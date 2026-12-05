"""HTTP client wrapper for communicating with the Restaurant Menu FastAPI backend."""

from __future__ import annotations

import base64
import os
from typing import Any, Optional

import requests
from dotenv import load_dotenv

load_dotenv(override=False)

API_BASE_URL = os.getenv("MENU_API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = 15

# Cache Base64 photos keyed by (dish_id, updated_at) so live polling avoids re-transferring unchanged images
_PHOTO_CACHE: dict[tuple[str, str], tuple[Optional[str], Optional[str]]] = {}


def clear_photo_cache() -> None:
    _PHOTO_CACHE.clear()


class MenuAPIError(Exception):
    """Raised when the FastAPI backend is unreachable or returns an error."""


def _handle_response(response: requests.Response) -> Any:
    if response.ok:
        return response.json()
    try:
        payload = response.json()
        detail = payload.get("detail", response.text)
    except ValueError:
        detail = response.text or f"HTTP {response.status_code}"
    raise MenuAPIError(str(detail))


def _request(method: str, path: str, **kwargs: Any) -> Any:
    url = f"{API_BASE_URL}{path}"
    try:
        response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
    except requests.RequestException as exc:
        raise MenuAPIError(
            f"Cannot reach FastAPI backend at {API_BASE_URL}. Make sure the backend server is running."
        ) from exc
    return _handle_response(response)


def check_health() -> dict[str, Any]:
    return _request("GET", "/health")


def fetch_options() -> dict[str, list[str]]:
    return _request("GET", "/options")


def fetch_dishes(
    dietary_types: Optional[list[str]] = None,
    categories: Optional[list[str]] = None,
    ingredients: Optional[list[str]] = None,
    cuisines: Optional[list[str]] = None,
    highlights: Optional[list[str]] = None,
    search: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    available_only: bool = False,
    sort_by: str = "newest",
    include_photos: bool = True,
    use_photo_cache: bool = False,
) -> list[dict[str, Any]]:
    params: list[tuple[str, Any]] = []
    for item in dietary_types or []:
        params.append(("dietary_type", item))
    for item in categories or []:
        params.append(("category", item))
    for item in ingredients or []:
        params.append(("ingredient", item))
    for item in cuisines or []:
        params.append(("cuisine", item))
    for item in highlights or []:
        params.append(("highlight", item))
    if search and search.strip():
        params.append(("search", search.strip()))
    if min_price is not None and min_price > 0:
        params.append(("min_price", min_price))
    if max_price is not None and max_price > 0:
        params.append(("max_price", max_price))
    if available_only:
        params.append(("available_only", "true"))
    if sort_by:
        params.append(("sort_by", sort_by))

    if not include_photos:
        params.append(("include_photos", "false"))
        return _request("GET", "/dishes", params=params)

    if not use_photo_cache:
        dishes = _request("GET", "/dishes", params=params)
        for d in dishes:
            _PHOTO_CACHE[(d["id"], d.get("updated_at", ""))] = (
                d.get("photo_base64"),
                d.get("photo_mime"),
            )
        return dishes

    # Fast cached path: poll lightweight metadata first, fetch photos only for cache misses
    meta_params = list(params) + [("include_photos", "false")]
    meta_dishes = _request("GET", "/dishes", params=meta_params)
    missing = [
        d for d in meta_dishes if (d["id"], d.get("updated_at", "")) not in _PHOTO_CACHE
    ]

    if len(missing) > 4:
        full_dishes = _request("GET", "/dishes", params=params)
        for d in full_dishes:
            _PHOTO_CACHE[(d["id"], d.get("updated_at", ""))] = (
                d.get("photo_base64"),
                d.get("photo_mime"),
            )
        return full_dishes

    for item in missing:
        try:
            full = _request("GET", f"/dishes/{item['id']}")
            _PHOTO_CACHE[(full["id"], full.get("updated_at", ""))] = (
                full.get("photo_base64"),
                full.get("photo_mime"),
            )
        except MenuAPIError:
            pass

    for d in meta_dishes:
        cached = _PHOTO_CACHE.get((d["id"], d.get("updated_at", "")))
        if cached is not None:
            d["photo_base64"], d["photo_mime"] = cached
    return meta_dishes


def fetch_dish(dish_id: str) -> dict[str, Any]:
    return _request("GET", f"/dishes/{dish_id}")


def attach_cached_photo(dish: dict[str, Any]) -> dict[str, Any]:
    """Ensure a metadata-only dish dict has its photo populated via _PHOTO_CACHE or GET /dishes/{id}."""
    if dish.get("photo_base64"):
        return dish
    dish_id = dish.get("id")
    if not dish_id:
        return dish
    cache_key = (dish_id, dish.get("updated_at", ""))
    cached = _PHOTO_CACHE.get(cache_key)
    if cached is None:
        try:
            full = fetch_dish(dish_id)
            cached = (full.get("photo_base64"), full.get("photo_mime"))
            _PHOTO_CACHE[(full["id"], full.get("updated_at", ""))] = cached
        except MenuAPIError:
            return dish
    enriched = dict(dish)
    enriched["photo_base64"], enriched["photo_mime"] = cached
    return enriched


def create_dish(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/dishes", json=payload)


def update_dish(dish_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return _request("PUT", f"/dishes/{dish_id}", json=payload)


def set_dish_availability(dish_id: str, is_available: bool) -> dict[str, Any]:
    return _request("PATCH", f"/dishes/{dish_id}", json={"is_available": is_available})


def delete_dish(dish_id: str) -> dict[str, Any]:
    return _request("DELETE", f"/dishes/{dish_id}")


def create_order(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("POST", "/orders", json=payload)


def fetch_orders(status_filter: Optional[str] = None) -> list[dict[str, Any]]:
    params = {"status": status_filter} if status_filter and status_filter != "All" else None
    return _request("GET", "/orders", params=params)


def fetch_order(order_id: str) -> dict[str, Any]:
    return _request("GET", f"/orders/{order_id}")


def update_order_status(order_id: str, new_status: str) -> dict[str, Any]:
    return _request("PATCH", f"/orders/{order_id}/status", json={"status": new_status})


def generate_order_bill(order_id: str) -> dict[str, Any]:
    return _request("POST", f"/orders/{order_id}/generate-bill")


def initiate_order_payment(order_id: str) -> dict[str, Any]:
    return _request("POST", f"/orders/{order_id}/pay")


def add_items_to_order(order_id: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return _request("POST", f"/orders/{order_id}/items", json={"items": items})


def delete_order_item(order_id: str, item_id: str) -> dict[str, Any]:
    return _request("DELETE", f"/orders/{order_id}/items/{item_id}")


def update_order_item_status(order_id: str, item_id: str, new_status: str) -> dict[str, Any]:
    return _request(
        "PATCH",
        f"/orders/{order_id}/items/{item_id}/status",
        json={"status": new_status},
    )


def delete_order(order_id: str) -> dict[str, Any]:
    return _request("DELETE", f"/orders/{order_id}")


def fetch_booked_tables() -> list[dict[str, str]]:
    return _request("GET", "/tables/booked")


def admin_login(username: str, password: str) -> dict[str, Any]:
    return _request("POST", "/admin/login", json={"username": username, "password": password})


def admin_verify(token: str) -> dict[str, Any]:
    return _request("GET", "/admin/verify", headers={"X-Admin-Token": token})


def admin_logout(token: Optional[str]) -> dict[str, Any]:
    headers = {"X-Admin-Token": token} if token else {}
    return _request("POST", "/admin/logout", headers=headers)


def fetch_guest_state(session_id: str = "default") -> dict[str, Any]:
    return _request("GET", f"/guest-state/{session_id}")


def save_guest_state(payload: dict[str, Any], session_id: str = "default") -> dict[str, Any]:
    return _request("PUT", f"/guest-state/{session_id}", json=payload)


def clear_guest_state(session_id: str = "default") -> dict[str, Any]:
    return _request("DELETE", f"/guest-state/{session_id}")


def fetch_outlet_location() -> dict[str, Any]:
    return _request("GET", "/outlet")


def save_outlet_location(payload: dict[str, Any]) -> dict[str, Any]:
    return _request("PUT", "/outlet", json=payload)


def clear_outlet_pin() -> dict[str, Any]:
    return _request("DELETE", "/outlet/pin")


def encode_uploaded_file(uploaded_file: Any) -> tuple[Optional[str], Optional[str]]:
    """Convert a Streamlit UploadedFile into (base64_str, mime_type)."""
    if uploaded_file is None:
        return None, None
    raw_bytes = uploaded_file.getvalue()
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    mime = getattr(uploaded_file, "type", None) or "image/png"
    return encoded, mime
