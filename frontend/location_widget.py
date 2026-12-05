"""Live pinpoint Outlet Location Pin detector (browser GPS + reverse geocode) & hero badge builder."""

from __future__ import annotations

import html
from typing import Any, Optional

import streamlit as st

from frontend.api_client import MenuAPIError, fetch_outlet_location, save_outlet_location
from frontend.icons import svg_external_link, svg_location_pin

_LOCATOR_CSS = """
:host {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
}
"""

_LOCATOR_JS = """
export default function(component) {
    const { data, setTriggerValue } = component;
    const nonce = Number((data && data.probe_nonce) || 1);
    const forceGps = Boolean(data && data.force_gps);

    if (window.__tchGeoProbeNonce === nonce) {
        return;
    }
    window.__tchGeoProbeNonce = nonce;

    const clean = (v) => String(v || "").trim();

    async function fetchWithTimeout(url, timeoutMs) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), timeoutMs);
        try {
            const resp = await fetch(url, {
                signal: controller.signal,
                headers: { "Accept": "application/json" }
            });
            if (!resp.ok) return null;
            return await resp.json();
        } catch (_err) {
            return null;
        } finally {
            clearTimeout(timer);
        }
    }

    async function reverseGeocode(lat, lng) {
        // Primary: OpenStreetMap Nominatim zoom=18 for pinpoint building / street / locality / PIN
        const nomUrl =
            "https://nominatim.openstreetmap.org/reverse?format=jsonv2" +
            "&lat=" + encodeURIComponent(lat) +
            "&lon=" + encodeURIComponent(lng) +
            "&zoom=18&addressdetails=1&accept-language=en";
        const nom = await fetchWithTimeout(nomUrl, 4800);
        if (nom && nom.address) {
            const a = nom.address;
            const micro =
                clean(a.amenity) ||
                clean(a.building) ||
                clean(a.commercial) ||
                clean(a.retail) ||
                clean(a.road) ||
                clean(a.pedestrian);
            const locality =
                clean(a.neighbourhood) ||
                clean(a.suburb) ||
                clean(a.quarter) ||
                clean(a.city_district) ||
                clean(a.town) ||
                clean(a.village);
            const areaParts = [];
            if (micro) areaParts.push(micro);
            if (locality && locality.toLowerCase() !== micro.toLowerCase()) {
                areaParts.push(locality);
            }
            const city =
                clean(a.city) ||
                clean(a.town) ||
                clean(a.municipality) ||
                clean(a.state_district) ||
                clean(a.county);
            const state = clean(a.state);
            const pincode = clean(a.postcode);
            return {
                area: areaParts.join(", "),
                city,
                state,
                pincode,
                full_address: clean(nom.display_name),
            };
        }

        // Secondary: BigDataCloud client reverse geocode (CORS-safe, keyless)
        const bdcUrl =
            "https://api.bigdatacloud.net/data/reverse-geocode-client" +
            "?latitude=" + encodeURIComponent(lat) +
            "&longitude=" + encodeURIComponent(lng) +
            "&localityLanguage=en";
        const bdc = await fetchWithTimeout(bdcUrl, 4500);
        if (bdc) {
            const locality = clean(bdc.locality);
            const city = clean(bdc.city) || clean(bdc.principalSubdivision);
            const state = clean(bdc.principalSubdivision);
            const pincode = clean(bdc.postcode);
            return {
                area: locality,
                city,
                state,
                pincode,
                full_address: [locality, city, state, pincode].filter(Boolean).join(", "),
            };
        }
        return { area: "", city: "", state: "", pincode: "", full_address: "" };
    }

    async function fallbackNetworkLocation() {
        const bdc = await fetchWithTimeout(
            "https://api.bigdatacloud.net/data/reverse-geocode-client?localityLanguage=en",
            4500
        );
        if (bdc && (bdc.locality || bdc.city || bdc.latitude)) {
            const lat = typeof bdc.latitude === "number" ? bdc.latitude : null;
            const lng = typeof bdc.longitude === "number" ? bdc.longitude : null;
            return {
                area: clean(bdc.locality),
                city: clean(bdc.city) || clean(bdc.principalSubdivision),
                state: clean(bdc.principalSubdivision),
                pincode: clean(bdc.postcode),
                full_address: [clean(bdc.locality), clean(bdc.city), clean(bdc.principalSubdivision), clean(bdc.postcode)]
                    .filter(Boolean)
                    .join(", "),
                latitude: lat,
                longitude: lng,
                accuracy_m: null,
                source: "network",
                nonce,
            };
        }
        return { source: "unavailable", nonce };
    }

    async function runProbe() {
        const canGeo = typeof navigator !== "undefined" && Boolean(navigator.geolocation);
        if (canGeo) {
            const pos = await new Promise((resolve) => {
                navigator.geolocation.getCurrentPosition(
                    (p) => resolve(p),
                    (_e) => resolve(null),
                    {
                        enableHighAccuracy: true,
                        timeout: forceGps ? 10000 : 7500,
                        maximumAge: forceGps ? 0 : 120000,
                    }
                );
            });
            if (pos && pos.coords) {
                const lat = Number(pos.coords.latitude);
                const lng = Number(pos.coords.longitude);
                const acc = Number(pos.coords.accuracy);
                const resolved = await reverseGeocode(lat, lng);
                setTriggerValue("location", {
                    ...resolved,
                    latitude: lat,
                    longitude: lng,
                    accuracy_m: Number.isFinite(acc) ? acc : null,
                    source: "gps",
                    nonce,
                });
                return;
            }
        }
        const netLoc = await fallbackNetworkLocation();
        setTriggerValue("location", netLoc);
    }

    runProbe();
}
"""

_PINPOINT_LOCATOR = st.components.v2.component(
    name="the_culinary_hub.outlet_pinpoint_locator",
    html="",
    css=_LOCATOR_CSS,
    js=_LOCATOR_JS,
    isolate_styles=True,
)


def _noop_location_change() -> None:
    return None


def trigger_live_pinpoint_refresh() -> None:
    """Force a fresh high-accuracy browser GPS pinpoint scan on the next render."""
    st.session_state["outlet_probe_nonce"] = int(st.session_state.get("outlet_probe_nonce", 1)) + 1
    st.session_state["outlet_probe_done"] = False
    st.session_state["outlet_force_gps"] = True


def sync_and_resolve_outlet_location(allow_auto_probe: bool = True) -> dict[str, Any]:
    """Load the outlet location from FastAPI and optionally run live pinpoint GPS detection once."""
    if "outlet_probe_nonce" not in st.session_state:
        st.session_state["outlet_probe_nonce"] = 1
    if "outlet_probe_done" not in st.session_state:
        st.session_state["outlet_probe_done"] = False
    if "outlet_force_gps" not in st.session_state:
        st.session_state["outlet_force_gps"] = False

    outlet: dict[str, Any]
    try:
        outlet = fetch_outlet_location()
        st.session_state["outlet_location"] = outlet
    except MenuAPIError:
        outlet = dict(
            st.session_state.get("outlet_location")
            or {
                "display_label": "Detecting exact outlet location...",
                "coordinates_label": "",
                "maps_url": "https://www.google.com/maps",
                "source": "default",
                "is_custom_pinned": False,
            }
        )

    is_custom_locked = bool(outlet.get("is_custom_pinned"))
    force_gps = bool(st.session_state.get("outlet_force_gps"))
    should_probe = allow_auto_probe and not st.session_state["outlet_probe_done"] and (
        force_gps or not is_custom_locked
    )

    if should_probe:
        probe_nonce = int(st.session_state["outlet_probe_nonce"])
        result = _PINPOINT_LOCATOR(
            key="tch_outlet_pinpoint_probe",
            data={"probe_nonce": probe_nonce, "force_gps": force_gps},
            on_location_change=_noop_location_change,
        )
        detected = result.get("location") if result else None
        if isinstance(detected, dict) and detected.get("nonce") == probe_nonce:
            st.session_state["outlet_probe_done"] = True
            st.session_state["outlet_force_gps"] = False
            src = str(detected.get("source") or "unavailable")
            if src in ("gps", "network") and (
                detected.get("area")
                or detected.get("city")
                or (detected.get("latitude") is not None and detected.get("longitude") is not None)
            ):
                payload = {
                    "outlet_label": "",
                    "area": str(detected.get("area") or ""),
                    "city": str(detected.get("city") or ""),
                    "state": str(detected.get("state") or ""),
                    "pincode": str(detected.get("pincode") or ""),
                    "full_address": str(detected.get("full_address") or ""),
                    "latitude": detected.get("latitude"),
                    "longitude": detected.get("longitude"),
                    "accuracy_m": detected.get("accuracy_m"),
                    "source": src,
                    "is_custom_pinned": False,
                }
                st.session_state["last_detected_gps"] = payload
                try:
                    saved = save_outlet_location(payload)
                    st.session_state["outlet_location"] = saved
                    outlet = saved
                except MenuAPIError:
                    pass

    return outlet


def build_hero_location_pin_html(outlet: Optional[dict[str, Any]]) -> str:
    """Build the clickable Location Pin pill rendered directly below 'The Culinary Hub'."""
    data = outlet or {}
    display_label = str(data.get("display_label") or "Detecting exact outlet location...").strip()
    coords_label = str(data.get("coordinates_label") or "").strip()
    maps_url = str(data.get("maps_url") or "https://www.google.com/maps").strip()
    full_address = str(data.get("full_address") or display_label).strip()
    source = str(data.get("source") or "default").strip().lower()
    is_custom = bool(data.get("is_custom_pinned"))
    accuracy_m = data.get("accuracy_m")

    dot_class = "hero-loc-dot hero-loc-dot-live" if source == "gps" else "hero-loc-dot"

    if is_custom:
        meta_text = f"Outlet Pin • {coords_label}" if coords_label else "Verified Outlet"
    elif source == "gps":
        if isinstance(accuracy_m, (int, float)) and accuracy_m > 0:
            meta_text = f"Exact Pin • ~{int(round(accuracy_m))}m"
        elif coords_label:
            meta_text = f"Exact Pin • {coords_label}"
        else:
            meta_text = "Exact GPS Pin"
    elif source == "network":
        meta_text = f"Area Pin • {coords_label}" if coords_label else "Area Pin"
    else:
        meta_text = "Pinpointing Outlet"

    tooltip = f"Open exact outlet pinpoint on Google Maps — {full_address}"
    if coords_label:
        tooltip = f"{tooltip} ({coords_label})"

    return (
        '<div class="hero-location-row">'
        f'<a class="hero-location-pin" href="{html.escape(maps_url, quote=True)}" '
        f'target="_blank" rel="noopener noreferrer" title="{html.escape(tooltip, quote=True)}">'
        f'<span class="{dot_class}"></span>'
        f'<span class="hero-loc-icon">{svg_location_pin(14, "#fde68a")}</span>'
        f'<span class="hero-loc-text">{html.escape(display_label)}</span>'
        f'<span class="hero-loc-meta">{html.escape(meta_text)}</span>'
        f'<span class="hero-loc-ext">{svg_external_link(11, "#fde68a")}</span>'
        "</a>"
        "</div>"
    )
