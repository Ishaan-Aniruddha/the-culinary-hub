"""Pydantic schemas and canonical menu taxonomy for the Restaurant Menu API."""

from typing import Optional
from pydantic import BaseModel, Field, field_validator

DIETARY_TYPES: list[str] = [
    "Veg",
    "Non-Veg",
]

CATEGORIES: list[str] = [
    "Starters",
    "Main Course",
    "Breads",
    "Rices",
    "Beverages",
    "Salads",
    "Appetisers",
    "Desserts",
    "Combos",
    "Liquors",
]

INGREDIENTS: list[str] = [
    "Egg",
    "Chicken",
    "Mutton",
    "Paneer",
    "Mushroom",
    "Greens",
    "Seafood",
    "Mixed Veg",
    "Cheese",
    "Dairy",
    "Pasta / Grain",
    "Chocolate / Sweet",
    "Fruits",
    "Spirits",
]

CUISINES: list[str] = [
    "Indian",
    "Italian",
    "Thai",
    "Chinese",
    "Indo-Chinese",
    "Japanese",
    "Bengali",
    "Bihari",
    "Mexican",
    "Continental",
    "Multi-Cuisine",
]

SPICE_LEVELS: list[str] = [
    "None",
    "Mild",
    "Medium",
    "Spicy",
]

HIGHLIGHT_TAGS: list[str] = [
    "Best Seller",
    "Must Try",
    "Chef's Special",
]

ORDER_STATUSES: list[str] = [
    "Pending",
    "Preparing",
    "Ready",
    "Served",
    "Completed",
    "Cancelled",
]

PAYMENT_STATUSES: list[str] = [
    "Unpaid",
    "Pending QR",
    "Paid",
]

ALLOWED_PHOTO_MIMES: set[str] = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}


def _clean_text(value: str) -> str:
    return value.strip()


def _clean_ingredients(items: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items:
        text = item.strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return cleaned


class DishBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    price: float = Field(..., ge=0)
    description: str = Field(..., min_length=1, max_length=1000)
    dietary_type: str = Field(..., min_length=1, max_length=40)
    category: str = Field(..., min_length=1, max_length=60)
    ingredients: list[str] = Field(default_factory=list)
    cuisine: str = Field(..., min_length=1, max_length=60)
    spice_level: str = Field(default="None", max_length=30)
    serving_info: str = Field(default="", max_length=80)
    highlights: list[str] = Field(default_factory=list)
    is_available: bool = Field(default=True)
    photo_base64: Optional[str] = Field(default=None)
    photo_mime: Optional[str] = Field(default=None)

    @field_validator("name", "description", "dietary_type", "category", "cuisine", "spice_level")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned

    @field_validator("serving_info")
    @classmethod
    def validate_optional_text(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("ingredients", "highlights")
    @classmethod
    def validate_ingredients(cls, value: list[str]) -> list[str]:
        return _clean_ingredients(value)

    @field_validator("photo_mime")
    @classmethod
    def validate_photo_mime(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        normalized = value.strip().lower()
        if normalized == "image/jpg":
            normalized = "image/jpeg"
        if normalized not in ALLOWED_PHOTO_MIMES:
            raise ValueError(f"Unsupported image MIME type: {value}")
        return normalized


class DishCreate(DishBase):
    """Schema used when adding a new dish to the menu."""


class DishUpdate(BaseModel):
    """Schema used when editing any field(s) of an existing dish."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    price: Optional[float] = Field(default=None, ge=0)
    description: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    dietary_type: Optional[str] = Field(default=None, min_length=1, max_length=40)
    category: Optional[str] = Field(default=None, min_length=1, max_length=60)
    ingredients: Optional[list[str]] = Field(default=None)
    cuisine: Optional[str] = Field(default=None, min_length=1, max_length=60)
    spice_level: Optional[str] = Field(default=None, max_length=30)
    serving_info: Optional[str] = Field(default=None, max_length=80)
    highlights: Optional[list[str]] = Field(default=None)
    is_available: Optional[bool] = Field(default=None)
    photo_base64: Optional[str] = Field(default=None)
    photo_mime: Optional[str] = Field(default=None)
    remove_photo: bool = Field(default=False)

    @field_validator("name", "description", "dietary_type", "category", "cuisine", "spice_level")
    @classmethod
    def validate_non_empty_if_set(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned

    @field_validator("serving_info")
    @classmethod
    def validate_serving_if_set(cls, value: Optional[str]) -> Optional[str]:
        return _clean_text(value) if value is not None else None

    @field_validator("ingredients", "highlights")
    @classmethod
    def validate_ingredients_if_set(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        return _clean_ingredients(value)

    @field_validator("photo_mime")
    @classmethod
    def validate_photo_mime_if_set(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        normalized = value.strip().lower()
        if normalized == "image/jpg":
            normalized = "image/jpeg"
        if normalized not in ALLOWED_PHOTO_MIMES:
            raise ValueError(f"Unsupported image MIME type: {value}")
        return normalized


class DishResponse(DishBase):
    """Full dish representation returned by the API."""

    id: str
    created_at: str
    updated_at: str


class MenuOptionsResponse(BaseModel):
    """Available filter values combining canonical defaults and custom tags in the menu."""

    dietary_types: list[str]
    categories: list[str]
    ingredients: list[str]
    cuisines: list[str]
    spice_levels: list[str]
    highlights: list[str] = Field(default_factory=list)


class OrderItemCreate(BaseModel):
    """Single item requested when a guest places an order."""

    dish_id: str = Field(..., min_length=1, max_length=40)
    quantity: int = Field(..., ge=1, le=99)


class OrderCreate(BaseModel):
    """Payload submitted by a guest to book a table and place an order."""

    guest_name: str = Field(..., min_length=1, max_length=100)
    table_number: str = Field(..., min_length=1, max_length=40)
    notes: str = Field(default="", max_length=400)
    items: list[OrderItemCreate] = Field(..., min_length=1)

    @field_validator("guest_name")
    @classmethod
    def validate_guest_name(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Guest name is required.")
        return cleaned

    @field_validator("table_number")
    @classmethod
    def validate_table_number(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Table No is required to book your order.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def clean_optional_fields(cls, value: str) -> str:
        return _clean_text(value)


class OrderAddItemsRequest(BaseModel):
    """Payload submitted by a guest to add more items to an existing order."""

    items: list[OrderItemCreate] = Field(..., min_length=1)


class OrderItemResponse(BaseModel):
    """Resolved order line item with its own independent status stored in the order dictionary."""

    item_id: str
    dish_id: str
    name: str
    dietary_type: str
    category: str
    cuisine: str
    unit_price: float
    quantity: int
    line_total: float
    status: str = "Pending"
    added_at: str = ""


class OrderStatusUpdate(BaseModel):
    """Schema used by Admin to update an order's status."""

    status: str = Field(..., min_length=1, max_length=30)

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        cleaned = _clean_text(value)
        for allowed in ORDER_STATUSES:
            if cleaned.lower() == allowed.lower():
                return allowed
        raise ValueError(f"Status must be one of: {', '.join(ORDER_STATUSES)}")


class OrderResponse(BaseModel):
    """Complete order representation returned by the API (including GST bill & QR payment state)."""

    id: str
    guest_name: str
    table_number: str
    notes: str
    items: list[OrderItemResponse]
    total_items: int
    total_amount: float
    status: str
    created_at: str
    updated_at: str
    bill_generated: bool = False
    bill_number: str = ""
    bill_generated_at: str = ""
    subtotal: float = 0.0
    gst_rate: float = 5.0
    gst_amount: float = 0.0
    grand_total: float = 0.0
    payment_status: str = "Unpaid"
    payment_initiated_at: str = ""
    payment_confirm_at: Optional[float] = None
    payment_remaining_seconds: int = 0
    paid_at: str = ""
    receipt_number: str = ""
    upi_payload: str = ""


class AdminLoginRequest(BaseModel):
    """Credentials payload submitted to the Admin verification API."""

    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)

    @field_validator("username", "password")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("Admin ID and Password cannot be empty.")
        return cleaned


class AdminLoginResponse(BaseModel):
    """Response returned upon successful Admin verification."""

    authenticated: bool
    username: str
    token: str


class GuestStatePayload(BaseModel):
    """Persistable Guest Cart, checkout draft, and order-history state."""

    cart: dict[str, int] = Field(default_factory=dict)
    guest_name: str = Field(default="", max_length=80)
    table_number: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=250)
    order_ids: list[str] = Field(default_factory=list)
    append_order_id: Optional[str] = Field(default=None, max_length=40)

    @field_validator("cart")
    @classmethod
    def validate_cart(cls, value: dict[str, int]) -> dict[str, int]:
        cleaned: dict[str, int] = {}
        for dish_id, qty in value.items():
            did = _clean_text(str(dish_id))
            if not did:
                continue
            qty_int = int(qty)
            if 1 <= qty_int <= 99:
                cleaned[did] = qty_int
        return cleaned

    @field_validator("guest_name", "table_number", "notes")
    @classmethod
    def clean_guest_strings(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("order_ids")
    @classmethod
    def clean_order_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        cleaned: list[str] = []
        for oid in value:
            c = _clean_text(str(oid))
            if c and c not in seen:
                seen.add(c)
                cleaned.append(c)
        return cleaned

    @field_validator("append_order_id")
    @classmethod
    def clean_append_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = _clean_text(value)
        return cleaned or None


class GuestStateResponse(GuestStatePayload):
    """Persisted Guest Cart & session state returned by FastAPI."""

    session_id: str
    updated_at: str


class OutletLocationUpdate(BaseModel):
    """Exact outlet pinpoint location payload (live GPS pinpoint or Admin-pinned outlet)."""

    outlet_label: str = Field(default="", max_length=120)
    area: str = Field(default="", max_length=200)
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    pincode: str = Field(default="", max_length=24)
    full_address: str = Field(default="", max_length=360)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    accuracy_m: Optional[float] = Field(default=None, ge=0.0, le=100000.0)
    source: str = Field(default="default", max_length=30)
    is_custom_pinned: bool = Field(default=False)

    @field_validator("outlet_label", "area", "city", "state", "pincode", "full_address", "source")
    @classmethod
    def clean_location_fields(cls, value: str) -> str:
        return _clean_text(value)


class OutletLocationResponse(OutletLocationUpdate):
    """Resolved outlet pinpoint location returned to Guest & Admin views."""

    display_label: str
    coordinates_label: str
    maps_url: str
    updated_at: str



