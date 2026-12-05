"""In-memory Python dictionary storage and image helpers for the Restaurant Menu."""

from __future__ import annotations

import base64
import hmac
import json
import math
import os
import secrets
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import RLock
from typing import Any, Optional
from urllib.parse import quote_plus

from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

from backend.config import (
    ADMIN_TOKEN_TTL_SECONDS,
    GST_RATE_PERCENT,
    OUTLET_AREA,
    OUTLET_CITY,
    OUTLET_LABEL,
    OUTLET_LAT,
    OUTLET_LNG,
    OUTLET_PINCODE,
    OUTLET_STATE,
    PAYMENT_QR_WAIT_SECONDS,
    UPI_MERCHANT_ID,
    load_env_admin_accounts,
)
from backend.models import (
    CATEGORIES,
    CUISINES,
    DIETARY_TYPES,
    HIGHLIGHT_TAGS,
    INGREDIENTS,
    ORDER_STATUSES,
    SPICE_LEVELS,
    DishCreate,
    DishUpdate,
    GuestStatePayload,
    OrderAddItemsRequest,
    OrderCreate,
    OrderItemCreate,
    OrderStatusUpdate,
    OutletLocationUpdate,
)

MAX_IMAGE_WIDTH = 960
MAX_IMAGE_HEIGHT = 720
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB safety limit

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
PHOTOS_DIR = BACKEND_DIR / "photos"
MENU_DATA_FILE = DATA_DIR / "menu_data.json"
ORDERS_DATA_FILE = DATA_DIR / "orders_data.json"
GUEST_STATE_DATA_FILE = DATA_DIR / "guest_state_data.json"
OUTLET_DATA_FILE = DATA_DIR / "outlet_data.json"

MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Safely write JSON via a temp file + atomic replace so restarts never corrupt state."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, path)


def _load_photo_from_file(photo_path: Path) -> tuple[Optional[str], Optional[str]]:
    """Read an image file from disk and return (base64_str, mime_type)."""
    if not photo_path.is_file():
        return None, None
    try:
        raw = photo_path.read_bytes()
    except OSError:
        return None, None
    mime = EXT_TO_MIME.get(photo_path.suffix.lower(), "image/jpeg")
    return base64.b64encode(raw).decode("ascii"), mime


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_photo(
    photo_base64: Optional[str],
    photo_mime: Optional[str] = None,
) -> tuple[Optional[str], Optional[str]]:
    """Validate, resize, and normalize a base64-encoded dish photo."""
    if not photo_base64:
        return None, None

    raw_b64 = photo_base64.strip()
    detected_mime = photo_mime

    if raw_b64.startswith("data:") and "," in raw_b64:
        header, raw_b64 = raw_b64.split(",", 1)
        if not detected_mime and ";" in header:
            detected_mime = header[5:].split(";", 1)[0].strip().lower()

    try:
        image_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image data.") from exc

    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Image size exceeds the 10 MB limit.")

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            img.load()
            original_format = (img.format or "").upper()
            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )

            img.thumbnail((MAX_IMAGE_WIDTH, MAX_IMAGE_HEIGHT), Image.Resampling.LANCZOS)

            output = BytesIO()
            if has_alpha or original_format == "PNG":
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA")
                img.save(output, format="PNG", optimize=True)
                out_mime = "image/png"
            elif original_format == "WEBP":
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGB")
                img.save(output, format="WEBP", quality=85)
                out_mime = "image/webp"
            else:
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(output, format="JPEG", quality=85, optimize=True)
                out_mime = "image/jpeg"
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc

    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return encoded, out_mime


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, max_chars: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines[:3]


@lru_cache(maxsize=32)
def _generate_dish_thumbnail(
    name: str,
    category: str,
    cuisine: str,
    dietary_type: str,
    palette: tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
) -> tuple[str, str]:
    """Generate and cache a clean, appetizing PNG dish card thumbnail for starter items."""
    width, height = 640, 400
    top_rgb, bottom_rgb, accent_rgb = palette

    # Fast vertical gradient via 1px strip stretched to full canvas
    gradient_strip = Image.new("RGB", (1, height))
    pixels = [
        (
            int(top_rgb[0] * (1 - y / (height - 1)) + bottom_rgb[0] * (y / (height - 1))),
            int(top_rgb[1] * (1 - y / (height - 1)) + bottom_rgb[1] * (y / (height - 1))),
            int(top_rgb[2] * (1 - y / (height - 1)) + bottom_rgb[2] * (y / (height - 1))),
        )
        for y in range(height)
    ]
    gradient_strip.putdata(pixels)
    img = gradient_strip.resize((width, height))
    draw = ImageDraw.Draw(img)

    # Decorative stylized plate motif on the right side
    cx, cy = 490, 200
    draw.ellipse((cx - 125, cy - 125, cx + 125, cy + 125), fill=(255, 252, 246))
    draw.ellipse(
        (cx - 102, cy - 102, cx + 102, cy + 102),
        outline=accent_rgb,
        width=4,
    )
    draw.ellipse((cx - 72, cy - 72, cx + 72, cy + 72), fill=accent_rgb)
    draw.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=(255, 244, 224))

    # Garnish dots
    draw.ellipse((cx - 58, cy - 14, cx - 38, cy + 6), fill=(46, 139, 87))
    draw.ellipse((cx + 28, cy + 20, cx + 48, cy + 40), fill=(217, 119, 6))
    draw.ellipse((cx + 18, cy - 52, cx + 34, cy - 36), fill=(220, 38, 38))

    # Veg / Non-Veg indicator box at top-left
    badge_color = (22, 163, 74) if dietary_type.lower() == "veg" else (220, 38, 38)
    draw.rounded_rectangle((32, 30, 64, 62), radius=6, fill=(255, 255, 255), outline=badge_color, width=3)
    draw.ellipse((41, 39, 55, 53), fill=badge_color)

    font_tag = _load_font(18, bold=True)
    font_title = _load_font(34, bold=True)
    font_sub = _load_font(20, bold=False)

    tag_text = f"{cuisine.upper()}  •  {category.upper()}"
    draw.text((78, 35), tag_text, fill=(255, 248, 240), font=font_tag)

    # Dish title wrapped nicely on the left side
    lines = _wrap_text(name, max_chars=18)
    y_cursor = 120
    for line in lines:
        draw.text((34, y_cursor), line, fill=(255, 255, 255), font=font_title)
        y_cursor += 44

    draw.text((34, height - 58), "Freshly Prepared  •  House Special", fill=(245, 236, 225), font=font_sub)

    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii"), "image/png"


from backend.seed_catalog import SAMPLE_DISHES

SEED_PHOTO_NAMES: set[str] = {item["seed_photo"] for item in SAMPLE_DISHES}


class MenuDictionaryStore:
    """Python dictionary store for all restaurant menu dishes with automatic JSON + photo persistence."""

    def __init__(
        self,
        seed: bool = True,
        data_file: Optional[Path] = MENU_DATA_FILE,
        photos_dir: Path = PHOTOS_DIR,
        persist: bool = True,
    ) -> None:
        self._lock = RLock()
        self.dishes: dict[str, dict[str, Any]] = {}
        self._counter = 0
        self.data_file = data_file
        self.photos_dir = photos_dir
        self.persist = persist

        loaded = False
        if self.persist and self.data_file is not None and self.data_file.is_file():
            loaded = self._load_from_disk()

        if not loaded and seed:
            self._seed_defaults()
            self._save_to_disk()

    def _next_id(self) -> str:
        self._counter += 1
        return f"dish_{self._counter:03d}"

    def _save_photo_file(
        self,
        dish_id: str,
        photo_base64: Optional[str],
        photo_mime: Optional[str],
    ) -> Optional[str]:
        """Write an uploaded dish photo to backend/photos/<dish_id>.<ext> when persistence is enabled."""
        if not self.persist or not photo_base64:
            return None
        self.photos_dir.mkdir(parents=True, exist_ok=True)
        ext = MIME_TO_EXT.get((photo_mime or "image/jpeg").lower(), ".jpg")
        filename = f"{dish_id}_upload{ext}"
        target = self.photos_dir / filename
        target.write_bytes(base64.b64decode(photo_base64))
        return filename

    def _delete_uploaded_photo_file(self, photo_file: Optional[str]) -> None:
        """Delete a user-uploaded photo file (never deletes shared starter seed photos)."""
        if not self.persist or not photo_file or photo_file in SEED_PHOTO_NAMES:
            return
        candidate = self.photos_dir / photo_file
        if candidate.is_file():
            try:
                candidate.unlink()
            except OSError:
                pass

    def _save_to_disk(self) -> None:
        if not self.persist or self.data_file is None:
            return
        serialized_dishes: dict[str, dict[str, Any]] = {}
        for dish_id, record in self.dishes.items():
            entry = dict(record)
            # Keep JSON clean & fast when the photo is stored as a real image file on disk
            if entry.get("photo_file") and (self.photos_dir / entry["photo_file"]).is_file():
                entry.pop("photo_base64", None)
            serialized_dishes[dish_id] = entry

        _write_json_atomic(
            self.data_file,
            {
                "counter": self._counter,
                "dishes": serialized_dishes,
            },
        )

    def _load_from_disk(self) -> bool:
        if self.data_file is None or not self.data_file.is_file():
            return False
        try:
            raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False

        dishes_raw = raw.get("dishes")
        if not isinstance(dishes_raw, dict):
            return False

        self.dishes.clear()
        self._counter = int(raw.get("counter", len(dishes_raw)))
        for dish_id, item in dishes_raw.items():
            record = dict(item)
            photo_file = record.get("photo_file")
            if photo_file and not record.get("photo_base64"):
                b64, mime = _load_photo_from_file(self.photos_dir / photo_file)
                record["photo_base64"] = b64
                record["photo_mime"] = mime or record.get("photo_mime")
            record.setdefault("highlights", [])
            record.setdefault("photo_base64", None)
            record.setdefault("photo_mime", None)
            record.setdefault("photo_file", photo_file)
            self.dishes[dish_id] = record
        return True

    def _public_record(self, record: dict[str, Any]) -> dict[str, Any]:
        out = dict(record)
        out.pop("photo_file", None)
        return out

    def _seed_defaults(self) -> None:
        now = _utc_now_iso()
        for item in SAMPLE_DISHES:
            seed_name = item.get("seed_photo")
            photo_b64, photo_mime = (
                _load_photo_from_file(self.photos_dir / seed_name)
                if seed_name
                else (None, None)
            )
            photo_file: Optional[str] = seed_name if photo_b64 else None
            if not photo_b64:
                photo_b64, photo_mime = _generate_dish_thumbnail(
                    name=item["name"],
                    category=item["category"],
                    cuisine=item["cuisine"],
                    dietary_type=item["dietary_type"],
                    palette=item["palette"],
                )
            dish_id = self._next_id()
            self.dishes[dish_id] = {
                "id": dish_id,
                "name": item["name"],
                "price": round(float(item["price"]), 2),
                "description": item["description"],
                "dietary_type": item["dietary_type"],
                "category": item["category"],
                "ingredients": list(item["ingredients"]),
                "cuisine": item["cuisine"],
                "spice_level": item["spice_level"],
                "serving_info": item["serving_info"],
                "highlights": list(item.get("highlights", [])),
                "is_available": True,
                "photo_base64": photo_b64,
                "photo_mime": photo_mime,
                "photo_file": photo_file,
                "created_at": now,
                "updated_at": now,
            }

    def reset(self, seed: bool = True) -> None:
        with self._lock:
            self.dishes.clear()
            self._counter = 0
            if seed:
                self._seed_defaults()
            self._save_to_disk()

    def create_dish(self, payload: DishCreate) -> dict[str, Any]:
        photo_b64, photo_mime = normalize_photo(payload.photo_base64, payload.photo_mime)
        now = _utc_now_iso()
        with self._lock:
            dish_id = self._next_id()
            photo_file = self._save_photo_file(dish_id, photo_b64, photo_mime)
            record: dict[str, Any] = {
                "id": dish_id,
                "name": payload.name,
                "price": round(float(payload.price), 2),
                "description": payload.description,
                "dietary_type": payload.dietary_type,
                "category": payload.category,
                "ingredients": list(payload.ingredients),
                "cuisine": payload.cuisine,
                "spice_level": payload.spice_level,
                "serving_info": payload.serving_info,
                "highlights": list(payload.highlights),
                "is_available": payload.is_available,
                "photo_base64": photo_b64,
                "photo_mime": photo_mime,
                "photo_file": photo_file,
                "created_at": now,
                "updated_at": now,
            }
            self.dishes[dish_id] = record
            self._save_to_disk()
            return self._public_record(record)

    def get_dish(self, dish_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            record = self.dishes.get(dish_id)
            return self._public_record(record) if record is not None else None

    def list_dishes(
        self,
        dietary_types: Optional[list[str]] = None,
        categories: Optional[list[str]] = None,
        ingredients: Optional[list[str]] = None,
        cuisines: Optional[list[str]] = None,
        highlights: Optional[list[str]] = None,
        search: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        available_only: bool = False,
        match_all_ingredients: bool = False,
        sort_by: str = "newest",
    ) -> list[dict[str, Any]]:
        dietary_set = {d.strip().lower() for d in (dietary_types or []) if d.strip()}
        category_set = {c.strip().lower() for c in (categories or []) if c.strip()}
        ingredient_set = {i.strip().lower() for i in (ingredients or []) if i.strip()}
        cuisine_set = {c.strip().lower() for c in (cuisines or []) if c.strip()}
        highlight_set = {h.strip().lower() for h in (highlights or []) if h.strip()}
        query = search.strip().lower() if search and search.strip() else None

        with self._lock:
            records = list(self.dishes.values())

        results: list[dict[str, Any]] = []
        for dish in records:
            if available_only and not dish["is_available"]:
                continue

            if dietary_set and dish["dietary_type"].lower() not in dietary_set:
                continue

            if category_set and dish["category"].lower() not in category_set:
                continue

            if cuisine_set and dish["cuisine"].lower() not in cuisine_set:
                continue

            if highlight_set:
                dish_hl_set = {h.lower() for h in dish.get("highlights", [])}
                if dish_hl_set.isdisjoint(highlight_set):
                    continue

            if ingredient_set:
                dish_ing_set = {ing.lower() for ing in dish["ingredients"]}
                if match_all_ingredients:
                    if not ingredient_set.issubset(dish_ing_set):
                        continue
                else:
                    if dish_ing_set.isdisjoint(ingredient_set):
                        continue

            if min_price is not None and dish["price"] < min_price:
                continue

            if max_price is not None and dish["price"] > max_price:
                continue

            if query:
                searchable = " ".join(
                    [
                        dish["name"],
                        dish["description"],
                        dish["dietary_type"],
                        dish["category"],
                        dish["cuisine"],
                        dish["spice_level"],
                        dish["serving_info"],
                        " ".join(dish["ingredients"]),
                        " ".join(dish.get("highlights", [])),
                    ]
                ).lower()
                if query not in searchable:
                    continue

            results.append(self._public_record(dish))

        if sort_by == "name_asc":
            results.sort(key=lambda d: d["name"].lower())
        elif sort_by == "name_desc":
            results.sort(key=lambda d: d["name"].lower(), reverse=True)
        elif sort_by == "price_asc":
            results.sort(key=lambda d: (d["price"], d["name"].lower()))
        elif sort_by == "price_desc":
            results.sort(key=lambda d: (-d["price"], d["name"].lower()))
        else:
            # Default: newest added first
            results.sort(key=lambda d: d["id"], reverse=True)

        return results

    def update_dish(self, dish_id: str, payload: DishUpdate) -> Optional[dict[str, Any]]:
        update_data = payload.model_dump(exclude_unset=True)
        remove_photo = update_data.pop("remove_photo", False)

        # Validate & normalize new photo outside lock if provided
        new_photo_provided = "photo_base64" in update_data and update_data["photo_base64"] is not None
        normalized_b64: Optional[str] = None
        normalized_mime: Optional[str] = None
        if new_photo_provided:
            normalized_b64, normalized_mime = normalize_photo(
                update_data.get("photo_base64"),
                update_data.get("photo_mime"),
            )

        with self._lock:
            existing = self.dishes.get(dish_id)
            if existing is None:
                return None

            for field in (
                "name",
                "description",
                "dietary_type",
                "category",
                "cuisine",
                "spice_level",
                "serving_info",
                "is_available",
            ):
                if field in update_data and update_data[field] is not None:
                    existing[field] = update_data[field]

            if "price" in update_data and update_data["price"] is not None:
                existing["price"] = round(float(update_data["price"]), 2)

            if "ingredients" in update_data and update_data["ingredients"] is not None:
                existing["ingredients"] = list(update_data["ingredients"])

            if "highlights" in update_data and update_data["highlights"] is not None:
                existing["highlights"] = list(update_data["highlights"])

            if remove_photo:
                self._delete_uploaded_photo_file(existing.get("photo_file"))
                existing["photo_base64"] = None
                existing["photo_mime"] = None
                existing["photo_file"] = None
            elif new_photo_provided:
                self._delete_uploaded_photo_file(existing.get("photo_file"))
                existing["photo_base64"] = normalized_b64
                existing["photo_mime"] = normalized_mime
                existing["photo_file"] = self._save_photo_file(
                    dish_id,
                    normalized_b64,
                    normalized_mime,
                )

            existing["updated_at"] = _utc_now_iso()
            self._save_to_disk()
            return self._public_record(existing)

    def delete_dish(self, dish_id: str) -> bool:
        with self._lock:
            removed = self.dishes.pop(dish_id, None)
            if removed is None:
                return False
            self._delete_uploaded_photo_file(removed.get("photo_file"))
            self._save_to_disk()
            return True

    def get_options(self) -> dict[str, list[str]]:
        def _merge(defaults: list[str], extras: set[str]) -> list[str]:
            seen = {d.lower() for d in defaults}
            merged = list(defaults)
            for item in sorted(extras, key=str.lower):
                if item.lower() not in seen:
                    seen.add(item.lower())
                    merged.append(item)
            return merged

        with self._lock:
            values = list(self.dishes.values())

        extra_dietary = {d["dietary_type"] for d in values}
        extra_categories = {d["category"] for d in values}
        extra_ingredients = {ing for d in values for ing in d["ingredients"]}
        extra_cuisines = {d["cuisine"] for d in values}
        extra_spice = {d["spice_level"] for d in values if d["spice_level"]}
        extra_highlights = {h for d in values for h in d.get("highlights", [])}

        return {
            "dietary_types": _merge(DIETARY_TYPES, extra_dietary),
            "categories": _merge(CATEGORIES, extra_categories),
            "ingredients": _merge(INGREDIENTS, extra_ingredients),
            "cuisines": _merge(CUISINES, extra_cuisines),
            "spice_levels": _merge(SPICE_LEVELS, extra_spice),
            "highlights": _merge(HIGHLIGHT_TAGS, extra_highlights),
        }


# Global in-memory store instance and direct dictionary reference
menu_store = MenuDictionaryStore(seed=True)
MENU_STORE: dict[str, dict[str, Any]] = menu_store.dishes


class TableBookingConflictError(ValueError):
    """Raised when a different guest tries to order for an already-booked active table."""


ACTIVE_BOOKING_STATUSES: set[str] = {"Pending", "Preparing", "Ready", "Served"}


def _normalize_table_key(table_number: str) -> str:
    """Normalize 'Table 5', 'table-5', or '5' to a consistent key for booking checks."""
    cleaned = table_number.strip().lower()
    if cleaned.startswith("table"):
        cleaned = cleaned[5:].strip(" -:#")
    return cleaned or table_number.strip().lower()


def _derive_order_status(items: list[dict[str, Any]]) -> str:
    """Derive overall order status from its individual line-item statuses."""
    active = [it for it in items if it.get("status") != "Cancelled"]
    if not active:
        return "Cancelled"

    statuses = {it.get("status", "Pending") for it in active}
    if statuses == {"Completed"}:
        return "Completed"
    if statuses.issubset({"Served", "Completed"}) and "Served" in statuses:
        return "Served"
    if statuses.issubset({"Ready", "Served", "Completed"}) and "Ready" in statuses:
        return "Ready"
    if "Preparing" in statuses:
        return "Preparing"
    if "Pending" in statuses:
        return "Pending"
    return "Pending"


def _build_upi_payload(bill_number: str, grand_total: float) -> str:
    note = quote_plus(f"The Culinary Hub {bill_number}".strip())
    return (
        f"upi://pay?pa={quote_plus(UPI_MERCHANT_ID)}"
        f"&pn=The%20Culinary%20Hub&am={grand_total:.2f}&cu=INR&tn={note}"
    )


def _sync_billing_totals(order: dict[str, Any]) -> None:
    """Ensure GST-only billing fields are always populated cleanly on every order record."""
    subtotal = round(float(order.get("total_amount", 0.0)), 2)
    gst_rate = round(float(order.get("gst_rate", GST_RATE_PERCENT) or GST_RATE_PERCENT), 2)
    gst_amount = round(subtotal * (gst_rate / 100.0), 2)
    grand_total = round(subtotal + gst_amount, 2)

    order["subtotal"] = subtotal
    order["gst_rate"] = gst_rate
    order["gst_amount"] = gst_amount
    order["grand_total"] = grand_total
    order.setdefault("bill_generated", False)
    order.setdefault("bill_number", "")
    order.setdefault("bill_generated_at", "")
    order.setdefault("payment_status", "Unpaid")
    order.setdefault("payment_initiated_at", "")
    order.setdefault("payment_confirm_at", None)
    order.setdefault("payment_remaining_seconds", 0)
    order.setdefault("paid_at", "")
    order.setdefault("receipt_number", "")
    if order.get("bill_number"):
        order["upi_payload"] = _build_upi_payload(str(order["bill_number"]), grand_total)
    else:
        order.setdefault("upi_payload", "")


def _recompute_order_summary(order: dict[str, Any]) -> None:
    """Recalculate payable total_items, total_amount, GST totals, and overall order status."""
    total_items = 0
    total_amount = 0.0
    for item in order["items"]:
        if item.get("status") != "Cancelled":
            total_items += int(item["quantity"])
            total_amount = round(total_amount + float(item["line_total"]), 2)
    order["total_items"] = total_items
    order["total_amount"] = total_amount
    order["status"] = _derive_order_status(order["items"])
    _sync_billing_totals(order)


def _copy_order(record: dict[str, Any]) -> dict[str, Any]:
    copied = dict(record)
    copied["items"] = [dict(it) for it in record["items"]]
    return copied


class OrderDictionaryStore:
    """Python dictionary store for guest orders, per-item statuses, and active table bookings with JSON persistence."""

    def __init__(
        self,
        menu: MenuDictionaryStore,
        data_file: Optional[Path] = ORDERS_DATA_FILE,
        persist: bool = True,
    ) -> None:
        self._lock = RLock()
        self._menu = menu
        self.orders: dict[str, dict[str, Any]] = {}
        self._counter = 0
        self._item_counter = 0
        self.data_file = data_file
        self.persist = persist

        if self.persist and self.data_file is not None and self.data_file.is_file():
            self._load_from_disk()

    def _next_id(self) -> str:
        self._counter += 1
        return f"ORD-{self._counter:03d}"

    def _next_item_id(self) -> str:
        self._item_counter += 1
        return f"itm_{self._item_counter:04d}"

    def _save_to_disk(self) -> None:
        if not self.persist or self.data_file is None:
            return
        _write_json_atomic(
            self.data_file,
            {
                "counter": self._counter,
                "item_counter": self._item_counter,
                "orders": self.orders,
            },
        )

    def _load_from_disk(self) -> bool:
        if self.data_file is None or not self.data_file.is_file():
            return False
        try:
            raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False

        orders_raw = raw.get("orders")
        if not isinstance(orders_raw, dict):
            return False

        self.orders.clear()
        self._counter = int(raw.get("counter", len(orders_raw)))
        self._item_counter = int(raw.get("item_counter", 0))
        for oid, order in orders_raw.items():
            record = _copy_order(order)
            # Backfill item_id / status / billing fields safely if loading an older record
            for item in record.get("items", []):
                if not item.get("item_id"):
                    item["item_id"] = self._next_item_id()
                item.setdefault("status", record.get("status", "Pending"))
                item.setdefault("added_at", record.get("created_at", ""))
            _sync_billing_totals(record)
            self.orders[oid] = record
        return True

    @staticmethod
    def _order_seq_suffix(order_id: str) -> str:
        digits = "".join(ch for ch in order_id if ch.isdigit())
        return digits.zfill(3) if digits else "001"

    def _auto_finalize_payment_if_due(self, record: dict[str, Any]) -> bool:
        """Automatically transition Pending QR -> Paid once the 30-second countdown elapses."""
        _sync_billing_totals(record)
        if record.get("payment_status") != "Pending QR":
            record["payment_remaining_seconds"] = 0
            return False

        confirm_at = record.get("payment_confirm_at")
        now_ts = datetime.now(timezone.utc).timestamp()
        if confirm_at is None or now_ts >= float(confirm_at):
            now_iso = _utc_now_iso()
            record["payment_status"] = "Paid"
            record["paid_at"] = now_iso
            record["payment_remaining_seconds"] = 0
            if not record.get("receipt_number"):
                record["receipt_number"] = f"TCH-RCPT-{self._order_seq_suffix(record['id'])}"
            record["updated_at"] = now_iso
            return True

        record["payment_remaining_seconds"] = max(1, int(math.ceil(float(confirm_at) - now_ts)))
        return False

    def reset(self) -> None:
        with self._lock:
            self.orders.clear()
            self._counter = 0
            self._item_counter = 0
            self._save_to_disk()

    def _resolve_requested_items(
        self,
        items_req: list[OrderItemCreate],
        now: str,
    ) -> list[dict[str, Any]]:
        """Validate requested dishes against MENU_STORE and build fresh Pending line items."""
        merged_qty: dict[str, int] = {}
        for item in items_req:
            merged_qty[item.dish_id] = merged_qty.get(item.dish_id, 0) + item.quantity

        resolved: list[dict[str, Any]] = []
        for dish_id, qty in merged_qty.items():
            dish = self._menu.get_dish(dish_id)
            if dish is None:
                raise KeyError(f"Dish '{dish_id}' does not exist in the menu.")
            if not dish.get("is_available", True):
                raise ValueError(f"Dish '{dish['name']}' is currently unavailable.")

            unit_price = round(float(dish["price"]), 2)
            line_total = round(unit_price * qty, 2)
            resolved.append(
                {
                    "item_id": self._next_item_id(),
                    "dish_id": dish["id"],
                    "name": dish["name"],
                    "dietary_type": dish["dietary_type"],
                    "category": dish["category"],
                    "cuisine": dish["cuisine"],
                    "unit_price": unit_price,
                    "quantity": qty,
                    "line_total": line_total,
                    "status": ORDER_STATUSES[0],
                    "added_at": now,
                }
            )
        return resolved

    def _assert_no_table_conflict(
        self,
        table_number: str,
        guest_name: str,
        ignore_order_id: Optional[str] = None,
    ) -> None:
        target_table_key = _normalize_table_key(table_number)
        guest_lower = guest_name.strip().lower()
        for existing in self.orders.values():
            if ignore_order_id and existing["id"] == ignore_order_id:
                continue
            if existing["status"] not in ACTIVE_BOOKING_STATUSES:
                continue
            if _normalize_table_key(existing["table_number"]) == target_table_key:
                if existing["guest_name"].strip().lower() != guest_lower:
                    raise TableBookingConflictError(
                        f"Table '{existing['table_number']}' is currently booked by "
                        f"{existing['guest_name']} ({existing['id']}). Please verify your Table No."
                    )

    def list_booked_tables(self) -> list[dict[str, str]]:
        """Return currently booked tables (orders in Pending, Preparing, Ready, or Served status)."""
        with self._lock:
            booked: dict[str, dict[str, str]] = {}
            for order in self.orders.values():
                if order["status"] in ACTIVE_BOOKING_STATUSES:
                    tkey = _normalize_table_key(order["table_number"])
                    if tkey not in booked:
                        booked[tkey] = {
                            "table_number": order["table_number"],
                            "guest_name": order["guest_name"],
                            "order_id": order["id"],
                            "status": order["status"],
                        }
            return list(booked.values())

    def create_order(self, payload: OrderCreate) -> dict[str, Any]:
        now = _utc_now_iso()
        with self._lock:
            self._assert_no_table_conflict(payload.table_number, payload.guest_name)
            resolved_items = self._resolve_requested_items(payload.items, now)
            order_id = self._next_id()
            record: dict[str, Any] = {
                "id": order_id,
                "guest_name": payload.guest_name,
                "table_number": payload.table_number,
                "notes": payload.notes,
                "items": resolved_items,
                "total_items": 0,
                "total_amount": 0.0,
                "status": ORDER_STATUSES[0],
                "created_at": now,
                "updated_at": now,
            }
            _recompute_order_summary(record)
            self.orders[order_id] = record
            self._save_to_disk()
            return _copy_order(record)

    def add_items_to_order(
        self,
        order_id: str,
        payload: OrderAddItemsRequest,
    ) -> Optional[dict[str, Any]]:
        """Append new Pending items to an active order (Pending, Preparing, Ready, or Served)."""
        now = _utc_now_iso()
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None
            if existing["status"] == "Cancelled":
                raise ValueError("Cannot add items to a cancelled order. Please place a new order.")
            if existing["status"] == "Completed":
                raise ValueError(
                    "Cannot add items to a Completed order because the guests have already left "
                    "and the table is closed. Please place a new order."
                )

            self._assert_no_table_conflict(
                existing["table_number"],
                existing["guest_name"],
                ignore_order_id=order_id,
            )

            new_items = self._resolve_requested_items(payload.items, now)
            existing["items"].extend(new_items)
            _recompute_order_summary(existing)
            existing["updated_at"] = now
            self._save_to_disk()
            return _copy_order(existing)

    def delete_order_item(self, order_id: str, item_id: str) -> Optional[dict[str, Any]]:
        """Delete a single specific item from an order ONLY while that item's status is Pending."""
        now = _utc_now_iso()
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None

            target_idx: Optional[int] = None
            target_item: Optional[dict[str, Any]] = None
            for idx, item in enumerate(existing["items"]):
                if item["item_id"] == item_id:
                    target_idx = idx
                    target_item = item
                    break

            if target_idx is None or target_item is None:
                raise LookupError(f"Item '{item_id}' not found in order '{order_id}'.")

            if target_item.get("status") != "Pending":
                raise ValueError(
                    f"Only Pending items can be deleted. '{target_item['name']}' is already {target_item['status']}."
                )

            existing["items"].pop(target_idx)
            _recompute_order_summary(existing)
            existing["updated_at"] = now
            self._save_to_disk()
            return _copy_order(existing)

    def update_item_status(
        self,
        order_id: str,
        item_id: str,
        payload: OrderStatusUpdate,
    ) -> Optional[dict[str, Any]]:
        """Update an individual item's own status (Admin) and recompute overall order summary."""
        now = _utc_now_iso()
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None
            if existing["status"] == "Completed":
                raise ValueError(
                    "Completed orders are closed because the guests have already left. "
                    "Items cannot be modified or cancelled; only deleting the order record is allowed."
                )

            target_item = next((it for it in existing["items"] if it["item_id"] == item_id), None)
            if target_item is None:
                raise LookupError(f"Item '{item_id}' not found in order '{order_id}'.")

            target_item["status"] = payload.status
            _recompute_order_summary(existing)
            existing["updated_at"] = now
            self._save_to_disk()
            return _copy_order(existing)

    def get_order(self, order_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            record = self.orders.get(order_id)
            if record is None:
                return None
            if self._auto_finalize_payment_if_due(record):
                self._save_to_disk()
            return _copy_order(record)

    def list_orders(self, status_filter: Optional[str] = None) -> list[dict[str, Any]]:
        target = status_filter.strip().lower() if status_filter and status_filter.strip() else None
        with self._lock:
            changed = False
            for rec in self.orders.values():
                if self._auto_finalize_payment_if_due(rec):
                    changed = True
            if changed:
                self._save_to_disk()
            records = list(self.orders.values())
        if target:
            records = [r for r in records if r["status"].lower() == target]
        records.sort(key=lambda r: r["id"], reverse=True)
        return [_copy_order(r) for r in records]

    def generate_bill(self, order_id: str) -> Optional[dict[str, Any]]:
        """Guest self-service bill generation: marks order Completed (frees table) and adds GST only."""
        now = _utc_now_iso()
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None
            if existing["status"] == "Cancelled":
                raise ValueError("Cannot generate a bill for a cancelled order.")

            active_items = [it for it in existing["items"] if it.get("status") != "Cancelled"]
            if not active_items:
                raise ValueError("Cannot generate a bill for an order with no active items.")

            if existing.get("bill_generated"):
                if self._auto_finalize_payment_if_due(existing):
                    self._save_to_disk()
                return _copy_order(existing)

            # Mark every active line item & the order Completed automatically without Admin intervention
            for item in active_items:
                item["status"] = "Completed"
            _recompute_order_summary(existing)
            existing["status"] = "Completed"
            existing["bill_generated"] = True
            existing["bill_number"] = f"TCH-BILL-{self._order_seq_suffix(order_id)}"
            existing["bill_generated_at"] = now
            existing["payment_status"] = "Unpaid"
            existing["payment_remaining_seconds"] = 0
            existing["updated_at"] = now
            _sync_billing_totals(existing)
            self._save_to_disk()
            return _copy_order(existing)

    def initiate_payment(
        self,
        order_id: str,
        wait_seconds: Optional[int] = None,
    ) -> Optional[dict[str, Any]]:
        """Start QR payment for a billed order; auto-updates to Paid with receipt after 30 seconds."""
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat(timespec="seconds")
        duration = PAYMENT_QR_WAIT_SECONDS if wait_seconds is None else max(0, int(wait_seconds))

        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None
            if existing["status"] == "Cancelled":
                raise ValueError("Cannot pay for a cancelled order.")

            # Ensure bill is generated & order is Completed before starting payment
            if not existing.get("bill_generated"):
                active_items = [it for it in existing["items"] if it.get("status") != "Cancelled"]
                if not active_items:
                    raise ValueError("Cannot pay for an order with no active items.")
                for item in active_items:
                    item["status"] = "Completed"
                _recompute_order_summary(existing)
                existing["status"] = "Completed"
                existing["bill_generated"] = True
                existing["bill_number"] = f"TCH-BILL-{self._order_seq_suffix(order_id)}"
                existing["bill_generated_at"] = now_iso
                _sync_billing_totals(existing)

            if existing.get("payment_status") == "Paid":
                return _copy_order(existing)

            if existing.get("payment_status") == "Pending QR":
                if self._auto_finalize_payment_if_due(existing):
                    self._save_to_disk()
                return _copy_order(existing)

            existing["payment_status"] = "Pending QR"
            existing["payment_initiated_at"] = now_iso
            existing["payment_confirm_at"] = now_dt.timestamp() + duration
            existing["payment_remaining_seconds"] = duration
            existing["updated_at"] = now_iso
            _sync_billing_totals(existing)
            self._auto_finalize_payment_if_due(existing)
            self._save_to_disk()
            return _copy_order(existing)

    def update_status(self, order_id: str, payload: OrderStatusUpdate) -> Optional[dict[str, Any]]:
        now = _utc_now_iso()
        with self._lock:
            existing = self.orders.get(order_id)
            if existing is None:
                return None
            if existing["status"] == "Completed" and payload.status != "Completed":
                raise ValueError(
                    "Completed orders cannot be cancelled or reopened because the guests have "
                    "already left and the table is free. Only deleting the record is allowed."
                )
            # Sync non-cancelled items (or all items if cancelling) to keep per-item & order status consistent
            if payload.status == "Cancelled":
                for item in existing["items"]:
                    item["status"] = "Cancelled"
            else:
                for item in existing["items"]:
                    if item.get("status") != "Cancelled":
                        item["status"] = payload.status
            _recompute_order_summary(existing)
            existing["status"] = payload.status
            existing["updated_at"] = now
            self._save_to_disk()
            return _copy_order(existing)

    def delete_order(self, order_id: str) -> bool:
        with self._lock:
            deleted = self.orders.pop(order_id, None) is not None
            if deleted:
                self._save_to_disk()
            return deleted


order_store = OrderDictionaryStore(menu_store)
ORDER_STORE: dict[str, dict[str, Any]] = order_store.orders


ADMIN_CREDENTIALS_PATH = Path(__file__).resolve().parent / "admin_credentials.json"


class AdminAuthStore:
    """Verifies admin ID/password via .env (fallback: JSON file) and manages expiring session tokens."""

    def __init__(
        self,
        credentials_path: Path = ADMIN_CREDENTIALS_PATH,
        token_ttl_seconds: int = ADMIN_TOKEN_TTL_SECONDS,
    ) -> None:
        self._lock = RLock()
        self.credentials_path = credentials_path
        self.token_ttl_seconds = token_ttl_seconds
        self.sessions: dict[str, dict[str, Any]] = {}

    def _load_admins(self) -> list[dict[str, str]]:
        # Priority 1: Enterprise .env / OS environment variable (`ADMIN_USERS`)
        env_admins = load_env_admin_accounts()
        if env_admins:
            return env_admins
        # Priority 2: Optional local JSON fallback (`backend/admin_credentials.json`)
        if not self.credentials_path.exists():
            return []
        try:
            data = json.loads(self.credentials_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        admins = data.get("admins", [])
        return [a for a in admins if isinstance(a, dict)]

    def login(self, username: str, password: str) -> Optional[dict[str, Any]]:
        for entry in self._load_admins():
            stored_user = str(entry.get("username", ""))
            stored_pass = str(entry.get("password", ""))
            if hmac.compare_digest(username, stored_user) and hmac.compare_digest(
                password, stored_pass
            ):
                token = secrets.token_urlsafe(32)
                now = datetime.now(timezone.utc)
                session_info: dict[str, Any] = {
                    "username": stored_user,
                    "token": token,
                    "logged_in_at": now.isoformat(),
                    "expires_at": now.timestamp() + self.token_ttl_seconds,
                }
                with self._lock:
                    self.sessions[token] = session_info
                return dict(session_info)
        return None

    def verify_token(self, token: Optional[str]) -> Optional[dict[str, Any]]:
        if not token:
            return None
        now_ts = datetime.now(timezone.utc).timestamp()
        with self._lock:
            session = self.sessions.get(token)
            if session is None:
                return None
            if float(session.get("expires_at", 0)) < now_ts:
                self.sessions.pop(token, None)
                return None
            return dict(session)

    def logout(self, token: Optional[str]) -> bool:
        if not token:
            return False
        with self._lock:
            return self.sessions.pop(token, None) is not None

    def reset(self) -> None:
        with self._lock:
            self.sessions.clear()


admin_auth_store = AdminAuthStore()
ADMIN_SESSIONS: dict[str, dict[str, Any]] = admin_auth_store.sessions


class GuestStateDictionaryStore:
    """Thread-safe Python dictionary store persisting Guest Cart & session state across restarts."""

    def __init__(
        self,
        data_file: Optional[Path] = GUEST_STATE_DATA_FILE,
        persist: bool = True,
    ) -> None:
        self._lock = RLock()
        self.states: dict[str, dict[str, Any]] = {}
        self.data_file = data_file
        self.persist = persist
        if self.persist and self.data_file is not None and self.data_file.is_file():
            self._load_from_disk()

    @staticmethod
    def _normalize_session_id(session_id: str) -> str:
        cleaned = "".join(ch for ch in session_id.strip() if ch.isalnum() or ch in ("_", "-"))[:64]
        return cleaned or "default"

    @staticmethod
    def _empty_state(session_id: str) -> dict[str, Any]:
        return {
            "session_id": session_id,
            "cart": {},
            "guest_name": "",
            "table_number": "",
            "notes": "",
            "order_ids": [],
            "append_order_id": None,
            "updated_at": "",
        }

    def _copy_state(self, state: dict[str, Any]) -> dict[str, Any]:
        copied = dict(state)
        copied["cart"] = dict(state.get("cart", {}))
        copied["order_ids"] = list(state.get("order_ids", []))
        return copied

    def _save_to_disk(self) -> None:
        if not self.persist or self.data_file is None:
            return
        _write_json_atomic(self.data_file, {"states": self.states})

    def _load_from_disk(self) -> bool:
        if self.data_file is None or not self.data_file.is_file():
            return False
        try:
            raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        saved = raw.get("states")
        if not isinstance(saved, dict):
            return False
        with self._lock:
            self.states.clear()
            for raw_sid, item in saved.items():
                if not isinstance(item, dict):
                    continue
                sid = self._normalize_session_id(str(raw_sid))
                self.states[sid] = {
                    "session_id": sid,
                    "cart": {
                        str(k): int(v)
                        for k, v in (item.get("cart") or {}).items()
                        if isinstance(v, (int, float)) and 1 <= int(v) <= 99
                    },
                    "guest_name": str(item.get("guest_name") or ""),
                    "table_number": str(item.get("table_number") or ""),
                    "notes": str(item.get("notes") or ""),
                    "order_ids": [str(o) for o in (item.get("order_ids") or []) if str(o).strip()],
                    "append_order_id": item.get("append_order_id") or None,
                    "updated_at": str(item.get("updated_at") or ""),
                }
        return True

    def reset(self) -> None:
        with self._lock:
            self.states.clear()
            self._save_to_disk()

    def get_state(self, session_id: str = "default") -> dict[str, Any]:
        sid = self._normalize_session_id(session_id)
        with self._lock:
            existing = self.states.get(sid)
            if existing is None:
                return self._empty_state(sid)
            return self._copy_state(existing)

    def save_state(self, session_id: str, payload: GuestStatePayload) -> dict[str, Any]:
        sid = self._normalize_session_id(session_id)
        record = {
            "session_id": sid,
            "cart": dict(payload.cart),
            "guest_name": payload.guest_name,
            "table_number": payload.table_number,
            "notes": payload.notes,
            "order_ids": list(payload.order_ids),
            "append_order_id": payload.append_order_id,
            "updated_at": _utc_now_iso(),
        }
        with self._lock:
            self.states[sid] = record
            self._save_to_disk()
            return self._copy_state(record)

    def clear_state(self, session_id: str = "default") -> bool:
        sid = self._normalize_session_id(session_id)
        with self._lock:
            removed = self.states.pop(sid, None) is not None
            if removed:
                self._save_to_disk()
            return removed


guest_state_store = GuestStateDictionaryStore()
GUEST_STATE_STORE: dict[str, dict[str, Any]] = guest_state_store.states


class OutletLocationStore:
    """Thread-safe dictionary store persisting the exact outlet pinpoint location."""

    def __init__(
        self,
        data_file: Optional[Path] = OUTLET_DATA_FILE,
        persist: bool = True,
    ) -> None:
        self._lock = RLock()
        self.data_file = data_file
        self.persist = persist
        self.outlet: dict[str, Any] = self._default_record()
        if self.persist and self.data_file is not None and self.data_file.is_file():
            self._load_from_disk()

    @staticmethod
    def _build_computed(record: dict[str, Any]) -> dict[str, Any]:
        label = str(record.get("outlet_label") or "").strip()
        area = str(record.get("area") or "").strip()
        city = str(record.get("city") or "").strip()
        state = str(record.get("state") or "").strip()
        pincode = str(record.get("pincode") or "").strip()
        full_address = str(record.get("full_address") or "").strip()
        lat = record.get("latitude")
        lng = record.get("longitude")

        parts: list[str] = []
        seen_lower: list[str] = []

        def _append_unique(val: str) -> None:
            cleaned = val.strip(" ,-")
            if not cleaned:
                return
            low = cleaned.lower()
            if any(low in existing or existing in low for existing in seen_lower):
                return
            seen_lower.append(low)
            parts.append(cleaned)

        if label:
            _append_unique(label)
        if area:
            for chunk in area.split(","):
                _append_unique(chunk)
        if city:
            _append_unique(city)
        if not parts and state:
            _append_unique(state)

        display_core = ", ".join(parts) if parts else "Detecting exact outlet location..."
        if pincode and pincode not in display_core and parts:
            display_label = f"{display_core} — {pincode}"
        else:
            display_label = display_core

        coords_label = ""
        if lat is not None and lng is not None:
            lat_f = round(float(lat), 6)
            lng_f = round(float(lng), 6)
            ns = "N" if lat_f >= 0 else "S"
            ew = "E" if lng_f >= 0 else "W"
            coords_label = f"{abs(lat_f):.4f}° {ns}, {abs(lng_f):.4f}° {ew}"
            maps_url = f"https://www.google.com/maps/search/?api=1&query={lat_f:.6f},{lng_f:.6f}"
        elif parts or full_address:
            query = full_address or display_label
            maps_url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
        else:
            maps_url = "https://www.google.com/maps"

        enriched = dict(record)
        enriched["display_label"] = display_label
        enriched["coordinates_label"] = coords_label
        enriched["maps_url"] = maps_url
        return enriched

    def _default_record(self) -> dict[str, Any]:
        has_env = bool(OUTLET_AREA or OUTLET_CITY or (OUTLET_LAT is not None and OUTLET_LNG is not None))
        base = {
            "outlet_label": OUTLET_LABEL,
            "area": OUTLET_AREA,
            "city": OUTLET_CITY,
            "state": OUTLET_STATE,
            "pincode": OUTLET_PINCODE,
            "full_address": "",
            "latitude": OUTLET_LAT,
            "longitude": OUTLET_LNG,
            "accuracy_m": None,
            "source": "env" if has_env else "default",
            "is_custom_pinned": has_env,
            "updated_at": _utc_now_iso(),
        }
        return self._build_computed(base)

    def _save_to_disk(self) -> None:
        if not self.persist or self.data_file is None:
            return
        _write_json_atomic(self.data_file, {"outlet": self.outlet})

    def _load_from_disk(self) -> bool:
        if self.data_file is None or not self.data_file.is_file():
            return False
        try:
            raw = json.loads(self.data_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        saved = raw.get("outlet")
        if not isinstance(saved, dict):
            return False
        with self._lock:
            merged = self._default_record()
            for key in (
                "outlet_label",
                "area",
                "city",
                "state",
                "pincode",
                "full_address",
                "latitude",
                "longitude",
                "accuracy_m",
                "source",
                "is_custom_pinned",
                "updated_at",
            ):
                if key in saved:
                    merged[key] = saved[key]
            self.outlet.clear()
            self.outlet.update(self._build_computed(merged))
        return True

    def reset(self) -> None:
        with self._lock:
            self.outlet.clear()
            self.outlet.update(self._default_record())
            self._save_to_disk()

    def get_location(self) -> dict[str, Any]:
        with self._lock:
            return dict(self.outlet)

    def update_location(self, payload: OutletLocationUpdate) -> dict[str, Any]:
        with self._lock:
            # Respect an Admin-pinned official outlet unless this update is also an explicit Admin pin
            if self.outlet.get("is_custom_pinned") and not payload.is_custom_pinned:
                return dict(self.outlet)

            updated = {
                "outlet_label": payload.outlet_label,
                "area": payload.area,
                "city": payload.city,
                "state": payload.state,
                "pincode": payload.pincode,
                "full_address": payload.full_address,
                "latitude": round(float(payload.latitude), 6) if payload.latitude is not None else None,
                "longitude": round(float(payload.longitude), 6) if payload.longitude is not None else None,
                "accuracy_m": round(float(payload.accuracy_m), 1) if payload.accuracy_m is not None else None,
                "source": payload.source or ("custom" if payload.is_custom_pinned else "gps"),
                "is_custom_pinned": bool(payload.is_custom_pinned),
                "updated_at": _utc_now_iso(),
            }
            self.outlet.clear()
            self.outlet.update(self._build_computed(updated))
            self._save_to_disk()
            return dict(self.outlet)

    def clear_custom_pin(self) -> dict[str, Any]:
        with self._lock:
            self.outlet.clear()
            self.outlet.update(
                self._build_computed(
                    {
                        "outlet_label": "",
                        "area": "",
                        "city": "",
                        "state": "",
                        "pincode": "",
                        "full_address": "",
                        "latitude": None,
                        "longitude": None,
                        "accuracy_m": None,
                        "source": "default",
                        "is_custom_pinned": False,
                        "updated_at": _utc_now_iso(),
                    }
                )
            )
            self._save_to_disk()
            return dict(self.outlet)


outlet_store = OutletLocationStore()
OUTLET_STORE: dict[str, Any] = outlet_store.outlet
