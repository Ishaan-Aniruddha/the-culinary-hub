# The Culinary Hub — Restaurant Menu Platform (FastAPI + Streamlit)

An enterprise-structured, responsive Python restaurant web application for **The Culinary Hub** (Desktop, Laptop, and Phone) serving both **Guest** and **Admin** experiences from a single host (`http://localhost:8501`), backed by **FastAPI**, **persistent Python dictionaries** (`MENU_STORE`, `ORDER_STORE`, `GUEST_STATE_STORE`, `ADMIN_SESSIONS`), **12-Factor `.env` secret management**, and **automatic atomic JSON + photo-file persistence**.

## Features

1. **Guest Interface (Default at `http://localhost:8501`)**:
   - **Multi-Food Photo Collage Landing Screen & Native 50% Food Backdrop**: On landing load, a 12-photo collage loading screen frames **"The Culinary Hub"** inside a temporary `st.empty()` slot and **deletes itself completely from the DOM** once loaded so clicks are never blocked. Behind the Menu Card sits a native **50%-transparency food photo backdrop** served from `/app/static/food_backdrop.jpg` (zero `z-index` hacks), with all 101 dish thumbnails served via Streamlit static serving (`enableStaticServing = true`, **38× lighter reruns** — 179 KB vs. 6.53 MB).
   - **Live Pinpoint Outlet Location Pin (Below Restaurant Name)**: Directly below **The Culinary Hub** sits an interactive SVG Location Pin pill (`frontend/location_widget.py`) powered by high-accuracy browser GPS (`navigator.geolocation`) + OpenStreetMap Nominatim / BigDataCloud reverse geocoding (with graceful network fallback and `.env` / Admin custom pin override via `GET/PUT /outlet` and `DELETE /outlet/pin`). Clicking the pin opens the **exact pinpoint marker on Google Maps**, so guests always know which outlet area they are dining at.
   - **Ordered Menu Card (114 Dishes Across 10 Sections — At Least 10 Per Section)**: `1. Starters` (10) → `2. Main Course` (17) → `3. Breads` (10) → `4. Rices` (11) → `5. Beverages` (10) → `6. Salads` (10) → `7. Appetisers` (11) → `8. Desserts` (11) → `9. Combos` (14, including `Chole Bhature`, `Chole Kulche`, `Rajma Chawal`, and `Chole Chawal`) → `10. Liquors` (10), grouped under **`a. Veg`** and **`b. Non-Veg`**, with **Cuisine Type** and **Price (₹)** aligned on the right and crisp inline **SVG icons** (zero Unicode emojis).
   - **Multi-Criteria Filtering & Curated Highlight Badges**: Search, Veg/Non-Veg toggle, 1-click multi-select **`Best Seller`** (10 dishes) / **`Must Try`** (10 dishes) / **`Chef's Special`** (10 dishes) filter pills with pure SVG badges on the Menu Card, Category, Main Ingredients, Cuisine (`Indian`, `Indo-Chinese`, `Italian`, `Thai`, `Chinese`, `Japanese`, `Bengali`, `Bihari`, `Mexican`, `Continental`), Price Range, Available Only, and Sorting.
   - **Orders Divided into `Cart`, `Ordered`, and `Cancelled`**:
     - **Cart (Auto-Saved, Persistent & With Item Photos)**: Add items with `- / qty / +` steppers, view each item's fetched dish photo thumbnail right inside the Cart, enter required **Table No** and **Guest Name** (with active table-booking conflict prevention), and place orders—or append Cart items directly to an existing order. Every cart change, table draft, and placed order ID persists atomically to `backend/data/guest_state_data.json` (`/guest-state/{session_id}`) across browser closes and server restarts *(supports optional `?guest=<name>` for separate per-device carts)*.
     - **Ordered + Self-Service Bill, GST, QR Payment & Printable PAID Receipt**: Live view of placed orders where **each item has its own independent status** (`Pending` → `Preparing` → `Ready` → `Served` → `Completed`, or `Cancelled`), **separate per-item Delete** while an item is `Pending`, and **Add More Items while dining** (`Pending`, `Preparing`, `Ready`, or `Served`). Guests can click **`Generate Bill`** directly to mark the order **`Completed`** without Admin intervention (immediately freeing the table and showing the Tax Bill with **added GST only** — 5% CGST+SGST), then click **`Pay`** to generate a scannable **UPI Payment QR Code** that auto-confirms after **30 seconds** into *"Thanks for coming! Please print your receipt."* with an official **`PAID`** receipt + **Print Receipt** & **Download Receipt** buttons. Once **`PAID`**, the order automatically clears from Guest View for any new browser window (or upon clicking **Done**) so walk-in guests always start fresh, while permanent records remain safely stored in the Admin Portal.
     - **Cancelled**: Cancelled order history with automatically released tables.
   - **Real-Time Availability Sync & Zero-Lag Change Detection**: A lightweight metadata watcher (`@st.fragment(run_every="4s")`) polls `GET /dishes?include_photos=false` with **zero UI redraws while idle**, triggering `st.rerun(scope="app")` only when Admin modifies availability or dishes. Items marked Unavailable turn **100% grayscale & unclickable**, auto-remove from active carts, and are rejected by FastAPI (`400 Bad Request`).
   - **Persistent Storage & 114 Visually Audited Food Photos**: All 114 starter dishes ship with visually verified photos in `backend/photos/` (strictly vegetarian imagery on every Veg dish). All UI edits, uploaded photos, orders, and Cart drafts save atomically to `backend/data/` and `backend/photos/`.

2. **Admin Interface (Top-Right `Admin` Button → `.env` Auth Verification)**:
   - Clicking **Admin** in the top-right opens Admin Login verified via FastAPI `POST /admin/login` against **gitignored `.env` `ADMIN_USERS`** (with constant-time `hmac.compare_digest` checks, cryptographically random `secrets.token_urlsafe(32)` tokens, and automatic **TTL session expiration** via `ADMIN_TOKEN_TTL_HOURS`).
   - **Full Menu CRUD**: Add dishes with photo upload, custom tags & Highlight badges, edit any field/photo directly on any Menu Card item, 2-step delete confirmation, and **1-click `Mark Unavailable` / `Mark Available`** toggle.
   - **Admin Orders Dashboard**: Divided into **Ordered** (independent per-item status dropdown + Save through `Pending` → `Preparing` → `Ready` → `Served`, 1-click **`Mark Completed`** to close the table once guests leave, plus `Cancel Order` / `Delete` on active orders — once **`Completed`**, the table is freed, Cancel is disabled, and **only `Delete`** remains) and **Cancelled**, auto-refreshing every 3 seconds.

## Enterprise Security & GitHub Push Hygiene

- **Zero Secrets in Version Control**: Real Admin credentials and local runtime overrides live strictly in `.env` (and optional local `backend/admin_credentials.json`), both excluded by `.gitignore`. Only safe placeholder templates (`.env.example` and `backend/admin_credentials.example.json`) are committed.
- **Internal Team Docs Excluded**: The local `docs/` directory (individual team playbooks and `.docx` files) is excluded via `.gitignore` so internal guides stay private and are never pushed to GitHub.
- **12-Factor Configuration (`backend/config.py`)**: Explicitly injected OS / CI / container environment variables always take precedence over local `.env`, while local `.env` changes to `ADMIN_USERS` hot-reload cleanly.
- **Secret-Free Automated Tests**: Both `tests/test_api.py` and `tests/test_ui.py` inject synthetic credentials via `monkeypatch.setenv` and disable disk persistence (`persist=False`), so CI pipelines and clean GitHub clones pass `pytest` out-of-the-box with no `.env` file required.

## Project Structure (GitHub-Tracked Repository)

```text
Team_Project/
├── .env.example                             # Safe environment template (copy to .env locally)
├── .gitignore                               # Excludes .env, admin_credentials.json, docs/, static/, .venv/
├── README.md                                # Project overview, enterprise setup & team roster
├── requirements.txt                         # Pinned Python dependencies (FastAPI, Streamlit, python-dotenv, Pillow, Pytest)
├── run_app.py                               # One-command .env-driven launcher (FastAPI + Streamlit + LAN IP)
├── .streamlit/
│   └── config.toml                          # Warm parchment theme, enableStaticServing = true & minimal toolbar
├── backend/
│   ├── admin_credentials.example.json       # Safe JSON fallback template (real JSON is gitignored)
│   ├── config.py                            # Centralized 12-Factor .env & OS env configuration loader
│   ├── models.py                            # Pydantic v2 schemas (dishes, highlights, orders, guest cart, auth)
│   ├── seed_catalog.py                      # Complete 114-dish starter catalog (10 sections, >=10 per section + 30 highlights)
│   ├── store.py                             # Persistent Python dicts + TTL AdminAuthStore + Pillow image pipeline
│   ├── main.py                              # FastAPI app exposing all 25 REST endpoints & .env CORS
│   ├── data/                                # Auto-persisted JSON state (menu, orders, guest cart)
│   └── photos/                              # 114 visually verified starter food photos + uploaded dish photos
├── frontend/
│   ├── api_client.py                        # .env-aware HTTP client talking to FastAPI + smart _PHOTO_CACHE
│   ├── icons.py                             # Pure inline SVG icon library (Veg/Non-Veg, Categories, Highlight badges, Location Pin)
│   ├── billing_components.py                # GST-only Tax Bill, scannable QR code generator, 30s countdown & printable PAID receipt
│   ├── location_widget.py                   # Live GPS pinpoint detector (st.components.v2) & hero Location Pin badge
│   ├── styles.py                            # Responsive CSS, native 50% backdrop, Cart thumbnails & Grayscale states
│   ├── visual_assets.py                     # Static-served 12-photo landing collage & 50% food backdrop generator
│   ├── menu_components.py                   # Shared Menu Card ordering (1–8, a/b), Highlight pills & order receipts
│   ├── guest_app.py                         # Guest interface (Menu Card, zero-lag watcher, persistent Cart/Ordered/Cancelled)
│   ├── admin_app.py                         # Admin interface (CRUD, Highlight badges, Availability Toggle, Orders)
│   └── app.py                               # Single-host router (Guest + Top-Right Admin Login + self-deleting splash)
└── tests/
    ├── test_api.py                          # 13 secret-free automated API, .env/TTL auth, outlet pin, GST/QR billing & persistence tests
    └── test_ui.py                           # 6 secret-free end-to-end Streamlit AppTest UI tests
```

## Team Roster

| Member | Name | Owned Modules & Scope |
| :---: | :--- | :--- |
| **Member 1** | **Aniruddha** | Data Models, 101-Dish Catalog, Persistent Storage & Live Pinpoint Outlet Location Pin (`backend/models.py`, `seed_catalog.py`, `store.py`, `frontend/location_widget.py`, `/outlet`) |
| **Member 2** | **Shreya** | 22-Endpoint FastAPI REST API, `.env` Config & Expiring Admin Auth (`backend/main.py`, `config.py`, `api_client.py`) |
| **Member 3** | **Moupiya** | UI/UX Design, Responsive CSS, Static Visual Assets, SVGs & Menu Card Engine (`styles.py`, `visual_assets.py`, `icons.py`, `menu_components.py`) |
| **Member 4** | **Pawani** | Single-Host Router, Guest Interface, Persistent Cart + Photos & Real-Time Ordering (`app.py`, `guest_app.py`) |
| **Member 5** | **Kashish** | Admin Portal CRUD/Orders, Enterprise DevOps (`.gitignore`, `run_app.py`) & 16-Test QA Suite (`admin_app.py`, `tests/`) |

## Quick Start (Windows PowerShell)

1. **Create virtual environment & install dependencies** *(Python 3.11+ recommended; tested on 3.10–3.15)*:
   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. **Configure local environment secrets (never committed to Git)**:
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` and set strong `ADMIN_USERS` credentials (`username:password` comma-separated pairs or JSON array).
3. **Launch the full application**:
   ```powershell
   .venv\Scripts\python.exe run_app.py
   ```
4. **Open in Browser**:
   - **Desktop / Laptop**: `http://localhost:8501`
   - **Phone (same Wi-Fi)**: `http://<your-pc-ip>:8501` *(printed on startup)*
   - **Admin Portal**: Click **Admin** at the top-right and sign in with any account configured in your local `.env`
   - **FastAPI Swagger Docs**: `http://localhost:8000/docs`

## Environment Variables (`.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Runtime environment (`development`, `staging`, `production`) reported by `/health` |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` | FastAPI bind host and port |
| `UI_HOST` / `UI_PORT` | `0.0.0.0` / `8501` | Streamlit bind host and port |
| `MENU_API_URL` | `http://127.0.0.1:8000` | Backend API base URL used by Streamlit frontend |
| `CORS_ALLOW_ORIGINS` | `*` | Comma-separated allowed CORS origins (restrict in production) |
| `ADMIN_TOKEN_TTL_HOURS` | `12` | Automatic Admin session token expiry window (in hours) |
| `MENU_POLL_INTERVAL` | `4s` | Live Guest availability change-detector interval (`off` in tests) |
| `MENU_USE_STATIC_PHOTOS` | `1` | Serve dish thumbnails & backdrop via Streamlit `/app/static/` (`1` on, `0` off) |
| `ADMIN_USERS` | *(required in `.env`)* | Comma-separated `username:password` pairs or JSON array of Admin accounts |

## Running Tests

```powershell
# Run all 19 secret-free automated API & UI tests
.venv\Scripts\python.exe -m pytest -v
```
