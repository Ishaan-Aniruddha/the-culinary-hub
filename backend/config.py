"""Enterprise environment configuration loader for The Culinary Hub (.env + OS env)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT_DIR / ".env"

# Track whether ADMIN_USERS was explicitly injected by OS / CI / container before loading .env
_PREEXISTING_ADMIN_USERS: bool = "ADMIN_USERS" in os.environ
_DOTENV_ADMIN_USERS_SNAPSHOT: str | None = (
    dotenv_values(ENV_FILE).get("ADMIN_USERS") if ENV_FILE.is_file() else None
)

# Load project-level .env without overriding explicitly injected OS environment variables
load_dotenv(dotenv_path=ENV_FILE, override=False)


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _get_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return list(default)
    items = [part.strip() for part in raw.split(",") if part.strip()]
    return items or list(default)


def _get_float(name: str) -> float | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


APP_ENV: str = os.getenv("APP_ENV", "development").strip() or "development"
API_HOST: str = os.getenv("API_HOST", "127.0.0.1").strip() or "127.0.0.1"
API_PORT: int = _get_int("API_PORT", 8000)
UI_HOST: str = os.getenv("UI_HOST", "0.0.0.0").strip() or "0.0.0.0"
UI_PORT: int = _get_int("UI_PORT", 8501)
MENU_API_URL: str = (
    os.getenv("MENU_API_URL", f"http://{API_HOST}:{API_PORT}").strip().rstrip("/")
)
CORS_ALLOW_ORIGINS: list[str] = _get_list("CORS_ALLOW_ORIGINS", ["*"])
ADMIN_TOKEN_TTL_SECONDS: int = max(300, _get_int("ADMIN_TOKEN_TTL_HOURS", 12) * 3600)
GST_RATE_PERCENT: float = float(_get_float("GST_RATE_PERCENT") if _get_float("GST_RATE_PERCENT") is not None else 5.0)
PAYMENT_QR_WAIT_SECONDS: int = max(1, _get_int("PAYMENT_QR_WAIT_SECONDS", 30))
UPI_MERCHANT_ID: str = os.getenv("UPI_MERCHANT_ID", "theculinaryhub@upi").strip() or "theculinaryhub@upi"

# Optional static outlet location override (leave blank for automatic live pinpoint detection)
OUTLET_LABEL: str = os.getenv("OUTLET_LABEL", "").strip()
OUTLET_AREA: str = os.getenv("OUTLET_AREA", "").strip()
OUTLET_CITY: str = os.getenv("OUTLET_CITY", "").strip()
OUTLET_STATE: str = os.getenv("OUTLET_STATE", "").strip()
OUTLET_PINCODE: str = os.getenv("OUTLET_PINCODE", "").strip()
OUTLET_LAT: float | None = _get_float("OUTLET_LAT")
OUTLET_LNG: float | None = _get_float("OUTLET_LNG")


def load_env_admin_accounts(env_file: Path | None = None) -> list[dict[str, str]]:
    """Parse Admin accounts from OS environment variable or `.env` key `ADMIN_USERS`.

    12-Factor Precedence:
      1. Explicitly injected OS / CI / container env var `ADMIN_USERS` always wins.
      2. Otherwise reads fresh `ADMIN_USERS` directly from `.env` so local secret
         rotations take effect immediately without restarting FastAPI.

    Supports either:
      - Comma-separated `username:password` pairs (e.g. `Admin:secret,Aniruddha:pass`)
      - A JSON list of `{"username": ..., "password": ...}` objects
    """
    target_env = env_file if env_file is not None else ENV_FILE
    os_raw = os.environ.get("ADMIN_USERS")

    if env_file is None and os_raw is not None and (
        _PREEXISTING_ADMIN_USERS or os_raw != _DOTENV_ADMIN_USERS_SNAPSHOT
    ):
        raw = os_raw.strip()
    elif target_env.is_file():
        raw = str(dotenv_values(target_env).get("ADMIN_USERS") or "").strip()
    else:
        raw = (os_raw or "").strip()

    if not raw:
        return []

    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [
                    {
                        "username": str(item.get("username", "")).strip(),
                        "password": str(item.get("password", "")),
                    }
                    for item in parsed
                    if isinstance(item, dict) and str(item.get("username", "")).strip()
                ]
        except json.JSONDecodeError:
            return []

    accounts: list[dict[str, str]] = []
    for pair in raw.split(","):
        part = pair.strip()
        if not part or ":" not in part:
            continue
        username, password = part.split(":", 1)
        username = username.strip()
        password = password.strip()
        if username and password:
            accounts.append({"username": username, "password": password})
    return accounts
