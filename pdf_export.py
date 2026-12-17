"""
pdf_export.py
--------------
PDF generation for ULTRA ERP.

This file assumes the project layout described in the ULTRA ERP reference
document:

    db.py        -> exposes get_connection() returning a sqlite3.Connection
                     to ultra_erp.db
    settings.py  -> exposes get_company_name() returning the company name
                     string to print on report headers

If your actual db.py / settings.py use different function names, just
adjust the two lines under "PROJECT HOOKS" below - everything else in
this file is self-contained.

WHAT THIS FILE ADDS
--------------------
Printable (PDF) versions of every report in reports_form.py:

    generate_cash_book_pdf(date_from, date_to, output_path=None)
    generate_party_ledger_pdf(party_id, date_from=None, date_to=None, output_path=None)
    generate_receivable_payable_pdf(as_of_date=None, output_path=None)
    generate_trial_balance_pdf(output_path=None)
    generate_stock_report_pdf(output_path=None)

Each function returns the path to the generated PDF file. If output_path
is not given, a sensible default filename is built and the file is placed
next to ultra_erp.db (same folder db.py resolves).

For per-transaction printable vouchers (Sale/Purchase D.O., Receipt,
Payment/Cash Voucher) see voucher_print.py - those are separate documents,
not part of a ledger, and are generated one-per-transaction.

INTEGRATION
-----------
In reports_form.py, each tab (Cash Book / Ledger / Balance Sheet / Stock)
should already have a "generate report" button. Add a second button next
to it, e.g.:

    import pdf_export

    def on_print_cash_book():
        path = pdf_export.generate_cash_book_pdf(date_from_var.get(), date_to_var.get())
        messagebox.showinfo("Saved", f"Cash Book PDF saved to:\\n{path}")
        os.startfile(path)   # Windows: opens the PDF in the default viewer
        # on Mac use: subprocess.run(["open", path])

    tk.Button(tab_cashbook, text="Print / Save PDF", command=on_print_cash_book).pack()
"""

import os
import sqlite3
from datetime import datetime, date as date_cls

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, BaseDocTemplate, PageTemplate, Frame,
    Table, TableStyle, Paragraph, Spacer, HRFlowable, KeepTogether
)

# ---------------------------------------------------------------------
# PROJECT HOOKS - adjust these two lines if your real module names differ
# ---------------------------------------------------------------------
try:
    import db as _db_module          # db.get_connection()
except ImportError:
    _db_module = None

try:
    import settings as _settings_module   # settings.get_company_name()
except ImportError:
    _settings_module = None

try:
    import ui_theme as _ui_theme
except ImportError:
    _ui_theme = None


def _get_connection():
    if _db_module is not None and hasattr(_db_module, "get_connection"):
        return _db_module.get_connection()
    # fallback: look for ultra_erp.db next to this file
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ultra_erp.db")
    return sqlite3.connect(db_path)


def _get_company_name():
    if _settings_module is not None and hasattr(_settings_module, "get_company_name"):
        return _settings_module.get_company_name()
    return "Company Name"


def _get_theme_colors():
    if _ui_theme is not None:
        try:
            return _ui_theme.get_colors()
        except Exception:
            pass
    return {"primary": "#2563eb", "primary_dark": "#1e40af", "light": "#eff6ff"}


def _format_voucher_no(voucher_type, voucher_no):
    if _db_module is not None and hasattr(_db_module, "format_voucher_no"):
        return _db_module.format_voucher_no(voucher_type, voucher_no)
    prefix = {"SALE": "INV", "PURCHASE": "PINV", "RECEIPT": "RCPT", "PAYMENT": "PAY"}.get(voucher_type, "V")
    return f"{prefix}-{(voucher_no or 0):06d}"


def _default_output_dir():
    if _db_module is not None and hasattr(_db_module, "get_active_db_path"):
        return os.path.dirname(os.path.abspath(_db_module.get_active_db_path()))
    return os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------
# shared formatting helpers
# ---------------------------------------------------------------------
def fmt_amount(value):
    if value is None:
        value = 0
    return f"{value:,.2f}"


def fmt_date(value):
    if not value:
        return ""
    return str(value)


styles = getSampleStyleSheet()
TITLE_STYLE = ParagraphStyle(
    "TitleStyle", parent=styles["Title"], fontSize=15, spaceAfter=2, alignment=TA_CENTER
)
SUB_STYLE = ParagraphStyle(
    "SubStyle", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER, textColor=colors.grey
)
SECTION_STYLE = ParagraphStyle(
    "SectionStyle", parent=styles["Heading2"], fontSize=11, spaceBefore=10, spaceAfter=4
)
SMALL_RIGHT = ParagraphStyle("SmallRight", parent=styles["Normal"], fontSize=9, alignment=TA_RIGHT)


def _header_flowables(report_title, subtitle=None):
    flow = [
        Paragraph(_get_company_name(), TITLE_STYLE),
        Paragraph(report_title, ParagraphStyle("RT", parent=styles["Heading2"], alignment=TA_CENTER, spaceAfter=2)),
    ]
    if subtitle:
        flow.append(Paragraph(subtitle, SUB_STYLE))
    flow.append(Spacer(1, 4 * mm))
    flow.append(HRFlowable(width="100%", color=colors.black, thickness=1))
    flow.append(Spacer(1, 3 * mm))
    return flow


def _footer_flowables():
    return [
        Spacer(1, 6 * mm),
        HRFlowable(width="100%", color=colors.grey, thickness=0.5),
        Paragraph(
            f"Generated on {datetime.now().strftime('%d-%b-%Y %I:%M %p')}",
            ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8, textColor=colors.grey),
        ),
    ]


def _build_pdf(output_path, flowables, landscape_mode=False):
    from reportlab.lib.pagesizes import landscape
    pagesize = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(
        output_path, pagesize=pagesize,
        topMargin=15 * mm, bottomMargin=15 * mm, leftMargin=15 * mm, rightMargin=15 * mm,
    )
    doc.build(flowables)
    return output_path


def _standard_table_style(header_bg=None):
    if header_bg is None:
        header_bg = colors.HexColor(_get_theme_colors()["primary_dark"])
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#bbbbbb")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f6fa")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])


def _elegant_table_style(accent=None):
    """A quieter alternative to _standard_table_style: no solid header
    fill, just a rule under the header row in the theme color, thin
    horizontal-only rules between rows (no vertical grid lines), and
    generous padding. Used for the ledgers and vouchers, which read
    better as clean statements than as boxed spreadsheets."""
    if accent is None:
        accent = colors.HexColor(_get_theme_colors()["primary_dark"])
    return TableStyle([
        ("TEXTCOLOR", (0, 0), (-1, 0), accent),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("LINEBELOW", (0, 0), (-1, 0), 1, accent),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, colors.HexColor("#e5e3df")),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ])


# =======================================================================
# 1. CASH BOOK (T-account: Debit left / Credit right)
# =======================================================================
def generate_cash_book_pdf(date_from, date_to, output_path=None):
    """
    Classic two-column T-account. Right side (Credit / money in):
    Opening Balance, Receipts, Capital Introduced. Left side (Debit /
    money out): Payments, Capital Withdrawn, Expense vouchers. Each
    entry carries its own reference (voucher) number. See
    db.get_cash_taccount() for the balancing logic.
    """
    if _db_module is None or not hasattr(_db_module, "get_cash_taccount"):
        raise RuntimeError("db.get_cash_taccount() not available - update db.py")

    t = _db_module.get_cash_taccount(date_from, date_to)

    flow = _header_flowables("Cash Book", f"{fmt_date(date_from)} to {fmt_date(date_to)}")

    cell_style = ParagraphStyle("cbcell", parent=styles["Normal"], fontSize=8)
    header_row = ["Ref #", "Date", "Account", "Remarks", "Amount"]

    debit_rows = [header_row] + [
        [e["ref"], fmt_date(e["date"]), Paragraph(e["party"], cell_style),
         Paragraph(e.get("remarks") or "", cell_style), fmt_amount(e["amount"])]
        for e in t["debit_entries"]
    ]
    debit_rows.append(["", "", "", "TOTAL", fmt_amount(t["total_debit"])])

    credit_rows = [header_row] + [
        [e["ref"], fmt_date(e["date"]), Paragraph(e["party"], cell_style),
         Paragraph(e.get("remarks") or "", cell_style), fmt_amount(e["amount"])]
        for e in t["credit_entries"]
    ]
    credit_rows.append(["", "", "", "TOTAL", fmt_amount(t["total_credit"])])

    # pad the shorter side with blank rows so both tables are the same
    # height and sit level with each other on the page
    while len(debit_rows) < len(credit_rows):
        debit_rows.insert(-1, ["", "", "", "", ""])
    while len(credit_rows) < len(debit_rows):
        credit_rows.insert(-1, ["", "", "", "", ""])

    col_w = [22 * mm, 16 * mm, 26 * mm, 26 * mm, 20 * mm]
    debit_tbl = Table(debit_rows, colWidths=col_w, repeatRows=1)
    debit_tbl.setStyle(_standard_table_style())
    debit_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (4, 1), (4, -1), "RIGHT"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
    ]))
    credit_tbl = Table(credit_rows, colWidths=col_w, repeatRows=1)
    credit_tbl.setStyle(_standard_table_style())
    credit_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (4, 1), (4, -1), "RIGHT"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
    ]))

    side_labels = Table(
        [[Paragraph("<b>BANAAM (money out)</b>", ParagraphStyle("DrLbl", parent=styles["Normal"], alignment=TA_CENTER)),
          Paragraph("<b>JAMA (money in)</b>", ParagraphStyle("CrLbl", parent=styles["Normal"], alignment=TA_CENTER))]],
        colWidths=[sum(col_w), sum(col_w)],
    )
    side_labels.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(_get_theme_colors()["light"])),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    flow.append(side_labels)
    flow.append(Spacer(1, 2 * mm))

    combined = Table([[debit_tbl, credit_tbl]], colWidths=[sum(col_w) + 2 * mm, sum(col_w) + 2 * mm])
    combined.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEAFTER", (0, 0), (0, 0), 1, colors.black),
        ("LEFTPADDING", (1, 0), (1, 0), 6),
    ]))
    flow.append(combined)

    flow.append(Spacer(1, 5 * mm))
    flow.append(Paragraph(
        f"Opening Balance: Rs. {fmt_amount(t['opening_balance'])}   |   "
        f"<b>Closing Balance: Rs. {fmt_amount(t['closing_balance'])}</b>",
        ParagraphStyle("CBTotals", parent=styles["Normal"], fontSize=10)))
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(
            _default_output_dir(), f"CashBook_{date_from}_to_{date_to}.pdf"
        )
    return _build_pdf(output_path, flow, landscape_mode=True)


# =======================================================================
# 2. PARTY LEDGER
# =======================================================================
LEDGER_TYPE_LABELS = {
    "SALE": "Sale", "PURCHASE": "Purchase", "RECEIPT": "Receipt", "PAYMENT": "Payment",
    "EXPENSE": "Expense", "CAPITAL_IN": "Capital In", "CAPITAL_OUT": "Capital Out",
    "CONTRA_DR": "Contra Banam", "CONTRA_CR": "Contra Jama",
}


def generate_party_ledger_pdf(party_id, date_from=None, date_to=None, output_path=None):
    """
    Prints the full running-balance ledger for one party (all voucher
    types affecting them: SALE, PURCHASE, RECEIPT, PAYMENT), optionally
    restricted to a date range. Opening balance is carried in as the
    starting row.
    """
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name, city, phone, ntn, stn, address, opening_balance, party_type FROM parties WHERE id = ?", (party_id,))
    party = cur.fetchone()
    if not party:
        conn.close()
        raise ValueError(f"Party id {party_id} not found")
    name, city, phone, ntn, stn, address, opening_balance, party_type = party

    query = """
        SELECT t.date, t.voucher_type, t.voucher_no, t.do_no, q.name, t.qty, t.amount, t.description
        FROM transactions t
        LEFT JOIN quality q ON q.id = t.quality_id
        WHERE t.party_id = ? AND t.voucher_type != 'BROKERAGE'
    """
    params = [party_id]
    if date_from and date_to:
        query += " AND t.date BETWEEN ? AND ?"
        params += [date_from, date_to]
    query += " ORDER BY t.date, t.id"
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()

    subtitle = f"{city or ''}"
    if date_from and date_to:
        subtitle += f" &nbsp;|&nbsp; {fmt_date(date_from)} to {fmt_date(date_to)}"
    flow = _header_flowables(f"Party Ledger — {name}", subtitle)

    info_lines = []
    if phone:
        info_lines.append(f"Phone: {phone}")
    if ntn:
        info_lines.append(f"NTN: {ntn}")
    if stn:
        info_lines.append(f"STN: {stn}")
    if address:
        info_lines.append(f"Address: {address}")
    if info_lines:
        flow.append(Paragraph(" &nbsp;&nbsp;|&nbsp;&nbsp; ".join(info_lines),
                               ParagraphStyle("Info", parent=styles["Normal"], fontSize=9)))
        flow.append(Spacer(1, 3 * mm))

    table_data = [["Date", "Reference", "Type", "D.O. #", "Item", "Qty", "Debit", "Credit", "Balance"]]
    ref_style = ParagraphStyle("LedgerRef", parent=styles["Normal"], fontSize=8, leading=9.5)
    balance = opening_balance or 0.0
    table_data.append(["Opening Balance", "", "", "", "", "", "", "", fmt_amount(balance)])

    total_debit = 0.0
    total_credit = 0.0

    for r in rows:
        t_date, v_type, voucher_no, do_no, item_name, qty, amount, desc = r
        amount = amount or 0
        ref = _format_voucher_no(v_type, voucher_no)
        # same sides as app.py's report_ledger() / db.get_trial_balance() -
        # covers GL accounts (Expense/Capital) too, not just ordinary
        # customers/suppliers
        if v_type in ("SALE", "PAYMENT", "CONTRA_DR", "EXPENSE", "CAPITAL_OUT"):
            debit, credit = amount, 0
            balance += amount
            total_debit += amount
        else:  # PURCHASE, RECEIPT, CONTRA_CR, CAPITAL_IN
            debit, credit = 0, amount
            balance -= amount
            total_credit += amount
        table_data.append([
            fmt_date(t_date), Paragraph(ref, ref_style), LEDGER_TYPE_LABELS.get(v_type, v_type),
            Paragraph(do_no or "-", ref_style), Paragraph(item_name or "-", ref_style),
            f"{qty:g}" if qty else "-",
            fmt_amount(debit) if debit else "", fmt_amount(credit) if credit else "",
            fmt_amount(balance),
        ])

    table_data.append(["", "", "", "", "", "TOTAL", fmt_amount(total_debit), fmt_amount(total_credit), fmt_amount(balance)])

    # Reference gets the widest text column so a full voucher/opening
    # reference fits without being cut off
    col_widths = [18 * mm, 30 * mm, 18 * mm, 16 * mm, 22 * mm, 12 * mm, 20 * mm, 20 * mm, 22 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(_standard_table_style())
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Oblique"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (5, 1), (8, -1), "RIGHT"),
        ("SPAN", (0, 1), (7, 1)),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
    ]))
    flow.append(tbl)

    status = "Receivable (owes you)" if balance > 0 else ("Payable (you owe)" if balance < 0 else "Settled")
    flow.append(Spacer(1, 4 * mm))
    flow.append(Paragraph(f"Closing status: <b>{status}</b> — Rs. {fmt_amount(abs(balance))}",
                           ParagraphStyle("Status", parent=styles["Normal"], fontSize=10)))
    flow.extend(_footer_flowables())

    if output_path is None:
        safe_name = "".join(ch for ch in name if ch.isalnum() or ch in " _-").strip().replace(" ", "_")
        output_path = os.path.join(_default_output_dir(), f"Ledger_{safe_name}_{party_id}.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 3. RECEIVABLE & PAYABLE (BALANCE SHEET)
# =======================================================================
def generate_receivable_payable_pdf(as_of_date=None, output_path=None):
    """
    Two-column report: parties with positive balance (Receivable) vs
    negative balance (Payable), as of a given date (defaults to today,
    i.e. all transactions).
    """
    if as_of_date is None:
        as_of_date = date_cls.today().isoformat()

    conn = _get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, opening_balance, party_type FROM parties WHERE is_gl = 0 ORDER BY name")
    parties = cur.fetchall()

    receivables, payables = [], []
    total_receivable, total_payable = 0.0, 0.0

    for party_id, name, opening_balance, party_type in parties:
        cur.execute(
            """
            SELECT voucher_type, SUM(amount) FROM transactions
            WHERE party_id = ? AND date <= ?
            GROUP BY voucher_type
            """,
            (party_id, as_of_date),
        )
        sums = {row[0]: (row[1] or 0) for row in cur.fetchall()}
        balance = (opening_balance or 0) + sums.get("SALE", 0) + sums.get("PAYMENT", 0) \
            - sums.get("PURCHASE", 0) - sums.get("RECEIPT", 0)
        if abs(balance) < 0.005:
            continue
        if balance > 0:
            receivables.append((name, balance))
            total_receivable += balance
        else:
            payables.append((name, -balance))
            total_payable += -balance
    conn.close()

    flow = _header_flowables("Receivable & Payable Statement", f"As of {fmt_date(as_of_date)}")

    max_len = max(len(receivables), len(payables), 1)
    receivables += [("", "")] * (max_len - len(receivables))
    payables += [("", "")] * (max_len - len(payables))

    table_data = [["Receivable (owes you)", "Amount", "Payable (you owe)", "Amount"]]
    for (rname, ramt), (pname, pamt) in zip(receivables, payables):
        table_data.append([
            rname, fmt_amount(ramt) if ramt != "" else "",
            pname, fmt_amount(pamt) if pamt != "" else "",
        ])
    table_data.append(["TOTAL", fmt_amount(total_receivable), "TOTAL", fmt_amount(total_payable)])

    col_widths = [55 * mm, 30 * mm, 55 * mm, 30 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(_standard_table_style())
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
    ]))
    flow.append(tbl)

    net = total_receivable - total_payable
    flow.append(Spacer(1, 4 * mm))
    flow.append(Paragraph(
        f"Net position: <b>{'Receivable' if net >= 0 else 'Payable'} of Rs. {fmt_amount(abs(net))}</b>",
        ParagraphStyle("Net", parent=styles["Normal"], fontSize=10)))
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), f"ReceivablePayable_{as_of_date}.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 4. TRIAL BALANCE (all-time, all parties)
# =======================================================================
def generate_trial_balance_pdf(output_path=None):
    rows, total_debit, total_credit = _db_module.get_trial_balance()

    table_data = [["Account", "Debit", "Credit", "Balance"]]
    for r in rows:
        table_data.append([r["name"], fmt_amount(r["debit"]), fmt_amount(r["credit"]), fmt_amount(r["balance"])])
    table_data.append(["TOTAL", fmt_amount(total_debit), fmt_amount(total_credit), fmt_amount(total_debit - total_credit)])

    flow = _header_flowables("Trial Balance", "All parties, all-time")
    col_widths = [55 * mm, 45 * mm, 45 * mm, 34 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(_standard_table_style())
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
    ]))
    flow.append(tbl)
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), "TrialBalance.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 4b. BALANCE SHEET (as of a given date)
# =======================================================================
def generate_balance_sheet_pdf(as_of_date=None, output_path=None):
    bs = _db_module.get_balance_sheet(as_of_date)

    table_data = [["Account", "Amount"]]
    section_rows = []  # row indices (into table_data) that are section/total headers

    def section(label):
        section_rows.append(len(table_data))
        table_data.append([label, ""])

    def line(label, amount, indent=True):
        table_data.append(["    " + label if indent else label, fmt_amount(amount)])

    def total(label, amount):
        section_rows.append(len(table_data))
        table_data.append([label, fmt_amount(amount)])

    section("ASSETS")
    line("Cash", bs["cash_balance"])
    for r in bs["receivables"]:
        line(f"Receivable — {r['name']}", r["amount"])
    line("Stock / Inventory", bs["stock_value"])
    total("TOTAL ASSETS", bs["total_assets"])

    section("LIABILITIES")
    if not bs["payables"]:
        line("(none)", 0)
    for p in bs["payables"]:
        line(f"Payable — {p['name']}", p["amount"])
    total("TOTAL LIABILITIES", bs["total_liabilities"])

    section("EQUITY")
    line("Capital Account", bs["capital"])
    line("Opening Balance Equity", bs["opening_balance_equity"])
    line("Retained Earnings", bs["retained_earnings"])
    total("TOTAL EQUITY", bs["total_equity"])

    total("TOTAL LIABILITIES + EQUITY", bs["total_liabilities_and_equity"])

    flow = _header_flowables("Balance Sheet", f"As of {bs['as_of_date']}")
    col_widths = [130 * mm, 40 * mm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(_get_theme_colors()["primary_dark"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#bbbbbb")),
    ]
    for idx in section_rows:
        style_cmds.append(("FONTNAME", (0, idx), (-1, idx), "Helvetica-Bold"))
        style_cmds.append(("LINEABOVE", (0, idx), (-1, idx), 0.75, colors.HexColor("#bbbbbb")))
    tbl.setStyle(TableStyle(style_cmds))
    flow.append(tbl)
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), "BalanceSheet.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 5. STOCK REPORT
# =======================================================================
def generate_stock_report_pdf(with_value=True, output_path=None):
    conn = _get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, city_area, opening_balance FROM quality ORDER BY name")
    items = cur.fetchall()

    if with_value:
        table_data = [["Item / Quality", "Area", "Closing Qty", "Purch. Rate (avg)", "Stock Value"]]
    else:
        table_data = [["Item / Quality", "Area", "Closing Qty"]]
    total_closing = 0.0
    total_value = 0.0

    for q_id, name, city_area, opening_balance in items:
        cur.execute(
            "SELECT voucher_type, SUM(qty) FROM transactions WHERE quality_id = ? GROUP BY voucher_type",
            (q_id,),
        )
        sums = {row[0]: (row[1] or 0) for row in cur.fetchall()}
        purchased = sums.get("PURCHASE", 0)
        sold = sums.get("SALE", 0)
        closing = (opening_balance or 0) + purchased - sold
        total_closing += closing
        if with_value:
            # same weighted-average rate the Stock report page and Excel
            # export use - not the raw (mostly unused) quality.purchase_rate
            # column, which only prices an item's opening stock
            rate = _db_module.get_weighted_avg_purchase_rate(q_id) if _db_module else 0.0
            value = closing * rate
            total_value += value
            table_data.append([name, city_area or "-", f"{closing:g}", fmt_amount(rate), fmt_amount(value)])
        else:
            table_data.append([name, city_area or "-", f"{closing:g}"])

    conn.close()
    if with_value:
        table_data.append(["", "TOTAL", f"{total_closing:g}", "", fmt_amount(total_value)])
        col_widths = [50 * mm, 30 * mm, 25 * mm, 30 * mm, 30 * mm]
    else:
        table_data.append(["", "TOTAL", f"{total_closing:g}"])
        col_widths = [80 * mm, 40 * mm, 30 * mm]

    subtitle = f"As of {date_cls.today().isoformat()}" + ("" if with_value else " (quantities only)")
    flow = _header_flowables("Stock Report", subtitle)
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(_standard_table_style())
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
    ]))
    flow.append(tbl)
    flow.extend(_footer_flowables())

    if output_path is None:
        suffix = "" if with_value else "_NoValue"
        output_path = os.path.join(_default_output_dir(), f"StockReport{suffix}.pdf")
    return _build_pdf(output_path, flow)


def generate_stock_ledger_pdf(date_from, date_to, output_path=None):
    """Stock ledger by count - per item: opening qty, qty in
    (purchased), qty out (sold), closing qty for the period. Quantities
    only, no values (see db.get_stock_ledger_by_count)."""
    rows = _db_module.get_stock_ledger_by_count(date_from, date_to)
    rows = [r for r in rows if any(abs(r[k]) > 1e-9 for k in ("opening", "qty_in", "qty_out", "closing"))]

    table_data = [["Item / Quality", "Area", "Opening Qty", "In (Purchased)", "Out (Sold)", "Closing Qty"]]
    totals = {"opening": 0.0, "qty_in": 0.0, "qty_out": 0.0, "closing": 0.0}
    for r in rows:
        for k in totals:
            totals[k] += r[k]
        table_data.append([r["name"], r["area"] or "-", f"{r['opening']:g}", f"{r['qty_in']:g}",
                           f"{r['qty_out']:g}", f"{r['closing']:g}"])
    table_data.append(["", "TOTAL", f"{totals['opening']:g}", f"{totals['qty_in']:g}",
                       f"{totals['qty_out']:g}", f"{totals['closing']:g}"])

    flow = _header_flowables("Stock Ledger (by count)", f"{fmt_date(date_from)} to {fmt_date(date_to)}")
    tbl = Table(table_data, colWidths=[50 * mm, 26 * mm, 25 * mm, 27 * mm, 25 * mm, 25 * mm], repeatRows=1)
    tbl.setStyle(_standard_table_style())
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
    ]))
    flow.append(tbl)
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), f"StockLedger_{date_from}_to_{date_to}.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 5b. BROKERAGE BILL (one broker, or every broker if none given)
# =======================================================================
def generate_brokerage_bill_pdf(broker_party_id=None, output_path=None):
    rows = _db_module.get_brokerage_report(broker_party_id=broker_party_id)
    summary = _db_module.get_brokerage_summary(broker_party_id=broker_party_id)

    by_broker = {}
    order = []
    for r in rows:
        key = r["broker_party_id"]
        if key not in by_broker:
            by_broker[key] = []
            order.append(key)
        by_broker[key].append(r)

    subtitle = "All brokers" if not broker_party_id else (summary[0]["broker_name"] if summary else "")
    flow = _header_flowables("Brokerage Bill", subtitle)

    if summary:
        sum_data = [["Broker", "Owed", "Paid", "Balance"]]
        for s in summary:
            sum_data.append([s["broker_name"], fmt_amount(s["owed"]), fmt_amount(s["paid"]), fmt_amount(s["balance"])])
        sum_tbl = Table(sum_data, colWidths=[60 * mm, 35 * mm, 35 * mm, 35 * mm], repeatRows=1)
        sum_tbl.setStyle(_standard_table_style())
        sum_tbl.setStyle(TableStyle([("ALIGN", (1, 1), (-1, -1), "RIGHT")]))
        flow.append(sum_tbl)
        flow.append(Spacer(1, 6 * mm))

    for key in order:
        broker_rows = by_broker[key]
        flow.append(Paragraph(broker_rows[0]["broker_name"], ParagraphStyle("BrokerHead", parent=styles["Heading3"])))
        table_data = [["Voucher #", "Date", "D.O.#", "Party", "Item", "Qty", "Amount", "Brokerage"]]
        subtotal = 0.0
        for r in broker_rows:
            subtotal += r["brokerage"]
            table_data.append([
                r["voucher_display"], fmt_date(r["date"]), r["do_no"] or "-", r["party_name"] or "-",
                r["item_name"] or "-", f"{(r['qty'] or 0):g}" if r["qty"] else "-",
                fmt_amount(r["amount"]), fmt_amount(r["brokerage"]),
            ])
        table_data.append(["", "", "", "", "", "", "Subtotal", fmt_amount(subtotal)])
        tbl = Table(table_data, colWidths=[25 * mm, 20 * mm, 18 * mm, 30 * mm, 30 * mm, 15 * mm, 22 * mm, 22 * mm], repeatRows=1)
        tbl.setStyle(_standard_table_style())
        tbl.setStyle(TableStyle([
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("ALIGN", (5, 1), (-1, -1), "RIGHT"),
        ]))
        flow.append(tbl)
        flow.append(Spacer(1, 6 * mm))

    flow.extend(_footer_flowables())

    if output_path is None:
        suffix = f"_{broker_party_id}" if broker_party_id else ""
        output_path = os.path.join(_default_output_dir(), f"BrokerageBill{suffix}.pdf")
    return _build_pdf(output_path, flow)


# =======================================================================
# 6. RECEIVABLE LEDGER (grouped by party, net of all payments - FIFO)
# =======================================================================
def _generate_aging_ledger_pdf(title, subtitle_label, aging_rows, voucher_type, filename, output_path=None, by_city=False):
    """Shared renderer for the Receivable and Payable ledgers.

    Portrait A4, laid out newspaper-style in two fixed-width columns
    side by side (left, then right). Each PARTY gets its own compact
    block - name, a small table of their outstanding invoices, and a
    subtotal - never split across a wide row the way a normal table
    would. A party's block only grows taller as they have more
    invoices; the column width never changes. Once a page's two
    columns are full, parties keep flowing onto the next page the same
    way, automatically.
    """
    theme = _get_theme_colors()
    accent = colors.HexColor(theme["primary_dark"])
    light_bg = colors.HexColor(theme["light"])

    parties_seen = []
    by_party = {}
    for r in aging_rows:
        key = r["party_id"]
        if key not in by_party:
            by_party[key] = []
            parties_seen.append(key)
        by_party[key].append(r)

    # phone numbers aren't part of the aging data itself - one small
    # lookup covering every party on this report at once
    phones = {}
    if _db_module is not None and parties_seen:
        conn = _db_module.get_connection()
        cur = conn.cursor()
        placeholders = ",".join("?" * len(parties_seen))
        cur.execute(f"SELECT id, phone FROM parties WHERE id IN ({placeholders})", parties_seen)
        phones = {pid: phone for pid, phone in cur.fetchall()}
        conn.close()

    grand_total = 0.0
    grand_overdue = 0.0

    party_name_style = ParagraphStyle("PartyColName", parent=styles["Normal"], fontSize=8.3,
                                       fontName="Helvetica-Bold", textColor=accent, spaceBefore=7, spaceAfter=2)
    cell_style = ParagraphStyle("AgeColCell", parent=styles["Normal"], fontSize=6.3, leading=7.4)
    cell_style_red = ParagraphStyle("AgeColCellRed", parent=cell_style, textColor=colors.red)
    phone_style = ParagraphStyle("AgeColPhone", parent=styles["Normal"], fontSize=6.3, textColor=colors.grey)

    city_style = ParagraphStyle("AgeCityHead", parent=styles["Normal"], fontSize=9.5, fontName="Helvetica-Bold",
                                 textColor=colors.white, backColor=accent, borderPadding=(3, 3, 3, 3),
                                 spaceBefore=10, spaceAfter=4)
    city_total_style = ParagraphStyle("AgeCityTotal", parent=styles["Normal"], fontSize=7.5, fontName="Helvetica-Bold",
                                       textColor=accent, spaceBefore=2, spaceAfter=4, alignment=2)
    city_totals = {}
    for pid in parties_seen:
        c = by_party[pid][0].get("party_city") or "City not set"
        city_totals[c] = city_totals.get(c, 0.0) + sum(r["outstanding"] for r in by_party[pid])
    last_city_of = {}
    for pid in parties_seen:
        last_city_of[by_party[pid][0].get("party_city") or "City not set"] = pid

    story = []
    current_city = None
    for party_id in parties_seen:
        rows_for_party = by_party[party_id]
        party_name = rows_for_party[0]["party_name"]
        party_city_label = rows_for_party[0].get("party_city") or "City not set"
        if by_city and party_city_label != current_city:
            current_city = party_city_label
            story.append(Paragraph(f"City: {party_city_label}", city_style))
        party_total = sum(r["outstanding"] for r in rows_for_party)
        party_overdue = sum(r["outstanding"] for r in rows_for_party if r["is_overdue"])
        grand_total += party_total
        grand_overdue += party_overdue

        table_data = [["Ref #", "Date", "Item", "Amt", "Status"]]
        row_is_overdue = [False]
        for r in rows_for_party:
            inv_no = r.get("voucher_display") or _format_voucher_no(voucher_type, r["voucher_no"])
            status_text = (f"{r['days']}d OD" if r["is_overdue"]
                            else "Today" if r["status"] == "Due today"
                            else f"OK {r['days']}d")
            style = cell_style_red if r["is_overdue"] else cell_style
            table_data.append([
                Paragraph(inv_no, style), fmt_date(r["date"])[5:] if fmt_date(r["date"]) else "-",
                Paragraph(r["item_name"] or "-", style),
                fmt_amount(r["outstanding"]), Paragraph(status_text, style),
            ])
            row_is_overdue.append(r["is_overdue"])

        phone = phones.get(party_id)
        subtotal_label = Paragraph(f"Ph: {phone}" if phone else "", phone_style)
        table_data.append([subtotal_label, "", "Subtotal", fmt_amount(party_total), ""])
        row_is_overdue.append(False)

        col_w = [16 * mm, 9 * mm, 20 * mm, 16 * mm, 13 * mm]  # fixed - never changes regardless of row count
        party_table = Table(table_data, colWidths=col_w, repeatRows=1)
        style_cmds = [
            ("SPAN", (0, -1), (1, -1)),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 6.3),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 0), (-1, 0), accent),
            ("ALIGN", (3, 0), (3, -1), "RIGHT"),
            ("FONTSIZE", (0, 1), (-1, -1), 6.3),
            ("LINEBELOW", (0, 1), (-1, -2), 0.3, colors.HexColor("#e5e3df")),
            ("LINEABOVE", (0, -1), (-1, -1), 0.75, accent),
            ("FONTNAME", (2, -1), (3, -1), "Helvetica-Bold"),
            ("BACKGROUND", (0, -1), (-1, -1), light_bg),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 2.5), ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ]
        party_table.setStyle(TableStyle(style_cmds))

        block = [Paragraph(party_name, party_name_style), party_table]
        # KeepTogether does its best to avoid splitting a party's block
        # across the column boundary - if a party genuinely has too many
        # invoices to fit in one column's remaining height, ReportLab
        # still flows it rather than erroring, it just starts the block
        # at the top of the next column/page instead of straining to
        # keep it together, which is the same "grow vertically, never
        # sideways" behavior asked for.
        story.append(KeepTogether(block))
        if by_city and last_city_of.get(party_city_label) == party_id:
            story.append(Paragraph(f"{party_city_label} total: Rs. {fmt_amount(city_totals[party_city_label])}", city_total_style))

    total_line = (f"<b>Grand Total Outstanding: Rs. {fmt_amount(grand_total)}</b>"
                  + (f'  <font color="red">(Overdue: Rs. {fmt_amount(grand_overdue)})</font>' if grand_overdue else ""))

    def _draw_header(canvas, doc, continued=False):
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawCentredString(A4[0] / 2, A4[1] - 16 * mm, _get_company_name())
        canvas.setFont("Helvetica-Bold", 10.5)
        header_title = f"{title} (continued)" if continued else title
        canvas.drawCentredString(A4[0] / 2, A4[1] - 22 * mm, header_title)
        if not continued:
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.grey)
            canvas.drawCentredString(A4[0] / 2, A4[1] - 27 * mm, subtitle_label)
        canvas.setStrokeColor(colors.black)
        canvas.line(15 * mm, A4[1] - 30 * mm, A4[0] - 15 * mm, A4[1] - 30 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 10 * mm, f"Generated on {datetime.now().strftime('%d-%b-%Y %I:%M %p')}")
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    def _on_first_page(canvas, doc):
        _draw_header(canvas, doc, continued=False)

    def _on_later_pages(canvas, doc):
        _draw_header(canvas, doc, continued=True)

    margin = 15 * mm
    gutter = 8 * mm
    top_margin = 34 * mm
    bottom_margin = 16 * mm
    col_width = (A4[0] - 2 * margin - gutter) / 2
    frame_height = A4[1] - top_margin - bottom_margin

    left_frame = Frame(margin, bottom_margin, col_width, frame_height, id="left",
                        leftPadding=0, rightPadding=6, topPadding=0, bottomPadding=0)
    right_frame = Frame(margin + col_width + gutter, bottom_margin, col_width, frame_height, id="right",
                         leftPadding=6, rightPadding=0, topPadding=0, bottomPadding=0)

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), filename)

    doc = BaseDocTemplate(output_path, pagesize=A4,
                           leftMargin=margin, rightMargin=margin,
                           topMargin=top_margin, bottomMargin=bottom_margin)

    def _on_page(canvas, doc):
        if canvas.getPageNumber() == 1:
            _on_first_page(canvas, doc)
        else:
            _on_later_pages(canvas, doc)

    doc.addPageTemplates([
        PageTemplate(id="Aging", frames=[left_frame, right_frame], onPage=_on_page),
    ])

    story.append(Paragraph(total_line, ParagraphStyle("AgeTotalsCol", parent=styles["Normal"], fontSize=8, spaceBefore=6)))
    doc.build(story)
    return output_path


_SORT_LABELS = {"num_asc": "amount, smallest first", "num_desc": "amount, largest first",
                "alpha_asc": "name, A to Z", "alpha_desc": "name, Z to A"}


def _flatten_view(view, city, sort):
    """Aging rows back in the order chosen by db.apply_aging_view."""
    return [r for g in view["groups"] for r in g["rows"]]


def _view_note(city, sort, by_city):
    bits = []
    if city and city.lower() != "all":
        bits.append(f"City: {city}")
    elif by_city:
        bits.append("Grouped by city")
    bits.append("Sorted by " + _SORT_LABELS.get(sort or "alpha_asc", _SORT_LABELS["alpha_asc"]))
    return " · ".join(bits)


def generate_receivable_ledger_pdf(as_of_date=None, output_path=None, city=None, sort=None, by_city=False):
    """Every SALE invoice still outstanding as of as_of_date, net of
    every RECEIPT posted against that party (oldest invoice paid
    first), grouped by party with a subtotal each - this is the true,
    up-to-date amount customers currently owe, not just a raw list of
    every sale ever made. Each line still shows item/qty/rate, credit
    days, due date, and Not due / Due today / Overdue status."""
    if _db_module is None or not hasattr(_db_module, "get_receivable_aging"):
        raise RuntimeError("db.get_receivable_aging() not available - update db.py")

    as_of = as_of_date or date_cls.today().isoformat()
    aging_rows = _flatten_view(_db_module.apply_aging_view(
        _db_module.get_receivable_aging(as_of), city=city, sort=sort, group_by_city=by_city), city, sort)
    return _generate_aging_ledger_pdf(
        "Receivable Ledger", f"Outstanding sale invoices, net of receipts — as of {fmt_date(as_of)}  |  {_view_note(city, sort, by_city)}",
        aging_rows, "SALE", "ReceivableLedger.pdf", output_path, by_city=by_city,
    )


# =======================================================================
# 7. PAYABLE LEDGER (grouped by party, net of all payments - FIFO)
# =======================================================================
def generate_payable_ledger_pdf(as_of_date=None, output_path=None, city=None, sort=None, by_city=False):
    """Same idea for the other side of the ledger: every PURCHASE
    invoice still outstanding, net of every PAYMENT, oldest-first."""
    if _db_module is None or not hasattr(_db_module, "get_payable_aging"):
        raise RuntimeError("db.get_payable_aging() not available - update db.py")

    as_of = as_of_date or date_cls.today().isoformat()
    aging_rows = _flatten_view(_db_module.apply_aging_view(
        _db_module.get_payable_aging(as_of), city=city, sort=sort, group_by_city=by_city), city, sort)
    return _generate_aging_ledger_pdf(
        "Payable Ledger", f"Outstanding purchase invoices, net of payments — as of {fmt_date(as_of)}  |  {_view_note(city, sort, by_city)}",
        aging_rows, "PURCHASE", "PayableLedger.pdf", output_path, by_city=by_city,
    )


# =======================================================================
# 8. PROFIT & CAPITAL SUMMARY
# =======================================================================
def generate_profit_report_pdf(date_from, date_to, output_path=None):
    """Gross Profit = Total Sales - Total Purchases for the period.
    Net Profit = Gross Profit - Home Expense - Office Expense for the
    same period. Also lists Capital In/Out entries (all-time, since
    capital is a running balance, not a period figure)."""
    if _db_module is None or not hasattr(_db_module, "get_profit_summary"):
        raise RuntimeError("db.get_profit_summary() not available - update db.py")

    profit = _db_module.get_profit_summary(date_from, date_to)
    capital = _db_module.get_capital_summary()

    flow = _header_flowables("Profit & Capital Summary", f"{fmt_date(date_from)} to {fmt_date(date_to)}")

    profit_data = [
        ["Total Sales", fmt_amount(profit["total_sales"])],
        ["Total Purchases", fmt_amount(profit["total_purchases"])],
        ["Opening Stock Value (at purchase rate)", fmt_amount(profit["opening_stock_value"])],
        ["Closing Stock Value (at purchase rate)", fmt_amount(profit["closing_stock_value"])],
        ["Cost of Goods Sold", fmt_amount(profit["cogs"])],
        ["Gross Profit (Sales − COGS)", fmt_amount(profit["gross_profit"])],
        ["Home Expense", fmt_amount(profit["home_expense"])],
        ["Office Expense", fmt_amount(profit["office_expense"])],
    ]
    for e in profit.get("other_expenses", []):
        profit_data.append([e["name"], fmt_amount(e["amount"])])
    profit_data.append(["Net Profit", fmt_amount(profit["net_profit"])])
    tbl = Table(profit_data, colWidths=[100 * mm, 60 * mm])
    tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 4), (-1, 4), 0.5, colors.grey),
        ("LINEABOVE", (0, 5), (-1, 5), 1, colors.black),
        ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, -1), (-1, -1), 11),
    ]))
    flow.append(tbl)

    flow.append(Spacer(1, 8 * mm))
    flow.append(Paragraph("Capital Account", ParagraphStyle("CapHead", parent=styles["Heading3"])))
    flow.append(Paragraph(
        "Zakat is a personal draw against capital, not a business expense - it reduces Capital below, not Net Profit above.",
        ParagraphStyle("CapNote", parent=styles["Normal"], fontSize=8, textColor=colors.grey, spaceAfter=4),
    ))
    cap_data = [["Total Capital Introduced", fmt_amount(capital["total_in"])],
                ["Total Capital Withdrawn", fmt_amount(capital["total_out"] - capital["zakat_total"])],
                ["Zakat Paid", fmt_amount(capital["zakat_total"])],
                ["Net Capital", fmt_amount(capital["net_capital"])]]
    cap_tbl = Table(cap_data, colWidths=[100 * mm, 60 * mm])
    cap_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEABOVE", (0, 3), (-1, 3), 1, colors.black),
        ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
    ]))
    flow.append(cap_tbl)
    flow.extend(_footer_flowables())

    if output_path is None:
        output_path = os.path.join(_default_output_dir(), f"ProfitSummary_{date_from}_to_{date_to}.pdf")
    return _build_pdf(output_path, flow)


if __name__ == "__main__":
    print("This module is meant to be imported from reports_form.py.")
    print("Example: python -c \"import pdf_export; pdf_export.generate_trial_balance_pdf()\"")
