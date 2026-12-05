"""Guest Interface — Real-Time Menu Card, Filters, and Orders (Cart / Ordered / Cancelled)."""

from __future__ import annotations

import html
import os
import sys
from pathlib import Path
from typing import Any, Callable, Optional

import streamlit as st

_POLL_ENV = os.getenv("MENU_POLL_INTERVAL", "4s").strip().lower()
MENU_POLL_EVERY: Optional[str] = None if _POLL_ENV in ("", "0", "off", "none", "false") else _POLL_ENV
ORDER_POLL_EVERY: Optional[str] = None if _POLL_ENV in ("", "0", "off", "none", "false") else "4s"

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.api_client import (
    API_BASE_URL,
    MenuAPIError,
    add_items_to_order,
    attach_cached_photo,
    check_health,
    create_order,
    delete_order_item,
    fetch_booked_tables,
    fetch_dishes,
    fetch_guest_state,
    fetch_order,
    fetch_options,
    generate_order_bill,
    initiate_order_payment,
    save_guest_state,
)
from frontend.billing_components import (
    build_paid_receipt_html,
    build_printable_receipt_document,
    build_qr_payment_panel_html,
    build_tax_bill_html,
    mount_qr_countdown_timer,
    render_print_receipt_button,
)
from frontend.icons import (
    svg_ban,
    svg_cancel_circle,
    svg_cart,
    svg_check_circle,
    svg_diet_mark,
    svg_logo,
    svg_menu_book,
    svg_receipt,
)
from frontend.location_widget import (
    build_hero_location_pin_html,
    sync_and_resolve_outlet_location,
    trigger_live_pinpoint_refresh,
)
from frontend.menu_components import (
    build_order_card_html,
    build_order_header_html,
    build_order_item_row_html,
    build_order_total_html,
    build_thumbnail_html,
    format_price,
    render_filter_controls,
    render_menu_card,
)
from frontend.styles import RESPONSIVE_CSS
from frontend.visual_assets import build_food_backdrop_css, build_landing_splash_html


def _get_guest_session_id() -> str:
    """Resolve persistent guest session ID from optional ?guest=<id> URL param (default: 'default')."""
    try:
        raw = st.query_params.get("guest", "default")
        if isinstance(raw, list):
            raw = raw[0] if raw else "default"
        cleaned = "".join(ch for ch in str(raw).strip() if ch.isalnum() or ch in ("_", "-"))[:64]
        return cleaned or "default"
    except Exception:
        return "default"


def _persist_guest_state() -> None:
    """Persist Guest Cart, checkout draft, and order history to backend/data/guest_state_data.json."""
    payload = {
        "cart": {
            str(did): int(qty)
            for did, qty in (st.session_state.get("guest_cart") or {}).items()
            if int(qty) > 0
        },
        "guest_name": str(st.session_state.get("guest_name") or ""),
        "table_number": str(st.session_state.get("guest_table") or ""),
        "notes": str(st.session_state.get("guest_notes") or ""),
        "order_ids": list(st.session_state.get("guest_order_ids") or []),
        "append_order_id": st.session_state.get("guest_append_order_id"),
    }
    try:
        save_guest_state(payload, session_id=_get_guest_session_id())
    except MenuAPIError:
        pass


def _init_state() -> None:
    defaults: dict[str, Any] = {
        "guest_view": "menu",  # "menu" | "orders"
        "guest_orders_tab": "cart",  # "cart" | "ordered" | "cancelled"
        "guest_cart": {},  # dict[dish_id, quantity]
        "guest_order_ids": [],  # active unpaid orders placed in this session
        "guest_paid_receipts": {},  # ephemeral in-tab PAID receipts shown only until guest prints/finishes (never persisted)
        "guest_append_order_id": None,  # set when browsing Menu Card to add more items to an existing order
        "guest_flash": None,
        "guest_name": "",
        "guest_table": "",
        "guest_notes": "",
        "guest_state_loaded": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if not st.session_state["guest_state_loaded"]:
        try:
            saved = fetch_guest_state(session_id=_get_guest_session_id())
            st.session_state["guest_cart"] = {
                str(k): int(v) for k, v in (saved.get("cart") or {}).items() if int(v) > 0
            }
            saved_order_ids = list(saved.get("order_ids") or [])
            # On a brand-new window, silently drop any orders already PAID so a new guest starts fresh
            active_ids: list[str] = []
            had_paid = False
            for oid in saved_order_ids:
                try:
                    ord_rec = fetch_order(oid)
                except MenuAPIError:
                    had_paid = True
                    continue
                if ord_rec.get("payment_status") == "Paid":
                    had_paid = True
                else:
                    active_ids.append(oid)

            has_unpaid_ordered = False
            for oid in active_ids:
                try:
                    if fetch_order(oid).get("status") != "Cancelled":
                        has_unpaid_ordered = True
                        break
                except MenuAPIError:
                    continue

            if had_paid and not has_unpaid_ordered:
                # Previous guest paid and left -> wipe leftover session fields cleanly for the new guest
                st.session_state["guest_order_ids"] = []
                st.session_state["guest_name"] = ""
                st.session_state["guest_table"] = ""
                st.session_state["guest_notes"] = ""
                st.session_state["guest_append_order_id"] = None
                _persist_guest_state()
            else:
                st.session_state["guest_order_ids"] = active_ids
                st.session_state["guest_name"] = str(saved.get("guest_name") or "")
                st.session_state["guest_table"] = str(saved.get("table_number") or "")
                st.session_state["guest_notes"] = str(saved.get("notes") or "")
                st.session_state["guest_append_order_id"] = saved.get("append_order_id") or None
                if had_paid:
                    _persist_guest_state()
        except MenuAPIError:
            pass
        st.session_state["guest_state_loaded"] = True


def _cart_totals(all_dishes_by_id: dict[str, dict[str, Any]]) -> tuple[int, float]:
    total_qty = 0
    total_amount = 0.0
    for dish_id, qty in st.session_state["guest_cart"].items():
        dish = all_dishes_by_id.get(dish_id)
        if dish is not None and dish.get("is_available", True) and qty > 0:
            total_qty += qty
            total_amount = round(total_amount + float(dish["price"]) * qty, 2)
    return total_qty, total_amount


def _increment_item(dish_id: str) -> None:
    cart: dict[str, int] = st.session_state["guest_cart"]
    cart[dish_id] = min(cart.get(dish_id, 0) + 1, 99)
    _persist_guest_state()


def _decrement_item(dish_id: str) -> None:
    cart: dict[str, int] = st.session_state["guest_cart"]
    current = cart.get(dish_id, 0)
    if current <= 1:
        cart.pop(dish_id, None)
    else:
        cart[dish_id] = current - 1
    _persist_guest_state()


def _remove_item(dish_id: str) -> None:
    st.session_state["guest_cart"].pop(dish_id, None)
    _persist_guest_state()


def _load_guest_orders() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch guest's active unpaid orders; once an order is Paid, purge it from persisted Guest state
    so any new browser window starts fresh for the next guest while keeping a one-time printable
    receipt in the current tab's memory only."""
    ordered_list: list[dict[str, Any]] = []
    cancelled_list: list[dict[str, Any]] = []
    remaining_ids: list[str] = []
    newly_paid = False

    paid_receipts: dict[str, dict[str, Any]] = st.session_state.setdefault("guest_paid_receipts", {})

    for oid in list(st.session_state.get("guest_order_ids", [])):
        try:
            order = fetch_order(oid)
        except MenuAPIError:
            continue

        if order.get("payment_status") == "Paid":
            # Keep receipt in-memory ONLY for this tab so guest can print it; remove from persisted state!
            paid_receipts[oid] = order
            newly_paid = True
            continue

        remaining_ids.append(oid)
        if order.get("status") == "Cancelled":
            cancelled_list.append(order)
        else:
            ordered_list.append(order)

    if newly_paid:
        if not ordered_list:
            # All active orders for this guest are now paid -> clear persisted session completely for next guest
            st.session_state["guest_order_ids"] = []
            st.session_state["guest_name"] = ""
            st.session_state["guest_table"] = ""
            st.session_state["guest_notes"] = ""
            st.session_state["guest_append_order_id"] = None
            cancelled_list = []
        else:
            st.session_state["guest_order_ids"] = remaining_ids
        _persist_guest_state()

    return ordered_list, cancelled_list


def _render_guest_item_actions(dish: dict[str, Any]) -> None:
    dish_id = dish["id"]
    if not dish.get("is_available", True):
        spacer, pill_col = st.columns([3.6, 1.6], gap="small")
        with pill_col:
            st.markdown(
                f'<div class="mc-unavail-pill-banner">{svg_ban(15)}<span>Currently Unavailable</span></div>',
                unsafe_allow_html=True,
            )
        return

    qty = st.session_state["guest_cart"].get(dish_id, 0)
    if qty == 0:
        spacer, btn_col = st.columns([3.8, 1.4], gap="small")
        with btn_col:
            st.button(
                "Add to Order",
                key=f"guest_add_{dish_id}",
                type="primary",
                icon=":material/add_shopping_cart:",
                width="stretch",
                on_click=_increment_item,
                args=(dish_id,),
            )
    else:
        spacer, minus_col, qty_col, plus_col = st.columns([3.2, 0.7, 0.8, 0.7], gap="small")
        with minus_col:
            st.button(
                "",
                key=f"guest_dec_{dish_id}",
                icon=":material/remove:",
                width="stretch",
                on_click=_decrement_item,
                args=(dish_id,),
            )
        with qty_col:
            st.markdown(f'<div class="qty-readout">{qty}</div>', unsafe_allow_html=True)
        with plus_col:
            st.button(
                "",
                key=f"guest_inc_{dish_id}",
                type="primary",
                icon=":material/add:",
                width="stretch",
                on_click=_increment_item,
                args=(dish_id,),
            )


def _menu_signature(dishes_meta: list[dict[str, Any]]) -> tuple[tuple[str, bool, str], ...]:
    """Compact fingerprint of live dish availability and timestamps for zero-lag change detection."""
    return tuple(
        sorted(
            (str(d["id"]), bool(d.get("is_available", True)), str(d.get("updated_at", "")))
            for d in dishes_meta
        )
    )


@st.fragment(run_every=MENU_POLL_EVERY)
def _watch_live_menu_changes() -> None:
    """Poll tiny metadata every 2s and trigger a full UI refresh ONLY when Admin changes the menu."""
    if MENU_POLL_EVERY is None:
        return
    try:
        live_meta = fetch_dishes(include_photos=False)
    except MenuAPIError:
        return

    live_sig = _menu_signature(live_meta)
    prev_sig = st.session_state.get("guest_menu_sig")
    if prev_sig is not None and live_sig != prev_sig:
        st.session_state["guest_menu_sig"] = live_sig
        st.rerun(scope="app")


def _render_guest_menu_content(
    query_kwargs: dict[str, Any],
    all_dishes: list[dict[str, Any]],
) -> None:
    """Render Guest Menu Card, cart banner, and unavailable-item cart protection."""
    try:
        dishes = fetch_dishes(**query_kwargs, use_photo_cache=True)
    except MenuAPIError as exc:
        st.error(str(exc))
        return

    all_dishes_by_id = {d["id"]: d for d in all_dishes}

    # Automatically remove unavailable or deleted items from the cart so they cannot be ordered
    removed_unavail: list[str] = []
    cart_changed = False
    cart: dict[str, int] = st.session_state["guest_cart"]
    for did in list(cart.keys()):
        d = all_dishes_by_id.get(did)
        if d is None or not d.get("is_available", True):
            cart.pop(did, None)
            cart_changed = True
            if d is not None:
                removed_unavail.append(d["name"])
    if cart_changed:
        _persist_guest_state()

    if removed_unavail:
        st.warning(
            f"Removed from your cart because it just became unavailable: {', '.join(removed_unavail)}.",
            icon=":material/info:",
        )

    append_oid: Optional[str] = st.session_state.get("guest_append_order_id")
    if append_oid:
        try:
            target_order = fetch_order(append_oid)
            if target_order.get("status") in ("Completed", "Cancelled"):
                st.session_state["guest_append_order_id"] = None
                _persist_guest_state()
                append_oid = None
        except MenuAPIError:
            st.session_state["guest_append_order_id"] = None
            _persist_guest_state()
            append_oid = None

    if append_oid:
        b_left, b_right = st.columns([3.4, 1.3], gap="small")
        with b_left:
            st.markdown(
                f'<div class="append-order-banner"><span>Adding more items to existing Order <strong>{html.escape(append_oid)}</strong></span></div>',
                unsafe_allow_html=True,
            )
        with b_right:
            if st.button(
                "New Order Instead",
                key="menu_cancel_append_btn",
                icon=":material/close:",
                width="stretch",
            ):
                st.session_state["guest_append_order_id"] = None
                _persist_guest_state()
                st.rerun()

    total_qty, total_amount = _cart_totals(all_dishes_by_id)
    if total_qty > 0:
        bar_left, bar_right = st.columns([2.6, 1.2], gap="small")
        with bar_left:
            item_word = "item" if total_qty == 1 else "items"
            st.markdown(
                f"""
                <div class="cart-summary-banner">
                    <span class="cart-summary-left">
                        {svg_cart(18, "#9a3412")}
                        <span>{total_qty} {item_word} in your cart</span>
                    </span>
                    <span class="cart-summary-total">{html.escape(format_price(total_amount))}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with bar_right:
            checkout_label = f"Add to {append_oid}" if append_oid else "Review & Place Order"
            if st.button(
                checkout_label,
                key="quick_checkout_btn",
                type="primary",
                icon=":material/shopping_cart_checkout:",
                width="stretch",
            ):
                st.session_state["guest_view"] = "orders"
                st.session_state["guest_orders_tab"] = "cart"
                st.rerun()

    render_menu_card(
        dishes,
        item_action_renderer=_render_guest_item_actions,
        empty_message="No dishes match your filters. Try clearing filters to view the full menu.",
    )


def _render_guest_menu_view(
    options: dict[str, list[str]],
    all_dishes: list[dict[str, Any]],
) -> None:
    st.session_state["guest_menu_sig"] = _menu_signature(all_dishes)
    _watch_live_menu_changes()
    query_kwargs = render_filter_controls(options, prefix="guest_filter")
    if query_kwargs is None:
        return
    _render_guest_menu_content(query_kwargs, all_dishes)


def _render_guest_cart_tab(all_dishes_by_id: dict[str, dict[str, Any]]) -> None:
    st.markdown(
        f'<h2 class="section-heading">{svg_cart(22, "#9a3412")}<span>Cart</span></h2>',
        unsafe_allow_html=True,
    )

    cart: dict[str, int] = st.session_state["guest_cart"]
    stale_ids = [did for did in list(cart.keys()) if did not in all_dishes_by_id]
    for did in stale_ids:
        cart.pop(did, None)
    if stale_ids:
        _persist_guest_state()
        st.warning("Some items in your cart were removed from the menu.")

    if not cart:
        with st.container(border=True):
            st.info("Your cart is empty. Browse the Menu Card to add available dishes.")
            if st.button("Browse Menu Card", type="primary", icon=":material/restaurant_menu:"):
                st.session_state["guest_view"] = "menu"
                st.rerun()
        return

    unavailable_ids: list[str] = []
    unavailable_names: list[str] = []

    with st.container(border=True):
        for dish_id, qty in list(cart.items()):
            dish = all_dishes_by_id[dish_id]
            unit_price = float(dish["price"])
            line_total = round(unit_price * qty, 2)
            is_avail = bool(dish.get("is_available", True))
            if not is_avail:
                unavailable_ids.append(dish_id)
                unavailable_names.append(dish["name"])

            dish_with_photo = attach_cached_photo(dish)
            thumb_html = build_thumbnail_html(dish_with_photo, wrapper_cls="cart-thumb-wrap")
            diet_svg = svg_diet_mark(dish.get("dietary_type", "Veg"), size=15)
            unavail_tag = (
                ' <span class="mc-unavail-badge">Unavailable</span>' if not is_avail else ""
            )
            row_style = ' style="filter:grayscale(100%);opacity:0.55;"' if not is_avail else ""

            info_col, ctrl_col = st.columns([2.4, 1.8], gap="small")
            with info_col:
                st.markdown(
                    f"""
                    <div class="cart-line-row"{row_style}>
                        <div class="cart-line-left">
                            {thumb_html}
                            <div>
                                <div class="cart-line-title">{diet_svg}<span>{html.escape(dish['name'])}</span>{unavail_tag}</div>
                                <div class="cart-line-meta">
                                    {html.escape(dish['category'])} &bull; {html.escape(dish['cuisine'])}
                                    &bull; {html.escape(format_price(unit_price))} each
                                </div>
                            </div>
                        </div>
                        <div class="cart-line-amount">{html.escape(format_price(line_total))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with ctrl_col:
                m_col, q_col, p_col, r_col = st.columns([0.8, 0.9, 0.8, 0.9], gap="small")
                with m_col:
                    st.button(
                        "",
                        key=f"cart_dec_{dish_id}",
                        icon=":material/remove:",
                        width="stretch",
                        on_click=_decrement_item,
                        args=(dish_id,),
                    )
                with q_col:
                    st.markdown(f'<div class="qty-readout">{qty}</div>', unsafe_allow_html=True)
                with p_col:
                    st.button(
                        "",
                        key=f"cart_inc_{dish_id}",
                        type="primary",
                        icon=":material/add:",
                        width="stretch",
                        disabled=not is_avail,
                        on_click=_increment_item,
                        args=(dish_id,),
                    )
                with r_col:
                    st.button(
                        "",
                        key=f"cart_rm_{dish_id}",
                        icon=":material/delete:",
                        width="stretch",
                        on_click=_remove_item,
                        args=(dish_id,),
                    )
            st.divider()

        total_qty, total_amount = _cart_totals(all_dishes_by_id)
        st.markdown(
            f"""
            <div class="order-total-row">
                <span>Cart Total ({total_qty} {'item' if total_qty == 1 else 'items'})</span>
                <span style="color:#9a3412;font-size:1.2rem;">{html.escape(format_price(total_amount))}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if unavailable_names:
        st.error(
            f"Unavailable item(s) cannot be ordered: {', '.join(unavailable_names)}. Remove them to continue."
        )
        if st.button(
            "Remove Unavailable Items",
            key="remove_unavail_cart_btn",
            icon=":material/delete_sweep:",
        ):
            for uid in unavailable_ids:
                cart.pop(uid, None)
            _persist_guest_state()
            st.rerun()

    # Check if guest is appending these cart items to an existing order
    append_oid: Optional[str] = st.session_state.get("guest_append_order_id")
    append_order: Optional[dict[str, Any]] = None
    if append_oid:
        try:
            fetched = fetch_order(append_oid)
            if fetched.get("status") not in ("Cancelled", "Completed"):
                append_order = fetched
            else:
                st.session_state["guest_append_order_id"] = None
                _persist_guest_state()
        except MenuAPIError:
            st.session_state["guest_append_order_id"] = None
            _persist_guest_state()

    if append_order is not None:
        st.markdown(
            f'<h3 class="section-heading" style="margin-top:1rem;">{svg_check_circle(20, "#9a3412")}<span>Add to Existing Order {html.escape(append_order["id"])}</span></h3>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.info(
                f"Appending to Order {append_order['id']} — Table {append_order['table_number']} "
                f"({append_order['guest_name']}, current status: {append_order['status']}). "
                "New items will start as Pending.",
                icon=":material/add_shopping_cart:",
            )
            a1, a2, a3 = st.columns([1.6, 1.1, 1], gap="small")
            with a1:
                append_clicked = st.button(
                    f"Add Items to {append_order['id']} ({format_price(total_amount)})",
                    key="append_order_submit",
                    type="primary",
                    icon=":material/check_circle:",
                    disabled=bool(unavailable_names),
                    width="stretch",
                )
            with a2:
                if st.button(
                    "Place as New Order",
                    key="cart_switch_new_order_btn",
                    icon=":material/receipt_long:",
                    width="stretch",
                ):
                    st.session_state["guest_append_order_id"] = None
                    _persist_guest_state()
                    st.rerun()
            with a3:
                if st.button("Add More Items", icon=":material/restaurant_menu:", width="stretch"):
                    st.session_state["guest_view"] = "menu"
                    st.rerun()

            if append_clicked:
                items_payload = [{"dish_id": did, "quantity": q} for did, q in cart.items()]
                try:
                    updated = add_items_to_order(append_order["id"], items_payload)
                    st.session_state["guest_cart"] = {}
                    st.session_state["guest_append_order_id"] = None
                    _persist_guest_state()
                    st.session_state["guest_flash"] = (
                        f"Added {total_qty} more item(s) to Order {updated['id']}! "
                        f"New Total: {format_price(updated['total_amount'])}."
                    )
                    st.session_state["guest_view"] = "orders"
                    st.session_state["guest_orders_tab"] = "ordered"
                    st.rerun()
                except MenuAPIError as exc:
                    st.error(str(exc))
        return

    st.markdown(
        f'<h3 class="section-heading" style="margin-top:1rem;">{svg_check_circle(20, "#9a3412")}<span>Book Table &amp; Place Order</span></h3>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        try:
            booked_tables = fetch_booked_tables()
        except MenuAPIError:
            booked_tables = []

        if booked_tables:
            booked_labels = ", ".join(
                f"{b['table_number']} ({b['guest_name']})" for b in booked_tables
            )
            st.info(
                f"Currently booked tables: {booked_labels}. Enter your own Table No & Name to avoid booking conflicts.",
                icon=":material/table_restaurant:",
            )

        st.caption("Your cart, table details, and orders are saved automatically — even if you close or restart the app.")

        c1, c2 = st.columns(2)
        with c1:
            table_number = st.text_input(
                "Table No *",
                key="guest_table",
                placeholder="e.g., Table 5",
                on_change=_persist_guest_state,
            )
        with c2:
            guest_name = st.text_input(
                "Guest Name *",
                key="guest_name",
                placeholder="e.g., Priya Sharma",
                on_change=_persist_guest_state,
            )

        notes = st.text_area(
            "Special Instructions (optional)",
            key="guest_notes",
            placeholder="e.g., Less spicy, no onions, serve beverages first...",
            height=85,
            on_change=_persist_guest_state,
        )

        b1, b2, b3 = st.columns([1.6, 1, 1], gap="small")
        with b1:
            place_clicked = st.button(
                f"Book Table & Place Order ({format_price(total_amount)})",
                key="place_order_submit",
                type="primary",
                icon=":material/check_circle:",
                disabled=bool(unavailable_names),
                width="stretch",
            )
        with b2:
            if st.button("Add More Items", icon=":material/restaurant_menu:", width="stretch"):
                st.session_state["guest_view"] = "menu"
                st.rerun()
        with b3:
            if st.button("Clear Cart", icon=":material/remove_shopping_cart:", width="stretch"):
                st.session_state["guest_cart"] = {}
                _persist_guest_state()
                st.rerun()

        if place_clicked:
            errors: list[str] = []
            if not table_number.strip():
                errors.append("Table No is required to book your order.")
            if not guest_name.strip():
                errors.append("Guest Name is required to book your order.")
            if errors:
                for err in errors:
                    st.error(err)
                return

            order_payload = {
                "table_number": table_number.strip(),
                "guest_name": guest_name.strip(),
                "notes": notes.strip(),
                "items": [{"dish_id": did, "quantity": q} for did, q in cart.items()],
            }
            try:
                created = create_order(order_payload)
                st.session_state["guest_cart"] = {}
                st.session_state["guest_order_ids"].insert(0, created["id"])
                _persist_guest_state()
                st.session_state["guest_flash"] = (
                    f"Table {created['table_number']} booked for {created['guest_name']}! "
                    f"Order {created['id']} placed — Total: {format_price(created['total_amount'])}."
                )
                st.session_state["guest_view"] = "orders"
                st.session_state["guest_orders_tab"] = "ordered"
                st.rerun()
            except MenuAPIError as exc:
                st.error(str(exc))


@st.fragment(run_every=ORDER_POLL_EVERY)
def _render_guest_ordered_live_tab() -> None:
    hdr_col, ref_col = st.columns([3, 1], gap="small")
    with hdr_col:
        st.markdown(
            f'<h2 class="section-heading">{svg_receipt(22, "#9a3412")}<span>Ordered</span></h2>',
            unsafe_allow_html=True,
        )
    with ref_col:
        if st.button("Refresh", key="guest_refresh_ordered", icon=":material/refresh:", width="stretch"):
            st.rerun()

    ordered_list, _ = _load_guest_orders()
    paid_receipts: dict[str, dict[str, Any]] = st.session_state.get("guest_paid_receipts") or {}
    outlet_label = str((st.session_state.get("outlet_location") or {}).get("display_label") or "")

    # Show any just-paid receipt ONLY in this current browser tab so the guest can print/download it,
    # then vanish completely once they click Done or open a new window (records remain safely with Admin).
    for paid_oid, paid_order in list(paid_receipts.items()):
        with st.container(border=True):
            st.markdown(build_paid_receipt_html(paid_order, outlet_label), unsafe_allow_html=True)
            receipt_doc = build_printable_receipt_document(paid_order, outlet_label)
            receipt_no = str(paid_order.get("receipt_number") or f"TCH-RCPT-{paid_oid}")
            p_col, dl_col, done_col = st.columns([1.2, 1.2, 1.1], gap="small")
            with p_col:
                render_print_receipt_button(receipt_doc, paid_oid)
            with dl_col:
                st.download_button(
                    "Download Receipt",
                    data=receipt_doc.encode("utf-8"),
                    file_name=f"{receipt_no}.html",
                    mime="text/html",
                    key=f"guest_dl_receipt_{paid_oid}",
                    icon=":material/download:",
                    width="stretch",
                )
            with done_col:
                if st.button(
                    "Done",
                    key=f"guest_done_receipt_{paid_oid}",
                    icon=":material/check_circle:",
                    help="Close receipt and clear Guest View for the next guest",
                    width="stretch",
                ):
                    st.session_state["guest_paid_receipts"].pop(paid_oid, None)
                    if not st.session_state["guest_paid_receipts"] and not ordered_list:
                        st.session_state["guest_view"] = "menu"
                    st.rerun()

    if not ordered_list:
        if not paid_receipts:
            with st.container(border=True):
                st.info("No active orders yet. Add items to your Cart and place an order!")
                if st.button("Browse Menu Card", key="ordered_browse_btn", type="primary", icon=":material/restaurant_menu:"):
                    st.session_state["guest_view"] = "menu"
                    st.rerun()
        return

    try:
        available_dishes = fetch_dishes(available_only=True, sort_by="name_asc", include_photos=False)
    except MenuAPIError:
        available_dishes = []
    avail_ids = [d["id"] for d in available_dishes]
    avail_labels = {
        d["id"]: f"{d['name']} ({format_price(d['price'])} | {d['dietary_type']} | {d['cuisine']})"
        for d in available_dishes
    }

    for order in ordered_list:
        oid = order["id"]
        is_completed = order.get("status") == "Completed"
        bill_generated = bool(order.get("bill_generated"))
        payment_status = str(order.get("payment_status") or "Unpaid")

        with st.container(border=True):
            st.markdown(build_order_header_html(order), unsafe_allow_html=True)

            # Show itemized status rows until the formal GST Bill / PAID Receipt takes over
            if not bill_generated:
                for item in order.get("items", []):
                    iid = item["item_id"]
                    item_status = item.get("status", "Pending")
                    row_col, act_col = st.columns([4.1, 1.05], gap="small")
                    with row_col:
                        st.markdown(build_order_item_row_html(item), unsafe_allow_html=True)
                    with act_col:
                        if item_status == "Pending" and not is_completed:
                            if st.button(
                                "Delete",
                                key=f"guest_del_item_{oid}_{iid}",
                                icon=":material/delete:",
                                width="stretch",
                            ):
                                try:
                                    updated = delete_order_item(oid, iid)
                                    if updated.get("status") == "Cancelled":
                                        st.session_state["guest_flash"] = (
                                            f"Removed '{item['name']}'. All items removed, so Order {oid} moved to Cancelled."
                                        )
                                        st.session_state["guest_orders_tab"] = "cancelled"
                                    else:
                                        st.session_state["guest_flash"] = (
                                            f"Removed '{item['name']}' from Order {oid}."
                                        )
                                    st.rerun()
                                except MenuAPIError as exc:
                                    st.error(str(exc))

                st.markdown(build_order_total_html(order), unsafe_allow_html=True)

            if is_completed:
                table_esc = html.escape(str(order.get("table_number", "")))
                if not bill_generated:
                    st.markdown(
                        f'<div class="order-closed-note">'
                        f"Order Completed &mdash; Guests have left and Table {table_esc} is now free. "
                        f"No further items can be added to this closed order."
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    st.divider()
                    _, gb_col = st.columns([2.6, 1.4], gap="small")
                    with gb_col:
                        if st.button(
                            "Generate Bill",
                            key=f"guest_gen_bill_{oid}",
                            type="primary",
                            icon=":material/receipt_long:",
                            width="stretch",
                        ):
                            try:
                                generate_order_bill(oid)
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
                elif payment_status == "Paid":
                    st.markdown(build_paid_receipt_html(order, outlet_label), unsafe_allow_html=True)
                    receipt_doc = build_printable_receipt_document(order, outlet_label)
                    receipt_no = str(order.get("receipt_number") or f"TCH-RCPT-{oid}")
                    p_col, dl_col = st.columns(2, gap="small")
                    with p_col:
                        render_print_receipt_button(receipt_doc, oid)
                    with dl_col:
                        st.download_button(
                            "Download Receipt",
                            data=receipt_doc.encode("utf-8"),
                            file_name=f"{receipt_no}.html",
                            mime="text/html",
                            key=f"guest_dl_receipt_{oid}",
                            icon=":material/download:",
                            width="stretch",
                        )
                elif payment_status == "Pending QR":
                    st.markdown(build_tax_bill_html(order, outlet_label), unsafe_allow_html=True)
                    st.markdown(build_qr_payment_panel_html(order), unsafe_allow_html=True)
                    if mount_qr_countdown_timer(order):
                        st.rerun()
                else:
                    # Bill generated with GST only, awaiting Guest to click Pay
                    st.markdown(
                        f'<div class="order-closed-note">'
                        f"Order Completed &mdash; Table {table_esc} is now free. Review your bill (with GST) below and click Pay."
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    st.markdown(build_tax_bill_html(order, outlet_label), unsafe_allow_html=True)
                    grand_total = float(order.get("grand_total", order.get("total_amount", 0.0)))
                    _, pay_col, _ = st.columns([1.0, 2.0, 1.0], gap="small")
                    with pay_col:
                        if st.button(
                            f"Pay {format_price(grand_total)}",
                            key=f"guest_pay_qr_{oid}",
                            type="primary",
                            icon=":material/qr_code_2:",
                            width="stretch",
                        ):
                            try:
                                initiate_order_payment(oid)
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
            else:
                st.divider()
                # Active order (Pending, Preparing, Ready, or Served): Add More OR Generate Bill directly
                add_left, add_mid, bill_right = st.columns([2.15, 1.25, 1.2], gap="small")
                with add_left:
                    with st.expander(f"Add More Items to {oid}", expanded=False, icon=":material/add_circle:"):
                        if not avail_ids:
                            st.info("No available dishes to add right now.")
                        else:
                            q_col1, q_col2, q_col3 = st.columns([2.6, 0.9, 1.2], gap="small")
                            with q_col1:
                                chosen_dish = st.selectbox(
                                    "Choose Dish",
                                    options=avail_ids,
                                    format_func=lambda did: avail_labels[did],
                                    key=f"quick_add_dish_{oid}",
                                    label_visibility="collapsed",
                                )
                            with q_col2:
                                chosen_qty = st.number_input(
                                    "Qty",
                                    min_value=1,
                                    max_value=20,
                                    value=1,
                                    step=1,
                                    key=f"quick_add_qty_{oid}",
                                    label_visibility="collapsed",
                                )
                            with q_col3:
                                if st.button(
                                    "Add Item",
                                    key=f"guest_quick_add_submit_{oid}",
                                    type="primary",
                                    icon=":material/add:",
                                    width="stretch",
                                ):
                                    try:
                                        updated = add_items_to_order(
                                            oid,
                                            [{"dish_id": chosen_dish, "quantity": int(chosen_qty)}],
                                        )
                                        st.session_state["guest_flash"] = (
                                            f"Added more item(s) to Order {oid}! New Total: {format_price(updated['total_amount'])}."
                                        )
                                        st.rerun()
                                    except MenuAPIError as exc:
                                        st.error(str(exc))
                with add_mid:
                    if st.button(
                        "Add from Menu Card",
                        key=f"guest_browse_append_{oid}",
                        icon=":material/restaurant_menu:",
                        width="stretch",
                    ):
                        st.session_state["guest_append_order_id"] = oid
                        _persist_guest_state()
                        st.session_state["guest_view"] = "menu"
                        st.rerun()
                with bill_right:
                    if st.button(
                        "Generate Bill",
                        key=f"guest_gen_bill_{oid}",
                        type="primary",
                        icon=":material/receipt_long:",
                        help="Marks this order Completed, frees the table, and displays your bill with GST",
                        width="stretch",
                    ):
                        try:
                            generate_order_bill(oid)
                            if st.session_state.get("guest_append_order_id") == oid:
                                st.session_state["guest_append_order_id"] = None
                                _persist_guest_state()
                            st.session_state["guest_flash"] = (
                                f"Bill generated for Order {oid}! Order marked Completed and table freed."
                            )
                            st.rerun()
                        except MenuAPIError as exc:
                            st.error(str(exc))


@st.fragment(run_every=ORDER_POLL_EVERY)
def _render_guest_cancelled_live_tab() -> None:
    hdr_col, ref_col = st.columns([3, 1], gap="small")
    with hdr_col:
        st.markdown(
            f'<h2 class="section-heading">{svg_cancel_circle(22)}<span>Cancelled Orders</span></h2>',
            unsafe_allow_html=True,
        )
    with ref_col:
        if st.button("Refresh", key="guest_refresh_cancelled", icon=":material/refresh:", width="stretch"):
            st.rerun()

    _, cancelled_list = _load_guest_orders()
    if not cancelled_list:
        with st.container(border=True):
            st.info("No cancelled orders.")
        return

    for order in cancelled_list:
        with st.container(border=True):
            st.markdown(build_order_card_html(order), unsafe_allow_html=True)


def _render_guest_orders_hub(all_dishes_by_id: dict[str, dict[str, Any]]) -> None:
    cart_qty, _ = _cart_totals(all_dishes_by_id)
    ordered_list, cancelled_list = _load_guest_orders()

    cart_tab_label = f"Cart ({cart_qty})" if cart_qty > 0 else "Cart"
    ordered_tab_label = f"Ordered ({len(ordered_list)})" if ordered_list else "Ordered"
    cancelled_tab_label = f"Cancelled ({len(cancelled_list)})" if cancelled_list else "Cancelled"

    t1, t2, t3 = st.columns(3, gap="small")
    with t1:
        if st.button(
            cart_tab_label,
            key="guest_tab_cart",
            type="primary" if st.session_state["guest_orders_tab"] == "cart" else "secondary",
            icon=":material/shopping_cart:",
            width="stretch",
        ):
            st.session_state["guest_orders_tab"] = "cart"
            st.rerun()
    with t2:
        if st.button(
            ordered_tab_label,
            key="guest_tab_ordered",
            type="primary" if st.session_state["guest_orders_tab"] == "ordered" else "secondary",
            icon=":material/check_circle:",
            width="stretch",
        ):
            st.session_state["guest_orders_tab"] = "ordered"
            st.rerun()
    with t3:
        if st.button(
            cancelled_tab_label,
            key="guest_tab_cancelled",
            type="primary" if st.session_state["guest_orders_tab"] == "cancelled" else "secondary",
            icon=":material/cancel:",
            width="stretch",
        ):
            st.session_state["guest_orders_tab"] = "cancelled"
            st.rerun()

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    active_tab = st.session_state["guest_orders_tab"]
    if active_tab == "cart":
        _render_guest_cart_tab(all_dishes_by_id)
    elif active_tab == "ordered":
        _render_guest_ordered_live_tab()
    else:
        _render_guest_cancelled_live_tab()


def render_guest_interface(on_open_admin: Optional[Callable[[], None]] = None) -> None:
    """Render the complete Guest interface with an optional top-right Admin trigger."""
    _init_state()

    if on_open_admin is not None:
        _, pin_btn_col, admin_btn_col = st.columns([4.1, 1.1, 1.0], gap="small")
        with pin_btn_col:
            st.button(
                "Pinpoint",
                key="top_right_pinpoint_btn",
                icon=":material/my_location:",
                help="Detect exact pinpoint GPS location of this outlet area",
                width="stretch",
                on_click=trigger_live_pinpoint_refresh,
            )
        with admin_btn_col:
            st.button(
                "Admin",
                key="top_right_admin_btn",
                icon=":material/admin_panel_settings:",
                width="stretch",
                on_click=on_open_admin,
            )

    try:
        check_health()
        options = fetch_options()
        all_dishes = fetch_dishes(include_photos=False)
    except MenuAPIError as exc:
        st.markdown(
            f"""
            <div class="menu-hero">
                <div class="menu-hero-brand">
                    <span class="menu-hero-icon">{svg_logo(28)}</span>
                    <div>
                        <h1 class="menu-hero-title">The Culinary Hub</h1>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.error(str(exc))
        st.info(f"Expected FastAPI backend at `{API_BASE_URL}`.")
        if st.button("Retry Connection", icon=":material/refresh:"):
            st.rerun()
        return

    all_dishes_by_id = {d["id"]: d for d in all_dishes}
    available_count = sum(1 for d in all_dishes if d.get("is_available", True))
    total_qty, total_amount = _cart_totals(all_dishes_by_id)
    outlet = sync_and_resolve_outlet_location(allow_auto_probe=True)
    location_pin_html = build_hero_location_pin_html(outlet)

    if total_qty > 0:
        stat_html = (
            f"{svg_cart(16, '#ffedd5')}"
            f"<span>{total_qty} in Cart &bull; {html.escape(format_price(total_amount))}</span>"
        )
    else:
        stat_html = f"{svg_menu_book(16, '#ffedd5')}<span>{available_count} Dishes Available</span>"

    st.markdown(
        f"""
        <div class="menu-hero">
            <div class="menu-hero-brand">
                <span class="menu-hero-icon">{svg_logo(28)}</span>
                <div>
                    <h1 class="menu-hero-title">The Culinary Hub</h1>
                    {location_pin_html}
                </div>
            </div>
            <div class="menu-hero-stat">{stat_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state["guest_flash"]:
        st.success(st.session_state["guest_flash"], icon=":material/check_circle:")
        st.session_state["guest_flash"] = None

    ordered_list, cancelled_list = _load_guest_orders()
    orders_badge_parts: list[str] = []
    if total_qty > 0:
        orders_badge_parts.append(f"{total_qty} Cart")
    if ordered_list:
        orders_badge_parts.append(f"{len(ordered_list)} Ordered")
    if cancelled_list:
        orders_badge_parts.append(f"{len(cancelled_list)} Cancelled")
    orders_nav_label = (
        f"Orders ({' | '.join(orders_badge_parts)})" if orders_badge_parts else "Orders"
    )

    def _go_guest_menu() -> None:
        st.session_state["guest_view"] = "menu"

    def _go_guest_orders() -> None:
        st.session_state["guest_view"] = "orders"

    nav1, nav2 = st.columns(2, gap="small")
    with nav1:
        st.button(
            "Menu Card",
            key="guest_nav_menu",
            type="primary" if st.session_state["guest_view"] == "menu" else "secondary",
            icon=":material/restaurant_menu:",
            width="stretch",
            on_click=_go_guest_menu,
        )
    with nav2:
        st.button(
            orders_nav_label,
            key="guest_nav_orders",
            type="primary" if st.session_state["guest_view"] == "orders" else "secondary",
            icon=":material/receipt_long:",
            width="stretch",
            on_click=_go_guest_orders,
        )

    st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)

    if st.session_state["guest_view"] == "menu":
        _render_guest_menu_view(options, all_dishes)
    else:
        _render_guest_orders_hub(all_dishes_by_id)


def main() -> None:
    st.set_page_config(
        page_title="The Culinary Hub",
        page_icon=":material/restaurant_menu:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(RESPONSIVE_CSS, unsafe_allow_html=True)
    backdrop_css = build_food_backdrop_css()
    if backdrop_css:
        st.markdown(backdrop_css, unsafe_allow_html=True)
    render_guest_interface()


if __name__ == "__main__":
    main()
