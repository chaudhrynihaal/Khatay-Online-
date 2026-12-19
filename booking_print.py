"""
booking_print.py - printable booking documents (Purchase bookings and Sale
bookings alike):
  * Booking confirmation: the Purchase Order (PO) or the Sale Order
  * Pending bookings overview: every party's pending bookings on one page
  * Booking ledger: the booking, each purchase/sale against it, the balance
All carry the company details and, when one is set, the company watermark
(they are built through voucher_print._build_pdf).
"""
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Image, Paragraph, Spacer, Table, TableStyle

import db
import settings
import voucher_print as vp

_styles = getSampleStyleSheet()


def _money(v, dec=2):
    return f"{(v or 0):,.{dec}f}"


def _header(title, subtitle=""):
    theme = vp._get_theme_colors()
    primary = colors.HexColor(theme["primary_dark"])
    flow = []
    logo = vp._get_logo_path()
    name = Paragraph(f"<b>{vp._get_company_name()}</b>", ParagraphStyle("co", fontSize=15, textColor=primary))
    addr = vp._get_warehouse_address()
    left = [name] + ([Paragraph(addr, ParagraphStyle("ad", fontSize=8.5, textColor=colors.grey))] if addr else [])
    cells = [[Image(logo, width=18 * mm, height=18 * mm, kind="proportional") if logo else "", left]]
    t = Table(cells, colWidths=[22 * mm, None])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    flow += [t, Spacer(1, 3 * mm), HRFlowable(width="100%", color=primary, thickness=1.4), Spacer(1, 3 * mm),
             Paragraph(f"<b>{title}</b>", ParagraphStyle("ti", fontSize=17, textColor=primary, alignment=TA_CENTER))]
    if subtitle:
        flow.append(Paragraph(subtitle, ParagraphStyle("su", fontSize=9, textColor=colors.grey, alignment=TA_CENTER)))
    flow.append(Spacer(1, 4 * mm))
    return flow, primary


def _out(name):
    return os.path.join(vp._default_output_dir(), name)


def _gst_text(gst):
    return f"GST: Rs. {_money(gst)}" if gst else "No GST (cash contract)"


def _kv_table(rows, primary, width):
    t = Table(rows, colWidths=[width * 0.32, width * 0.68])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 10), ("TEXTCOLOR", (0, 0), (0, -1), primary), ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#dddddd")),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def generate_booking_confirmation_pdf(booking_id):
    b = db.get_booking(booking_id)
    if not b:
        raise ValueError("Booking not found")
    sale = b["voucher_type"] == "SALE"
    title = "SALE ORDER" if sale else "PURCHASE ORDER (PO)"
    flow, primary = _header(title, "Sale Booking Confirmation" if sale else "Purchase Booking Confirmation")
    width = A4[0] - 36 * mm
    base = b["qty"] * b["rate"]
    gst = b["gst_amount"] or 0.0
    rows = [
        ["Booking No.", b["booking_display"]], ["Booking date", b["date"]],
        ["Customer" if sale else "Supplier", b["party_name"] or "-"],
        ["Item / Quality", b["item_name"] or "-"],
        ["Booked quantity", f"{b['qty']:g}"], ["Rate", _money(b["rate"])],
        ["Amount (before GST)", _money(base)], ["GST", _gst_text(gst)],
        ["Total amount", _money(base + gst)],
        ["Credit days", str(b["credit_days"] or 0)],
        ["Broker", b["broker_name"] or "Direct deal (no broker)"],
        ["Delivery terms", b["delivery_terms"] or "-"],
    ]
    flow.append(_kv_table(rows, primary, width))
    flow += [Spacer(1, 22 * mm)]
    sig = Table([["_______________________", "_______________________"],
                 ["Authorised signature (Company)", "Customer signature" if sale else "Supplier signature"]], colWidths=[width / 2] * 2)
    sig.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    flow += [sig, Spacer(1, 6 * mm),
             Paragraph(f"Generated on {datetime.now().strftime('%d-%b-%Y %I:%M %p')} - {b['booking_display']}",
                       ParagraphStyle("ft", fontSize=7, textColor=colors.grey))]
    return vp._build_pdf(_out(f"{b['booking_display']}_{'SaleOrder' if sale else 'PurchaseOrder'}.pdf"), flow, margins=(15, 15, 18, 18))


def generate_booking_ledger_pdf(booking_id):
    led = db.get_booking_ledger(booking_id)
    if not led:
        raise ValueError("Booking not found")
    b, deliveries = led["booking"], led["deliveries"]
    sale = b["voucher_type"] == "SALE"
    flow, primary = _header(f"BOOKING LEDGER - {b['booking_display']}", ("Sale" if sale else "Purchase") + " booking")
    width = A4[0] - 30 * mm
    gst = b["gst_amount"] or 0.0
    rows = [["Booking date", b["date"]], ["Booking rate", _money(b["rate"])], ["Booked quantity", f"{b['qty']:g}"],
            ["Customer" if sale else "Supplier", b["party_name"] or "-"], ["Item / Quality", b["item_name"] or "-"],
            ["GST", _gst_text(gst)], ["Credit days", str(b["credit_days"] or 0)],
            ["Broker", b["broker_name"] or "Direct deal (no broker)"], ["Status", b["status"]]]
    flow.append(_kv_table(rows, primary, width))
    flow.append(Spacer(1, 6 * mm))
    cell = ParagraphStyle("c", fontSize=8.5, leading=10)
    data = [["Date", "Reference", "Party", "Qty", "Rate", "GST", "Balance"]]
    for d in deliveries:
        data.append([d["date"], Paragraph(f"{d['voucher_display']}" + (f" / {d['do_no']}" if d["do_no"] else ""), cell),
                     Paragraph(d["party_name"] or "", cell), f"{d['qty']:g}", _money(d["rate"]),
                     _money(d["gst_amount"]) if d["gst_amount"] else "-", f"{d['balance']:g}"])
    if not deliveries:
        data.append(["", "No purchases/sales against this booking yet", "", "", "", "", f"{b['qty']:g}"])
    data.append(["", "", "", "", "", "Pending balance", f"{led['booking']['pending_qty']:g}"])
    t = Table(data, colWidths=[22 * mm, 40 * mm, 38 * mm, 18 * mm, 22 * mm, 20 * mm, 22 * mm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), primary), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
                           ("LINEBELOW", (0, 1), (-1, -2), 0.3, colors.HexColor("#dddddd")),
                           ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (0, -1), (-1, -1), 0.8, primary),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    flow += [t, Spacer(1, 5 * mm), Paragraph(f"Generated on {datetime.now().strftime('%d-%b-%Y %I:%M %p')}",
                                              ParagraphStyle("ft", fontSize=7, textColor=colors.grey))]
    return vp._build_pdf(_out(f"{b['booking_display']}_BookingLedger.pdf"), flow, margins=(15, 15, 15, 15))


def generate_pending_overview_pdf(voucher_type="SALE"):
    ov = db.get_pending_bookings_overview(voucher_type)
    sale = voucher_type == "SALE"
    flow, primary = _header(("SALE" if sale else "PURCHASE") + " BOOKINGS - PENDING OVERVIEW",
                            f"{ov['total_bookings']} open bookings | total pending quantity {ov['total_pending']:g} | {datetime.now().strftime('%d-%b-%Y')}")
    cell = ParagraphStyle("c", fontSize=8.5, leading=10)
    boldp = ParagraphStyle("b", fontSize=9.5, leading=11, fontName="Helvetica-Bold", textColor=primary)
    data = [["Party / Booking", "Bookings", "Rate", "Pending qty"]]
    style = [("BACKGROUND", (0, 0), (-1, 0), primary), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
             ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for g in ov["parties"]:
        r = len(data)
        data.append([Paragraph(g["party_name"] or "-", boldp), str(g["count"]), g["rate_text"], f"{g['pending_qty']:g}"])
        style += [("BACKGROUND", (0, r), (-1, r), colors.HexColor("#eef2ff")), ("FONTNAME", (1, r), (-1, r), "Helvetica-Bold")]
        for b in g["bookings"]:
            gst = f" | GST {_money(b['gst_amount'])}" if b["gst_amount"] else ""
            brk = f" | Broker: {b['broker_name']}" if b["broker_name"] else ""
            data.append([Paragraph(f"&nbsp;&nbsp;{b['booking_display']} - {b['date']} - {b['item_name'] or ''} "
                                   f"({b['qty']:g} booked, {b['delivered_qty']:g} done, {b['credit_days'] or 0}d credit{gst}{brk})", cell),
                         "", _money(b["rate"]), f"{b['remaining_qty']:g}"])
    data.append(["TOTAL PENDING", str(ov["total_bookings"]), "", f"{ov['total_pending']:g}"])
    style += [("FONTNAME", (0, len(data) - 1), (-1, len(data) - 1), "Helvetica-Bold"), ("LINEABOVE", (0, len(data) - 1), (-1, len(data) - 1), 0.9, primary)]
    t = Table(data, colWidths=[110 * mm, 22 * mm, 30 * mm, 28 * mm], repeatRows=1)
    t.setStyle(TableStyle(style))
    flow.append(t)
    return vp._build_pdf(_out(f"PendingBookings_{voucher_type}.pdf"), flow, margins=(15, 15, 10, 10))
