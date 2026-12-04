"""One-command launcher to start FastAPI (8000) and The Culinary Hub web app (8501)."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import API_HOST, API_PORT, MENU_API_URL, UI_HOST, UI_PORT


def _detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "localhost"


def _wait_for_url(url: str, timeout_seconds: float = 15.0) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except URLError:
            time.sleep(0.3)
    return False


def main() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR)
    env["MENU_API_URL"] = MENU_API_URL

    print("Starting FastAPI backend...")
    api_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            API_HOST,
            "--port",
            str(API_PORT),
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    if not _wait_for_url(f"http://{API_HOST}:{API_PORT}/health"):
        print("ERROR: FastAPI backend did not become ready in time.")
        api_proc.terminate()
        sys.exit(1)

    lan_ip = _detect_lan_ip()
    print("\n" + "=" * 66)
    print("  The Culinary Hub — Guest & Admin (Single Host)")
    print("-" * 66)
    print(f"  Web App (Desktop/Laptop) : http://localhost:{UI_PORT}")
    print(f"  Web App (Phone same WiFi): http://{lan_ip}:{UI_PORT}")
    print("  Admin Access             : Click 'Admin' at top-right (credentials in .env)")
    print("-" * 66)
    print(f"  FastAPI Swagger Docs     : http://localhost:{API_PORT}/docs")
    print("=" * 66 + "\n")

    # Ensure Streamlit's static directory exists before startup so /app/static/ is mounted
    (ROOT_DIR / "frontend" / "static" / "photos").mkdir(parents=True, exist_ok=True)

    ui_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(ROOT_DIR / "frontend" / "app.py"),
            "--server.address",
            UI_HOST,
            "--server.port",
            str(UI_PORT),
            "--server.headless",
            "true",
        ],
        cwd=str(ROOT_DIR),
        env=env,
    )

    procs = [("FastAPI", api_proc), ("Streamlit UI", ui_proc)]
    try:
        while True:
            for name, proc in procs:
                if proc.poll() is not None:
                    print(f"{name} process exited.")
                    return
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nShutting down The Culinary Hub...")
    finally:
        for _, proc in reversed(procs):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    main()
