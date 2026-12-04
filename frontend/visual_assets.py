"""Cached static food photo server helpers, landing multi-food collage, and 50% food backdrop."""

from __future__ import annotations

import base64
import hashlib
import html
import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageEnhance, ImageOps

from frontend.icons import svg_logo, svg_ornament_divider

ROOT_DIR = Path(__file__).resolve().parent.parent
PHOTOS_DIR = ROOT_DIR / "backend" / "photos"
STATIC_DIR = ROOT_DIR / "frontend" / "static"
STATIC_PHOTOS_DIR = STATIC_DIR / "photos"
STATIC_COLLAGE_DIR = STATIC_DIR / "collage"

MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

# 12 visually verified signature dishes spanning Indian, Biryani, Bengali, Sushi, Italian,
# Thai, Mexican, Indo-Chinese, Desserts, Salads & Cocktails.
COLLAGE_PHOTO_FILES: tuple[str, ...] = (
    "hyderabadi_chicken_biryani.jpg",
    "paneer_tikka.jpg",
    "japanese_sushi.jpg",
    "italian_margherita.jpg",
    "bengali_shorshe_ilish.jpg",
    "gulab_jamun_rabri.jpg",
    "smoked_old_fashioned.jpg",
    "thai_green_curry.jpg",
    "mexican_chicken_tacos.jpg",
    "japanese_veg_ramen.jpg",
    "chilli_paneer_dry.jpg",
    "greens_burrata_salad.jpg",
)


def use_static_serving() -> bool:
    """Use ultra-fast Streamlit /app/static/ URLs in live mode; Base64 data URIs in isolated AppTest."""
    poll_env = os.getenv("MENU_POLL_INTERVAL", "").strip().lower()
    if poll_env in ("0", "off", "none", "false"):
        return False
    return os.getenv("MENU_USE_STATIC_PHOTOS", "1").strip().lower() not in ("0", "false", "off")


def _resolve_collage_paths(count: int = 12) -> list[Path]:
    """Return up to `count` verified food photo paths from backend/photos/."""
    selected: list[Path] = []
    seen: set[str] = set()

    for fname in COLLAGE_PHOTO_FILES:
        candidate = PHOTOS_DIR / fname
        if candidate.is_file():
            selected.append(candidate)
            seen.add(fname)
        if len(selected) >= count:
            return selected

    if PHOTOS_DIR.is_dir():
        for extra in sorted(PHOTOS_DIR.glob("*.jpg")):
            if extra.name not in seen:
                selected.append(extra)
                seen.add(extra.name)
            if len(selected) >= count:
                break

    return selected


def _encode_jpeg_bytes(img: Image.Image, quality: int = 74) -> bytes:
    buf = BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


@lru_cache(maxsize=1)
def get_collage_tile_data_uris() -> tuple[str, ...]:
    """Build 12 compact JPEG data URIs (320x220) for fallback / test mode."""
    uris: list[str] = []
    for path in _resolve_collage_paths(12):
        try:
            with Image.open(path) as src:
                tile = ImageOps.fit(
                    src.convert("RGB"),
                    (320, 220),
                    method=Image.Resampling.LANCZOS,
                )
                tile = ImageEnhance.Color(tile).enhance(1.08)
                b64 = base64.b64encode(_encode_jpeg_bytes(tile, quality=76)).decode("ascii")
                uris.append(f"data:image/jpeg;base64,{b64}")
        except Exception:
            continue
    return tuple(uris)


@lru_cache(maxsize=1)
def ensure_static_collage_urls() -> tuple[str, ...]:
    """Write 12 compact collage tiles into static/collage/ and return /app/static/ URLs."""
    STATIC_COLLAGE_DIR.mkdir(parents=True, exist_ok=True)
    urls: list[str] = []
    for idx, path in enumerate(_resolve_collage_paths(12), start=1):
        fname = f"tile_{idx:02d}.jpg"
        dest = STATIC_COLLAGE_DIR / fname
        if not dest.is_file() or dest.stat().st_mtime < path.stat().st_mtime:
            try:
                with Image.open(path) as src:
                    tile = ImageOps.fit(
                        src.convert("RGB"),
                        (320, 220),
                        method=Image.Resampling.LANCZOS,
                    )
                    tile = ImageEnhance.Color(tile).enhance(1.08)
                    _write_bytes_atomic(dest, _encode_jpeg_bytes(tile, quality=76))
            except Exception:
                continue
        urls.append(f"/app/static/collage/{fname}")
    return tuple(urls)


@lru_cache(maxsize=1)
def _build_backdrop_jpeg_bytes() -> bytes:
    """Compose a seamless 4x3 multi-food backdrop photograph (1280x720) for the 50%-opacity background."""
    paths = _resolve_collage_paths(12)
    if not paths:
        return b""

    cols, rows = 4, 3
    tile_w, tile_h = 320, 240
    gap = 4
    canvas_w = cols * tile_w + (cols - 1) * gap
    canvas_h = rows * tile_h + (rows - 1) * gap
    canvas = Image.new("RGB", (canvas_w, canvas_h), (41, 23, 17))

    for idx in range(cols * rows):
        path = paths[idx % len(paths)]
        r, c = divmod(idx, cols)
        try:
            with Image.open(path) as src:
                tile = ImageOps.fit(
                    src.convert("RGB"),
                    (tile_w, tile_h),
                    method=Image.Resampling.LANCZOS,
                )
                tile = ImageEnhance.Color(tile).enhance(1.05)
                tile = ImageEnhance.Contrast(tile).enhance(0.96)
                x = c * (tile_w + gap)
                y = r * (tile_h + gap)
                canvas.paste(tile, (x, y))
        except Exception:
            continue

    return _encode_jpeg_bytes(canvas, quality=72)


@lru_cache(maxsize=1)
def get_food_backdrop_data_uri() -> str:
    raw = _build_backdrop_jpeg_bytes()
    if not raw:
        return ""
    return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"


@lru_cache(maxsize=1)
def ensure_static_backdrop_url() -> str:
    """Write the composite multi-food backdrop to static/food_backdrop.jpg and return its static URL."""
    dest = STATIC_DIR / "food_backdrop.jpg"
    raw = _build_backdrop_jpeg_bytes()
    if not raw:
        return ""
    if not dest.is_file() or dest.stat().st_size != len(raw):
        _write_bytes_atomic(dest, raw)
    return "/app/static/food_backdrop.jpg"


_DISH_STATIC_CACHE: dict[tuple[str, str], str] = {}


def resolve_dish_photo_src(dish: dict[str, Any]) -> Optional[str]:
    """Return a fast /app/static/photos/... URL in live mode, or Base64 data URI in test/fallback mode."""
    photo_b64 = dish.get("photo_base64")
    if not photo_b64:
        return None
    mime = dish.get("photo_mime") or "image/jpeg"

    if not use_static_serving():
        return f"data:{mime};base64,{photo_b64}"

    dish_id = str(dish.get("id") or "dish")
    sig = hashlib.sha1(f"{dish_id}:{dish.get('updated_at', '')}:{len(photo_b64)}:{photo_b64[:48]}".encode("ascii")).hexdigest()[:10]
    cache_key = (dish_id, sig)
    cached_url = _DISH_STATIC_CACHE.get(cache_key)
    if cached_url:
        return cached_url

    ext = MIME_TO_EXT.get(mime.lower(), ".jpg")
    safe_id = "".join(ch for ch in dish_id if ch.isalnum() or ch in ("_", "-")) or "dish"
    fname = f"{safe_id}_{sig}{ext}"
    dest = STATIC_PHOTOS_DIR / fname
    if not dest.is_file():
        try:
            raw = base64.b64decode(photo_b64)
            _write_bytes_atomic(dest, raw)
        except Exception:
            return f"data:{mime};base64,{photo_b64}"

    url = f"/app/static/photos/{fname}"
    _DISH_STATIC_CACHE[cache_key] = url
    return url


def build_food_backdrop_css() -> str:
    """Return clean native CSS applying the 50%-transparency food background with zero z-index conflicts."""
    bg_url = ensure_static_backdrop_url() if use_static_serving() else get_food_backdrop_data_uri()
    if not bg_url:
        return ""

    return (
        "<style>"
        ".stApp {"
        "  background-color: #f6f1ea !important;"
        "  background-image:"
        "    linear-gradient(rgba(246, 241, 234, 0.50), rgba(246, 241, 234, 0.50)),"
        f'    url("{bg_url}") !important;'
        "  background-size: cover !important;"
        "  background-position: center center !important;"
        "  background-attachment: fixed !important;"
        "  background-repeat: no-repeat !important;"
        "}"
        ".menu-hero {"
        "  background-image:"
        "    linear-gradient(135deg, rgba(35, 20, 14, 0.84) 0%, rgba(107, 37, 16, 0.78) 58%, rgba(180, 83, 9, 0.74) 100%),"
        f'    url("{bg_url}") !important;'
        "  background-size: cover !important;"
        "  background-position: center center !important;"
        "}"
        ".menu-hero-admin {"
        "  background-image:"
        "    linear-gradient(135deg, rgba(17, 24, 39, 0.88) 0%, rgba(59, 29, 20, 0.84) 60%, rgba(154, 52, 18, 0.78) 100%),"
        f'    url("{bg_url}") !important;'
        "  background-size: cover !important;"
        "  background-position: center center !important;"
        "}"
        "@media (max-width: 768px) {"
        "  .stApp { background-attachment: scroll !important; }"
        "}"
        "</style>"
    )


def build_landing_splash_html(
    restaurant_name: str = "The Culinary Hub",
    subtitle: str = "Curated Global & Regional Kitchen • Crafted Fresh",
) -> str:
    """Build the multi-food photo collage loading screen shown in a temporary st.empty() slot."""
    tile_srcs = ensure_static_collage_urls() if use_static_serving() else get_collage_tile_data_uris()
    name_esc = html.escape(restaurant_name)
    sub_esc = html.escape(subtitle)

    tiles_html = "".join(
        f'<div class="tch-splash-tile" style="animation-delay:{idx * 45}ms;">'
        f'  <img src="{src}" alt="{name_esc} dish {idx + 1}" />'
        f"</div>"
        for idx, src in enumerate(tile_srcs)
    )

    return (
        '<div class="tch-splash-overlay" role="status" aria-label="Loading The Culinary Hub">'
        f'  <div class="tch-splash-collage">{tiles_html}</div>'
        '  <div class="tch-splash-scrim"></div>'
        '  <div class="tch-splash-center">'
        f'    <div class="tch-splash-emblem">{svg_logo(40, "#fef3c7")}</div>'
        '    <div class="tch-splash-eyebrow">Welcome To</div>'
        f'    <h1 class="tch-splash-title">{name_esc}</h1>'
        f'    <div class="tch-splash-ornament">{svg_ornament_divider()}</div>'
        f'    <div class="tch-splash-subtitle">{sub_esc}</div>'
        '    <div class="tch-splash-loader-track">'
        '      <div class="tch-splash-loader-fill"></div>'
        "    </div>"
        '    <div class="tch-splash-loading-text">Preparing Menu Card&hellip;</div>'
        "  </div>"
        "</div>"
    )
