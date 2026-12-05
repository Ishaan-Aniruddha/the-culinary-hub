"""Automated API tests for the Restaurant Menu FastAPI backend."""

from __future__ import annotations

import base64
import json
import time
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.main import app
from backend.models import (
    DishCreate,
    DishUpdate,
    GuestStatePayload,
    OrderAddItemsRequest,
    OrderCreate,
    OrderItemCreate,
    OrderStatusUpdate,
    OutletLocationUpdate,
)
from backend.store import (
    ADMIN_SESSIONS,
    GUEST_STATE_STORE,
    MENU_STORE,
    ORDER_STORE,
    OUTLET_STORE,
    PHOTOS_DIR,
    SEED_PHOTO_NAMES,
    AdminAuthStore,
    GuestStateDictionaryStore,
    MenuDictionaryStore,
    OrderDictionaryStore,
    OutletLocationStore,
    admin_auth_store,
    guest_state_store,
    menu_store,
    order_store,
    outlet_store,
)

client = TestClient(app)


def _make_png_b64(color: tuple[int, int, int] = (220, 90, 40), size: tuple[int, int] = (160, 100)) -> str:
    img = Image.new("RGB", size, color)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


@pytest.fixture(autouse=True)
def reset_store(monkeypatch: pytest.MonkeyPatch):
    # Inject synthetic test credentials so tests contain ZERO real secrets and pass in CI without .env
    monkeypatch.setenv("ADMIN_USERS", "Admin:TestAdminPass!1,LeadDev:TestLeadPass!2")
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
    yield
    menu_store.reset(seed=True)
    order_store.reset()
    guest_state_store.reset()
    outlet_store.reset()
    admin_auth_store.reset()
    menu_store.persist = orig_menu_persist
    order_store.persist = orig_order_persist
    guest_state_store.persist = orig_guest_persist
    outlet_store.persist = orig_outlet_persist


def test_health_and_dictionary_storage():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["storage"] == "in-memory-dict"
    assert isinstance(body["environment"], str) and body["environment"]
    assert isinstance(MENU_STORE, dict)
    assert body["dish_count"] == len(MENU_STORE) == 114

    opts = client.get("/options")
    assert opts.status_code == 200
    options = opts.json()
    for required in ("Veg", "Non-Veg"):
        assert required in options["dietary_types"]
    for required in (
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
    ):
        assert required in options["categories"]
    for required in ("Egg", "Chicken", "Mutton", "Paneer", "Mushroom", "Greens"):
        assert required in options["ingredients"]
    for required in ("Italian", "Indian", "Indo-Chinese", "Thai", "Chinese", "Japanese", "Bengali", "Bihari", "Mexican"):
        assert required in options["cuisines"]
    for required in ("Best Seller", "Must Try", "Chef's Special"):
        assert required in options["highlights"]


def test_add_dish_with_photo_and_fetch():
    photo = _make_png_b64((34, 139, 34))
    payload = {
        "name": "Palak Paneer Royale",
        "price": 325.5,
        "description": "Velvety spinach gravy folded with seared cottage cheese cubes and roasted garlic.",
        "dietary_type": "Veg",
        "category": "Main Course",
        "ingredients": ["Paneer", "Greens"],
        "cuisine": "Indian",
        "spice_level": "Mild",
        "serving_info": "Serves 2",
        "is_available": True,
        "photo_base64": photo,
        "photo_mime": "image/png",
    }

    create_res = client.post("/dishes", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    dish_id = created["id"]

    assert dish_id in MENU_STORE
    assert created["name"] == "Palak Paneer Royale"
    assert created["price"] == 325.5
    assert created["photo_base64"] is not None
    assert created["photo_mime"] == "image/png"

    get_res = client.get(f"/dishes/{dish_id}")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Palak Paneer Royale"


def test_filter_all_requested_dimensions():
    # Dietary types
    veg = client.get("/dishes", params={"dietary_type": "Veg"}).json()
    non_veg = client.get("/dishes", params={"dietary_type": "Non-Veg"}).json()
    assert len(veg) > 0 and all(d["dietary_type"] == "Veg" for d in veg)
    assert len(non_veg) > 0 and all(d["dietary_type"] == "Non-Veg" for d in non_veg)

    # Every requested category (all 10 sections) has at least 10 dishes
    for cat in (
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
    ):
        items = client.get("/dishes", params={"category": cat}).json()
        assert len(items) >= 10, f"Expected at least 10 dishes in category {cat}, got {len(items)}"
        assert all(d["category"] == cat for d in items)

    # Every requested ingredient
    for ing in ("Egg", "Chicken", "Mutton", "Paneer", "Mushroom", "Greens"):
        items = client.get("/dishes", params={"ingredient": ing}).json()
        assert len(items) >= 1, f"Expected at least one dish with ingredient {ing}"
        assert all(ing in d["ingredients"] for d in items)

    # Cuisines (including Indo-Chinese)
    for cuisine in ("Indian", "Indo-Chinese", "Italian", "Thai", "Chinese", "Japanese", "Bengali", "Bihari", "Mexican"):
        items = client.get("/dishes", params={"cuisine": cuisine}).json()
        assert len(items) >= 1, f"Expected at least one dish for cuisine {cuisine}"
        assert all(d["cuisine"] == cuisine for d in items)

    # Requested signature additions: Biryanis/Rices, Breads, Combos, Sushi, Bengali Non-Veg Mains, Indo-Chinese, Cocktails
    biryanis = client.get("/dishes", params={"category": "Rices", "search": "Biryani"}).json()
    assert len(biryanis) >= 4
    combo_names = {d["name"] for d in client.get("/dishes", params={"category": "Combos", "include_photos": "false"}).json()}
    for required_combo in ("Chole Bhature", "Chole Kulche", "Rajma Chawal", "Chole Chawal"):
        assert required_combo in combo_names
    bread_names = {d["name"] for d in client.get("/dishes", params={"category": "Breads", "include_photos": "false"}).json()}
    for required_bread in ("Butter Garlic Naan", "Rumali Roti", "Butter Tandoori Roti", "Mughlai Paratha", "Plain Butter Naan", "Missi Roti"):
        assert required_bread in bread_names
    rice_names = {d["name"] for d in client.get("/dishes", params={"category": "Rices", "include_photos": "false"}).json()}
    for required_rice in ("Steamed Basmati Rice", "Aromatic Jeera Rice", "Bengali Basanti Pulao", "Kashmiri Shahi Pulao", "Burnt Garlic Chicken Fried Rice"):
        assert required_rice in rice_names
    sushi_rolls = client.get("/dishes", params={"category": "Appetisers", "cuisine": "Japanese"}).json()
    assert len(sushi_rolls) >= 5
    bengali_nv_mains = client.get(
        "/dishes",
        params={"category": "Main Course", "cuisine": "Bengali", "dietary_type": "Non-Veg"},
    ).json()
    assert len(bengali_nv_mains) >= 4
    indo_chinese = client.get("/dishes", params={"cuisine": "Indo-Chinese"}).json()
    assert len(indo_chinese) >= 8
    cocktails = client.get("/dishes", params={"category": "Liquors"}).json()
    assert len(cocktails) >= 10

    # Highlight badges & multi-facet highlight filtering (10 Best Seller, 10 Must Try, 10 Chef's Special)
    best_sellers = client.get("/dishes", params={"highlight": "Best Seller", "include_photos": "false"}).json()
    must_tries = client.get("/dishes", params={"highlight": "Must Try", "include_photos": "false"}).json()
    chefs_specials = client.get("/dishes", params={"highlight": "Chef's Special", "include_photos": "false"}).json()
    assert len(best_sellers) == 10
    assert len(must_tries) == 10
    assert len(chefs_specials) == 10
    assert {d["name"] for d in best_sellers} == {
        "Crispy Baby Corn Salt & Pepper",
        "Crispy Honey Chilli Potato",
        "Chilli Paneer Dry",
        "Crispy Chicken Lollipop",
        "Chole Bhature",
        "Wood-Fired Margherita Pizza",
        "Shiitake Vegetable Ramen Bowl",
        "Mughlai Paratha",
        "Chingri Malai Curry (Bengali Prawns)",
        "Kolkata Chicken & Egg Biryani",
    }
    assert {d["name"] for d in must_tries} == {
        "Smoky Paneer Tikka",
        "Dragon Chilli Chicken",
        "Dal Makhni",
        "Schezwan Veg Fried Rice",
        "Chilli Garlic Hakka Noodles",
        "Champaran Mutton Handi Pulao",
        "Kulhad Masala Chai",
        "Garden Greens & Burrata Salad",
        "Crispy Prawn Tempura Sushi Roll",
        "Salmon & Ebi Nigiri Platter",
    }
    assert {d["name"] for d in chefs_specials} == {
        "Classic Bengali Rosogolla",
        "Karnataka Ghee Mysore Pak",
        "Hyderabadi Biryani & Kebab Feast",
        "Bengali Bhuri Bhoj Fish Thali",
        "Royal Indian Feast Combo",
        "Kosha Mangsho (Bengali Mutton)",
        "Shorshe Ilish (Mustard Hilsa)",
        "Kashmiri Mutton Rogan Josh",
        "Paneer Butter Masala",
        "Mushroom Butter Masala",
    }

    # Multi-highlight OR + combined Dietary AND filter
    bs_or_mt = client.get(
        "/dishes",
        params=[("highlight", "Best Seller"), ("highlight", "Must Try"), ("include_photos", "false")],
    ).json()
    assert len(bs_or_mt) == 20
    veg_bs = client.get(
        "/dishes",
        params={"dietary_type": "Veg", "highlight": "Best Seller", "include_photos": "false"},
    ).json()
    assert len(veg_bs) == 6
    assert all(d["dietary_type"] == "Veg" and "Best Seller" in d["highlights"] for d in veg_bs)

    # Metadata-only fast polling mode (include_photos=false)
    meta_only = client.get("/dishes", params={"include_photos": "false"}).json()
    assert len(meta_only) == 114
    assert all(d["photo_base64"] is None for d in meta_only)
    all_names = {d["name"] for d in meta_only}
    for required_dish in (
        "Chicken Butter Masala",
        "Butter Garlic Naan",
        "Rumali Roti",
        "Paneer Butter Masala",
        "Butter Tandoori Roti",
        "Mushroom Butter Masala",
        "Dal Makhni",
        "Chole Masale",
        "Chole Bhature",
        "Chole Kulche",
        "Mughlai Paratha",
        "Classic Bengali Rosogolla",
    ):
        assert required_dish in all_names

    # Combined multi-facet filter (AND across facets)
    combo = client.get(
        "/dishes",
        params={
            "dietary_type": "Veg",
            "category": "Starters",
            "ingredient": "Paneer",
            "cuisine": "Indian",
        },
    ).json()
    assert len(combo) == 1
    assert combo[0]["name"] == "Smoky Paneer Tikka"

    # Multi-value OR within a single facet
    meats = client.get("/dishes", params=[("ingredient", "Chicken"), ("ingredient", "Mutton")]).json()
    names = {d["name"] for d in meats}
    assert "Tandoori Chicken Wings" in names
    assert "Kashmiri Mutton Rogan Josh" in names

    # Price range and sort
    priced = client.get("/dishes", params={"min_price": 200, "max_price": 350, "sort_by": "price_asc"}).json()
    assert len(priced) >= 2
    prices = [d["price"] for d in priced]
    assert prices == sorted(prices)
    assert all(200 <= p <= 350 for p in prices)

    # Keyword search
    searched = client.get("/dishes", params={"search": "truffle"}).json()
    assert len(searched) == 1
    assert searched[0]["name"] == "Truffle Mushroom Alfredo Pasta"


def test_edit_every_field_and_photo():
    dishes = client.get("/dishes").json()
    dish_id = dishes[0]["id"]
    new_photo = _make_png_b64((20, 60, 190), (300, 200))

    edit_payload = {
        "name": "Updated Margherita Supreme",
        "price": 415.0,
        "description": "Wood-fired sourdough pizza topped with San Marzano tomatoes, basil, and fresh mozzarella.",
        "dietary_type": "Veg",
        "category": "Main Course",
        "ingredients": ["Cheese", "Greens"],
        "cuisine": "Italian",
        "spice_level": "Mild",
        "serving_info": "12-inch pizza",
        "is_available": False,
        "photo_base64": new_photo,
        "photo_mime": "image/png",
    }

    res = client.put(f"/dishes/{dish_id}", json=edit_payload)
    assert res.status_code == 200
    updated = res.json()

    assert updated["name"] == edit_payload["name"]
    assert updated["price"] == 415.0
    assert updated["description"] == edit_payload["description"]
    assert updated["dietary_type"] == "Veg"
    assert updated["category"] == "Main Course"
    assert updated["ingredients"] == ["Cheese", "Greens"]
    assert updated["cuisine"] == "Italian"
    assert updated["spice_level"] == "Mild"
    assert updated["serving_info"] == "12-inch pizza"
    assert updated["is_available"] is False
    assert updated["photo_base64"] is not None

    # Upload replacement photo via multipart endpoint
    img_bytes = base64.b64decode(_make_png_b64((240, 200, 10), (120, 120)))
    upload_res = client.post(
        f"/dishes/{dish_id}/photo",
        files={"file": ("pizza.png", img_bytes, "image/png")},
    )
    assert upload_res.status_code == 200
    assert upload_res.json()["photo_base64"] != updated["photo_base64"]

    # Remove photo explicitly
    remove_res = client.patch(f"/dishes/{dish_id}", json={"remove_photo": True})
    assert remove_res.status_code == 200
    assert remove_res.json()["photo_base64"] is None
    assert remove_res.json()["photo_mime"] is None


def test_delete_dish():
    dishes = client.get("/dishes").json()
    dish_id = dishes[0]["id"]

    del_res = client.delete(f"/dishes/{dish_id}")
    assert del_res.status_code == 200
    assert dish_id not in MENU_STORE

    assert client.get(f"/dishes/{dish_id}").status_code == 404
    assert client.delete(f"/dishes/{dish_id}").status_code == 404


def test_invalid_photo_rejected():
    payload = {
        "name": "Bad Photo Dish",
        "price": 100,
        "description": "Testing invalid photo validation.",
        "dietary_type": "Veg",
        "category": "Starters",
        "ingredients": ["Paneer"],
        "cuisine": "Indian",
        "photo_base64": "not-valid-base64!!!",
        "photo_mime": "image/png",
    }
    res = client.post("/dishes", json=payload)
    assert res.status_code == 400


def test_order_lifecycle_and_dictionary_storage():
    dishes = client.get("/dishes").json()
    d1, d2 = dishes[0], dishes[1]

    # Place order (including duplicate dish_id to test quantity merging)
    order_payload = {
        "guest_name": "Rohan Verma",
        "table_number": "Table 7",
        "notes": "Serve starters first",
        "items": [
            {"dish_id": d1["id"], "quantity": 1},
            {"dish_id": d1["id"], "quantity": 1},
            {"dish_id": d2["id"], "quantity": 1},
        ],
    }
    create_res = client.post("/orders", json=order_payload)
    assert create_res.status_code == 201
    order = create_res.json()

    assert isinstance(ORDER_STORE, dict)
    assert order["id"] in ORDER_STORE
    assert order["status"] == "Pending"
    assert order["total_items"] == 3
    expected_total = round(d1["price"] * 2 + d2["price"], 2)
    assert order["total_amount"] == expected_total

    # Fetch single & list filtered by status
    assert client.get(f"/orders/{order['id']}").status_code == 200
    pending = client.get("/orders", params={"status": "Pending"}).json()
    assert len(pending) == 1

    # Admin updates status
    upd = client.patch(f"/orders/{order['id']}/status", json={"status": "Preparing"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "Preparing"

    # Reject missing Table No when placing an order
    missing_table = client.post(
        "/orders",
        json={"guest_name": "Rohan Verma", "table_number": "   ", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    )
    assert missing_table.status_code == 422

    # Active table booking conflict: different guest cannot book Table 7 while active
    conflict_res = client.post(
        "/orders",
        json={"guest_name": "Neha", "table_number": "7", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    )
    assert conflict_res.status_code == 409

    # Same guest CAN add another order on their own booked Table 7
    second_same_guest = client.post(
        "/orders",
        json={"guest_name": "Rohan Verma", "table_number": "Table 7", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    )
    assert second_same_guest.status_code == 201
    second_id = second_same_guest.json()["id"]

    # Booked tables endpoint lists Table 7
    booked = client.get("/tables/booked").json()
    assert any(b["table_number"] == "Table 7" for b in booked)

    # Admin completes both orders -> Table 7 becomes free for Neha
    assert client.patch(f"/orders/{order['id']}/status", json={"status": "Completed"}).status_code == 200
    assert client.patch(f"/orders/{second_id}/status", json={"status": "Completed"}).status_code == 200
    neha_ok = client.post(
        "/orders",
        json={"guest_name": "Neha", "table_number": "Table 7", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    )
    assert neha_ok.status_code == 201

    # Reject ordering an unavailable dish or unknown dish
    client.patch(f"/dishes/{d2['id']}", json={"is_available": False})
    bad_unavail = client.post(
        "/orders",
        json={"guest_name": "Test", "table_number": "Table 12", "items": [{"dish_id": d2["id"], "quantity": 1}]},
    )
    assert bad_unavail.status_code == 400

    bad_missing = client.post(
        "/orders",
        json={"guest_name": "Test", "table_number": "Table 12", "items": [{"dish_id": "dish_999", "quantity": 1}]},
    )
    assert bad_missing.status_code == 404

    # Delete order
    del_res = client.delete(f"/orders/{order['id']}")
    assert del_res.status_code == 200
    assert order["id"] not in ORDER_STORE
    assert client.get(f"/orders/{order['id']}").status_code == 404


def test_admin_env_credentials_login_verify_ttl_and_logout(tmp_path, monkeypatch):
    # Wrong credentials fail with 401
    bad = client.post("/admin/login", json={"username": "Admin", "password": "WrongPassword"})
    assert bad.status_code == 401

    # Valid credentials loaded from .env / OS environment variable ADMIN_USERS succeed
    for uname, pwd in (("Admin", "TestAdminPass!1"), ("LeadDev", "TestLeadPass!2")):
        ok = client.post("/admin/login", json={"username": uname, "password": pwd})
        assert ok.status_code == 200
        body = ok.json()
        assert body["authenticated"] is True
        assert body["username"] == uname
        token = body["token"]
        assert token in ADMIN_SESSIONS

        # Verify active token
        ver = client.get("/admin/verify", headers={"X-Admin-Token": token})
        assert ver.status_code == 200
        assert ver.json()["authenticated"] is True

        # Logout revokes token
        out = client.post("/admin/logout", headers={"X-Admin-Token": token})
        assert out.status_code == 200
        assert token not in ADMIN_SESSIONS
        assert client.get("/admin/verify", headers={"X-Admin-Token": token}).status_code == 401

    # Token TTL expiration: expired session is rejected with 401 and evicted automatically
    exp_login = client.post("/admin/login", json={"username": "Admin", "password": "TestAdminPass!1"})
    exp_token = exp_login.json()["token"]
    ADMIN_SESSIONS[exp_token]["expires_at"] = time.time() - 5.0
    assert client.get("/admin/verify", headers={"X-Admin-Token": exp_token}).status_code == 401
    assert exp_token not in ADMIN_SESSIONS

    # JSON-array format in ADMIN_USERS also works cleanly
    monkeypatch.setenv(
        "ADMIN_USERS",
        json.dumps([{"username": "JsonAdmin", "password": "JsonSecret!9"}]),
    )
    json_ok = client.post("/admin/login", json={"username": "JsonAdmin", "password": "JsonSecret!9"})
    assert json_ok.status_code == 200
    assert client.post("/admin/logout", headers={"X-Admin-Token": json_ok.json()["token"]}).status_code == 200

    # Optional local JSON fallback works when ADMIN_USERS env is empty
    monkeypatch.setenv("ADMIN_USERS", "")
    fallback_file = tmp_path / "admin_credentials.json"
    fallback_file.write_text(
        json.dumps({"admins": [{"username": "FallbackAdmin", "password": "FallbackPass!7"}]}),
        encoding="utf-8",
    )
    fallback_store = AdminAuthStore(credentials_path=fallback_file, token_ttl_seconds=600)
    fb_session = fallback_store.login("FallbackAdmin", "FallbackPass!7")
    assert fb_session is not None
    assert fallback_store.verify_token(fb_session["token"]) is not None
    assert fallback_store.login("FallbackAdmin", "wrong") is None


def test_per_item_status_add_more_items_and_pending_item_delete():
    dishes = client.get("/dishes").json()
    d1, d2, d3, d4 = dishes[0], dishes[1], dishes[2], dishes[3]

    # 1. Create order with 2 items — each gets its own item_id & Pending status
    created = client.post(
        "/orders",
        json={
            "guest_name": "Meera Nair",
            "table_number": "Table 4",
            "items": [
                {"dish_id": d1["id"], "quantity": 1},
                {"dish_id": d2["id"], "quantity": 2},
            ],
        },
    ).json()
    oid = created["id"]
    assert len(created["items"]) == 2
    item1_id = created["items"][0]["item_id"]
    item2_id = created["items"][1]["item_id"]
    assert all(it["status"] == "Pending" for it in created["items"])

    # 2. Admin sets item 1 to Preparing while item 2 stays Pending
    upd1 = client.patch(f"/orders/{oid}/items/{item1_id}/status", json={"status": "Preparing"})
    assert upd1.status_code == 200
    body1 = upd1.json()
    assert body1["status"] == "Preparing"
    statuses_by_id = {it["item_id"]: it["status"] for it in body1["items"]}
    assert statuses_by_id[item1_id] == "Preparing"
    assert statuses_by_id[item2_id] == "Pending"

    # 3. Deleting item 1 (Preparing) MUST fail with 400; deleting item 2 (Pending) MUST succeed
    del_preparing = client.delete(f"/orders/{oid}/items/{item1_id}")
    assert del_preparing.status_code == 400

    del_pending = client.delete(f"/orders/{oid}/items/{item2_id}")
    assert del_pending.status_code == 200
    after_del = del_pending.json()
    assert len(after_del["items"]) == 1
    assert after_del["items"][0]["item_id"] == item1_id
    assert after_del["total_amount"] == round(d1["price"], 2)

    # 4. Guest adds item 3 while order is Preparing
    add_during_prep = client.post(
        f"/orders/{oid}/items",
        json={"items": [{"dish_id": d3["id"], "quantity": 1}]},
    )
    assert add_during_prep.status_code == 200
    body_prep = add_during_prep.json()
    assert len(body_prep["items"]) == 2
    item3_id = body_prep["items"][1]["item_id"]
    assert body_prep["items"][0]["status"] == "Preparing"
    assert body_prep["items"][1]["status"] == "Pending"

    # 5. Admin marks both items Served -> overall order becomes Served & table stays occupied
    assert client.patch(f"/orders/{oid}/items/{item1_id}/status", json={"status": "Served"}).status_code == 200
    served = client.patch(f"/orders/{oid}/items/{item3_id}/status", json={"status": "Served"}).json()
    assert served["status"] == "Served"

    # Table 4 is STILL occupied while Served (another guest gets 409 Conflict)
    clash_while_served = client.post(
        "/orders",
        json={
            "guest_name": "Other Guest",
            "table_number": "Table 4",
            "items": [{"dish_id": d1["id"], "quantity": 1}],
        },
    )
    assert clash_while_served.status_code == 409

    # 6. Guest adds item 4 while order is Served -> old items stay Served, new item is Pending
    add_during_served = client.post(
        f"/orders/{oid}/items",
        json={"items": [{"dish_id": d4["id"], "quantity": 1}]},
    )
    assert add_during_served.status_code == 200
    body_served_add = add_during_served.json()
    assert len(body_served_add["items"]) == 3
    item4_id = body_served_add["items"][2]["item_id"]
    assert body_served_add["items"][0]["status"] == "Served"
    assert body_served_add["items"][1]["status"] == "Served"
    assert body_served_add["items"][2]["status"] == "Pending"
    assert body_served_add["status"] == "Pending"

    # 7. Guest can still delete newly added Pending item 4, returning order to Served
    del_item4 = client.delete(f"/orders/{oid}/items/{item4_id}")
    assert del_item4.status_code == 200
    assert del_item4.json()["status"] == "Served"

    # 8. Admin marks order Completed (guests left) -> table is FREE, Add More & Cancel are BLOCKED, only Delete allowed
    done = client.patch(f"/orders/{oid}/status", json={"status": "Completed"})
    assert done.status_code == 200
    assert done.json()["status"] == "Completed"
    assert all(b["order_id"] != oid for b in client.get("/tables/booked").json())

    # Adding more items to a Completed order is rejected (400)
    add_completed = client.post(
        f"/orders/{oid}/items",
        json={"items": [{"dish_id": d4["id"], "quantity": 1}]},
    )
    assert add_completed.status_code == 400

    # Cancelling or editing a Completed order is rejected (400)
    cancel_completed = client.patch(f"/orders/{oid}/status", json={"status": "Cancelled"})
    assert cancel_completed.status_code == 400
    edit_item_completed = client.patch(f"/orders/{oid}/items/{item1_id}/status", json={"status": "Cancelled"})
    assert edit_item_completed.status_code == 400

    # Only Delete is allowed on a Completed order
    assert client.delete(f"/orders/{oid}").status_code == 200

    # 9. Adding items to a Cancelled order is also rejected (400)
    cancelled_ord = client.post(
        "/orders",
        json={"guest_name": "Other Guest", "table_number": "Table 4", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    ).json()
    assert client.patch(f"/orders/{cancelled_ord['id']}/status", json={"status": "Cancelled"}).status_code == 200
    add_cancelled = client.post(
        f"/orders/{cancelled_ord['id']}/items",
        json={"items": [{"dish_id": d4["id"], "quantity": 1}]},
    )
    assert add_cancelled.status_code == 400


def test_real_downloaded_photos_and_persistence_across_restart(tmp_path):
    # All 114 real downloaded starter photos exist on disk in backend/photos/
    assert len(SEED_PHOTO_NAMES) == 114
    for fname in SEED_PHOTO_NAMES:
        photo_path = PHOTOS_DIR / fname
        assert photo_path.is_file(), f"Missing downloaded photo: {photo_path}"
        assert photo_path.stat().st_size > 5_000

    menu_file = tmp_path / "menu_data.json"
    orders_file = tmp_path / "orders_data.json"
    photos_dir = tmp_path / "photos"

    # Session 1: Create stores, modify menu & photo, place order & update item status
    m1 = MenuDictionaryStore(seed=True, data_file=menu_file, photos_dir=photos_dir, persist=True)
    o1 = OrderDictionaryStore(m1, data_file=orders_file, persist=True)

    custom_photo = _make_png_b64((40, 140, 90), (200, 140))
    added = m1.create_dish(
        DishCreate(
            name="Persisted Dal Makhani",
            price=315.0,
            description="Slow-cooked black lentils finished with cream and butter.",
            dietary_type="Veg",
            category="Main Course",
            ingredients=["Mixed Veg", "Dairy"],
            cuisine="Indian",
            photo_base64=custom_photo,
            photo_mime="image/png",
        )
    )
    m1.update_dish("dish_001", DishUpdate(price=333.0, is_available=False))

    order = o1.create_order(
        OrderCreate(
            guest_name="Aarav",
            table_number="Table 8",
            items=[OrderItemCreate(dish_id=added["id"], quantity=2)],
        )
    )
    first_iid = order["items"][0]["item_id"]
    o1.update_item_status(order["id"], first_iid, OrderStatusUpdate(status="Preparing"))
    o1.add_items_to_order(order["id"], OrderAddItemsRequest(items=[OrderItemCreate(dish_id="dish_002", quantity=1)]))

    # Session 2: Simulate full server restart with brand-new store instances reading the same files
    m2 = MenuDictionaryStore(seed=True, data_file=menu_file, photos_dir=photos_dir, persist=True)
    o2 = OrderDictionaryStore(m2, data_file=orders_file, persist=True)

    reloaded_added = m2.get_dish(added["id"])
    assert reloaded_added is not None
    assert reloaded_added["name"] == "Persisted Dal Makhani"
    assert reloaded_added["photo_base64"] is not None
    assert reloaded_added["photo_mime"] == "image/png"

    reloaded_edited = m2.get_dish("dish_001")
    assert reloaded_edited is not None
    assert reloaded_edited["price"] == 333.0
    assert reloaded_edited["is_available"] is False

    reloaded_order = o2.get_order(order["id"])
    assert reloaded_order is not None
    assert reloaded_order["guest_name"] == "Aarav"
    assert len(reloaded_order["items"]) == 2
    assert reloaded_order["items"][0]["status"] == "Preparing"
    assert reloaded_order["items"][1]["status"] == "Pending"

    # Verify counters survived so next created IDs never collide
    next_dish = m2.create_dish(
        DishCreate(
            name="Fresh Lime Soda",
            price=120.0,
            description="Refreshing sweet and salted lime soda.",
            dietary_type="Veg",
            category="Beverages",
            ingredients=["Fruits"],
            cuisine="Indian",
        )
    )
    assert next_dish["id"] != added["id"]


def test_guest_cart_state_api_and_restart_persistence(tmp_path):
    # Default state starts empty
    empty = client.get("/guest-state/default")
    assert empty.status_code == 200
    assert empty.json()["cart"] == {}

    # Save Cart + Table + Name + Order IDs via PUT
    saved = client.put(
        "/guest-state/default",
        json={
            "cart": {"dish_001": 2, "dish_008": 1},
            "guest_name": "Riya Sen",
            "table_number": "Table 6",
            "notes": "Less oil",
            "order_ids": ["ORD-001"],
            "append_order_id": None,
        },
    )
    assert saved.status_code == 200
    assert "default" in GUEST_STATE_STORE
    assert saved.json()["cart"] == {"dish_001": 2, "dish_008": 1}

    fetched = client.get("/guest-state/default")
    assert fetched.status_code == 200
    assert fetched.json()["guest_name"] == "Riya Sen"
    assert fetched.json()["table_number"] == "Table 6"
    assert fetched.json()["order_ids"] == ["ORD-001"]

    # Delete clears state
    cleared = client.delete("/guest-state/default")
    assert cleared.status_code == 200
    assert client.get("/guest-state/default").json()["cart"] == {}

    # Simulate full server restart with fresh GuestStateDictionaryStore reading same JSON file
    state_file = tmp_path / "guest_state_data.json"
    g1 = GuestStateDictionaryStore(data_file=state_file, persist=True)
    g1.save_state(
        "default",
        GuestStatePayload(
            cart={"dish_001": 3, "dish_002": 1},
            guest_name="Kabir",
            table_number="Table 2",
            notes="Extra chutney",
            order_ids=["ORD-010"],
        ),
    )

    g2 = GuestStateDictionaryStore(data_file=state_file, persist=True)
    restored = g2.get_state("default")
    assert restored["cart"] == {"dish_001": 3, "dish_002": 1}
    assert restored["guest_name"] == "Kabir"
    assert restored["table_number"] == "Table 2"
    assert restored["notes"] == "Extra chutney"
    assert restored["order_ids"] == ["ORD-010"]


def test_outlet_pinpoint_location_api_lock_and_persistence(tmp_path):
    # Initial outlet response always returns a valid display_label & Google Maps URL
    initial = client.get("/outlet")
    assert initial.status_code == 200
    assert initial.json()["maps_url"].startswith("https://www.google.com/maps")

    # 1. Auto-detected GPS pinpoint saves exact area, coordinates & pinpoint Google Maps link
    gps_res = client.put(
        "/outlet",
        json={
            "area": "Sector V, Salt Lake",
            "city": "Kolkata",
            "state": "West Bengal",
            "pincode": "700091",
            "latitude": 22.574412,
            "longitude": 88.433915,
            "accuracy_m": 24.0,
            "source": "gps",
            "is_custom_pinned": False,
        },
    )
    assert gps_res.status_code == 200
    gps_body = gps_res.json()
    assert gps_body["display_label"] == "Sector V, Salt Lake, Kolkata — 700091"
    assert gps_body["coordinates_label"] == "22.5744° N, 88.4339° E"
    assert gps_body["maps_url"] == "https://www.google.com/maps/search/?api=1&query=22.574412,88.433915"
    assert OUTLET_STORE["display_label"] == gps_body["display_label"]

    # 2. Admin pins an official outlet -> auto-detect probes cannot overwrite a locked custom pin
    pin_res = client.put(
        "/outlet",
        json={
            "outlet_label": "Park Street Flagship",
            "area": "Park Street",
            "city": "Kolkata",
            "pincode": "700016",
            "latitude": 22.5535,
            "longitude": 88.3524,
            "source": "custom",
            "is_custom_pinned": True,
        },
    )
    assert pin_res.status_code == 200
    assert pin_res.json()["is_custom_pinned"] is True
    assert "Park Street Flagship" in pin_res.json()["display_label"]

    ignored_probe = client.put(
        "/outlet",
        json={
            "area": "Random Other Area",
            "city": "Mumbai",
            "source": "network",
            "is_custom_pinned": False,
        },
    )
    assert ignored_probe.status_code == 200
    assert "Park Street Flagship" in ignored_probe.json()["display_label"]

    # 3. Clearing custom pin resumes auto-detect mode
    cleared = client.delete("/outlet/pin")
    assert cleared.status_code == 200
    assert cleared.json()["is_custom_pinned"] is False

    # 4. Restart persistence with atomic JSON file
    outlet_file = tmp_path / "outlet_data.json"
    o1 = OutletLocationStore(data_file=outlet_file, persist=True)
    o1.update_location(
        OutletLocationUpdate(
            outlet_label="New Town Flagship",
            area="Action Area I",
            city="Kolkata",
            pincode="700156",
            latitude=22.5804,
            longitude=88.4596,
            source="custom",
            is_custom_pinned=True,
        )
    )
    o2 = OutletLocationStore(data_file=outlet_file, persist=True)
    reloaded = o2.get_location()
    assert reloaded["display_label"] == "New Town Flagship, Action Area I, Kolkata — 700156"
    assert reloaded["maps_url"] == "https://www.google.com/maps/search/?api=1&query=22.580400,88.459600"
    assert reloaded["is_custom_pinned"] is True


def test_guest_generate_bill_gst_qr_payment_and_30s_auto_paid_receipt():
    dishes = client.get("/dishes", params={"include_photos": "false"}).json()
    d1, d2 = dishes[0], dishes[1]

    created = client.post(
        "/orders",
        json={
            "guest_name": "Siddharth Roy",
            "table_number": "Table 5",
            "items": [
                {"dish_id": d1["id"], "quantity": 2},
                {"dish_id": d2["id"], "quantity": 1},
            ],
        },
    ).json()
    oid = created["id"]
    assert created["status"] == "Pending"
    assert any(b["order_id"] == oid for b in client.get("/tables/booked").json())

    # 1. Guest clicks Generate Bill -> marks order Completed automatically, frees table, adds GST only (5%)
    bill_res = client.post(f"/orders/{oid}/generate-bill")
    assert bill_res.status_code == 200
    bill = bill_res.json()
    assert bill["status"] == "Completed"
    assert all(it["status"] == "Completed" for it in bill["items"])
    assert bill["bill_generated"] is True
    assert bill["bill_number"].startswith("TCH-BILL-")
    assert bill["payment_status"] == "Unpaid"
    expected_sub = round(d1["price"] * 2 + d2["price"], 2)
    expected_gst = round(expected_sub * 0.05, 2)
    expected_grand = round(expected_sub + expected_gst, 2)
    assert bill["subtotal"] == expected_sub
    assert bill["gst_rate"] == 5.0
    assert bill["gst_amount"] == expected_gst
    assert bill["grand_total"] == expected_grand

    # Table is immediately free & no more items or cancel allowed
    assert all(b["order_id"] != oid for b in client.get("/tables/booked").json())
    assert client.post(f"/orders/{oid}/items", json={"items": [{"dish_id": d1["id"], "quantity": 1}]}).status_code == 400
    assert client.patch(f"/orders/{oid}/status", json={"status": "Cancelled"}).status_code == 400

    # 2. Guest clicks Pay -> enters Pending QR with scannable UPI payload & 30s countdown
    pay_res = client.post(f"/orders/{oid}/pay")
    assert pay_res.status_code == 200
    paying = pay_res.json()
    assert paying["payment_status"] == "Pending QR"
    assert paying["upi_payload"].startswith("upi://pay?")
    assert f"am={expected_grand:.2f}" in paying["upi_payload"]
    assert 1 <= paying["payment_remaining_seconds"] <= 30
    assert paying["receipt_number"] == ""

    # 3. After 30 seconds elapse -> GET /orders/{oid} automatically marks PAID and issues receipt
    ORDER_STORE[oid]["payment_confirm_at"] = time.time() - 1.0
    settled = client.get(f"/orders/{oid}").json()
    assert settled["payment_status"] == "Paid"
    assert settled["payment_remaining_seconds"] == 0
    assert settled["receipt_number"].startswith("TCH-RCPT-")
    assert settled["paid_at"] != ""

    # 4. Cancelled orders cannot generate a bill
    c_ord = client.post(
        "/orders",
        json={"guest_name": "Cancel Test", "table_number": "Table 5", "items": [{"dish_id": d1["id"], "quantity": 1}]},
    ).json()
    assert client.patch(f"/orders/{c_ord['id']}/status", json={"status": "Cancelled"}).status_code == 200
    assert client.post(f"/orders/{c_ord['id']}/generate-bill").status_code == 400
