"""Print sorting, Founder & Capital, Period End Closing, booking confirmation /
overview / ledger, GST, broker, credit days, Outstanding D.O red highlight."""
import io
import re
from datetime import date, timedelta

import fitz
import openpyxl
import pytest

import db
import master
import settings
import report_builders as rb
import app as app_module
from test_amendments_4 import _p, _q, _txn

TODAY = date.today()


def _staff(company, name="stx", can_edit=False):
    uid = master.create_user(company["id"], name, "staffpass123", role="staff", full_name=name)
    if can_edit:
        master.set_can_edit(uid, True)
    c = app_module.app.test_client()
    with c.session_transaction() as sess:
        sess["user_id"] = uid
    return c


def _pdf_text(resp):
    assert resp.status_code == 200 and resp.data[:4] == b"%PDF"
    return "".join(p.get_text() for p in fitz.open(stream=resp.data, filetype="pdf"))


def _order(text, names):
    pos = [text.index(n) for n in names]
    return pos == sorted(pos)


def _sheet_col(resp, col=0):
    ws = openpyxl.load_workbook(io.BytesIO(resp.data)).active
    return [r[col] for r in ws.iter_rows(values_only=True) if r and r[col] is not None]


# ------------------------------------------------------------ 1. print follows the sort
@pytest.fixture()
def book(client, company):
    q = _q(client)
    ids = {}
    for n, amt in {"MMM Mills": 300, "AAA Traders": 900, "ZZZ Co": 100}.items():
        ids[n] = _p(client, n)
        _txn("SALE", "2026-12-01", ids[n], amt, quality_id=q, qty=1, rate=amt)
    return ids


def test_trial_balance_print_follows_sort(client, book):
    def pdf(sort):
        return _pdf_text(client.get("/reports/pdf/trial_balance" + (f"?sort={sort}" if sort else "")))
    assert _order(pdf("alpha_asc"), ["AAA Traders", "MMM Mills", "ZZZ Co"])
    assert _order(pdf("alpha_desc"), ["ZZZ Co", "MMM Mills", "AAA Traders"])
    assert _order(pdf("num_desc"), ["AAA Traders", "MMM Mills", "ZZZ Co"])
    assert _order(pdf("num_asc"), ["ZZZ Co", "MMM Mills", "AAA Traders"])
    default = pdf("")
    assert _order(default, ["AAA Traders", "MMM Mills", "ZZZ Co"]) and "TOTAL" in default
    x = _sheet_col(client.get("/reports/excel/trial_balance?sort=alpha_desc"))
    assert x.index("ZZZ Co") < x.index("MMM Mills") < x.index("AAA Traders")


def test_balance_sheet_print_follows_sort(client, book):
    q = _q(client, "Q2")
    pid = _p(client, "Sup One", ptype="Supplier"); _txn("PURCHASE", "2026-12-02", pid, 50, quality_id=q, qty=1, rate=50)
    pid = _p(client, "Sup Two", ptype="Supplier"); _txn("PURCHASE", "2026-12-02", pid, 500, quality_id=q, qty=1, rate=500)
    base = _pdf_text(client.get("/reports/pdf/balance_sheet"))
    asc = _pdf_text(client.get("/reports/pdf/balance_sheet?sort=num_asc"))
    desc = _pdf_text(client.get("/reports/pdf/balance_sheet?sort=num_desc"))
    assert _order(asc, ["Payable — Sup One", "Payable — Sup Two"]) and _order(desc, ["Payable — Sup Two", "Payable — Sup One"])
    assert _order(_pdf_text(client.get("/reports/pdf/balance_sheet?sort=alpha_desc")),
                  ["Receivable — ZZZ Co", "Receivable — MMM Mills", "Receivable — AAA Traders"])
    assert "TOTAL ASSETS" in base and "TOTAL LIABILITIES + EQUITY" in base and "ASSETS" in asc
    xl = _sheet_col(client.get("/reports/excel/balance_sheet?sort=alpha_asc"))
    r = [c.strip() for c in xl if "Receivable" in str(c)]
    assert r == sorted(r)


def test_stock_ledger_profit_cashbook_brokerage_daily_follow_sort(client, company):
    q1 = _q(client, "ALPHA yarn"); q2 = _q(client, "ZETA yarn")
    a = _p(client, "Ordering Co")
    _txn("PURCHASE", "2026-12-01", a, 10, quality_id=q1, qty=5, rate=2)
    _txn("PURCHASE", "2026-12-01", a, 100, quality_id=q2, qty=50, rate=2)
    t = lambda url: _pdf_text(client.get(url))
    assert _order(t("/reports/pdf/stock?sort=alpha_desc"), ["ZETA yarn", "ALPHA yarn"])
    assert _order(t("/reports/pdf/stock?sort=num_asc"), ["ALPHA yarn", "ZETA yarn"])
    assert _order(t("/reports/pdf/stock?sort=num_desc"), ["ZETA yarn", "ALPHA yarn"])
    assert _order(t("/reports/pdf/stock_ledger?from=2026-12-01&to=2026-12-31&sort=num_desc"), ["ZETA yarn", "ALPHA yarn"])
    x = _sheet_col(client.get("/reports/excel/stock?sort=alpha_desc"))
    assert x.index("ZETA yarn") < x.index("ALPHA yarn")
    p1 = _p(client, "Rent Account", ptype="Expense"); p2 = _p(client, "Zakat Fund", ptype="Expense")
    _txn("PAYMENT", "2026-12-03", p1, 50); _txn("PAYMENT", "2026-12-03", p2, 900)
    assert _order(t("/reports/pdf/profit?from=2026-12-01&to=2026-12-31&sort=alpha_desc"), ["Zakat Fund", "Rent Account"])
    assert _order(t("/reports/pdf/profit?from=2026-12-01&to=2026-12-31&sort=num_asc"), ["Rent Account", "Zakat Fund"])
    r1 = _p(client, "Beta Payer"); r2 = _p(client, "Alpha Payer")
    _txn("RECEIPT", "2026-12-05", r1, 10); _txn("RECEIPT", "2026-12-05", r2, 20)
    cb = lambda s: t(f"/reports/pdf/cashbook?from=2026-12-01&to=2026-12-31&sort={s}")
    assert _order(cb("alpha_asc"), ["Alpha Payer", "Beta Payer"]) and _order(cb("alpha_desc"), ["Beta Payer", "Alpha Payer"])
    dd = lambda s: t(f"/reports/pdf/daily_cashbook?date=2026-12-05&sort={s}")
    assert _order(dd("alpha_asc"), ["Alpha Payer", "Beta Payer"])
    assert _order(dd("num_desc"), ["Alpha Payer", "Beta Payer"]) and _order(dd("num_asc"), ["Beta Payer", "Alpha Payer"])
    pid = _p(client, "Led Party")
    _txn("SALE", "2026-12-01", pid, 100); _txn("SALE", "2026-12-02", pid, 900); _txn("RECEIPT", "2026-12-03", pid, 300)
    asc = _pdf_text(client.get(f"/reports/pdf/ledger?party_id={pid}&sort=num_asc"))
    assert asc.index("300.00") < asc.index("900.00") and "700.00" in asc
    assert db.get_party_ledger(pid)["closing_balance"] == 700
    b1 = _p(client, "Broker One", ptype="Broker")
    c = db.get_connection()
    c.execute("UPDATE parties SET brokerage_type='percentage', brokerage_rate=1 WHERE id=?", (b1,)); c.commit(); c.close()
    assert client.get("/reports/pdf/brokerage?sort=alpha_desc").status_code == 200


def test_receivable_payable_still_sorted_in_print(client, book):
    assert _order(_pdf_text(client.get("/reports/pdf/receivable?sort=alpha_desc")), ["ZZZ Co", "MMM Mills", "AAA Traders"])
    assert _order(_pdf_text(client.get("/reports/pdf/outstanding_do?sort=num_desc")), ["AAA Traders", "MMM Mills", "ZZZ Co"])


def test_export_buttons_send_the_screen_sort(client, company):
    shell = client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)
    assert "window.__reportSort" in shell and 'url.searchParams.set("sort", window.__reportSort)' in shell


# ------------------------------------------------------------ 2. Founder & Capital
def _founder(client, name="Muhammad Shahid", capital=0):
    pid = _p(client, name, ptype="Founder & Capital")
    if capital:
        c = db.get_connection(); c.execute("UPDATE parties SET opening_balance = ? WHERE id = ?", (-capital, pid)); c.commit(); c.close()
    return pid


def test_founder_type_available_and_excluded_from_ledgers(client, company):
    assert "Founder & Capital" in client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)
    f = _founder(client, capital=5_000_000)
    assert db.get_founders() == [{"id": f, "name": "Muhammad Shahid", "capital": 5_000_000}]
    assert "Muhammad Shahid" not in [r["party_name"] for r in db.get_payable_aging() + db.get_receivable_aging()]
    page = client.get("/parties").get_data(as_text=True)
    obj = re.search(r'\{[^{}]*"name": "Muhammad Shahid"[^{}]*\}', page).group(0)
    assert '"status": "Capital"' in obj and '"balance": 5000000.0' in obj


def test_existing_capital_reclassification_does_not_change_cash(client, company):
    q = _q(client); a = _p(client, "Cust")
    _txn("SALE", "2026-12-01", a, 1000, quality_id=q, qty=1, rate=1000); _txn("RECEIPT", "2026-12-02", a, 400)
    cash_before = db.get_balance_sheet()["cash_balance"]
    book_before = db.get_cash_taccount("2026-12-01", "2026-12-31")["closing_balance"]
    _founder(client, capital=2_000_000)
    bs = db.get_balance_sheet()
    assert bs["cash_balance"] == cash_before
    assert db.get_cash_taccount("2026-12-01", "2026-12-31")["closing_balance"] == book_before
    assert bs["founders"] == [{"name": "Muhammad Shahid", "amount": 2_000_000}]
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01
    assert "Muhammad Shahid" not in [p["name"] for p in bs["payables"]]


def test_new_capital_raises_cash_and_founder_capital(client, company):
    f = _founder(client, capital=1000)
    before = db.get_balance_sheet()
    client.post("/capital-expense", data={"kind": "capital", "direction": "CAPITAL_IN", "date": "2026-12-05", "amount": "250", "description": "intro"})
    after = db.get_balance_sheet()
    assert after["cash_balance"] == before["cash_balance"] + 250 and after["founders"][0]["amount"] == 1250
    assert abs(after["total_assets"] - after["total_liabilities_and_equity"]) < 0.01
    assert db.get_party_ledger(f)["rows"][-1]["type"] == "CAPITAL_IN"
    client.post("/capital-expense", data={"kind": "capital", "direction": "CAPITAL_OUT", "date": "2026-12-06", "amount": "50"})
    assert db.get_balance_sheet()["founders"][0]["amount"] == 1200
    client.post("/recovery", data={"voucher_type": "RECEIPT", "party_id": str(f), "date": "2026-12-07", "mode": "Cash", "amount": "100"})
    assert db.get_balance_sheet()["founders"][0]["amount"] == 1300


def test_multiple_founders_must_choose(client, company):
    _founder(client, "Founder A"); f2 = _founder(client, "Founder B")
    client.post("/capital-expense", data={"kind": "capital", "direction": "CAPITAL_IN", "date": "2026-12-05", "amount": "100"})
    c = db.get_connection(); assert c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0; c.close()
    client.post("/capital-expense", data={"kind": "capital", "direction": "CAPITAL_IN", "date": "2026-12-05", "amount": "100", "founder_id": str(f2)})
    assert [f["amount"] for f in db.get_balance_sheet()["founders"]] == [0, 100]


# ------------------------------------------------------------ 3. Period End Closing
def _profit_month(client):
    q = _q(client); a = _p(client, "Trade Cust")
    _txn("PURCHASE", "2026-11-05", _p(client, "Trade Sup", ptype="Supplier"), 600, quality_id=q, qty=6, rate=100)
    _txn("SALE", "2026-11-10", a, 1000, quality_id=q, qty=6, rate=1000 / 6)
    e = _p(client, "Office Rent", ptype="Expense"); _txn("PAYMENT", "2026-11-12", e, 100)
    return db.get_profit_summary("2026-11-01", "2026-11-30")["net_profit"]


def test_closing_moves_profit_into_capital_without_touching_cash_and_locks(client, company):
    f = _founder(client, capital=1000)
    net = _profit_month(client)
    assert net > 0
    eq0 = db.get_balance_sheet()
    r = client.post("/period-closing/close", data={"from": "2026-11-01", "to": "2026-11-30", f"split_{f}": "100"})
    assert r.status_code == 302
    bs = db.get_balance_sheet()
    assert bs["cash_balance"] == eq0["cash_balance"]
    assert abs(bs["founders"][0]["amount"] - (1000 + net)) < 0.01
    assert abs(bs["retained_earnings"] - (eq0["retained_earnings"] - net)) < 0.01
    assert abs(bs["total_equity"] - eq0["total_equity"]) < 0.01
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01
    _tb, td, tc = db.get_trial_balance()
    assert abs(td - tc) < 0.01
    pc = db.get_closed_periods()
    assert len(pc) == 1 and pc[0]["entries"][2]["text"].startswith("Move the profit") and [e["step"] for e in pc[0]["entries"]] == [1, 2, 3]
    a = _p(client, "Late Cust")
    client.post("/recovery", data={"voucher_type": "RECEIPT", "party_id": str(a), "date": "2026-11-15", "mode": "Cash", "amount": "5"})
    client.post("/transactions", data={"voucher_type": "SALE", "date": "2026-11-20", "party_id": str(a), "quality_id": "1", "qty": "1", "rate": "1"})
    client.post("/capital-expense", data={"kind": "expense", "date": "2026-11-21", "category": "Home", "amount": "5"})
    c = db.get_connection()
    assert c.execute("SELECT COUNT(*) FROM transactions WHERE party_id = ?", (a,)).fetchone()[0] == 0
    tid = c.execute("SELECT id FROM transactions WHERE voucher_type='SALE'").fetchone()[0]
    cl = c.execute("SELECT id FROM transactions WHERE closing_id IS NOT NULL").fetchone()[0]
    c.close()
    client.post(f"/transaction/{tid}/delete")
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-11-11", "do_no": "", "party_id": "1", "broker": "", "quality_id": "1", "qty": "1",
                                                   "rate": "5", "mode": "Cash", "description": "", "credit_days": "0"})
    client.post(f"/transaction/{cl}/delete")
    c = db.get_connection()
    assert c.execute("SELECT COUNT(*) FROM transactions WHERE id = ?", (tid,)).fetchone()[0] == 1
    assert c.execute("SELECT COUNT(*) FROM transactions WHERE id = ?", (cl,)).fetchone()[0] == 1
    c.close()
    client.post("/recovery", data={"voucher_type": "RECEIPT", "party_id": str(a), "date": "2026-12-02", "mode": "Cash", "amount": "5"})
    c = db.get_connection(); assert c.execute("SELECT COUNT(*) FROM transactions WHERE party_id = ?", (a,)).fetchone()[0] == 1; c.close()


def test_loss_decreases_capital_and_split_between_founders(client, company):
    f1 = _founder(client, "Founder A", 1000); f2 = _founder(client, "Founder B", 1000)
    e = _p(client, "Big Expense", ptype="Expense")
    _txn("PAYMENT", "2026-10-05", e, 1000)
    loss = db.get_profit_summary("2026-10-01", "2026-10-31")["net_profit"]
    assert loss < 0
    client.post("/period-closing/close", data={"from": "2026-10-01", "to": "2026-10-31", f"split_{f1}": "60", f"split_{f2}": "40"})
    caps = {f["name"]: f["capital"] for f in db.get_founders()}
    assert abs(caps["Founder A"] - (1000 + loss * 0.6)) < 0.01 and abs(caps["Founder B"] - (1000 + loss * 0.4)) < 0.01
    bs = db.get_balance_sheet()
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01
    c = db.get_connection()
    assert {r[0] for r in c.execute("SELECT voucher_type FROM transactions WHERE closing_id IS NOT NULL")} == {"CLOSING_LOSS"}
    c.close()


def test_closing_rules_validation_overlap_reopen_and_admin_only(client, company):
    f = _founder(client); f2 = _founder(client, "Second")
    _profit_month(client)
    client.post("/period-closing/close", data={"from": "2026-11-01", "to": "2026-11-30", f"split_{f}": "50", f"split_{f2}": "40"})
    assert db.get_closed_periods() == []
    client.post("/period-closing/close", data={"from": "2026-11-01", "to": (TODAY + timedelta(days=5)).isoformat()})
    assert db.get_closed_periods() == []
    client.post("/period-closing/close", data={"from": "2026-11-01", "to": "2026-11-30", f"split_{f}": "50", f"split_{f2}": "50"})
    assert len(db.get_closed_periods()) == 1
    client.post("/period-closing/close", data={"from": "2026-11-15", "to": "2026-12-05", f"split_{f}": "50", f"split_{f2}": "50"})
    assert len(db.get_closed_periods()) == 1
    staff = _staff(company)
    assert staff.get("/period-closing").status_code in (302, 403)
    cid = db.get_closed_periods()[0]["id"]
    staff.post(f"/period-closing/{cid}/reopen")
    assert len(db.get_closed_periods()) == 1
    caps_closed = sum(x["capital"] for x in db.get_founders())
    client.post(f"/period-closing/{cid}/reopen")
    assert db.get_closed_periods() == [] and sum(x["capital"] for x in db.get_founders()) < caps_closed
    client.post("/recovery", data={"voucher_type": "RECEIPT", "party_id": str(f), "date": "2026-11-15", "mode": "Cash", "amount": "5"})
    c = db.get_connection(); assert c.execute("SELECT COUNT(*) FROM transactions WHERE voucher_type='RECEIPT'").fetchone()[0] == 1; c.close()
    assert client.get("/period-closing?from=2026-11-01&to=2026-11-30").status_code == 200
    assert "Period End Closing" in client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)


def test_closing_needs_a_founder(client, company):
    _profit_month(client)
    client.post("/period-closing/close", data={"from": "2026-11-01", "to": "2026-11-30"})
    assert db.get_closed_periods() == []


# ------------------------------------------------------------ 4/5/6/7. bookings
def test_booking_confirmation_po_and_sale_order_with_gst_broker_watermark(client, company):
    a = _p(client, "Mahmood Textile", ptype="Supplier"); b = _p(client, "Sale Cust"); q = _q(client)
    br = _p(client, "Broker Bob", ptype="Broker")
    settings.set_company_name("SS OFFICE")
    po = db.create_booking("PURCHASE", "2026-12-01", a, q, 200, 100, "ex-mill", credit_days=15, gst_amount=3400, broker_party_id=br)
    so = db.create_booking("SALE", "2026-12-01", b, q, 100, 90)
    t = _pdf_text(client.get(f"/bookings/{po}/print"))
    for token in ("PURCHASE ORDER", "SS OFFICE", "Mahmood Textile", "Supplier", "200", "100.00", "GST: Rs. 3,400.00", "23,400.00", "15",
                  "Broker Bob", "ex-mill", "BK-000001"):
        assert token in t, token
    t = _pdf_text(client.get(f"/bookings/{so}/print"))
    assert "SALE ORDER" in t and "Customer" in t and "No GST (cash contract)" in t and "Direct deal" in t and "PURCHASE ORDER" not in t
    client.post("/settings", data={"company_name": "SS OFFICE", "theme": "Purple", "wm_source": "text", "wm_text": "ORIGINAL SS", "wm_design": "center"})
    assert "ORIGINAL SS" in _pdf_text(client.get(f"/bookings/{po}/print"))
    r = client.post("/bookings", data={"voucher_type": "SALE", "date": "2026-12-02", "party_id": str(b), "quality_id": str(q), "qty": "10", "rate": "5",
                                        "credit_days": "7", "gst_amount": "8", "broker_party_id": str(br)})
    assert "saved_booking=" in r.headers["Location"]
    page = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "savedBooking: {" in page and "printBookingUrlBase" in page


def test_pending_overview_and_booking_ledger_balances(client, company):
    mah = _p(client, "Mahmood Textile", ptype="Supplier"); cust = _p(client, "Customer X"); q = _q(client)
    pb = db.create_booking("PURCHASE", "2026-12-01", mah, q, 200, 100)
    sb = db.create_booking("SALE", "2026-12-01", cust, q, 100, 90)
    db.create_booking("SALE", "2026-12-02", cust, q, 50, 95)
    db.deliver_booking(pb, 50); db.deliver_booking(sb, 40)
    ov = db.get_pending_bookings_overview("PURCHASE")
    assert ov["parties"][0]["party_name"] == "Mahmood Textile" and ov["parties"][0]["pending_qty"] == 150 and ov["parties"][0]["count"] == 1
    so = db.get_pending_bookings_overview("SALE")
    g = so["parties"][0]
    assert g["count"] == 2 and g["pending_qty"] == 110 and g["rate_text"] == "90.00 - 95.00" and so["total_pending"] == 110
    led = db.get_booking_ledger(sb)
    assert led["booking"]["pending_qty"] == 60 and led["deliveries"][0]["balance"] == 60 and led["deliveries"][0]["qty"] == 40
    page = client.get("/bookings/overview?type=SALE").get_data(as_text=True)
    assert "Customer X" in page and "overview:" in page
    js = client.get("/static/js/pages/yarn-bookings-overview.js").get_data(as_text=True)
    assert "Purchase bookings" in js and "onDoubleClick" in js
    t = _pdf_text(client.get("/bookings/overview/print?type=SALE"))
    assert "Customer X" in t and "110" in t and "PENDING OVERVIEW" in t
    t = _pdf_text(client.get(f"/bookings/{sb}/ledger-print"))
    assert "BOOKING LEDGER" in t and "Customer X" in t and "60" in t and "Pending balance" in t
    det = client.get(f"/bookings/{sb}").get_data(as_text=True)
    assert '"pending_qty": 60.0' in det and '"balance": 60.0' in det
    db.deliver_booking(pb, 25)
    assert db.get_pending_bookings_overview("PURCHASE")["parties"][0]["pending_qty"] == 125


def test_gst_added_to_total_and_empty_means_cash_contract(client, company):
    a = _p(client, "Gst Cust"); q = _q(client)
    base = {"voucher_type": "SALE", "party_id": str(a), "quality_id": str(q), "qty": "10", "rate": "100", "mode": "Cash", "credit_days": "0"}
    client.post("/transactions", data=dict(base, date="2026-12-01", gst_amount="170"))
    client.post("/transactions", data=dict(base, date="2026-12-02", gst_amount=""))
    c = db.get_connection(); rows = c.execute("SELECT amount, gst_amount FROM transactions ORDER BY id").fetchall(); c.close()
    assert rows == [(1170.0, 170.0), (1000.0, 0.0)]
    assert db.get_party_balance(a) == 2170
    ed = {"date": "2026-12-01", "do_no": "", "party_id": str(a), "quality_id": str(q), "qty": "10", "rate": "100", "mode": "Cash", "description": "", "credit_days": "0"}
    client.post("/transaction/1/edit", data=dict(ed, gst_amount="200"))
    c = db.get_connection(); assert c.execute("SELECT amount, gst_amount FROM transactions WHERE id=1").fetchone() == (1200.0, 200.0); c.close()
    client.post("/transaction/1/edit", data=dict(ed, gst_amount=""))
    c = db.get_connection(); assert c.execute("SELECT amount, gst_amount FROM transactions WHERE id=1").fetchone() == (1000.0, 0.0); c.close()
    client.post("/transactions", data=dict(base, date="2026-12-03", qty="1", gst_amount="17"))
    t = _pdf_text(client.get("/transaction/3/print"))
    assert "17.00" in t and "GST" in t


def test_booking_credit_days_gst_and_broker_carry_over_to_entries(client, company):
    a = _p(client, "Carry Co"); q = _q(client); br = _p(client, "Broker Z", ptype="Broker")
    bid = db.create_booking("SALE", "2026-12-01", a, q, 100, 50, credit_days=30, gst_amount=500, broker_party_id=br)
    tid = db.deliver_booking(bid, 40, delivery_date="2026-12-10")
    c = db.get_connection()
    row = c.execute("SELECT credit_days, gst_amount, amount, broker_party_id, broker FROM transactions WHERE id=?", (tid,)).fetchone()
    c.close()
    assert row == (30, 200.0, 2200.0, br, "Broker Z")
    line = [r for r in db.get_receivable_aging("2026-12-12") if r["txn_id"] == tid][0]
    assert line["credit_days"] == 30 and line["due_date"] == "2027-01-09" and not line["is_overdue"]
    tid2 = db.deliver_booking(bid, 10, delivery_date="2026-12-10", credit_days=5)
    c = db.get_connection(); assert c.execute("SELECT credit_days FROM transactions WHERE id=?", (tid2,)).fetchone()[0] == 5; c.close()
    client.post("/transactions", data={"voucher_type": "SALE", "date": "2026-12-11", "booking_id": str(bid), "qty": "5", "credit_days": "", "mode": "Cash"})
    c = db.get_connection()
    assert c.execute("SELECT credit_days, broker_party_id FROM transactions ORDER BY id DESC LIMIT 1").fetchone() == (30, br)
    c.close()
    js = client.get("/static/js/pages/yarn-transactions.js").get_data(as_text=True)
    assert "setCreditDays(String(b.credit_days" in js and "GST amount" in js


def test_broker_optional_on_booking_and_editable_on_purchase_and_sale(client, company):
    a = _p(client, "Brk Cust"); q = _q(client)
    b1 = _p(client, "Broker One", ptype="Broker"); b2 = _p(client, "Broker Two", ptype="Broker")
    bid = db.create_booking("SALE", "2026-12-01", a, q, 10, 5)
    assert db.get_booking(bid)["broker_party_id"] is None
    client.post(f"/bookings/{bid}/edit", data={"voucher_type": "SALE", "date": "2026-12-01", "party_id": str(a), "quality_id": str(q),
                                                "qty": "10", "rate": "5", "broker_party_id": str(b1)})
    assert db.get_booking(bid)["broker_name"] == "Broker One"
    client.post("/transactions", data={"voucher_type": "SALE", "date": "2026-12-02", "party_id": str(a), "quality_id": str(q), "qty": "4", "rate": "100", "mode": "Cash"})
    c = db.get_connection(); assert c.execute("SELECT broker_party_id FROM transactions").fetchone()[0] is None; c.close()

    def edit(**k):
        data = {"date": "2026-12-02", "do_no": "", "party_id": str(a), "quality_id": str(q), "qty": "4", "rate": "100", "mode": "Cash",
                "description": "", "credit_days": "0", "gst_amount": ""}
        data.update(k)
        return client.post("/transaction/1/edit", data=data)
    one = lambda: db.get_connection().execute("SELECT broker_party_id, broker FROM transactions WHERE id=1").fetchone()
    edit(broker_party_id=str(b1))
    assert one() == (b1, "Broker One") and db.get_brokerage_report(b1)
    edit(broker_party_id=str(b2))
    assert one()[0] == b2
    edit(broker_party_id="")
    assert one() == (None, "")
    edit(broker_party_id=str(a))
    assert one()[0] is None
    page = client.get("/transaction/1/edit").get_data(as_text=True)
    assert "brokers:" in page and "Broker One" in page


# ------------------------------------------------------------ 7. Outstanding D.O red
def test_outstanding_do_red_only_when_credit_days_complete(client, company):
    a = _p(client, "Red Co"); q = _q(client)
    d0 = (TODAY - timedelta(days=10)).isoformat()
    _txn("SALE", d0, a, 100, quality_id=q, qty=1, rate=100, days=5, do_no="D1")
    _txn("SALE", d0, a, 200, quality_id=q, qty=1, rate=200, days=10, do_no="D2")
    _txn("SALE", d0, a, 300, quality_id=q, qty=1, rate=300, days=30, do_no="D3")
    lines = {l["ref"]: l for l in rb.get_outstanding_do(TODAY.isoformat())["parties"][0]["lines"]}
    assert lines["DO D1"]["is_due"] and lines["DO D1"]["status"] == "Overdue"
    assert lines["DO D2"]["is_due"] and lines["DO D2"]["status"] == "Due today"
    party = rb.get_outstanding_do(TODAY.isoformat())["parties"][0]
    assert party["dues_all_red"] == 300 and party["dues_last_item"] == 300                    # D1 + D2 are red
    assert not lines["DO D3"]["is_due"] and lines["DO D3"]["due_date"] == (TODAY - timedelta(days=10) + timedelta(days=30)).isoformat()
    js = client.get("/static/js/pages/yarn-report-receivable.js").get_data(as_text=True)
    assert "l.is_due" in js and "#FDE3E3" in js
    doc = fitz.open(stream=client.get(f"/reports/pdf/outstanding_do?as_of={TODAY.isoformat()}").data, filetype="pdf")
    red_words = black_words = 0
    for blk in doc[0].get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            for sp in ln["spans"]:
                txt = sp["text"].strip()
                if txt in ("DO D1", "DO D2"):
                    assert sp["color"] != 0, txt
                    red_words += 1
                if txt == "DO D3":
                    assert sp["color"] == 0
                    black_words += 1
    assert red_words == 2 and black_words == 1
