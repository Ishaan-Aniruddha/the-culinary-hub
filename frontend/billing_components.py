"""Guest Self-Service GST Bill, Scannable QR Payment, 30s Auto-Settlement Timer & Printable Paid Receipt."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from io import BytesIO
from typing import Any

import qrcode
import streamlit as st

from frontend.icons import svg_check_circle
from frontend.menu_components import format_price


@lru_cache(maxsize=64)
def generate_payment_qr_data_uri(upi_payload: str) -> str:
    """Generate a crisp scannable ISO-18004 QR code PNG encoded as a Base64 data URI."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(upi_payload or "upi://pay?pa=theculinaryhub@upi&pn=The%20Culinary%20Hub&cu=INR")
    qr.make(fit=True)
    img = qr.make_image(fill_color="#291711", back_color="#fffdf9").convert("RGB")
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_payment_badge_html(payment_status: str) -> str:
    status_clean = str(payment_status or "Unpaid").strip()
    low = status_clean.lower()
    if low == "paid":
        cls = "pay-pill pay-paid"
        label = "PAID"
    elif "qr" in low or "pending" in low:
        cls = "pay-pill pay-pending-qr"
        label = "Awaiting QR Payment"
    else:
        cls = "pay-pill pay-unpaid"
        label = "Unpaid"
    return f'<span class="{cls}">{html.escape(label)}</span>'


def _build_bill_items_table_html(order: dict[str, Any]) -> str:
    rows: list[str] = []
    for item in order.get("items", []):
        if item.get("status") == "Cancelled":
            continue
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(item['name']))}</td>"
            f"<td class='num-col'>{int(item['quantity'])}</td>"
            f"<td class='num-col'>{html.escape(format_price(float(item['unit_price'])))}</td>"
            f"<td class='num-col'><strong>{html.escape(format_price(float(item['line_total'])))}</strong></td>"
            "</tr>"
        )
    return (
        '<table class="order-items-table">'
        "<thead><tr><th>Item</th><th class='num-col'>Qty</th><th class='num-col'>Rate</th><th class='num-col'>Amount</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
    )


def build_tax_bill_html(order: dict[str, Any], outlet_label: str = "") -> str:
    """Render the GST-only Tax Invoice / Bill shown right after Guest clicks Generate Bill."""
    bill_no = html.escape(str(order.get("bill_number") or f"TCH-BILL-{order['id']}"))
    oid = html.escape(str(order["id"]))
    table_no = html.escape(str(order.get("table_number") or ""))
    guest_name = html.escape(str(order.get("guest_name") or ""))
    bill_time = html.escape(str(order.get("bill_generated_at") or order.get("updated_at") or "")[:19].replace("T", " "))
    outlet_line = html.escape(outlet_label) if outlet_label and "Detecting" not in outlet_label else "Fine Dining Outlet"

    subtotal = float(order.get("subtotal", order.get("total_amount", 0.0)))
    gst_rate = float(order.get("gst_rate", 5.0))
    half_gst = round(gst_rate / 2.0, 2)
    gst_amount = float(order.get("gst_amount", round(subtotal * gst_rate / 100.0, 2)))
    grand_total = float(order.get("grand_total", round(subtotal + gst_amount, 2)))
    pay_badge = build_payment_badge_html(str(order.get("payment_status") or "Unpaid"))

    return (
        '<div class="bill-sheet">'
        '  <div class="bill-brand-head">'
        '    <div class="bill-brand-title">The Culinary Hub &mdash; Tax Bill</div>'
        f'    <div class="bill-brand-sub">{outlet_line}</div>'
        "  </div>"
        '  <div class="bill-meta-grid">'
        f"    <div><strong>Bill No:</strong> {bill_no} &nbsp;&bull;&nbsp; <strong>Order:</strong> {oid}</div>"
        f"    <div>{pay_badge}</div>"
        "  </div>"
        '  <div class="bill-meta-grid">'
        f"    <div><strong>Guest:</strong> {guest_name} &nbsp;&bull;&nbsp; <strong>Table:</strong> {table_no}</div>"
        f"    <div><strong>Date (UTC):</strong> {bill_time}</div>"
        "  </div>"
        f"  {_build_bill_items_table_html(order)}"
        '  <div class="bill-summary-box">'
        f'    <div class="bill-summary-line"><span>Subtotal</span><span>{html.escape(format_price(subtotal))}</span></div>'
        f'    <div class="bill-summary-line"><span>GST ({gst_rate:g}% &mdash; CGST {half_gst:g}% + SGST {half_gst:g}%)</span><span>{html.escape(format_price(gst_amount))}</span></div>'
        f'    <div class="bill-summary-grand"><span>Grand Total Payable</span><span>{html.escape(format_price(grand_total))}</span></div>'
        "  </div>"
        "</div>"
    )


def build_qr_payment_panel_html(order: dict[str, Any]) -> str:
    """Render the scannable QR code payment panel with amount & bill details."""
    bill_no = html.escape(str(order.get("bill_number") or ""))
    grand_total = float(order.get("grand_total", order.get("total_amount", 0.0)))
    remaining = int(order.get("payment_remaining_seconds", 30))
    qr_src = generate_payment_qr_data_uri(str(order.get("upi_payload") or ""))

    return (
        '<div class="qr-pay-box">'
        '  <div class="qr-pay-title">Scan QR Code to Pay</div>'
        f'  <div class="qr-pay-amount">{html.escape(format_price(grand_total))}</div>'
        f'  <img class="qr-pay-img" src="{qr_src}" alt="Payment QR Code for {bill_no}" />'
        f'  <div class="qr-pay-meta"><strong>Bill:</strong> {bill_no} &nbsp;&bull;&nbsp; UPI / Scan &amp; Pay</div>'
        f'  <div class="qr-pay-meta" style="margin-top:0.25rem;">Auto-verifying payment &mdash; updating to <strong>PAID</strong> receipt in ~<strong>{remaining}s</strong>...</div>'
        "</div>"
    )


def build_paid_receipt_html(order: dict[str, Any], outlet_label: str = "") -> str:
    """Render the celebratory thank-you banner + official PAID receipt card."""
    receipt_no = html.escape(str(order.get("receipt_number") or f"TCH-RCPT-{order['id']}"))
    bill_no = html.escape(str(order.get("bill_number") or f"TCH-BILL-{order['id']}"))
    oid = html.escape(str(order["id"]))
    table_no = html.escape(str(order.get("table_number") or ""))
    guest_name = html.escape(str(order.get("guest_name") or ""))
    paid_time = html.escape(str(order.get("paid_at") or order.get("updated_at") or "")[:19].replace("T", " "))
    outlet_line = html.escape(outlet_label) if outlet_label and "Detecting" not in outlet_label else "Fine Dining Outlet"

    subtotal = float(order.get("subtotal", order.get("total_amount", 0.0)))
    gst_rate = float(order.get("gst_rate", 5.0))
    half_gst = round(gst_rate / 2.0, 2)
    gst_amount = float(order.get("gst_amount", round(subtotal * gst_rate / 100.0, 2)))
    grand_total = float(order.get("grand_total", round(subtotal + gst_amount, 2)))

    return (
        '<div class="paid-thanks-banner">'
        f'  <div class="paid-thanks-title">{svg_check_circle(18, "#dcfce7")} &nbsp;Thanks for coming! Please print your receipt.</div>'
        '  <div class="paid-thanks-sub">Payment confirmed &bull; Your official tax receipt is ready below.</div>'
        "</div>"
        '<div class="bill-sheet bill-sheet-paid">'
        '  <div class="bill-brand-head">'
        '    <div class="bill-brand-title">The Culinary Hub &mdash; Official Receipt</div>'
        f'    <div class="bill-brand-sub">{outlet_line}</div>'
        '    <div style="margin-top:0.42rem;"><span class="paid-stamp">PAID</span></div>'
        "  </div>"
        '  <div class="bill-meta-grid">'
        f"    <div><strong>Receipt No:</strong> {receipt_no} &nbsp;&bull;&nbsp; <strong>Bill No:</strong> {bill_no}</div>"
        f"    <div><strong>Order:</strong> {oid} &nbsp;&bull;&nbsp; <strong>Status:</strong> PAID</div>"
        "  </div>"
        '  <div class="bill-meta-grid">'
        f"    <div><strong>Guest:</strong> {guest_name} &nbsp;&bull;&nbsp; <strong>Table:</strong> {table_no}</div>"
        f"    <div><strong>Paid At (UTC):</strong> {paid_time}</div>"
        "  </div>"
        f"  {_build_bill_items_table_html(order)}"
        '  <div class="bill-summary-box">'
        f'    <div class="bill-summary-line"><span>Subtotal</span><span>{html.escape(format_price(subtotal))}</span></div>'
        f'    <div class="bill-summary-line"><span>GST ({gst_rate:g}% &mdash; CGST {half_gst:g}% + SGST {half_gst:g}%)</span><span>{html.escape(format_price(gst_amount))}</span></div>'
        f'    <div class="bill-summary-grand"><span>Total Paid (PAID)</span><span>{html.escape(format_price(grand_total))}</span></div>'
        "  </div>"
        "</div>"
    )


def build_printable_receipt_document(order: dict[str, Any], outlet_label: str = "") -> str:
    """Build a standalone self-contained HTML receipt file ready for browser printing or download."""
    receipt_no = html.escape(str(order.get("receipt_number") or f"TCH-RCPT-{order['id']}"))
    bill_no = html.escape(str(order.get("bill_number") or f"TCH-BILL-{order['id']}"))
    oid = html.escape(str(order["id"]))
    table_no = html.escape(str(order.get("table_number") or ""))
    guest_name = html.escape(str(order.get("guest_name") or ""))
    paid_time = html.escape(str(order.get("paid_at") or order.get("updated_at") or "")[:19].replace("T", " "))
    outlet_line = html.escape(outlet_label) if outlet_label and "Detecting" not in outlet_label else "Fine Dining Outlet"

    subtotal = float(order.get("subtotal", order.get("total_amount", 0.0)))
    gst_rate = float(order.get("gst_rate", 5.0))
    half_gst = round(gst_rate / 2.0, 2)
    gst_amount = float(order.get("gst_amount", round(subtotal * gst_rate / 100.0, 2)))
    grand_total = float(order.get("grand_total", round(subtotal + gst_amount, 2)))

    rows_html = []
    for item in order.get("items", []):
        if item.get("status") == "Cancelled":
            continue
        rows_html.append(
            f"<tr><td>{html.escape(str(item['name']))}</td>"
            f"<td class='r'>{int(item['quantity'])}</td>"
            f"<td class='r'>{html.escape(format_price(float(item['unit_price'])))}</td>"
            f"<td class='r'><strong>{html.escape(format_price(float(item['line_total'])))}</strong></td></tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>The Culinary Hub — Receipt {receipt_no}</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f6f1ea; color: #1f2937; margin: 0; padding: 24px; }}
  .receipt {{ max-width: 520px; margin: 0 auto; background: #fffdf9; border: 1.5px solid #d4bfa4; border-radius: 12px; padding: 24px 28px; box-shadow: 0 8px 24px rgba(0,0,0,0.08); }}
  .head {{ text-align: center; border-bottom: 2px double #d4bfa4; padding-bottom: 12px; margin-bottom: 14px; }}
  .head h1 {{ font-family: Georgia, serif; margin: 0; font-size: 24px; color: #291711; }}
  .head p {{ margin: 4px 0 0 0; font-size: 13px; color: #57534e; }}
  .paid {{ display: inline-block; margin-top: 8px; padding: 3px 14px; border: 2px solid #15803d; border-radius: 6px; color: #15803d; background: #dcfce7; font-weight: 800; letter-spacing: 0.14em; font-size: 13px; }}
  .meta {{ font-size: 13px; line-height: 1.65; margin-bottom: 12px; color: #44403c; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; margin: 10px 0; }}
  th {{ text-align: left; border-bottom: 1px solid #d4bfa4; padding: 6px 4px; font-size: 11px; text-transform: uppercase; color: #78716c; }}
  td {{ border-bottom: 1px dotted #e4d8c8; padding: 7px 4px; }}
  .r {{ text-align: right; white-space: nowrap; }}
  .totals {{ border-top: 1px dashed #d4bfa4; margin-top: 10px; padding-top: 10px; font-size: 14px; }}
  .row {{ display: flex; justify-content: space-between; margin: 4px 0; }}
  .grand {{ font-size: 17px; font-weight: 800; color: #9a3412; border-top: 1.5px solid #d4bfa4; margin-top: 8px; padding-top: 8px; }}
  .thanks {{ text-align: center; margin-top: 16px; font-weight: 600; color: #15803d; font-size: 14px; }}
  .print-btn {{ display: block; width: 100%; margin-top: 16px; padding: 10px; background: #9a3412; color: #fff; border: none; border-radius: 8px; font-size: 14px; font-weight: 700; cursor: pointer; }}
  @media print {{ body {{ background: #fff; padding: 0; }} .receipt {{ box-shadow: none; border: none; }} .print-btn {{ display: none; }} }}
</style>
</head>
<body>
  <div class="receipt">
    <div class="head">
      <h1>The Culinary Hub</h1>
      <p>{outlet_line}</p>
      <div class="paid">PAID</div>
    </div>
    <div class="meta">
      <div><strong>Receipt No:</strong> {receipt_no} &nbsp;|&nbsp; <strong>Bill No:</strong> {bill_no}</div>
      <div><strong>Order ID:</strong> {oid} &nbsp;|&nbsp; <strong>Status:</strong> Completed (PAID)</div>
      <div><strong>Guest:</strong> {guest_name} &nbsp;|&nbsp; <strong>Table:</strong> {table_no}</div>
      <div><strong>Paid At (UTC):</strong> {paid_time}</div>
    </div>
    <table>
      <thead><tr><th>Item</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Amount</th></tr></thead>
      <tbody>{"".join(rows_html)}</tbody>
    </table>
    <div class="totals">
      <div class="row"><span>Subtotal</span><span>{html.escape(format_price(subtotal))}</span></div>
      <div class="row"><span>GST ({gst_rate:g}% — CGST {half_gst:g}% + SGST {half_gst:g}%)</span><span>{html.escape(format_price(gst_amount))}</span></div>
      <div class="row grand"><span>Total Paid</span><span>{html.escape(format_price(grand_total))}</span></div>
    </div>
    <div class="thanks">Thanks for coming! We hope to serve you again soon.</div>
    <button class="print-btn" onclick="window.print()">Print Receipt</button>
  </div>
</body>
</html>"""


_QR_TIMER_CSS = """
.qr-timer-wrap {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #fff7ed;
    border: 1px solid #fed7aa;
    border-radius: 10px;
    padding: 8px 12px;
    text-align: center;
}
.qr-timer-label {
    font-size: 13px;
    font-weight: 700;
    color: #9a3412;
    margin-bottom: 6px;
}
.qr-timer-track {
    width: 100%;
    height: 7px;
    border-radius: 999px;
    background: #ffedd5;
    overflow: hidden;
}
.qr-timer-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #f59e0b 0%, #15803d 100%);
    transition: width 0.85s linear;
}
"""

_QR_TIMER_HTML = """
<div class="qr-timer-wrap">
  <div class="qr-timer-label" id="tch-qr-countdown">Confirming payment...</div>
  <div class="qr-timer-track"><div class="qr-timer-fill" id="tch-qr-bar" style="width: 0%;"></div></div>
</div>
"""

_QR_TIMER_JS = """
export default function(component) {
    const { data, parentElement, setTriggerValue } = component;
    const orderId = String((data && data.order_id) || "");
    const confirmAtMs = Number((data && data.confirm_at_ms) || 0);
    const totalSec = Math.max(1, Number((data && data.total_seconds) || 30));

    const labelEl = parentElement.querySelector("#tch-qr-countdown");
    const barEl = parentElement.querySelector("#tch-qr-bar");
    let fired = false;

    function tick() {
        const now = Date.now();
        const remainingMs = Math.max(0, confirmAtMs - now);
        const remainingSec = Math.ceil(remainingMs / 1000);
        const elapsedPct = Math.min(100, Math.max(0, ((totalSec * 1000 - remainingMs) / (totalSec * 1000)) * 100));

        if (barEl) barEl.style.width = elapsedPct.toFixed(1) + "%";
        if (remainingMs <= 0) {
            if (labelEl) labelEl.textContent = "Payment confirmed! Generating PAID receipt...";
            if (!fired) {
                fired = true;
                setTriggerValue("settled", { order_id: orderId, at: now });
            }
            return true;
        }
        if (labelEl) {
            labelEl.textContent = "Waiting for QR payment confirmation (" + remainingSec + "s remaining)...";
        }
        return false;
    }

    if (tick()) return;
    const interval = setInterval(() => {
        if (tick()) {
            clearInterval(interval);
        }
    }, 500);

    return () => clearInterval(interval);
}
"""

_QR_TIMER_COMPONENT = st.components.v2.component(
    name="the_culinary_hub.qr_payment_timer",
    html=_QR_TIMER_HTML,
    css=_QR_TIMER_CSS,
    js=_QR_TIMER_JS,
    isolate_styles=True,
)


_PRINT_BTN_CSS = """
.tch-print-btn {
    width: 100%;
    padding: 0.56rem 1rem;
    border-radius: 10px;
    border: 1.5px solid #15803d;
    background: linear-gradient(135deg, #15803d 0%, #166534 100%);
    color: #ffffff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 0.9rem;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.tch-print-btn:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 14px rgba(21, 128, 61, 0.25);
}
"""

_PRINT_BTN_HTML = """
<button type="button" class="tch-print-btn" id="tch-print-receipt-btn">
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <polyline points="6 9 6 2 18 2 18 9"></polyline>
    <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path>
    <rect x="6" y="14" width="12" height="8"></rect>
  </svg>
  <span>Print Receipt</span>
</button>
"""

_PRINT_BTN_JS = """
export default function(component) {
    const { data, parentElement } = component;
    const btn = parentElement.querySelector("#tch-print-receipt-btn");
    if (!btn) return;
    btn.onclick = () => {
        const docHtml = String((data && data.receipt_html) || "");
        if (!docHtml) return;
        const win = window.open("", "_blank", "width=620,height=780");
        if (win) {
            win.document.open();
            win.document.write(docHtml);
            win.document.close();
            setTimeout(() => { try { win.focus(); win.print(); } catch (_e) {} }, 250);
        } else {
            window.print();
        }
    };
}
"""

_PRINT_RECEIPT_COMPONENT = st.components.v2.component(
    name="the_culinary_hub.print_receipt_button",
    html=_PRINT_BTN_HTML,
    css=_PRINT_BTN_CSS,
    js=_PRINT_BTN_JS,
    isolate_styles=True,
)


def _noop_settled() -> None:
    return None


def mount_qr_countdown_timer(order: dict[str, Any]) -> bool:
    """Mount the live 30-second QR payment countdown bar; returns True when timer completes."""
    confirm_at = order.get("payment_confirm_at")
    if confirm_at is None:
        return False
    res = _QR_TIMER_COMPONENT(
        key=f"qr_timer_{order['id']}",
        data={
            "order_id": str(order["id"]),
            "confirm_at_ms": int(float(confirm_at) * 1000),
            "total_seconds": 30,
        },
        on_settled_change=_noop_settled,
    )
    settled = res.get("settled") if res else None
    return isinstance(settled, dict) and settled.get("order_id") == str(order["id"])


def render_print_receipt_button(receipt_html_doc: str, order_id: str) -> None:
    """Render a 1-click browser Print Receipt button opening a clean print-only dialog."""
    _PRINT_RECEIPT_COMPONENT(
        key=f"print_rcpt_btn_{order_id}",
        data={"receipt_html": receipt_html_doc},
    )
