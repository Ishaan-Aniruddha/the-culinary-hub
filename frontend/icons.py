"""Clean inline SVG icons used throughout the Restaurant Menu UI (no emojis)."""

from __future__ import annotations


def svg_logo(size: int = 34, color: str = "#ffedd5") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M3 17h18"/>'
        '<path d="M5 17a7 7 0 0 1 14 0"/>'
        '<path d="M12 10V7"/>'
        '<circle cx="12" cy="6" r="1.2" fill="currentColor" stroke="none"/>'
        '<path d="M2 20h20"/>'
        "</svg>"
    )


def svg_menu_book(size: int = 18, color: str = "currentColor") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>'
        '<path d="M8 7h8"/>'
        '<path d="M8 11h6"/>'
        "</svg>"
    )


def svg_veg_mark(size: int = 16) -> str:
    """Standard Indian green square with circle Veg dietary mark."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 20 20" fill="none" '
        f'aria-label="Veg" role="img">'
        '<rect x="1.5" y="1.5" width="17" height="17" rx="3" fill="#ffffff" stroke="#15803d" stroke-width="2"/>'
        '<circle cx="10" cy="10" r="4.5" fill="#15803d"/>'
        "</svg>"
    )


def svg_nonveg_mark(size: int = 16) -> str:
    """Standard Indian crimson square with triangle Non-Veg dietary mark."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 20 20" fill="none" '
        f'aria-label="Non-Veg" role="img">'
        '<rect x="1.5" y="1.5" width="17" height="17" rx="3" fill="#ffffff" stroke="#dc2626" stroke-width="2"/>'
        '<polygon points="10,4.8 15.2,14.5 4.8,14.5" fill="#dc2626"/>'
        "</svg>"
    )


def svg_diet_mark(dietary_type: str, size: int = 16) -> str:
    if dietary_type.strip().lower() == "veg":
        return svg_veg_mark(size=size)
    return svg_nonveg_mark(size=size)


def svg_cuisine(size: int = 14, color: str = "currentColor") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M3.6 9h16.8"/>'
        '<path d="M3.6 15h16.8"/>'
        '<path d="M12 3a13.5 13.5 0 0 0 0 18"/>'
        '<path d="M12 3a13.5 13.5 0 0 1 0 18"/>'
        "</svg>"
    )


def svg_spice(size: int = 13, color: str = "#b91c1c") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M12 2c.5 3.5-2 5.5-2 8.5a4 4 0 0 0 8 0c0-3-2.5-5.5-6-8.5z"/>'
        '<path d="M8.5 11.5C6.5 13 6 15.2 6 16.5a6 6 0 0 0 12 0"/>'
        "</svg>"
    )


def svg_serving(size: int = 13, color: str = "#6b7280") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="8"/>'
        '<circle cx="12" cy="12" r="4"/>'
        "</svg>"
    )


def svg_no_photo(size: int = 28, color: str = "#a8a29e") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<rect x="3" y="5" width="18" height="14" rx="2"/>'
        '<circle cx="8.5" cy="10" r="1.5"/>'
        '<path d="M21 15l-5-5L5 19"/>'
        "</svg>"
    )


def svg_plus_circle(size: int = 20, color: str = "#c2410c") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 8v8"/>'
        '<path d="M8 12h8"/>'
        "</svg>"
    )


def svg_edit_pen(size: int = 20, color: str = "#c2410c") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M12 20h9"/>'
        '<path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>'
        "</svg>"
    )


def svg_category_icon(category: str, size: int = 20, color: str = "#9a3412") -> str:
    key = category.strip().lower()
    if key == "starters":
        body = (
            '<path d="M12 3l1.9 4.6L19 9.5l-5.1 1.9L12 16l-1.9-4.6L5 9.5l5.1-1.9z"/>'
            '<path d="M5 19h14"/>'
        )
    elif key == "main course":
        body = (
            '<path d="M3 16h18"/>'
            '<path d="M5 16a7 7 0 0 1 14 0"/>'
            '<path d="M12 9V6"/>'
            '<path d="M2 19h20"/>'
        )
    elif key == "breads":
        body = (
            '<path d="M4 15c0-4.2 3.6-7.5 8-7.5s8 3.3 8 7.5a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3Z"/>'
            '<path d="M9 11l1.5 2.5"/>'
            '<path d="M13.5 10.5L15 13"/>'
        )
    elif key == "rices":
        body = (
            '<path d="M4 13h16a8 8 0 0 1-16 0Z"/>'
            '<path d="M6.5 13a5.5 5.5 0 0 1 11 0"/>'
            '<path d="M9 5c0 1.2 1 1.8 1 3"/>'
            '<path d="M14 5c0 1.2 1 1.8 1 3"/>'
        )
    elif key == "beverages":
        body = (
            '<path d="M6 7h12l-1.5 13h-9L6 7z"/>'
            '<path d="M14 7l2-4h3"/>'
            '<path d="M7.5 12h9"/>'
        )
    elif key == "salads":
        body = (
            '<path d="M4 13a8 8 0 0 0 16 0H4z"/>'
            '<path d="M12 13c0-4 2.5-7 6-7 0 3.5-2.5 7-6 7z"/>'
            '<path d="M12 13c0-3.5-2-6-5-6 0 3 2 6 5 6z"/>'
        )
    elif key in ("appetisers", "appetizers", "apetisers"):
        body = (
            '<path d="M4 17h16"/>'
            '<circle cx="8" cy="12" r="2.2"/>'
            '<circle cx="16" cy="12" r="2.2"/>'
            '<circle cx="12" cy="8.5" r="2.2"/>'
            '<path d="M6 20h12"/>'
        )
    elif key == "desserts":
        body = (
            '<path d="M5 13h14v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-6z"/>'
            '<path d="M5 13a7 7 0 0 1 14 0"/>'
            '<circle cx="12" cy="5" r="1.5"/>'
        )
    elif key == "liquors":
        body = (
            '<path d="M8 22h8"/>'
            '<path d="M12 15v7"/>'
            '<path d="M6 3h12l-1 6a5 5 0 0 1-10 0L6 3z"/>'
        )
    elif key == "combos":
        body = (
            '<rect x="3" y="4" width="8" height="7" rx="1.5"/>'
            '<rect x="13" y="4" width="8" height="7" rx="1.5"/>'
            '<rect x="3" y="13" width="18" height="7" rx="1.5"/>'
        )
    else:
        body = (
            '<path d="M4 6h16"/>'
            '<path d="M4 12h16"/>'
            '<path d="M4 18h10"/>'
        )
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{body}</svg>'
    )


def svg_ornament_divider() -> str:
    return (
        '<svg width="160" height="14" viewBox="0 0 160 14" fill="none" aria-hidden="true">'
        '<line x1="0" y1="7" x2="62" y2="7" stroke="#d6bfa7" stroke-width="1.2"/>'
        '<polygon points="80,2 85,7 80,12 75,7" fill="#c2410c"/>'
        '<circle cx="68" cy="7" r="2" fill="#d6bfa7"/>'
        '<circle cx="92" cy="7" r="2" fill="#d6bfa7"/>'
        '<line x1="98" y1="7" x2="160" y2="7" stroke="#d6bfa7" stroke-width="1.2"/>'
        "</svg>"
    )


def svg_cart(size: int = 18, color: str = "currentColor") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="9" cy="20" r="1.5"/>'
        '<circle cx="18" cy="20" r="1.5"/>'
        '<path d="M2 3h3l2.4 11.2a2 2 0 0 0 2 1.6h8.9a2 2 0 0 0 1.9-1.5L22 7H6"/>'
        "</svg>"
    )


def svg_receipt(size: int = 18, color: str = "currentColor") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M4 3v18l3-2 2.5 2 2.5-2 2.5 2 2.5-2 3 2V3l-3 2-2.5-2-2.5 2-2.5-2-2.5 2Z"/>'
        '<path d="M8 9h8"/>'
        '<path d="M8 13h8"/>'
        '<path d="M8 17h5"/>'
        "</svg>"
    )


def svg_shield(size: int = 18, color: str = "currentColor") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
        '<path d="M9 12l2 2 4-4"/>'
        "</svg>"
    )


def svg_check_circle(size: int = 18, color: str = "#15803d") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M9 12l2 2 4-4"/>'
        "</svg>"
    )


def svg_ban(size: int = 16, color: str = "#6b7280") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M5.6 5.6l12.8 12.8"/>'
        "</svg>"
    )


def svg_cancel_circle(size: int = 20, color: str = "#b91c1c") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M15 9l-6 6"/>'
        '<path d="M9 9l6 6"/>'
        "</svg>"
    )


def svg_highlight_icon(label: str, size: int = 12) -> str:
    """Return a crisp pure-SVG icon for Best Seller, Must Try, or Chef's Special badges."""
    low = label.strip().lower()
    if "best" in low:
        # Star award SVG
        return (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="#d97706" '
            f'stroke="#92400e" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">'
            '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 '
            '5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>'
            "</svg>"
        )
    if "must" in low:
        # Sparkle / flame SVG
        return (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="#e11d48" '
            f'stroke="#9f1239" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">'
            '<path d="M12 2l2.6 6.4L21 11l-6.4 2.6L12 20l-2.6-6.4L3 11l6.4-2.6L12 2z"/>'
            "</svg>"
        )
    # Chef's Special — chef toque / crown SVG
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="#7e22ce" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M6 14h12v5a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1v-5z"/>'
        '<path d="M6 14a4 4 0 0 1-.8-7.9A4.5 4.5 0 0 1 12 4a4.5 4.5 0 0 1 6.8 2.1A4 4 0 0 1 18 14"/>'
        "</svg>"
    )


def svg_location_pin(size: int = 15, color: str = "#fde68a") -> str:
    """Crisp pinpoint map marker SVG for the outlet location badge."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/>'
        '<circle cx="12" cy="10" r="2.8" fill="currentColor" stroke="none"/>'
        "</svg>"
    )


def svg_external_link(size: int = 12, color: str = "#fde68a") -> str:
    """Subtle external map-link arrow SVG."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">'
        '<path d="M15 3h6v6"/>'
        '<path d="M10 14 21 3"/>'
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
        "</svg>"
    )


