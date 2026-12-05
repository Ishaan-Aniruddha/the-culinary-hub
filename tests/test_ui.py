"""End-to-end Streamlit UI integration tests for Guest & Admin flows, availability, and Orders."""

from __future__ import annotations

import os
import time
from pathlib import Path

os.environ["MENU_POLL_INTERVAL"] = "off"

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend.main import app as fastapi_app
from backend.store import (
    ADMIN_SESSIONS,
    GUEST_STATE_STORE,
    MENU_STORE,
    ORDER_STORE,
    admin_auth_store,
    guest_state_store,
    menu_store,
    order_store,
    outlet_store,
)
from frontend import api_client

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_PATH = ROOT_DIR / "frontend" / "app.py"

api_test_client = TestClient(fastapi_app)
FORBIDDEN_EMOJIS = ("🍽", "📋", "➕", "✏", "🗑", "🎛", "🔄", "💾", "🌶")


@pytest.fixture(autouse=True)
def wire_frontend_to_testclient(monkeypatch: pytest.MonkeyPatch):
    """Route frontend HTTP calls directly to FastAPI TestClient for isolated E2E UI tests."""
    # Inject synthetic credentials so UI tests hold zero real secrets & run cleanly in CI without .env
    monkeypatch.setenv("ADMIN_USERS", "TestAdmin:TestSecret!99")
    orig_menu_persist = menu_store.persist
    orig_order_persist = order_store.persist
    orig_guest_persist = guest_state_store.persist
    orig_outlet_persist = outlet_store.persist
    menu_store.persist = False
    order_store.persist = False
    guest_state_store.persist = False
    outlet_store.persist = False
    menu_store.reset(seed=True)
    order_store.reset()
    guest_state_store.reset()
    outlet_store.reset()
    admin_auth_store.reset()
    api_client.clear_photo_cache()

    def _mock_request(method: str, path: str, **kwargs):
        kwargs.pop("timeout", None)
        response = api_test_client.request(method, path, **kwargs)
        if response.is_success:
            return response.json()
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise api_client.MenuAPIError(str(detail))

    monkeypatch.setattr(api_client, "_request", _mock_request)
    yield
    api_client.clear_photo_cache()
    menu_store.reset(seed=True)
    order_store.reset()
    guest_state_store.reset()
    outlet_store.reset()
    admin_auth_store.reset()
    menu_store.persist = orig_menu_persist
    order_store.persist = orig_order_persist
    guest_state_store.persist = orig_guest_persist
    outlet_store.persist = orig_outlet_persist


def _all_markdown_text(at: AppTest) -> str:
    return "\n".join(md.value for md in at.markdown)


def _find_button(at: AppTest, label_substring: str):
    for btn in at.button:
        if label_substring in btn.label:
            return btn
    raise AssertionError(
        f"Button containing {label_substring!r} not found. Available: {[b.label for b in at.button]}"
    )


def _find_button_by_key(at: AppTest, key: str):
    for btn in at.button:
        if btn.key == key:
            return btn
    raise AssertionError(f"Button with key {key!r} not found.")


def _has_button_key(at: AppTest, key: str) -> bool:
    return any(btn.key == key for btn in at.button)


def test_guest_default_view_menu_card_and_top_right_admin_button():
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    md = _all_markdown_text(at)
    assert "The Culinary Hub" in md
    assert "MENU CARD" in md
    assert "114 Dishes Available" in md
    assert "<svg " in md
    assert "data:image/jpeg;base64," in md
    assert "Interactive Menu Card for Desktop, Laptop" not in md

    # Landing page loading overlay: 12-photo multi-food collage with "The Culinary Hub"
    assert 'class="tch-splash-overlay"' in md
    assert md.count('class="tch-splash-tile"') == 12
    assert '<h1 class="tch-splash-title">The Culinary Hub</h1>' in md

    # 50% transparency food photo backdrop behind item cards (clean native .stApp background, zero z-index hacks)
    assert "rgba(246, 241, 234, 0.50)" in md
    assert ".stApp::before" not in md

    # Subsequent interaction does NOT replay the landing splash, while keeping 50% food backdrop
    _find_button_by_key(at, "guest_nav_orders").click().run()
    assert not at.exception
    md_after = _all_markdown_text(at)
    assert 'class="tch-splash-overlay"' not in md_after
    assert "rgba(246, 241, 234, 0.50)" in md_after
    _find_button_by_key(at, "guest_nav_menu").click().run()
    assert not at.exception

    # Outlet Location Pin directly below "The Culinary Hub" with pinpoint Google Maps link
    assert 'class="hero-location-pin"' in md
    assert "https://www.google.com/maps" in md
    assert _find_button_by_key(at, "top_right_pinpoint_btn").label == "Pinpoint"

    # Guest interface shows top-right Admin button, Menu Card & Orders, and NO Admin CRUD buttons
    all_labels = [b.label for b in at.button]
    assert _find_button_by_key(at, "top_right_admin_btn").label == "Admin"
    assert _find_button_by_key(at, "guest_nav_menu").label == "Menu Card"
    assert _find_button_by_key(at, "guest_nav_orders").label.startswith("Orders")
    assert "Add Item" not in all_labels
    assert "Edit" not in all_labels
    assert "Delete" not in all_labels

    # Zero emojis anywhere in markdown or buttons
    labels_joined = " ".join(all_labels)
    for emoji in FORBIDDEN_EMOJIS:
        assert emoji not in md
        assert emoji not in labels_joined

    # Ordered Menu Card sections: 1. Starters -> 2. Main Course -> 3. Breads -> 4. Rices -> ... -> 10. Liquors
    positions = [md.index(f'<span class="mc-category-num">{idx}.</span>') for idx in range(1, 11)]
    assert positions == sorted(positions)
    pos_starters, pos_main = positions[0], positions[1]
    assert ">Breads</h3>" in md
    assert ">Rices</h3>" in md
    assert ">Appetisers</h3>" in md

    for cuisine_name in ("Indo-Chinese", "Thai", "Chinese", "Japanese", "Italian", "Bengali", "Bihari", "Mexican"):
        assert f"{cuisine_name}</span>" in md

    starters_block = md[pos_starters:pos_main]
    assert '<span class="mc-subgroup-letter">a.</span>' in starters_block
    assert '<span class="mc-subgroup-letter">b.</span>' in starters_block
    assert starters_block.index("Smoky Paneer Tikka") < starters_block.index("Tandoori Chicken Wings")

    # Right-aligned cuisine badge & special highlight badges (Best Seller / Must Try / Chef's Special)
    assert 'class="mc-right-col"' in md
    assert 'class="mc-cuisine-badge"' in md
    assert 'class="mc-hl-badge mc-hl-bestseller"' in md
    assert 'class="mc-hl-badge mc-hl-musttry"' in md
    assert 'class="mc-hl-badge mc-hl-chefspecial"' in md

    # Filter directly by Best Seller, then Best Seller + Chef's Special via quick pills
    at.pills[0].select("Best Seller").run()
    assert not at.exception
    md_bs = _all_markdown_text(at)
    assert "Showing <strong>10</strong> dishes" in md_bs
    assert "Wood-Fired Margherita Pizza" in md_bs
    assert "Chole Bhature" in md_bs

    at.pills[0].select("Chef's Special").run()
    assert not at.exception
    assert "Showing <strong>20</strong> dishes" in _all_markdown_text(at)

    _find_button_by_key(at, "guest_filter_clear_btn").click().run()
    assert not at.exception
    assert "Showing <strong>114</strong> dishes" in _all_markdown_text(at)


def test_guest_orders_divided_cart_ordered_and_cancelled():
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    # Apply multi-criteria filter
    at.multiselect[0].select("Starters")
    at.multiselect[1].select("Paneer")
    at.multiselect[2].select("Indian")
    at.run()
    assert not at.exception
    assert "Showing <strong>1</strong> dish" in _all_markdown_text(at)

    # Add Smoky Paneer Tikka to cart and increment qty to 2
    paneer_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Smoky Paneer Tikka")
    cooler_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Mint Cucumber Cooler")
    _find_button_by_key(at, f"guest_add_{paneer_id}").click().run()
    assert not at.exception
    _find_button_by_key(at, f"guest_inc_{paneer_id}").click().run()
    assert not at.exception
    assert "2 items in your cart" in _all_markdown_text(at)

    # Clear filters, add Mint Cucumber Cooler too, and verify cart persists
    _find_button_by_key(at, "guest_filter_clear_btn").click().run()
    assert not at.exception
    assert "Showing <strong>114</strong> dishes" in _all_markdown_text(at)
    _find_button_by_key(at, f"guest_add_{cooler_id}").click().run()
    assert not at.exception

    # Open Orders -> Cart tab (and verify Cart items render their fetched dish photo!)
    _find_button_by_key(at, "quick_checkout_btn").click().run()
    assert not at.exception
    assert _has_button_key(at, "guest_tab_cart")
    assert _has_button_key(at, "guest_tab_ordered")
    assert _has_button_key(at, "guest_tab_cancelled")
    cart_md = _all_markdown_text(at)
    assert 'class="cart-thumb-wrap"' in cart_md
    assert "data:image/jpeg;base64," in cart_md

    # Attempt placing order without Table No -> blocked with error
    at.text_input[1].set_value("Ananya Rao")
    _find_button_by_key(at, "place_order_submit").click().run()
    assert not at.exception
    assert len(ORDER_STORE) == 0
    assert any("Table No is required" in err.value for err in at.error)

    # Book Table 3 & place order -> moves straight to Ordered tab
    at.text_input[0].set_value("Table 3")
    at.text_input[1].set_value("Ananya Rao")
    at.text_area[0].set_value("Extra mint chutney please")
    _find_button_by_key(at, "place_order_submit").click().run()
    assert not at.exception

    assert len(ORDER_STORE) == 1
    order_id = next(iter(ORDER_STORE.keys()))
    order_items = ORDER_STORE[order_id]["items"]
    paneer_iid = next(it["item_id"] for it in order_items if it["dish_id"] == paneer_id)
    cooler_iid = next(it["item_id"] for it in order_items if it["dish_id"] == cooler_id)

    md_ordered = _all_markdown_text(at)
    assert order_id in md_ordered
    assert "Table 3" in md_ordered
    assert "Ananya Rao" in md_ordered
    # Both Pending items have their own separate Delete button
    assert _has_button_key(at, f"guest_del_item_{order_id}_{paneer_iid}")
    assert _has_button_key(at, f"guest_del_item_{order_id}_{cooler_iid}")

    # Admin moves Paneer Tikka to Preparing -> its Delete button disappears, Cooler stays deletable
    assert (
        api_test_client.patch(
            f"/orders/{order_id}/items/{paneer_iid}/status",
            json={"status": "Preparing"},
        ).status_code
        == 200
    )
    at.run()
    assert not at.exception
    assert not _has_button_key(at, f"guest_del_item_{order_id}_{paneer_iid}")
    assert _has_button_key(at, f"guest_del_item_{order_id}_{cooler_iid}")

    # Guest deletes ONLY Mint Cucumber Cooler (not the whole order!)
    _find_button_by_key(at, f"guest_del_item_{order_id}_{cooler_iid}").click().run()
    assert not at.exception
    assert len(ORDER_STORE[order_id]["items"]) == 1
    assert ORDER_STORE[order_id]["items"][0]["item_id"] == paneer_iid

    # Admin marks Paneer Tikka as Served -> Guest can STILL add MORE items inline while dining!
    assert (
        api_test_client.patch(
            f"/orders/{order_id}/items/{paneer_iid}/status",
            json={"status": "Served"},
        ).status_code
        == 200
    )
    at.run()
    assert not at.exception
    _find_button_by_key(at, f"guest_quick_add_submit_{order_id}").click().run()
    assert not at.exception
    assert len(ORDER_STORE[order_id]["items"]) == 2
    assert ORDER_STORE[order_id]["items"][0]["status"] == "Served"
    assert ORDER_STORE[order_id]["items"][1]["status"] == "Pending"

    # Guest can also browse Menu Card to append another item while order is still active
    _find_button_by_key(at, f"guest_browse_append_{order_id}").click().run()
    assert not at.exception
    assert f"Adding more items to existing Order <strong>{order_id}</strong>" in _all_markdown_text(at)
    _find_button_by_key(at, f"guest_add_{cooler_id}").click().run()
    _find_button_by_key(at, "quick_checkout_btn").click().run()
    _find_button_by_key(at, "append_order_submit").click().run()
    assert not at.exception
    assert len(ORDER_STORE[order_id]["items"]) == 3

    # Once Admin marks the order Completed (guests left) -> Add More buttons disappear & table is freed
    assert api_test_client.patch(f"/orders/{order_id}/status", json={"status": "Completed"}).status_code == 200
    at.run()
    assert not at.exception
    assert not _has_button_key(at, f"guest_quick_add_submit_{order_id}")
    assert not _has_button_key(at, f"guest_browse_append_{order_id}")
    assert "Order Completed" in _all_markdown_text(at)


def test_admin_availability_toggle_makes_guest_item_gray_and_unclickable():
    paneer_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Smoky Paneer Tikka")

    # 1. Guest initially sees Add to Order button on Smoky Paneer Tikka
    guest_at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    guest_at.run()
    assert not guest_at.exception
    assert _has_button_key(guest_at, f"guest_add_{paneer_id}")
    assert 'class="mc-item mc-item-unavailable"' not in _all_markdown_text(guest_at)

    # Guest adds it to cart before Admin marks it unavailable
    _find_button_by_key(guest_at, f"guest_add_{paneer_id}").click().run()
    assert not guest_at.exception
    assert paneer_id in guest_at.session_state["guest_cart"]

    # 2. Admin logs in and clicks 1-click "Mark Unavailable" on Smoky Paneer Tikka
    admin_at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    admin_at.run()
    _find_button_by_key(admin_at, "top_right_admin_btn").click().run()
    admin_at.text_input[0].set_value("TestAdmin")
    admin_at.text_input[1].set_value("TestSecret!99")
    _find_button(admin_at, "Verify & Enter Admin Panel").click().run()
    assert not admin_at.exception

    _find_button_by_key(admin_at, f"avail_toggle_{paneer_id}").click().run()
    assert not admin_at.exception
    assert MENU_STORE[paneer_id]["is_available"] is False
    assert _find_button_by_key(admin_at, f"avail_toggle_{paneer_id}").label == "Mark Available"

    # 3. Guest window refreshes (as happens every 2s via @st.fragment) -> item turns gray & unclickable
    guest_at.run()
    assert not guest_at.exception
    guest_md = _all_markdown_text(guest_at)
    assert 'class="mc-item mc-item-unavailable"' in guest_md
    assert "Currently Unavailable" in guest_md
    assert not _has_button_key(guest_at, f"guest_add_{paneer_id}")
    assert not _has_button_key(guest_at, f"guest_inc_{paneer_id}")
    assert paneer_id not in guest_at.session_state["guest_cart"]

    # 4. Admin marks it Available again -> Guest can immediately order it again
    _find_button_by_key(admin_at, f"avail_toggle_{paneer_id}").click().run()
    assert not admin_at.exception
    assert MENU_STORE[paneer_id]["is_available"] is True

    guest_at.run()
    assert not guest_at.exception
    assert 'class="mc-item mc-item-unavailable"' not in _all_markdown_text(guest_at)
    assert _has_button_key(guest_at, f"guest_add_{paneer_id}")


def test_top_right_admin_login_crud_orders_ordered_cancelled_and_logout():
    paneer_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Smoky Paneer Tikka")
    order_res = api_test_client.post(
        "/orders",
        json={
            "guest_name": "Karan Mehta",
            "table_number": "Table 9",
            "items": [{"dish_id": paneer_id, "quantity": 2}],
        },
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    # Click top-right Admin button -> Admin Login view
    _find_button_by_key(at, "top_right_admin_btn").click().run()
    assert not at.exception
    assert "Admin Login" in _all_markdown_text(at)

    # Wrong password rejected
    at.text_input[0].set_value("TestAdmin")
    at.text_input[1].set_value("wrong")
    _find_button(at, "Verify & Enter Admin Panel").click().run()
    assert not at.exception
    assert any("Invalid Admin ID or Password" in err.value for err in at.error)
    assert len(ADMIN_SESSIONS) == 0

    # Valid .env credentials verified via FastAPI /admin/login
    at.text_input[0].set_value("TestAdmin")
    at.text_input[1].set_value("TestSecret!99")
    _find_button(at, "Verify & Enter Admin Panel").click().run()
    assert not at.exception
    assert len(ADMIN_SESSIONS) == 1
    admin_md = _all_markdown_text(at)
    assert "The Culinary Hub" in admin_md
    assert "Admin Portal" in admin_md

    # 1. Add a new dish
    _find_button(at, "Add Item").click().run()
    assert not at.exception
    at.text_input[0].set_value("Margherita Classic")
    at.number_input[0].set_value(350.0)
    at.selectbox[0].select("Veg")
    at.selectbox[1].select("Main Course")
    at.selectbox[2].select("Italian")
    at.multiselect[0].select("Cheese")
    at.text_input[1].set_value("Basil")
    at.text_area[0].set_value("Classic wood-fired pizza with fresh basil and mozzarella.")
    _find_button(at, "Save Dish to Menu").click().run()
    assert not at.exception

    created_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Margherita Classic")

    # 2. Edit directly from item card
    _find_button_by_key(at, f"edit_btn_{created_id}").click().run()
    assert not at.exception
    at.text_input[0].set_value("Margherita Grande")
    at.number_input[0].set_value(399.0)
    _find_button(at, "Save Changes").click().run()
    assert not at.exception
    assert "Margherita Grande" in _all_markdown_text(at)

    # 3. Delete via 2-step confirmation
    _find_button_by_key(at, f"del_btn_{created_id}").click().run()
    assert not at.exception
    _find_button_by_key(at, f"confirm_del_{created_id}").click().run()
    assert not at.exception
    assert created_id not in MENU_STORE

    # 4. Open Orders -> Ordered tab -> update individual item status to Preparing -> then Cancel -> verify in Cancelled tab
    _find_button(at, "Orders").click().run()
    assert not at.exception
    assert _has_button_key(at, "admin_tab_ordered")
    assert _has_button_key(at, "admin_tab_cancelled")
    assert order_id in _all_markdown_text(at)

    first_item_id = ORDER_STORE[order_id]["items"][0]["item_id"]
    at.selectbox[0].select("Served")
    _find_button_by_key(at, f"admin_item_save_{order_id}_{first_item_id}").click().run()
    assert not at.exception
    assert ORDER_STORE[order_id]["items"][0]["status"] == "Served"
    assert ORDER_STORE[order_id]["status"] == "Served"

    _find_button_by_key(at, f"admin_ord_cancel_{order_id}").click().run()
    assert not at.exception
    assert ORDER_STORE[order_id]["status"] == "Cancelled"

    _find_button_by_key(at, "admin_tab_cancelled").click().run()
    assert not at.exception
    assert order_id in _all_markdown_text(at)

    # 4b. Place a second order -> Admin marks it Completed -> Cancel button disappears & ONLY Delete stays
    order2_res = api_test_client.post(
        "/orders",
        json={
            "guest_name": "Priya Sen",
            "table_number": "Table 9",
            "items": [{"dish_id": paneer_id, "quantity": 1}],
        },
    )
    assert order2_res.status_code == 201
    order2_id = order2_res.json()["id"]

    _find_button_by_key(at, "admin_tab_ordered").click().run()
    assert not at.exception
    _find_button_by_key(at, f"admin_ord_complete_{order2_id}").click().run()
    assert not at.exception
    assert ORDER_STORE[order2_id]["status"] == "Completed"
    assert not _has_button_key(at, f"admin_ord_cancel_{order2_id}")
    assert not _has_button_key(at, f"admin_ord_complete_{order2_id}")
    assert _has_button_key(at, f"admin_ord_del_{order2_id}")
    assert "only Delete is available" in _all_markdown_text(at)

    _find_button_by_key(at, f"admin_ord_del_{order2_id}").click().run()
    assert not at.exception
    assert order2_id not in ORDER_STORE

    # 5. Logout returns to Guest view and revokes session
    _find_button_by_key(at, "top_right_logout_btn").click().run()
    assert not at.exception
    assert len(ADMIN_SESSIONS) == 0
    assert _find_button_by_key(at, "top_right_admin_btn").label == "Admin"


def test_guest_cart_persists_across_reopened_browser_window():
    paneer_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Smoky Paneer Tikka")
    cooler_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Mint Cucumber Cooler")

    # Browser Window 1: Guest adds 2 dishes (qty 2 + qty 1)
    win1 = AppTest.from_file(str(APP_PATH), default_timeout=30)
    win1.run()
    assert not win1.exception
    _find_button_by_key(win1, f"guest_add_{paneer_id}").click().run()
    _find_button_by_key(win1, f"guest_inc_{paneer_id}").click().run()
    _find_button_by_key(win1, f"guest_add_{cooler_id}").click().run()
    assert not win1.exception
    assert GUEST_STATE_STORE["default"]["cart"] == {paneer_id: 2, cooler_id: 1}

    # Browser Window 2 (brand-new session + empty photo cache): Cart AND dish photos restore automatically!
    api_client.clear_photo_cache()
    win2 = AppTest.from_file(str(APP_PATH), default_timeout=30)
    win2.run()
    assert not win2.exception
    assert win2.session_state["guest_cart"] == {paneer_id: 2, cooler_id: 1}
    assert "3 items in your cart" in _all_markdown_text(win2)
    _find_button_by_key(win2, "quick_checkout_btn").click().run()
    assert not win2.exception
    win2_cart_md = _all_markdown_text(win2)
    assert 'class="cart-thumb-wrap"' in win2_cart_md
    assert "data:image/jpeg;base64," in win2_cart_md


def test_guest_generate_bill_qr_payment_and_paid_receipt_ui():
    paneer_id = next(did for did, d in MENU_STORE.items() if d["name"] == "Smoky Paneer Tikka")

    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception

    # Guest adds dish, goes to Cart, books Table 11, and places order
    _find_button_by_key(at, f"guest_add_{paneer_id}").click().run()
    _find_button_by_key(at, "quick_checkout_btn").click().run()
    at.text_input[0].set_value("Table 11")
    at.text_input[1].set_value("Ritika Bose")
    _find_button_by_key(at, "place_order_submit").click().run()
    assert not at.exception

    oid = next(iter(ORDER_STORE.keys()))
    assert ORDER_STORE[oid]["status"] == "Pending"

    # 1. Guest clicks Generate Bill -> marks order Completed automatically & shows GST-only Tax Bill
    _find_button_by_key(at, f"guest_gen_bill_{oid}").click().run()
    assert not at.exception
    assert ORDER_STORE[oid]["status"] == "Completed"
    assert ORDER_STORE[oid]["bill_generated"] is True
    md_bill = _all_markdown_text(at)
    assert "The Culinary Hub &mdash; Tax Bill" in md_bill
    assert "GST (5%" in md_bill
    assert "Grand Total Payable" in md_bill
    assert not _has_button_key(at, f"guest_quick_add_submit_{oid}")
    assert _has_button_key(at, f"guest_pay_qr_{oid}")

    # 2. Guest clicks Pay -> renders scannable QR code & 30s countdown state
    _find_button_by_key(at, f"guest_pay_qr_{oid}").click().run()
    assert not at.exception
    assert ORDER_STORE[oid]["payment_status"] == "Pending QR"
    md_qr = _all_markdown_text(at)
    assert "Scan QR Code to Pay" in md_qr
    assert "data:image/png;base64," in md_qr
    assert "Awaiting QR Payment" in md_qr

    # 3. Simulate 30 seconds elapsed -> current tab shows "Thanks for coming! Please print your receipt." + PAID receipt,
    #    AND immediately clears persisted guest orders so any new window starts fresh for the next guest!
    ORDER_STORE[oid]["payment_confirm_at"] = time.time() - 1.0
    at.run()
    assert not at.exception
    assert ORDER_STORE[oid]["payment_status"] == "Paid"
    md_paid = _all_markdown_text(at)
    assert "Thanks for coming! Please print your receipt." in md_paid
    assert "The Culinary Hub &mdash; Official Receipt" in md_paid
    assert '<span class="paid-stamp">PAID</span>' in md_paid
    assert "TCH-RCPT-" in md_paid
    assert any(btn.key == f"guest_dl_receipt_{oid}" for btn in at.get("download_button"))
    assert GUEST_STATE_STORE["default"]["order_ids"] == []
    assert GUEST_STATE_STORE["default"]["guest_name"] == ""
    assert GUEST_STATE_STORE["default"]["table_number"] == ""

    # 4. Clicking Done vanishes the receipt from the current Guest tab cleanly
    _find_button_by_key(at, f"guest_done_receipt_{oid}").click().run()
    assert not at.exception
    assert "TCH-RCPT-" not in _all_markdown_text(at)

    # 5. Opening a NEW browser window (new walk-in guest) sees ZERO previous guest orders,
    #    while Admin's ORDER_STORE retains the permanent PAID record!
    new_guest_win = AppTest.from_file(str(APP_PATH), default_timeout=30)
    new_guest_win.run()
    assert not new_guest_win.exception
    assert new_guest_win.session_state["guest_order_ids"] == []
    _find_button_by_key(new_guest_win, "guest_nav_orders").click().run()
    _find_button_by_key(new_guest_win, "guest_tab_ordered").click().run()
    assert not new_guest_win.exception
    assert oid not in _all_markdown_text(new_guest_win)
    assert "No active orders yet" in "\n".join(i.value for i in new_guest_win.info)
    # Permanent record remains safely stored for Admin
    assert oid in ORDER_STORE
    assert ORDER_STORE[oid]["payment_status"] == "Paid"
