"""FastAPI application exposing CRUD and multi-criteria filtering for Restaurant Menu."""

from __future__ import annotations

import base64
from typing import Optional

from fastapi import FastAPI, File, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from backend.config import APP_ENV, CORS_ALLOW_ORIGINS
from backend.models import (
    AdminLoginRequest,
    AdminLoginResponse,
    DishCreate,
    DishResponse,
    DishUpdate,
    GuestStatePayload,
    GuestStateResponse,
    MenuOptionsResponse,
    OrderAddItemsRequest,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    OutletLocationResponse,
    OutletLocationUpdate,
)
from backend.store import (
    TableBookingConflictError,
    admin_auth_store,
    guest_state_store,
    menu_store,
    order_store,
    outlet_store,
)

app = FastAPI(
    title="The Culinary Hub — Restaurant Menu API",
    description="FastAPI backend using persistent Python dictionary storage for The Culinary Hub restaurant menu and orders.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health_check() -> dict[str, object]:
    """Verify the backend is running and report current menu and order counts."""
    return {
        "status": "ok",
        "environment": APP_ENV,
        "storage": "in-memory-dict",
        "persistent": menu_store.persist,
        "dish_count": len(menu_store.dishes),
        "order_count": len(order_store.orders),
    }


@app.get("/options", response_model=MenuOptionsResponse, tags=["Metadata"])
def get_filter_options() -> MenuOptionsResponse:
    """Return available dietary types, categories, ingredients, cuisines, and spice levels."""
    return MenuOptionsResponse(**menu_store.get_options())


@app.get("/dishes", response_model=list[DishResponse], tags=["Dishes"])
def list_dishes(
    dietary_type: Optional[list[str]] = Query(default=None, description="Filter by Veg / Non-Veg"),
    category: Optional[list[str]] = Query(
        default=None,
        description="Filter by Starters, Main Course, Desserts, Beverages, Combos, Liquors, Salads, etc.",
    ),
    ingredient: Optional[list[str]] = Query(
        default=None,
        description="Filter by Egg, Chicken, Mutton, Paneer, Mushroom, Greens, etc.",
    ),
    cuisine: Optional[list[str]] = Query(default=None, description="Filter by Indian, Italian, etc."),
    highlight: Optional[list[str]] = Query(
        default=None,
        description="Filter by Best Seller, Must Try, Chef's Special",
    ),
    search: Optional[str] = Query(default=None, description="Keyword search across name, description, tags"),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    available_only: bool = Query(default=False),
    match_all_ingredients: bool = Query(default=False),
    include_photos: bool = Query(
        default=True,
        description="Set to false for fast metadata-only polling without base64 photo payloads.",
    ),
    sort_by: str = Query(
        default="newest",
        pattern="^(newest|name_asc|name_desc|price_asc|price_desc)$",
    ),
) -> list[DishResponse]:
    """Fetch all dishes or filter by any combination of dietary type, category, ingredients, cuisine, highlights, and search."""
    dishes = menu_store.list_dishes(
        dietary_types=dietary_type,
        categories=category,
        ingredients=ingredient,
        cuisines=cuisine,
        highlights=highlight,
        search=search,
        min_price=min_price,
        max_price=max_price,
        available_only=available_only,
        match_all_ingredients=match_all_ingredients,
        sort_by=sort_by,
    )
    if not include_photos:
        for dish in dishes:
            dish["photo_base64"] = None
    return [DishResponse(**dish) for dish in dishes]


@app.get("/dishes/{dish_id}", response_model=DishResponse, tags=["Dishes"])
def get_dish(dish_id: str) -> DishResponse:
    """Fetch a single dish by its ID."""
    dish = menu_store.get_dish(dish_id)
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return DishResponse(**dish)


@app.post(
    "/dishes",
    response_model=DishResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Dishes"],
)
def create_dish(payload: DishCreate) -> DishResponse:
    """Add a new dish (including optional base64 photo) to the dictionary store."""
    try:
        dish = menu_store.create_dish(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return DishResponse(**dish)


@app.put("/dishes/{dish_id}", response_model=DishResponse, tags=["Dishes"])
@app.patch("/dishes/{dish_id}", response_model=DishResponse, tags=["Dishes"])
def update_dish(dish_id: str, payload: DishUpdate) -> DishResponse:
    """Edit any field(s) of an existing dish, including updating or removing its photo."""
    try:
        updated = menu_store.update_dish(dish_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return DishResponse(**updated)


@app.post("/dishes/{dish_id}/photo", response_model=DishResponse, tags=["Dishes"])
async def upload_dish_photo(dish_id: str, file: UploadFile = File(...)) -> DishResponse:
    """Upload or replace a dish's photo via multipart/form-data."""
    raw_bytes = await file.read()
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    try:
        updated = menu_store.update_dish(
            dish_id,
            DishUpdate(photo_base64=encoded, photo_mime=file.content_type),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return DishResponse(**updated)


@app.delete("/dishes/{dish_id}", tags=["Dishes"])
def delete_dish(dish_id: str) -> dict[str, str]:
    """Delete a dish from the dictionary store."""
    deleted = menu_store.delete_dish(dish_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return {"message": "Dish deleted successfully.", "id": dish_id}


@app.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Orders"],
)
def create_order(payload: OrderCreate) -> OrderResponse:
    """Book a table and place a new guest order stored in the in-memory order dictionary."""
    try:
        order = order_store.create_order(payload)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TableBookingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return OrderResponse(**order)


@app.get("/tables/booked", tags=["Orders"])
def list_booked_tables() -> list[dict[str, str]]:
    """List currently booked tables with active guest orders."""
    return order_store.list_booked_tables()


@app.get("/orders", response_model=list[OrderResponse], tags=["Orders"])
def list_orders(
    order_status: Optional[str] = Query(default=None, alias="status"),
) -> list[OrderResponse]:
    """List all placed orders (newest first), optionally filtered by status."""
    orders = order_store.list_orders(status_filter=order_status)
    return [OrderResponse(**order) for order in orders]


@app.get("/orders/{order_id}", response_model=OrderResponse, tags=["Orders"])
def get_order(order_id: str) -> OrderResponse:
    """Fetch a single order by ID."""
    order = order_store.get_order(order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**order)


@app.patch("/orders/{order_id}/status", response_model=OrderResponse, tags=["Orders"])
def update_order_status(order_id: str, payload: OrderStatusUpdate) -> OrderResponse:
    """Update the overall fulfillment status of an order (Admin operation)."""
    try:
        updated = order_store.update_status(order_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.post("/orders/{order_id}/items", response_model=OrderResponse, tags=["Orders"])
def add_items_to_order(order_id: str, payload: OrderAddItemsRequest) -> OrderResponse:
    """Add more available items to an active order (allowed at Pending, Preparing, Ready, or Served)."""
    try:
        updated = order_store.add_items_to_order(order_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TableBookingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.delete("/orders/{order_id}/items/{item_id}", response_model=OrderResponse, tags=["Orders"])
def delete_order_item(order_id: str, item_id: str) -> OrderResponse:
    """Delete a specific item from an order only while that item's status is Pending."""
    try:
        updated = order_store.delete_order_item(order_id, item_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.patch(
    "/orders/{order_id}/items/{item_id}/status",
    response_model=OrderResponse,
    tags=["Orders"],
)
def update_order_item_status(
    order_id: str,
    item_id: str,
    payload: OrderStatusUpdate,
) -> OrderResponse:
    """Update the independent status of one specific item inside an order (Admin operation)."""
    try:
        updated = order_store.update_item_status(order_id, item_id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.post("/orders/{order_id}/generate-bill", response_model=OrderResponse, tags=["Orders"])
def generate_order_bill(order_id: str) -> OrderResponse:
    """Guest self-service bill generation: marks order Completed, frees table, and computes GST only."""
    try:
        updated = order_store.generate_bill(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.post("/orders/{order_id}/pay", response_model=OrderResponse, tags=["Orders"])
def initiate_order_payment(order_id: str) -> OrderResponse:
    """Generate payment QR session for a billed order (auto-settles to Paid after 30 seconds)."""
    try:
        updated = order_store.initiate_payment(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return OrderResponse(**updated)


@app.delete("/orders/{order_id}", tags=["Orders"])
def delete_order(order_id: str) -> dict[str, str]:
    """Remove an order from the in-memory order dictionary."""
    deleted = order_store.delete_order(order_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    return {"message": "Order deleted successfully.", "id": order_id}


@app.post("/admin/login", response_model=AdminLoginResponse, tags=["Admin Auth"])
def admin_login(payload: AdminLoginRequest) -> AdminLoginResponse:
    """Verify Admin ID and Password against backend/admin_credentials.json."""
    session = admin_auth_store.login(payload.username, payload.password)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Admin ID or Password.",
        )
    return AdminLoginResponse(
        authenticated=True,
        username=session["username"],
        token=session["token"],
    )


@app.get("/admin/verify", tags=["Admin Auth"])
def admin_verify(x_admin_token: Optional[str] = Header(default=None)) -> dict[str, object]:
    """Check whether an Admin session token is valid."""
    session = admin_auth_store.verify_token(x_admin_token)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin session is missing or expired.",
        )
    return {"authenticated": True, "username": session["username"]}


@app.post("/admin/logout", tags=["Admin Auth"])
def admin_logout(x_admin_token: Optional[str] = Header(default=None)) -> dict[str, str]:
    """Revoke an active Admin session token."""
    admin_auth_store.logout(x_admin_token)
    return {"message": "Logged out successfully."}


@app.get("/guest-state/{session_id}", response_model=GuestStateResponse, tags=["Guest State"])
def get_guest_state(session_id: str) -> GuestStateResponse:
    """Fetch a guest's persisted Cart, checkout draft, and placed order history."""
    return GuestStateResponse(**guest_state_store.get_state(session_id))


@app.put("/guest-state/{session_id}", response_model=GuestStateResponse, tags=["Guest State"])
def save_guest_state(session_id: str, payload: GuestStatePayload) -> GuestStateResponse:
    """Persist a guest's Cart, checkout draft, and order history to disk."""
    return GuestStateResponse(**guest_state_store.save_state(session_id, payload))


@app.delete("/guest-state/{session_id}", tags=["Guest State"])
def clear_guest_state(session_id: str) -> dict[str, str]:
    """Clear a guest's persisted Cart and session state."""
    guest_state_store.clear_state(session_id)
    return {"message": "Guest state cleared successfully.", "session_id": session_id}


@app.get("/outlet", response_model=OutletLocationResponse, tags=["Outlet Location"])
def get_outlet_location() -> OutletLocationResponse:
    """Fetch the active pinpoint outlet location shown beneath the restaurant name."""
    return OutletLocationResponse(**outlet_store.get_location())


@app.put("/outlet", response_model=OutletLocationResponse, tags=["Outlet Location"])
def update_outlet_location(payload: OutletLocationUpdate) -> OutletLocationResponse:
    """Save a detected pinpoint GPS area or an Admin-pinned official outlet location."""
    return OutletLocationResponse(**outlet_store.update_location(payload))


@app.delete("/outlet/pin", response_model=OutletLocationResponse, tags=["Outlet Location"])
def clear_outlet_pin() -> OutletLocationResponse:
    """Reset any custom Admin outlet pin so live pinpoint GPS auto-detection resumes."""
    return OutletLocationResponse(**outlet_store.clear_custom_pin())
