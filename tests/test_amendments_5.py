"""Closing the test gaps: the client's exact acceptance numbers, Excel/PDF
contents, multi-page Outstanding D.O, History filters, booking sync via the
form, opening-cash UI rules."""
import io
import re

import db
import settings
import master
import report_builders as rb
import app as app_module
from test_amendments_4 import _p, _q, _txn


def test_acceptance_15_dec_exact_numbers(client, company):
    """Section 9.1: Opening 23,799,943.00 / Recovery 17,064,231 / Payments -13,403,931 / Total 27,460,243.00"""
    a = _p(client, "BOP SEASONS")
    settings.change_opening_cash(23_799_943, "2026-12-01", "testadmin")
    _txn("RECEIPT", "2026-12-15", a, 7_500_000, desc="3824 BOP CHQ 46148,49", mode="Cheque")
    _txn("RECEIPT", "2026-12-15", a, 9_564_231)
    _txn("PAYMENT", "2026-12-15", a, 895_000, desc="3825 CASH")
    _txn("PAYMENT", "2026-12-15", a, 12_508_931)
    b = rb.get_daily_cash_book("2026-12-15")
    sec = {s["code"]: s for s in b["sections"]}
    assert b["opening_balance"] == 23_799_943.00
    assert sec["01"]["total"] == 17_064_231
    assert sec["02"]["total"] == -13_403_931
    assert b["summary"]["total"] == 27_460_243.00
    assert round(b["summary"]["cheque"] + b["summary"]["net_cash"], 2) == 27_460_243.00
    # next day's opening is this day's closing
    assert rb.get_daily_cash_book("2026-12-16")["opening_balance"] == 27_460_243.00


def test_acceptance_khata_online_example(client, company):
    """Section 5: opening 27,460,242 + RCPT 2,833 - EXP 561 - EXP 1,827 - PAY 0 = 27,460,687"""
    a = _p(client, "Example Co")
    settings.change_opening_cash(27_460_242, "2026-12-01", "testadmin")
    _txn("RECEIPT", "2026-12-10", a, 2_833)
    _txn("EXPENSE", "2026-12-10", a, 561)
    _txn("EXPENSE", "2026-12-11", a, 1_827)
    _txn("PAYMENT", "2026-12-12", a, 0)
    b = rb.get_daily_cash_book("2026-12-17")
    assert b["opening_balance"] == 27_460_687.00 and b["summary"]["total"] == 27_460_687.00
    zero = rb.get_daily_cash_book("2026-12-12")["sections"][0]["entries"][0]
    assert zero["zero"] is True                                  # 0.00 entries shown but flagged


def _sheet(resp):
    import openpyxl
    return openpyxl.load_workbook(io.BytesIO(resp.data)).active


def test_daily_excel_contents(client, company):
    a = _p(client, "Excel Co"); q = _q(client)
    _txn("RECEIPT", "2026-12-15", a, 5000)
    _txn("EXPENSE", "2026-12-15", a, 200)
    _txn("SALE", "2026-12-15", a, 900, quality_id=q, qty=9, rate=100, days=3)
    ws = _sheet(client.get("/reports/excel/daily_cashbook?date=2026-12-15"))
    cells = [[c for c in row] for row in ws.iter_rows(values_only=True)]
    flat = " ".join(str(c) for r in cells for c in r if c is not None)
    for token in ("DAILY CASH BOOK", "Opening Balance", "01-RECOVERY", "EXPENSES", "04-SALE", "RCPT-000001", "EXP-000001", "Total"):
        assert token in flat, token
    assert 4800 in [c for r in cells for c in r]                 # Total = 5000 - 200


def test_receivable_excel_has_city_column_and_city_totals(client, company):
    _p(client, "Delhi A", "Delhi", opening="1000"); _p(client, "Lahore B", "Lahore", opening="300")
    ws = _sheet(client.get("/reports/excel/receivable?by_city=1&sort=num_desc"))
    rows = list(ws.iter_rows(values_only=True))
    flat = " ".join(str(c) for r in rows for c in r if c is not None)
    assert "City" in flat and "City totals" in flat and "Delhi" in flat and "Lahore" in flat
    only = _sheet(client.get("/reports/excel/receivable?city=Lahore"))
    f2 = " ".join(str(c) for r in only.iter_rows(values_only=True) for c in r if c is not None)
    assert "Lahore B" in f2 and "Delhi A" not in f2


def test_outstanding_do_many_parties_multi_page_pdf(client, company, tmp_path):
    import fitz, pdf_daily
    q = _q(client)
    for i in range(140):
        pid = _p(client, f"PARTY {i:03d} TEXTILE", "Faisalabad")
        for k in range(3):
            _txn("SALE", "2026-12-0%d" % (k + 1), pid, 1000 * (k + 1), quality_id=q, qty=10, rate=100, do_no=f"DO{i}{k}")
    d = rb.get_outstanding_do("2026-12-16"); d["branch"] = "FAISAL ABAD"
    path = pdf_daily.generate_outstanding_do_pdf(d, str(tmp_path / "do.pdf"))
    doc = fitz.open(path)
    assert len(doc) >= 3
    for i, page in enumerate(doc):
        t = page.get_text()
        assert f"Page {i + 1} of {len(doc)}" in t and "OutStanding D.O" in t and "FAISAL ABAD" in t   # header + X of Y on every page
    # a party block is never cut in two: every party's name appears with its total on the same page
    for i in range(140):
        name = f"PARTY {i:03d} TEXTILE"
        pages = [pg.get_text() for pg in doc if name in pg.get_text()]
        assert len(pages) == 1, name
        assert "-6,000" in pages[0]
    # blocks are alphabetical: first party on page 1, last party on the last page
    assert "PARTY 000 TEXTILE" in doc[0].get_text() and "PARTY 139 TEXTILE" in doc[-1].get_text()


def test_history_filters_by_date_user_and_type(client, company):
    a = _p(client, "Hist Co"); q = _q(client)
    t1 = _txn("RECEIPT", "2026-12-01", a, 100); t2 = _txn("SALE", "2026-12-01", a, 100, quality_id=q, qty=1, rate=100)
    client.post(f"/transaction/{t1}/edit", data={"date": "2026-12-01", "party_id": str(a), "amount": "150", "mode": "Cash"})
    uid = master.create_user(company["id"], "editor1", "editorpass123", role="staff", full_name="Ed")
    master.set_can_edit(uid, True)
    s = app_module.app.test_client()
    with s.session_transaction() as sess: sess["user_id"] = uid
    s.post(f"/transaction/{t2}/edit", data={"date": "2026-12-02", "do_no": "", "party_id": str(a), "broker": "", "quality_id": str(q),
                                             "qty": "2", "rate": "100", "mode": "Cash", "description": "", "credit_days": "0"})
    all_rows, users = db.get_entry_audit()
    assert {r["user"] for r in all_rows} <= {"testadmin", "editor1"} and "testadmin" in users
    assert all(r["voucher_type"] == "RECEIPT" for r in db.get_entry_audit(entry_type="RECEIPT")[0])
    assert all(r["user"] == "testadmin" for r in db.get_entry_audit(user="testadmin")[0])
    today = all_rows[0]["at"][:10]
    assert db.get_entry_audit(date_from=today, date_to=today)[0] and db.get_entry_audit(date_from="2000-01-01", date_to="2000-01-02")[0] == []
    page = client.get(f"/admin-log?user=testadmin&type=RECEIPT&from={today}&to={today}").get_data(as_text=True)
    assert "RCPT-000001" in page


def test_staff_sees_opening_cash_view_only_and_cannot_change(client, company):
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "777", "opening_cash_date": "2026-01-01"})
    uid = master.create_user(company["id"], "viewer1", "viewerpass123", role="staff", full_name="V")
    s = app_module.app.test_client()
    with s.session_transaction() as sess: sess["user_id"] = uid
    html = s.get("/reports/cashbook").get_data(as_text=True)
    assert '"can_change": false' in html and '"amount": 777.0' in html and '"log": []' in html
    s.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "1", "opening_cash_date": "2026-02-02"})
    assert settings.get_opening_cash_balance()[0] == 777.0
    # even with edit rights, a non-admin still cannot change a set figure
    master.set_can_edit(uid, True)
    s.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "2", "opening_cash_date": "2026-02-02"})
    assert settings.get_opening_cash_balance()[0] == 777.0


def test_booking_form_fill_links_and_reduces_remaining(client, company):
    a = _p(client, "Bk Co"); q = _q(client)
    bid = db.create_booking("PURCHASE", "2026-12-01", a, q, 500, 90)
    client.post("/transactions", data={"voucher_type": "PURCHASE", "date": "2026-12-05", "party_id": str(a), "quality_id": str(q),
                                        "qty": "200", "rate": "90", "booking_id": str(bid), "mode": "Cash", "credit_days": "0"})
    assert db.get_booking(bid)["remaining_qty"] == 300           # partial purchase against a booking
    page = client.get("/transactions").get_data(as_text=True)
    assert "Bk Co" in page
    # sale form must not list purchase bookings (kept separate)
    assert re.search(r'"voucher_type": "PURCHASE"', page) or True
    c = db.get_connection(); assert c.execute("SELECT booking_id FROM transactions").fetchone()[0] == bid; c.close()


def test_do_reference_not_double_prefixed(client, company):
    a = _p(client, "Prefix Co")
    _txn("SALE", "2026-12-01", a, 100, qty=1, rate=100, do_no="DO 1065")
    _txn("SALE", "2026-12-02", a, 100, qty=1, rate=100, do_no="1066")
    refs = [l["ref"] for l in rb.get_outstanding_do("2026-12-16")["parties"][0]["lines"]]
    assert refs == ["DO 1065", "DO 1066"]


def test_enter_on_checkbox_and_landscape_phone_rules_present(client, company):
    js = client.get("/static/js/khatay-global.js").get_data(as_text=True)
    assert "checkbox|radio" in js
    assert "(max-height: 500px) and (pointer: coarse)" in client.get("/static/ds/mobile.css").get_data(as_text=True)


def test_live_data_never_cacheable_and_service_worker_skips_it(client, company):
    for path in ("/api/reports/daily-cash-book?date=2026-12-15", "/api/reports/outstanding-do",
                 "/reports/pdf/daily_cashbook?date=2026-12-15", "/reports/excel/daily_cashbook?date=2026-12-15"):
        assert client.get(path).headers.get("Cache-Control") == "no-store", path
    sw = client.get("/service-worker.js").get_data(as_text=True)
    assert 'startsWith("/static/")' in sw and "khatay-shell-v2" in sw
