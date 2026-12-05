"""Shared Menu Card rendering, filtering, and order card helpers for Guest & Admin apps."""

from __future__ import annotations

import html
from typing import Any, Callable, Optional

import streamlit as st

from frontend.api_client import MenuAPIError, fetch_dishes
from frontend.visual_assets import resolve_dish_photo_src
from frontend.icons import (
    svg_category_icon,
    svg_cuisine,
    svg_diet_mark,
    svg_highlight_icon,
    svg_no_photo,
    svg_ornament_divider,
    svg_receipt,
    svg_serving,
    svg_spice,
)

CURRENCY = "₹"
ALLOWED_MIME_PREFIXES = {"image/png", "image/jpeg", "image/webp"}
CATEGORY_ORDER = [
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
SORT_OPTIONS = {
    "Newest Added": "newest",
    "Name (A -> Z)": "name_asc",
    "Name (Z -> A)": "name_desc",
    "Price: Low -> High": "price_asc",
    "Price: High -> Low": "price_desc",
}


def format_price(price: float) -> str:
    if float(price).is_integer():
        return f"{CURRENCY}{int(price):,}"
    return f"{CURRENCY}{price:,.2f}"


def ordered_categories(dishes: list[dict[str, Any]]) -> list[str]:
    """Order categories as 1. Starters, 2. Main Course, 3. Beverages, 4. Salads, then remaining."""
    present_by_lower: dict[str, str] = {}
    for dish in dishes:
        cat = dish["category"]
        key = cat.strip().lower()
        if key not in present_by_lower:
            present_by_lower[key] = cat

    ordered: list[str] = []
    seen: set[str] = set()
    for canonical in CATEGORY_ORDER:
        key = canonical.lower()
        if key in present_by_lower:
            ordered.append(present_by_lower[key])
            seen.add(key)

    extras = [name for key, name in present_by_lower.items() if key not in seen]
    ordered.extend(sorted(extras, key=str.lower))
    return ordered


def ordered_dietary_groups(dishes: list[dict[str, Any]]) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """Group dishes under a category into (letter, label, items): a. Veg, b. Non-Veg, then extras."""
    veg_items: list[dict[str, Any]] = []
    nonveg_items: list[dict[str, Any]] = []
    other_groups: dict[str, list[dict[str, Any]]] = {}

    for dish in dishes:
        diet = dish.get("dietary_type", "Veg").strip()
        lower = diet.lower()
        if lower == "veg":
            veg_items.append(dish)
        elif lower in ("non-veg", "non veg", "nonveg"):
            nonveg_items.append(dish)
        else:
            other_groups.setdefault(diet, []).append(dish)

    groups: list[tuple[str, str, list[dict[str, Any]]]] = []
    if veg_items:
        groups.append(("a", "Veg", veg_items))
    if nonveg_items:
        groups.append(("b", "Non-Veg", nonveg_items))

    extra_ord = ord("c")
    for label in sorted(other_groups.keys(), key=str.lower):
        groups.append((chr(extra_ord), label, other_groups[label]))
        extra_ord += 1

    return groups


def build_thumbnail_html(dish: dict[str, Any], wrapper_cls: str = "mc-thumb-wrap") -> str:
    mime = (dish.get("photo_mime") or "image/jpeg").lower()
    src = resolve_dish_photo_src(dish) if mime in ALLOWED_MIME_PREFIXES else None
    if src:
        alt = html.escape(dish.get("name", "Dish photo"))
        inner = f'<img src="{html.escape(src, quote=True)}" alt="{alt}" loading="lazy" />'
    else:
        inner = (
            f'<div class="mc-thumb-placeholder">'
            f"{svg_no_photo(size=26)}"
            f"<span>No Photo</span>"
            f"</div>"
        )
    return f'<div class="{wrapper_cls}">{inner}</div>'


def build_menu_item_html(dish: dict[str, Any], gray_out_unavailable: bool = True) -> str:
    name_esc = html.escape(dish["name"])
    price_esc = html.escape(format_price(dish["price"]))
    desc_esc = html.escape(dish["description"])
    cuisine_esc = html.escape(dish["cuisine"])
    diet_icon = svg_diet_mark(dish.get("dietary_type", "Veg"), size=16)
    is_available = bool(dish.get("is_available", True))

    unavail_html = (
        '<span class="mc-unavail-badge">Unavailable</span>'
        if not is_available
        else ""
    )

    highlight_badges: list[str] = []
    for hl in dish.get("highlights", []):
        low = hl.strip().lower()
        if "best" in low:
            hl_cls = "mc-hl-badge mc-hl-bestseller"
        elif "must" in low:
            hl_cls = "mc-hl-badge mc-hl-musttry"
        else:
            hl_cls = "mc-hl-badge mc-hl-chefspecial"
        highlight_badges.append(
            f'<span class="{hl_cls}">{svg_highlight_icon(hl, 12)}<span>{html.escape(hl)}</span></span>'
        )
    highlights_html = "".join(highlight_badges)

    tags: list[str] = []
    for ing in dish.get("ingredients", []):
        tags.append(f'<span class="mc-chip">{html.escape(ing)}</span>')

    spice = dish.get("spice_level", "")
    if spice and spice.lower() != "none":
        tags.append(
            f'<span class="mc-chip mc-chip-spice">{svg_spice(12)}{html.escape(spice)}</span>'
        )

    serving = dish.get("serving_info", "")
    if serving:
        tags.append(
            f'<span class="mc-chip mc-chip-serving">{svg_serving(12)}{html.escape(serving)}</span>'
        )

    item_cls = "mc-item mc-item-unavailable" if (not is_available and gray_out_unavailable) else "mc-item"

    return (
        f'<div class="{item_cls}">'
        f"{build_thumbnail_html(dish)}"
        f'<div class="mc-body">'
        f'  <div class="mc-top-row">'
        f'    <div class="mc-title-group">'
        f'      <span class="mc-diet-icon">{diet_icon}</span>'
        f'      <h4 class="mc-dish-name">{name_esc}</h4>'
        f"      {highlights_html}"
        f"      {unavail_html}"
        f"    </div>"
        f'    <div class="mc-right-col">'
        f'      <span class="mc-cuisine-badge">{svg_cuisine(13)}{cuisine_esc}</span>'
        f'      <span class="mc-price">{price_esc}</span>'
        f"    </div>"
        f"  </div>"
        f'  <p class="mc-desc">{desc_esc}</p>'
        f'  <div class="mc-tags">{"".join(tags)}</div>'
        f"</div>"
        f"</div>"
    )


def init_filter_state(prefix: str = "filter") -> None:
    defaults: dict[str, Any] = {
        f"{prefix}_dietary": "All",
        f"{prefix}_highlights": [],
        f"{prefix}_categories": [],
        f"{prefix}_ingredients": [],
        f"{prefix}_cuisines": [],
        f"{prefix}_search": "",
        f"{prefix}_min_price": 0.0,
        f"{prefix}_max_price": 0.0,
        f"{prefix}_available_only": False,
        f"{prefix}_sort_label": "Newest Added",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_filter_state(prefix: str = "filter") -> None:
    st.session_state[f"{prefix}_dietary"] = "All"
    st.session_state[f"{prefix}_highlights"] = []
    st.session_state[f"{prefix}_categories"] = []
    st.session_state[f"{prefix}_ingredients"] = []
    st.session_state[f"{prefix}_cuisines"] = []
    st.session_state[f"{prefix}_search"] = ""
    st.session_state[f"{prefix}_min_price"] = 0.0
    st.session_state[f"{prefix}_max_price"] = 0.0
    st.session_state[f"{prefix}_available_only"] = False
    st.session_state[f"{prefix}_sort_label"] = "Newest Added"


def render_filter_controls(
    options: dict[str, list[str]],
    prefix: str = "filter",
    default_available_only: bool = False,
) -> Optional[dict[str, Any]]:
    """Render Search, Veg/Non-Veg toggle, and Filter/Sort expander, returning query kwargs."""
    init_filter_state(prefix)

    s_col, d_col = st.columns([2.2, 1.3])
    with s_col:
        st.text_input(
            "Search dishes",
            key=f"{prefix}_search",
            placeholder="Search by dish name, ingredient, cuisine, or description...",
            label_visibility="collapsed",
        )
    with d_col:
        diet_choices = ["All"] + options["dietary_types"]
        if st.session_state[f"{prefix}_dietary"] not in diet_choices:
            st.session_state[f"{prefix}_dietary"] = "All"
        st.segmented_control(
            "Dietary",
            options=diet_choices,
            key=f"{prefix}_dietary",
            label_visibility="collapsed",
            selection_mode="single",
            required=True,
            width="stretch",
        )

    highlight_opts = options.get("highlights") or ["Best Seller", "Must Try", "Chef's Special"]
    st.pills(
        "Special Picks",
        options=highlight_opts,
        selection_mode="multi",
        key=f"{prefix}_highlights",
        label_visibility="collapsed",
    )

    active_count = (
        len(st.session_state[f"{prefix}_highlights"])
        + len(st.session_state[f"{prefix}_categories"])
        + len(st.session_state[f"{prefix}_ingredients"])
        + len(st.session_state[f"{prefix}_cuisines"])
        + (1 if st.session_state[f"{prefix}_dietary"] != "All" else 0)
        + (1 if st.session_state[f"{prefix}_search"].strip() else 0)
        + (1 if st.session_state[f"{prefix}_min_price"] > 0 else 0)
        + (1 if st.session_state[f"{prefix}_max_price"] > 0 else 0)
        + (1 if st.session_state[f"{prefix}_available_only"] else 0)
    )
    # Keep expander label constant so selecting a filter never collapses the panel mid-selection
    with st.expander(
        "Filter & Sort Menu (Category, Ingredients, Cuisine, Price)",
        expanded=False,
        icon=":material/tune:",
    ):
        if active_count:
            st.caption(f"{active_count} active {'filter' if active_count == 1 else 'filters'} applied")
        f1, f2, f3 = st.columns(3)
        with f1:
            st.multiselect(
                "Category / Course",
                options=options["categories"],
                key=f"{prefix}_categories",
                placeholder="Starters, Main Course, Beverages, Salads...",
            )
        with f2:
            st.multiselect(
                "Main Ingredients / Type",
                options=options["ingredients"],
                key=f"{prefix}_ingredients",
                placeholder="Egg, Chicken, Mutton, Paneer, Mushroom, Greens...",
            )
        with f3:
            st.multiselect(
                "Cuisine",
                options=options["cuisines"],
                key=f"{prefix}_cuisines",
                placeholder="Indian, Italian, Continental...",
            )

        p1, p2, p3, p4 = st.columns([1, 1, 1.3, 1])
        with p1:
            st.number_input(
                f"Min Price ({CURRENCY})",
                min_value=0.0,
                step=50.0,
                key=f"{prefix}_min_price",
            )
        with p2:
            st.number_input(
                f"Max Price ({CURRENCY}, 0 = any)",
                min_value=0.0,
                step=50.0,
                key=f"{prefix}_max_price",
            )
        with p3:
            st.selectbox(
                "Sort By",
                options=list(SORT_OPTIONS.keys()),
                key=f"{prefix}_sort_label",
            )
        with p4:
            st.markdown("<div style='height: 1.65rem;'></div>", unsafe_allow_html=True)
            st.checkbox("Available only", key=f"{prefix}_available_only")

        if active_count:
            st.button(
                "Clear All Filters",
                key=f"{prefix}_clear_btn",
                icon=":material/restart_alt:",
                on_click=reset_filter_state,
                args=(prefix,),
            )

    dietary_param = (
        [st.session_state[f"{prefix}_dietary"]]
        if st.session_state[f"{prefix}_dietary"] != "All"
        else None
    )
    min_p = st.session_state[f"{prefix}_min_price"] or None
    max_p = st.session_state[f"{prefix}_max_price"] or None
    if min_p is not None and max_p is not None and max_p < min_p:
        st.warning("Max Price is smaller than Min Price. Increase Max Price or set it to 0.")
        return None

    return {
        "dietary_types": dietary_param,
        "categories": st.session_state[f"{prefix}_categories"] or None,
        "ingredients": st.session_state[f"{prefix}_ingredients"] or None,
        "cuisines": st.session_state[f"{prefix}_cuisines"] or None,
        "highlights": st.session_state[f"{prefix}_highlights"] or None,
        "search": st.session_state[f"{prefix}_search"],
        "min_price": min_p,
        "max_price": max_p,
        "available_only": default_available_only or st.session_state[f"{prefix}_available_only"],
        "sort_by": SORT_OPTIONS[st.session_state[f"{prefix}_sort_label"]],
    }


def render_filter_bar_and_fetch(
    options: dict[str, list[str]],
    prefix: str = "filter",
    default_available_only: bool = False,
) -> Optional[list[dict[str, Any]]]:
    """Render Search, Veg/Non-Veg toggle, and Filter/Sort expander, then return matching dishes."""
    query_kwargs = render_filter_controls(
        options,
        prefix=prefix,
        default_available_only=default_available_only,
    )
    if query_kwargs is None:
        return None
    try:
        return fetch_dishes(**query_kwargs, use_photo_cache=True)
    except MenuAPIError as exc:
        st.error(str(exc))
        return None


def render_menu_card(
    dishes: list[dict[str, Any]],
    item_action_renderer: Callable[[dict[str, Any]], None],
    empty_message: str = "No dishes match the selected filters.",
) -> None:
    """Render the ordered Menu Card container (1. Starters -> 2. Main Course -> 3. Beverages -> 4. Salads)."""
    with st.container(border=True, key="menu_card_sheet"):
        dish_word = "dish" if len(dishes) == 1 else "dishes"
        st.markdown(
            f"""
            <div class="menu-card-banner">
                <div class="menu-card-eyebrow">The Culinary Hub</div>
                <h2 class="menu-card-title">MENU CARD</h2>
                <div class="menu-card-ornament">{svg_ornament_divider()}</div>
                <div class="menu-card-count">Showing <strong>{len(dishes)}</strong> {dish_word}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if not dishes:
            st.info(empty_message)
            return

        ordered_cats = ordered_categories(dishes)
        for cat_idx, category_name in enumerate(ordered_cats, start=1):
            cat_dishes = [
                d for d in dishes if d["category"].strip().lower() == category_name.strip().lower()
            ]
            cat_icon = svg_category_icon(category_name, size=20)
            st.markdown(
                f"""
                <div class="mc-category-header">
                    <div class="mc-category-left">
                        <span class="mc-category-num">{cat_idx}.</span>
                        {cat_icon}
                        <h3 class="mc-category-name">{html.escape(category_name)}</h3>
                    </div>
                    <span class="mc-category-right-hint">Cuisine &amp; Price</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            subgroups = ordered_dietary_groups(cat_dishes)
            for letter, diet_label, group_items in subgroups:
                pill_cls = "veg" if diet_label.lower() == "veg" else "nonveg"
                mark_svg = svg_diet_mark(diet_label, size=15)
                count_text = f"{len(group_items)} {'item' if len(group_items) == 1 else 'items'}"
                st.markdown(
                    f"""
                    <div class="mc-subgroup-header">
                        <span class="mc-subgroup-letter">{letter}.</span>
                        <span class="mc-subgroup-pill {pill_cls}">{mark_svg}{html.escape(diet_label)}</span>
                        <span class="mc-subgroup-count">{count_text}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                for dish in group_items:
                    with st.container(border=True, key=f"mc_dish_card_{dish['id']}"):
                        st.markdown(build_menu_item_html(dish), unsafe_allow_html=True)
                        item_action_renderer(dish)


def build_order_header_html(order: dict[str, Any]) -> str:
    """Render the order receipt header (ID, overall status, table, guest, timestamp, notes)."""
    status_val = order.get("status", "Pending")
    status_cls = f"status-{status_val.lower()}"
    order_id_esc = html.escape(order["id"])
    guest_esc = html.escape(order["guest_name"])
    table_esc = html.escape(order.get("table_number") or "Not specified")
    notes_esc = html.escape(order.get("notes") or "")
    created_esc = html.escape(order.get("created_at", "").replace("T", " ").replace("+00:00", " UTC"))

    notes_block = (
        f'<div class="order-meta-line"><strong>Notes:</strong> {notes_esc}</div>'
        if notes_esc
        else ""
    )

    return (
        f'<div class="order-card-header">'
        f'  <span class="order-id-label">{svg_receipt(18, "#9a3412")}{order_id_esc}</span>'
        f'  <span class="order-status-pill {status_cls}">{html.escape(status_val)}</span>'
        f"</div>"
        f'<div class="order-meta-line">'
        f"  <strong>Table No:</strong> {table_esc} &nbsp;|&nbsp; "
        f"  <strong>Booked By:</strong> {guest_esc} &nbsp;|&nbsp; "
        f"  <strong>Placed:</strong> {created_esc}"
        f"</div>"
        f"{notes_block}"
    )


def build_order_item_row_html(item: dict[str, Any]) -> str:
    """Render one individual line item with its own independent status pill."""
    item_status = item.get("status", "Pending")
    status_cls = f"status-{item_status.lower()}"
    row_cls = "order-item-row order-item-cancelled" if item_status == "Cancelled" else "order-item-row"
    diet_svg = svg_diet_mark(item.get("dietary_type", "Veg"), size=14)
    name_esc = html.escape(item["name"])
    cuisine_esc = html.escape(item["cuisine"])
    qty_text = f"{item['quantity']} x {html.escape(format_price(item['unit_price']))}"
    amount_esc = html.escape(format_price(item["line_total"]))

    return (
        f'<div class="{row_cls}">'
        f'  <div class="order-item-left">'
        f'    <div class="order-item-name">{diet_svg}<span>{name_esc}</span></div>'
        f'    <div class="order-item-sub">{cuisine_esc} &bull; {qty_text}</div>'
        f"  </div>"
        f'  <div class="order-item-right">'
        f'    <span class="item-status-pill {status_cls}">{html.escape(item_status)}</span>'
        f'    <span class="cart-line-amount">{amount_esc}</span>'
        f"  </div>"
        f"</div>"
    )


def build_order_total_html(order: dict[str, Any]) -> str:
    """Render the payable total summary bar for an order."""
    item_word = "item" if order["total_items"] == 1 else "items"
    return (
        f'<div class="order-total-row">'
        f'  <span>Total ({order["total_items"]} {item_word})</span>'
        f'  <span style="color:#9a3412;">{html.escape(format_price(order["total_amount"]))}</span>'
        f"</div>"
    )


def build_order_card_html(order: dict[str, Any]) -> str:
    """Render a compact read-only order receipt (used for Cancelled order history)."""
    rows_html: list[str] = []
    for item in order.get("items", []):
        diet_svg = svg_diet_mark(item.get("dietary_type", "Veg"), size=13)
        item_status = item.get("status", "Cancelled")
        status_cls = f"status-{item_status.lower()}"
        rows_html.append(
            f"<tr>"
            f'<td><span style="display:inline-flex;align-items:center;gap:6px;">{diet_svg}'
            f"{html.escape(item['name'])}</span></td>"
            f"<td>{html.escape(item['cuisine'])}</td>"
            f'<td><span class="item-status-pill {status_cls}">{html.escape(item_status)}</span></td>'
            f'<td class="num-col">{item["quantity"]} x {html.escape(format_price(item["unit_price"]))}</td>'
            f'<td class="num-col"><strong>{html.escape(format_price(item["line_total"]))}</strong></td>'
            f"</tr>"
        )

    table_block = (
        f'<table class="order-items-table">'
        f"  <thead><tr><th>Item</th><th>Cuisine</th><th>Status</th><th class='num-col'>Qty</th><th class='num-col'>Amount</th></tr></thead>"
        f'  <tbody>{"".join(rows_html)}</tbody>'
        f"</table>"
        if rows_html
        else '<div class="order-meta-line">All items were removed from this order.</div>'
    )

    return f"{build_order_header_html(order)}{table_block}{build_order_total_html(order)}"
