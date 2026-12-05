"""Unified Single-Host Entrypoint — Guest Interface by default + Top-Right Admin Login."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.admin_app import render_admin_interface
from frontend.api_client import MenuAPIError, admin_login, admin_logout, admin_verify
from frontend.guest_app import render_guest_interface
from frontend.icons import svg_logo, svg_shield
from frontend.location_widget import (
    build_hero_location_pin_html,
    sync_and_resolve_outlet_location,
)
from frontend.styles import RESPONSIVE_CSS
from frontend.visual_assets import (
    build_food_backdrop_css,
    build_landing_splash_html,
    ensure_static_backdrop_url,
    ensure_static_collage_urls,
    use_static_serving,
)

st.set_page_config(
    page_title="The Culinary Hub",
    page_icon=":material/restaurant_menu:",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _init_router_state() -> None:
    if "app_mode" not in st.session_state:
        st.session_state["app_mode"] = "guest"  # "guest" | "admin_login" | "admin"
    if "admin_token" not in st.session_state:
        st.session_state["admin_token"] = None
    if "admin_username" not in st.session_state:
        st.session_state["admin_username"] = None
    if "landing_splash_shown" not in st.session_state:
        st.session_state["landing_splash_shown"] = False


def _open_admin() -> None:
    token = st.session_state.get("admin_token")
    if token:
        try:
            verified = admin_verify(token)
            if verified.get("authenticated"):
                st.session_state["app_mode"] = "admin"
                return
        except MenuAPIError:
            st.session_state["admin_token"] = None
            st.session_state["admin_username"] = None
    st.session_state["app_mode"] = "admin_login"


def _logout_admin() -> None:
    token = st.session_state.get("admin_token")
    if token:
        try:
            admin_logout(token)
        except MenuAPIError:
            pass
    st.session_state["admin_token"] = None
    st.session_state["admin_username"] = None
    st.session_state["app_mode"] = "guest"


def _back_to_guest() -> None:
    st.session_state["app_mode"] = "guest"


def _render_admin_login() -> None:
    _, back_col = st.columns([4.6, 1.4], gap="small")
    with back_col:
        st.button(
            "Back to Guest Menu",
            key="login_back_guest_btn",
            icon=":material/arrow_back:",
            width="stretch",
            on_click=_back_to_guest,
        )

    outlet = sync_and_resolve_outlet_location(allow_auto_probe=False)
    location_pin_html = build_hero_location_pin_html(outlet)

    st.markdown(
        f"""
        <div class="menu-hero menu-hero-admin">
            <div class="menu-hero-brand">
                <span class="menu-hero-icon">{svg_logo(28)}</span>
                <div>
                    <span class="role-badge">{svg_shield(13, '#ffedd5')}<span>Admin Verification</span></span>
                    <h1 class="menu-hero-title">The Culinary Hub</h1>
                    {location_pin_html}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, card_col, _ = st.columns([1, 1.8, 1])
    with card_col:
        with st.container(border=True):
            st.markdown(
                f'<h2 class="section-heading">{svg_shield(22, "#9a3412")}<span>Admin Login</span></h2>',
                unsafe_allow_html=True,
            )
            with st.form("admin_login_form", clear_on_submit=False):
                admin_id = st.text_input("Admin ID *", placeholder="Enter Admin ID")
                admin_pass = st.text_input(
                    "Password *",
                    type="password",
                    placeholder="Enter Password",
                )
                submitted = st.form_submit_button(
                    "Verify & Enter Admin Panel",
                    type="primary",
                    icon=":material/login:",
                    width="stretch",
                )

            if submitted:
                if not admin_id.strip() or not admin_pass.strip():
                    st.error("Please enter both Admin ID and Password.")
                    return
                try:
                    result = admin_login(admin_id.strip(), admin_pass.strip())
                    st.session_state["admin_token"] = result["token"]
                    st.session_state["admin_username"] = result["username"]
                    st.session_state["app_mode"] = "admin"
                    st.rerun()
                except MenuAPIError as exc:
                    st.error(str(exc))


def main() -> None:
    _init_router_state()
    st.markdown(RESPONSIVE_CSS, unsafe_allow_html=True)
    backdrop_css = build_food_backdrop_css()
    if backdrop_css:
        st.markdown(backdrop_css, unsafe_allow_html=True)

    mode = st.session_state["app_mode"]
    show_landing_splash = mode == "guest" and not st.session_state["landing_splash_shown"]
    splash_slot = st.empty()

    if show_landing_splash:
        if use_static_serving():
            # Show the multi-food collage loading screen briefly while pre-warming static assets,
            # then delete it completely from the DOM via splash_slot.empty() so it can NEVER block clicks.
            splash_slot.markdown(build_landing_splash_html("The Culinary Hub"), unsafe_allow_html=True)
            t_start = time.monotonic()
            ensure_static_backdrop_url()
            ensure_static_collage_urls()
            elapsed = time.monotonic() - t_start
            if elapsed < 1.35:
                time.sleep(1.35 - elapsed)
            splash_slot.empty()
            st.session_state["landing_splash_shown"] = True
        else:
            splash_slot.markdown(build_landing_splash_html("The Culinary Hub"), unsafe_allow_html=True)
            st.session_state["landing_splash_shown"] = True

    if mode == "admin":
        token = st.session_state.get("admin_token")
        try:
            verified = admin_verify(token) if token else None
        except MenuAPIError:
            verified = None

        if not verified or not verified.get("authenticated"):
            st.session_state["admin_token"] = None
            st.session_state["admin_username"] = None
            st.session_state["app_mode"] = "admin_login"
            st.rerun()
            return

        render_admin_interface(
            admin_username=st.session_state.get("admin_username") or "Admin",
            on_logout=_logout_admin,
        )
    elif mode == "admin_login":
        _render_admin_login()
    else:
        render_guest_interface(on_open_admin=_open_admin)


if __name__ == "__main__":
    main()
