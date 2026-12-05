"""Admin Interface — Full Menu CRUD, 1-Click Availability Toggle, and Ordered/Cancelled Orders."""

from __future__ import annotations

import html
import os
import sys
from pathlib import Path
from typing import Any, Callable, Optional

import streamlit as st

_POLL_ENV = os.getenv("MENU_POLL_INTERVAL", "3s").strip().lower()
ADMIN_ORDER_POLL_EVERY: Optional[str] = None if _POLL_ENV in ("", "0", "off", "none", "false") else "3s"

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.models import ORDER_STATUSES
from frontend.api_client import (
    API_BASE_URL,
    MenuAPIError,
    check_health,
    clear_outlet_pin,
    create_dish,
    delete_dish,
    delete_order,
    encode_uploaded_file,
    fetch_dish,
    fetch_options,
    fetch_orders,
    save_outlet_location,
    set_dish_availability,
    update_dish,
    update_order_item_status,
    update_order_status,
)
from frontend.icons import (
    svg_cancel_circle,
    svg_edit_pen,
    svg_logo,
    svg_menu_book,
    svg_plus_circle,
    svg_receipt,
    svg_shield,
)
from frontend.location_widget import (
    build_hero_location_pin_html,
    sync_and_resolve_outlet_location,
    trigger_live_pinpoint_refresh,
)
from frontend.billing_components import build_payment_badge_html
from frontend.menu_components import (
    CURRENCY,
    build_order_card_html,
    build_order_header_html,
    build_order_item_row_html,
    build_order_total_html,
    build_thumbnail_html,
    format_price,
    render_filter_bar_and_fetch,
    render_menu_card,
)
from frontend.styles import RESPONSIVE_CSS
from frontend.visual_assets import build_food_backdrop_css

ACTIVE_ORDER_STATUSES = [s for s in ORDER_STATUSES if s != "Cancelled"]


def _init_state() -> None:
    defaults: dict[str, Any] = {
        "admin_view": "browse",
        "admin_orders_tab": "ordered",  # "ordered" | "cancelled"
        "edit_dish_id": None,
        "confirm_delete_id": None,
        "admin_flash": None,
        "order_status_filter": "All",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _parse_custom_tags(raw_text: str) -> list[str]:
    if not raw_text.strip():
        return []
    return [part.strip() for part in raw_text.split(",") if part.strip()]


def _render_admin_item_actions(dish: dict[str, Any]) -> None:
    dish_id = dish["id"]
    is_available = bool(dish.get("is_available", True))

    if st.session_state["confirm_delete_id"] == dish_id:
        st.warning(f"Delete **{dish['name']}** permanently?")
        c1, c2 = st.columns(2)
        with c1:
            if st.button(
                "Yes, Delete",
                key=f"confirm_del_{dish_id}",
                type="primary",
                icon=":material/delete_forever:",
                width="stretch",
            ):
                try:
                    delete_dish(dish_id)
                    st.session_state["confirm_delete_id"] = None
                    if st.session_state["edit_dish_id"] == dish_id:
                        st.session_state["edit_dish_id"] = None
                    st.session_state["admin_flash"] = f"Deleted '{dish['name']}' from the menu."
                    st.rerun()
                except MenuAPIError as exc:
                    st.error(str(exc))
        with c2:
            if st.button(
                "Cancel",
                key=f"cancel_del_{dish_id}",
                icon=":material/close:",
                width="stretch",
            ):
                st.session_state["confirm_delete_id"] = None
                st.rerun()
    else:
        spacer, avail_col, b1, b2 = st.columns([1.9, 1.65, 0.95, 0.95], gap="small")
        with avail_col:
            if is_available:
                if st.button(
                    "Mark Unavailable",
                    key=f"avail_toggle_{dish_id}",
                    icon=":material/visibility_off:",
                    width="stretch",
                ):
                    try:
                        set_dish_availability(dish_id, False)
                        st.session_state["admin_flash"] = (
                            f"Marked '{dish['name']}' as Unavailable — guests now see it grayed out and unclickable."
                        )
                        st.rerun()
                    except MenuAPIError as exc:
                        st.error(str(exc))
            else:
                if st.button(
                    "Mark Available",
                    key=f"avail_toggle_{dish_id}",
                    type="primary",
                    icon=":material/visibility:",
                    width="stretch",
                ):
                    try:
                        set_dish_availability(dish_id, True)
                        st.session_state["admin_flash"] = (
                            f"Marked '{dish['name']}' as Available — guests can order it again."
                        )
                        st.rerun()
                    except MenuAPIError as exc:
                        st.error(str(exc))
        with b1:
            if st.button(
                "Edit",
                key=f"edit_btn_{dish_id}",
                icon=":material/edit:",
                width="stretch",
            ):
                st.session_state["edit_dish_id"] = dish_id
                st.session_state["confirm_delete_id"] = None
                st.session_state["admin_view"] = "edit"
                st.rerun()
        with b2:
            if st.button(
                "Delete",
                key=f"del_btn_{dish_id}",
                icon=":material/delete:",
                width="stretch",
            ):
                st.session_state["confirm_delete_id"] = dish_id
                st.rerun()


def _render_outlet_pin_manager(outlet: dict[str, Any]) -> None:
    """Collapsible Admin control to inspect, pin, or auto-detect the outlet's exact location."""
    with st.expander(
        "Outlet Location Pin — Branch & Exact GPS Coordinates",
        icon=":material/location_on:",
        expanded=False,
    ):
        status_note = (
            "Pinned Official Outlet (shown to all Guests)"
            if outlet.get("is_custom_pinned")
            else f"Auto-Detected ({str(outlet.get('source') or 'default').upper()})"
        )
        st.caption(f"Current Status: **{status_note}**  |  Map Pin: {outlet.get('maps_url', '')}")
        prefill = st.session_state.get("last_detected_gps") or outlet

        with st.form("admin_outlet_pin_form"):
            r1c1, r1c2 = st.columns([1.4, 1.6])
            with r1c1:
                outlet_label = st.text_input(
                    "Outlet Branch Label (optional)",
                    value=str(outlet.get("outlet_label") or ""),
                    placeholder="e.g., Salt Lake Sector V Outlet",
                )
            with r1c2:
                area = st.text_input(
                    "Exact Area / Street / Locality *",
                    value=str(prefill.get("area") or outlet.get("area") or ""),
                    placeholder="e.g., Action Area I, New Town",
                )

            r2c1, r2c2, r2c3 = st.columns([1.2, 1.2, 0.9])
            with r2c1:
                city = st.text_input(
                    "City *",
                    value=str(prefill.get("city") or outlet.get("city") or ""),
                    placeholder="e.g., Kolkata",
                )
            with r2c2:
                state = st.text_input(
                    "State",
                    value=str(prefill.get("state") or outlet.get("state") or ""),
                    placeholder="e.g., West Bengal",
                )
            with r2c3:
                pincode = st.text_input(
                    "PIN Code",
                    value=str(prefill.get("pincode") or outlet.get("pincode") or ""),
                    placeholder="e.g., 700156",
                )

            lat_val = prefill.get("latitude") if prefill.get("latitude") is not None else outlet.get("latitude")
            lng_val = prefill.get("longitude") if prefill.get("longitude") is not None else outlet.get("longitude")
            r3c1, r3c2 = st.columns(2)
            with r3c1:
                lat_raw = st.text_input(
                    "Latitude (exact GPS pin)",
                    value="" if lat_val is None else str(lat_val),
                    placeholder="e.g., 22.574400",
                )
            with r3c2:
                lng_raw = st.text_input(
                    "Longitude (exact GPS pin)",
                    value="" if lng_val is None else str(lng_val),
                    placeholder="e.g., 88.433900",
                )

            save_pin = st.form_submit_button(
                "Save & Lock Official Outlet Pin",
                type="primary",
                icon=":material/push_pin:",
                width="stretch",
            )

        if save_pin:
            if not area.strip() and not city.strip():
                st.error("Please enter at least the Area or City to pin the outlet location.")
            else:
                parsed_lat: Optional[float] = None
                parsed_lng: Optional[float] = None
                coord_err = False
                if lat_raw.strip() or lng_raw.strip():
                    try:
                        parsed_lat = float(lat_raw.strip())
                        parsed_lng = float(lng_raw.strip())
                    except ValueError:
                        st.error("Latitude and Longitude must both be valid decimal numbers.")
                        coord_err = True
                if not coord_err:
                    try:
                        save_outlet_location(
                            {
                                "outlet_label": outlet_label.strip(),
                                "area": area.strip(),
                                "city": city.strip(),
                                "state": state.strip(),
                                "pincode": pincode.strip(),
                                "full_address": ", ".join(
                                    p for p in (outlet_label.strip(), area.strip(), city.strip(), state.strip(), pincode.strip()) if p
                                ),
                                "latitude": parsed_lat,
                                "longitude": parsed_lng,
                                "source": "custom",
                                "is_custom_pinned": True,
                            }
                        )
                        st.session_state["admin_flash"] = "Updated official Outlet Location Pin for all Guests."
                        st.rerun()
                    except MenuAPIError as exc:
                        st.error(str(exc))

        act1, act2 = st.columns(2, gap="small")
        with act1:
            st.button(
                "Detect Live GPS Pin Now",
                key="admin_detect_gps_btn",
                icon=":material/my_location:",
                width="stretch",
                on_click=trigger_live_pinpoint_refresh,
            )
        with act2:
            if st.button(
                "Reset to Auto-Detect",
                key="admin_reset_pin_btn",
                icon=":material/restart_alt:",
                width="stretch",
            ):
                try:
                    clear_outlet_pin()
                    trigger_live_pinpoint_refresh()
                    st.session_state["admin_flash"] = "Outlet pin reset to live automatic GPS detection."
                    st.rerun()
                except MenuAPIError as exc:
                    st.error(str(exc))


def _render_browse_view(options: dict[str, list[str]], outlet: dict[str, Any]) -> None:
    _render_outlet_pin_manager(outlet)
    dishes = render_filter_bar_and_fetch(options, prefix="admin_filter")
    if dishes is None:
        return
    render_menu_card(
        dishes,
        item_action_renderer=_render_admin_item_actions,
        empty_message="No dishes match the selected filters. Try clearing filters or adding a new item.",
    )


def _render_add_view(options: dict[str, list[str]]) -> None:
    st.markdown(
        f'<h2 class="section-heading">{svg_plus_circle(22)}<span>Add a New Item</span></h2>',
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        c1, c2 = st.columns([2, 1])
        with c1:
            name = st.text_input("Dish Name *", placeholder="e.g., Butter Chicken, Margherita Pizza")
        with c2:
            price = st.number_input(f"Price ({CURRENCY}) *", min_value=0.0, value=250.0, step=10.0)

        d1, d2, d3 = st.columns(3)
        with d1:
            dietary_type = st.selectbox("Dietary Type *", options=options["dietary_types"])
        with d2:
            category_choice = st.selectbox(
                "Category / Course *",
                options=options["categories"] + ["+ Custom Category"],
            )
            custom_category = ""
            if category_choice == "+ Custom Category":
                custom_category = st.text_input("Custom Category Name *", placeholder="e.g., Soups, Grill")
        with d3:
            cuisine_choice = st.selectbox(
                "Cuisine *",
                options=options["cuisines"] + ["+ Custom Cuisine"],
            )
            custom_cuisine = ""
            if cuisine_choice == "+ Custom Cuisine":
                custom_cuisine = st.text_input("Custom Cuisine Name *", placeholder="e.g., Thai, Mediterranean")

        i1, i2 = st.columns([2, 1.2])
        with i1:
            selected_ingredients = st.multiselect(
                "Main Ingredients / Sub-types",
                options=options["ingredients"],
                placeholder="Select Egg, Chicken, Mutton, Paneer, Mushroom, Greens...",
            )
        with i2:
            custom_ingredients_raw = st.text_input(
                "Extra Ingredients (comma-separated)",
                placeholder="e.g., Prawns, Tofu, Truffle",
            )

        e1, e2, e3 = st.columns(3)
        with e1:
            spice_level = st.selectbox("Spice Level", options=options["spice_levels"])
        with e2:
            serving_info = st.text_input("Serving / Portion Info", placeholder="e.g., Serves 2, 6 pcs, 350 ml")
        with e3:
            st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
            is_available = st.checkbox("Currently Available", value=True)

        selected_highlights = st.multiselect(
            "Menu Badges (Best Seller / Must Try / Chef's Special)",
            options=options.get("highlights") or ["Best Seller", "Must Try", "Chef's Special"],
            placeholder="Optional: tag as Best Seller, Must Try, or Chef's Special...",
        )

        description = st.text_area(
            "Description *",
            placeholder="Describe flavors, preparation style, accompaniments...",
            height=100,
        )

        uploaded_photo = st.file_uploader(
            "Dish Photo (PNG, JPG, WEBP)",
            type=["png", "jpg", "jpeg", "webp"],
            key="add_dish_photo",
        )
        if uploaded_photo is not None:
            st.image(uploaded_photo, caption="Photo Preview", width=280)

        submit_col, cancel_col = st.columns([1.5, 1])
        with submit_col:
            submitted = st.button(
                "Save Dish to Menu",
                type="primary",
                icon=":material/save:",
                width="stretch",
            )
        with cancel_col:
            if st.button("Back to Menu", icon=":material/arrow_back:", width="stretch"):
                st.session_state["admin_view"] = "browse"
                st.rerun()

        if submitted:
            final_category = custom_category.strip() if category_choice == "+ Custom Category" else category_choice
            final_cuisine = custom_cuisine.strip() if cuisine_choice == "+ Custom Cuisine" else cuisine_choice
            final_ingredients = selected_ingredients + _parse_custom_tags(custom_ingredients_raw)

            errors: list[str] = []
            if not name.strip():
                errors.append("Dish Name is required.")
            if not description.strip():
                errors.append("Description is required.")
            if not final_category:
                errors.append("Category is required.")
            if not final_cuisine:
                errors.append("Cuisine is required.")

            if errors:
                for err in errors:
                    st.error(err)
                return

            photo_b64, photo_mime = encode_uploaded_file(uploaded_photo)
            payload = {
                "name": name.strip(),
                "price": float(price),
                "description": description.strip(),
                "dietary_type": dietary_type,
                "category": final_category,
                "ingredients": final_ingredients,
                "cuisine": final_cuisine,
                "spice_level": spice_level,
                "serving_info": serving_info.strip(),
                "highlights": selected_highlights,
                "is_available": is_available,
                "photo_base64": photo_b64,
                "photo_mime": photo_mime,
            }
            try:
                created = create_dish(payload)
                st.session_state["admin_flash"] = f"Added '{created['name']}' to the menu!"
                st.session_state["admin_view"] = "browse"
                st.rerun()
            except MenuAPIError as exc:
                st.error(f"Could not add dish: {exc}")


def _render_edit_view(options: dict[str, list[str]]) -> None:
    selected_id: Optional[str] = st.session_state.get("edit_dish_id")
    if not selected_id:
        st.session_state["admin_view"] = "browse"
        st.rerun()
        return

    try:
        dish = fetch_dish(selected_id)
    except MenuAPIError as exc:
        st.error(str(exc))
        if st.button("Back to Menu Card", icon=":material/arrow_back:"):
            st.session_state["edit_dish_id"] = None
            st.session_state["admin_view"] = "browse"
            st.rerun()
        return

    st.markdown(
        f'<h2 class="section-heading">{svg_edit_pen(21)}<span>Edit Item: {html.escape(dish["name"])}</span></h2>',
        unsafe_allow_html=True,
    )

    k = f"edit_{dish['id']}"

    with st.container(border=True):
        c1, c2 = st.columns([2, 1])
        with c1:
            name = st.text_input("Dish Name *", value=dish["name"], key=f"{k}_name")
        with c2:
            price = st.number_input(
                f"Price ({CURRENCY}) *",
                min_value=0.0,
                value=float(dish["price"]),
                step=10.0,
                key=f"{k}_price",
            )

        diet_opts = list(options["dietary_types"])
        if dish["dietary_type"] not in diet_opts:
            diet_opts.append(dish["dietary_type"])

        cat_opts = list(options["categories"])
        if dish["category"] not in cat_opts:
            cat_opts.append(dish["category"])
        cat_opts.append("+ Custom Category")

        cuisine_opts = list(options["cuisines"])
        if dish["cuisine"] not in cuisine_opts:
            cuisine_opts.append(dish["cuisine"])
        cuisine_opts.append("+ Custom Cuisine")

        d1, d2, d3 = st.columns(3)
        with d1:
            dietary_type = st.selectbox(
                "Dietary Type *",
                options=diet_opts,
                index=diet_opts.index(dish["dietary_type"]),
                key=f"{k}_diet",
            )
        with d2:
            category_choice = st.selectbox(
                "Category / Course *",
                options=cat_opts,
                index=cat_opts.index(dish["category"]),
                key=f"{k}_cat",
            )
            custom_category = ""
            if category_choice == "+ Custom Category":
                custom_category = st.text_input("Custom Category Name *", key=f"{k}_custom_cat")
        with d3:
            cuisine_choice = st.selectbox(
                "Cuisine *",
                options=cuisine_opts,
                index=cuisine_opts.index(dish["cuisine"]),
                key=f"{k}_cuisine",
            )
            custom_cuisine = ""
            if cuisine_choice == "+ Custom Cuisine":
                custom_cuisine = st.text_input("Custom Cuisine Name *", key=f"{k}_custom_cuisine")

        ing_opts = list(options["ingredients"])
        for ing in dish.get("ingredients", []):
            if ing not in ing_opts:
                ing_opts.append(ing)

        i1, i2 = st.columns([2, 1.2])
        with i1:
            selected_ingredients = st.multiselect(
                "Main Ingredients / Sub-types",
                options=ing_opts,
                default=dish.get("ingredients", []),
                key=f"{k}_ings",
            )
        with i2:
            custom_ingredients_raw = st.text_input(
                "Add Extra Ingredients (comma-separated)",
                placeholder="e.g., Olives, Prawns",
                key=f"{k}_custom_ings",
            )

        spice_opts = list(options["spice_levels"])
        cur_spice = dish.get("spice_level") or "None"
        if cur_spice not in spice_opts:
            spice_opts.append(cur_spice)

        e1, e2, e3 = st.columns(3)
        with e1:
            spice_level = st.selectbox(
                "Spice Level",
                options=spice_opts,
                index=spice_opts.index(cur_spice),
                key=f"{k}_spice",
            )
        with e2:
            serving_info = st.text_input(
                "Serving / Portion Info",
                value=dish.get("serving_info", ""),
                key=f"{k}_serving",
            )
        with e3:
            st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
            is_available = st.checkbox(
                "Currently Available",
                value=bool(dish.get("is_available", True)),
                key=f"{k}_avail",
            )

        hl_opts = list(options.get("highlights") or ["Best Seller", "Must Try", "Chef's Special"])
        for h in dish.get("highlights", []):
            if h not in hl_opts:
                hl_opts.append(h)
        selected_highlights = st.multiselect(
            "Menu Badges (Best Seller / Must Try / Chef's Special)",
            options=hl_opts,
            default=dish.get("highlights", []),
            key=f"{k}_highlights",
        )

        description = st.text_area(
            "Description *",
            value=dish["description"],
            height=110,
            key=f"{k}_desc",
        )

        st.markdown("#### Dish Photo")
        photo_col1, photo_col2 = st.columns([1, 1.4])
        with photo_col1:
            st.markdown(
                build_thumbnail_html(dish, wrapper_cls="edit-photo-preview"),
                unsafe_allow_html=True,
            )
            remove_photo = st.checkbox(
                "Remove existing photo",
                value=False,
                key=f"{k}_remove_photo",
                disabled=not bool(dish.get("photo_base64")),
            )
        with photo_col2:
            replacement_photo = st.file_uploader(
                "Upload Replacement Photo (optional)",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"{k}_new_photo",
            )
            if replacement_photo is not None:
                st.image(replacement_photo, caption="New Photo Preview", width=240)

        a1, a2, a3 = st.columns([1.4, 1, 1])
        with a1:
            save_clicked = st.button(
                "Save Changes",
                type="primary",
                icon=":material/save:",
                width="stretch",
            )
        with a2:
            if st.button("Back to Menu", icon=":material/arrow_back:", width="stretch"):
                st.session_state["admin_view"] = "browse"
                st.rerun()
        with a3:
            delete_clicked = st.button(
                "Delete Dish",
                icon=":material/delete:",
                width="stretch",
            )

        if delete_clicked:
            st.session_state["confirm_delete_id"] = dish["id"]
            st.session_state["admin_view"] = "browse"
            st.rerun()

        if save_clicked:
            final_category = custom_category.strip() if category_choice == "+ Custom Category" else category_choice
            final_cuisine = custom_cuisine.strip() if cuisine_choice == "+ Custom Cuisine" else cuisine_choice
            final_ingredients = selected_ingredients + _parse_custom_tags(custom_ingredients_raw)

            errors: list[str] = []
            if not name.strip():
                errors.append("Dish Name is required.")
            if not description.strip():
                errors.append("Description is required.")
            if not final_category:
                errors.append("Category is required.")
            if not final_cuisine:
                errors.append("Cuisine is required.")

            if errors:
                for err in errors:
                    st.error(err)
                return

            payload: dict[str, Any] = {
                "name": name.strip(),
                "price": float(price),
                "description": description.strip(),
                "dietary_type": dietary_type,
                "category": final_category,
                "ingredients": final_ingredients,
                "cuisine": final_cuisine,
                "spice_level": spice_level,
                "serving_info": serving_info.strip(),
                "highlights": selected_highlights,
                "is_available": is_available,
                "remove_photo": remove_photo and replacement_photo is None,
            }

            if replacement_photo is not None:
                photo_b64, photo_mime = encode_uploaded_file(replacement_photo)
                payload["photo_base64"] = photo_b64
                payload["photo_mime"] = photo_mime

            try:
                updated = update_dish(dish["id"], payload)
                st.session_state["admin_flash"] = f"Updated '{updated['name']}' successfully!"
                st.session_state["admin_view"] = "browse"
                st.rerun()
            except MenuAPIError as exc:
                st.error(f"Could not save changes: {exc}")


@st.fragment(run_every=ADMIN_ORDER_POLL_EVERY)
def _render_orders_live_section() -> None:
    try:
        all_orders = fetch_orders()
    except MenuAPIError as exc:
        st.error(str(exc))
        return

    ordered_list = [o for o in all_orders if o["status"] != "Cancelled"]
    cancelled_list = [o for o in all_orders if o["status"] == "Cancelled"]

    tab1, tab2 = st.columns(2, gap="small")
    with tab1:
        if st.button(
            f"Ordered ({len(ordered_list)})",
            key="admin_tab_ordered",
            type="primary" if st.session_state["admin_orders_tab"] == "ordered" else "secondary",
            icon=":material/check_circle:",
            width="stretch",
        ):
            st.session_state["admin_orders_tab"] = "ordered"
            st.rerun()
    with tab2:
        if st.button(
            f"Cancelled ({len(cancelled_list)})",
            key="admin_tab_cancelled",
            type="primary" if st.session_state["admin_orders_tab"] == "cancelled" else "secondary",
            icon=":material/cancel:",
            width="stretch",
        ):
            st.session_state["admin_orders_tab"] = "cancelled"
            st.rerun()

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    if st.session_state["admin_orders_tab"] == "ordered":
        status_choices = ["All"] + ACTIVE_ORDER_STATUSES
        if st.session_state["order_status_filter"] not in status_choices:
            st.session_state["order_status_filter"] = "All"
        st.segmented_control(
            "Filter Ordered by Status",
            options=status_choices,
            key="order_status_filter",
            label_visibility="collapsed",
            selection_mode="single",
            required=True,
            width="stretch",
        )

        selected_filter = st.session_state["order_status_filter"]
        visible_orders = (
            ordered_list
            if selected_filter == "All"
            else [o for o in ordered_list if o["status"] == selected_filter]
        )

        if not visible_orders:
            with st.container(border=True):
                st.info("No active or completed orders match this status.")
            return

        for order in visible_orders:
            oid = order["id"]
            is_completed = order.get("status") == "Completed"
            with st.container(border=True):
                st.markdown(build_order_header_html(order), unsafe_allow_html=True)

                if is_completed:
                    # Closed order: guests have left & table is free -> read-only items & ONLY Delete
                    for item in order.get("items", []):
                        st.markdown(build_order_item_row_html(item), unsafe_allow_html=True)

                    st.markdown(build_order_total_html(order), unsafe_allow_html=True)
                    table_esc = html.escape(str(order.get("table_number", "")))
                    pay_badge = build_payment_badge_html(str(order.get("payment_status") or "Unpaid"))
                    bill_info = ""
                    if order.get("bill_generated"):
                        grand_esc = html.escape(format_price(float(order.get("grand_total", order.get("total_amount", 0.0)))))
                        gst_esc = html.escape(format_price(float(order.get("gst_amount", 0.0))))
                        bill_no_esc = html.escape(str(order.get("bill_number") or ""))
                        rcpt_part = (
                            f" &bull; Receipt: <strong>{html.escape(str(order['receipt_number']))}</strong>"
                            if order.get("receipt_number")
                            else ""
                        )
                        bill_info = (
                            f"<div style='margin-top:0.35rem;'>"
                            f"Bill <strong>{bill_no_esc}</strong>{rcpt_part} &bull; "
                            f"GST: {gst_esc} &bull; Grand Total: <strong>{grand_esc}</strong> &nbsp;{pay_badge}"
                            f"</div>"
                        )
                    st.markdown(
                        f'<div class="order-closed-note">'
                        f"Order Completed &mdash; Guests have left &amp; Table {table_esc} is now free. "
                        f"Cancel is disabled; only Delete is available.{bill_info}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    st.divider()
                    _, d_col = st.columns([4.15, 0.95], gap="small")
                    with d_col:
                        if st.button(
                            "Delete",
                            key=f"admin_ord_del_{oid}",
                            icon=":material/delete:",
                            width="stretch",
                        ):
                            try:
                                delete_order(oid)
                                st.session_state["admin_flash"] = f"Deleted completed order {oid}."
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
                else:
                    # Active order (Pending, Preparing, Ready, Served): per-item status + Complete / Cancel / Delete
                    for item in order.get("items", []):
                        iid = item["item_id"]
                        item_status = item.get("status", "Pending")
                        row_col, stat_col, save_col = st.columns([2.9, 1.35, 0.85], gap="small")
                        with row_col:
                            st.markdown(build_order_item_row_html(item), unsafe_allow_html=True)
                        with stat_col:
                            cur_idx = (
                                ORDER_STATUSES.index(item_status)
                                if item_status in ORDER_STATUSES
                                else 0
                            )
                            chosen_item_status = st.selectbox(
                                "Item Status",
                                options=ORDER_STATUSES,
                                index=cur_idx,
                                key=f"admin_item_status_{oid}_{iid}",
                                label_visibility="collapsed",
                            )
                        with save_col:
                            if st.button(
                                "Save",
                                key=f"admin_item_save_{oid}_{iid}",
                                type="primary",
                                icon=":material/check:",
                                width="stretch",
                            ):
                                try:
                                    update_order_item_status(oid, iid, chosen_item_status)
                                    st.session_state["admin_flash"] = (
                                        f"Updated '{item['name']}' in {oid} to {chosen_item_status}."
                                    )
                                    st.rerun()
                                except MenuAPIError as exc:
                                    st.error(str(exc))

                    st.markdown(build_order_total_html(order), unsafe_allow_html=True)
                    st.divider()
                    _, comp_col, c_col, d_col = st.columns([1.8, 1.35, 1.1, 0.9], gap="small")
                    with comp_col:
                        if st.button(
                            "Mark Completed",
                            key=f"admin_ord_complete_{oid}",
                            type="primary",
                            icon=":material/task_alt:",
                            help="Guests have paid & left — closes order and frees the table",
                            width="stretch",
                        ):
                            try:
                                update_order_status(oid, "Completed")
                                st.session_state["admin_flash"] = (
                                    f"Order {oid} marked Completed and Table {order['table_number']} is now free."
                                )
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
                    with c_col:
                        if st.button(
                            "Cancel Order",
                            key=f"admin_ord_cancel_{oid}",
                            icon=":material/cancel:",
                            width="stretch",
                        ):
                            try:
                                update_order_status(oid, "Cancelled")
                                st.session_state["admin_flash"] = (
                                    f"Order {oid} moved to Cancelled and Table {order['table_number']} freed."
                                )
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
                    with d_col:
                        if st.button(
                            "Delete",
                            key=f"admin_ord_del_{oid}",
                            icon=":material/delete:",
                            width="stretch",
                        ):
                            try:
                                delete_order(oid)
                                st.session_state["admin_flash"] = f"Deleted order {oid}."
                                st.rerun()
                            except MenuAPIError as exc:
                                st.error(str(exc))
    else:
        st.markdown(
            f'<h3 class="section-heading">{svg_cancel_circle(20)}<span>Cancelled Orders</span></h3>',
            unsafe_allow_html=True,
        )
        if not cancelled_list:
            with st.container(border=True):
                st.info("No cancelled orders.")
            return

        for order in cancelled_list:
            oid = order["id"]
            with st.container(border=True):
                st.markdown(build_order_card_html(order), unsafe_allow_html=True)
                st.divider()
                _, d_col = st.columns([4.2, 1.1], gap="small")
                with d_col:
                    if st.button(
                        "Delete Record",
                        key=f"admin_ord_del_{oid}",
                        icon=":material/delete:",
                        width="stretch",
                    ):
                        try:
                            delete_order(oid)
                            st.session_state["admin_flash"] = f"Deleted cancelled order {oid}."
                            st.rerun()
                        except MenuAPIError as exc:
                            st.error(str(exc))


def _render_orders_view() -> None:
    top_l, top_r = st.columns([2.8, 1], gap="small")
    with top_l:
        st.markdown(
            f'<h2 class="section-heading">{svg_receipt(22, "#9a3412")}<span>Guest Orders</span></h2>',
            unsafe_allow_html=True,
        )
    with top_r:
        if st.button("Refresh", icon=":material/refresh:", width="stretch"):
            st.rerun()

    _render_orders_live_section()


def render_admin_interface(
    admin_username: str = "Admin",
    on_logout: Optional[Callable[[], None]] = None,
) -> None:
    """Render the complete Admin CRUD & Orders portal with an optional top-right Logout button."""
    _init_state()

    if on_logout is not None:
        _, logout_col = st.columns([4.6, 1.4], gap="small")
        with logout_col:
            st.button(
                "Logout (Guest View)",
                key="top_right_logout_btn",
                icon=":material/logout:",
                width="stretch",
                on_click=on_logout,
            )

    try:
        health = check_health()
        options = fetch_options()
    except MenuAPIError as exc:
        st.markdown(
            f"""
            <div class="menu-hero menu-hero-admin">
                <div class="menu-hero-brand">
                    <span class="menu-hero-icon">{svg_logo(28)}</span>
                    <div>
                        <span class="role-badge">{svg_shield(13, '#ffedd5')}<span>Admin Portal</span></span>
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

    dish_count = health.get("dish_count", 0)
    order_count = health.get("order_count", 0)
    outlet = sync_and_resolve_outlet_location(allow_auto_probe=True)
    location_pin_html = build_hero_location_pin_html(outlet)

    st.markdown(
        f"""
        <div class="menu-hero menu-hero-admin">
            <div class="menu-hero-brand">
                <span class="menu-hero-icon">{svg_logo(28)}</span>
                <div>
                    <span class="role-badge">{svg_shield(13, '#ffedd5')}<span>Admin Portal &bull; {html.escape(admin_username)}</span></span>
                    <h1 class="menu-hero-title">The Culinary Hub</h1>
                    {location_pin_html}
                </div>
            </div>
            <div class="menu-hero-stat">
                {svg_menu_book(16, '#ffedd5')}<span>{dish_count} Dishes &bull; {order_count} Orders</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state["admin_flash"]:
        st.success(st.session_state["admin_flash"], icon=":material/check_circle:")
        st.session_state["admin_flash"] = None

    orders_label = f"Orders ({order_count})" if order_count > 0 else "Orders"

    nav1, nav2, nav3 = st.columns(3, gap="small")
    with nav1:
        if st.button(
            "Menu Card",
            type="primary" if st.session_state["admin_view"] == "browse" else "secondary",
            icon=":material/restaurant_menu:",
            width="stretch",
        ):
            st.session_state["admin_view"] = "browse"
            st.session_state["edit_dish_id"] = None
            st.session_state["confirm_delete_id"] = None
            st.rerun()
    with nav2:
        if st.button(
            "Add Item",
            type="primary" if st.session_state["admin_view"] == "add" else "secondary",
            icon=":material/add_circle:",
            width="stretch",
        ):
            st.session_state["admin_view"] = "add"
            st.session_state["edit_dish_id"] = None
            st.session_state["confirm_delete_id"] = None
            st.rerun()
    with nav3:
        if st.button(
            orders_label,
            type="primary" if st.session_state["admin_view"] == "orders" else "secondary",
            icon=":material/receipt_long:",
            width="stretch",
        ):
            st.session_state["admin_view"] = "orders"
            st.session_state["edit_dish_id"] = None
            st.session_state["confirm_delete_id"] = None
            st.rerun()

    st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)

    view = st.session_state["admin_view"]
    if view == "browse":
        _render_browse_view(options, outlet)
    elif view == "add":
        _render_add_view(options)
    elif view == "orders":
        _render_orders_view()
    else:
        _render_edit_view(options)


def main() -> None:
    st.set_page_config(
        page_title="The Culinary Hub — Admin",
        page_icon=":material/admin_panel_settings:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(RESPONSIVE_CSS, unsafe_allow_html=True)
    backdrop_css = build_food_backdrop_css()
    if backdrop_css:
        st.markdown(backdrop_css, unsafe_allow_html=True)
    render_admin_interface()


if __name__ == "__main__":
    main()
