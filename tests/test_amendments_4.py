"""Fourth round: Daily Cash Book (SS Brokerage format), Outstanding D.O view,
Urdu names, receipt<->payment sign conversion, logged deletes, booking sync."""
from datetime import date, timedelta

import db
import master
import app as app_module
import report_builders as rb
import urdu


def _p(client, name, city="Delhi", opening="0", ptype="Customer"):
    client.post("/parties", data={"name": name, "city": city, "party_type": ptype, "opening_balance": opening})
    c = db.get_connection(); pid = c.execute("SELECT id FROM parties WHERE name=?", (name,)).fetchone()[0]; c.close()
    return pid


def _q(client, name="40 PC ANJUM"):
    client.post("/quality", data={"name": name, "purchase_rate": "100"})
    c = db.get_connection(); qid = c.execute("SELECT id FROM quality WHERE name=?", (name,)).fetchone()[0]; c.close()
    return qid


def _txn(vt, d, party, amount, **kw):
    c = db.get_connection()
    no = db.get_next_voucher_no(vt, c)
    c.execute("""INSERT INTO transactions (date, voucher_type, voucher_no, party_id, quality_id, qty, rate, amount,
                 cash_or_cheque, description, credit_days, do_no, booking_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (d, vt, no, party, kw.get("quality_id"), kw.get("qty"), kw.get("rate"), amount, kw.get("mode", "Cash"),
               kw.get("desc", ""), kw.get("days"), kw.get("do_no"), kw.get("booking_id"), db.now_iso()))
    tid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.commit(); c.close()
    return tid


# ---------------- Daily Cash Book ----------------
def test_daily_cash_book_sections_totals_and_closing(client, company):
    a = _p(client, "Alpha"); q = _q(client)
    day = "2026-12-15"
    _txn("RECEIPT", day, a, 7_500_000, desc="3824 BOP CHQ", mode="Cheque")
    _txn("RECEIPT", day, a, 100)
    _txn("PAYMENT", day, a, 895_000, desc="3825 CASH")
    _txn("EXPENSE", day, a, 561)
    _txn("PURCHASE", day, a, 5000, quality_id=q, qty=316, rate=100, days=10)
    _txn("SALE", day, a, 3000, quality_id=q, qty=104, rate=50, days=5)
    b = rb.get_daily_cash_book(day)
    secs = {s["code"]: s for s in b["sections"]}
    assert secs["01"]["total"] == 7_500_100 and secs["01"]["entries"][0]["credit"] == 7_500_000
    assert secs["02"]["total"] == -895_000 and secs["02"]["entries"][0]["debit"] == 895_000
    assert secs["EXP"]["total"] == -561                       # expenses in their own section
    assert secs["03"]["total"] == 316 and secs["04"]["total"] == -104   # qty totals
    # purchase/sale do not change net cash
    assert b["summary"]["total"] == 7_500_100 - 895_000 - 561
    assert b["summary"]["cheque"] == 7_500_000
    assert round(b["summary"]["cheque"] + b["summary"]["net_cash"], 2) == b["summary"]["total"]
    # closing matches the T-account closing
    t = db.get_cash_taccount(day, day)
    assert abs(t["closing_balance"] - b["summary"]["total"]) < 0.01
    assert b["weekday"] == "Tuesday"


def test_daily_book_chain_hides_empty_sections_and_zero_flag(client, company):
    a = _p(client, "Beta")
    _txn("RECEIPT", "2026-12-10", a, 1000)
    _txn("PAYMENT", "2026-12-11", a, 0)
    d10, d11, d12 = (rb.get_daily_cash_book(x) for x in ("2026-12-10", "2026-12-11", "2026-12-12"))
    assert d11["opening_balance"] == d10["summary"]["total"]       # opening = previous closing
    assert d12["opening_balance"] == d11["summary"]["total"]
    assert d12["sections"] == [] and d12["summary"]["total"] == d12["opening_balance"]   # empty day still reports
    assert d11["sections"][0]["entries"][0]["zero"] is True


def test_daily_book_edit_recalculates_later_days(client, company):
    a = _p(client, "Gamma")
    tid = _txn("RECEIPT", "2026-12-10", a, 1000)
    assert rb.get_daily_cash_book("2026-12-12")["opening_balance"] == 1000
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-12-10", "party_id": str(a), "amount": "400", "mode": "Cash"})
    assert rb.get_daily_cash_book("2026-12-12")["opening_balance"] == 400


def test_daily_cash_book_routes_api_pdf_excel(client, company):
    a = _p(client, "Delta")
    _txn("RECEIPT", "2026-12-15", a, 2833)
    assert client.get("/reports/daily-cashbook?date=2026-12-15").status_code == 200
    j = client.get("/api/reports/daily-cash-book?date=2026-12-15").get_json()
    assert j["report_date"] == "2026-12-15" and j["sections"][0]["code"] == "01" and j["company"]
    r = client.get("/reports/pdf/daily_cashbook?date=2026-12-15")
    assert r.status_code == 200 and r.data[:4] == b"%PDF"
    r = client.get("/reports/excel/daily_cashbook?date=2026-12-15")
    assert r.status_code == 200 and r.data[:2] == b"PK"


def test_daily_pdf_paginates_500_entries(client, company):
    a = _p(client, "Bulk")
    c = db.get_connection()
    for i in range(520):
        n = i + 1
        c.execute("INSERT INTO transactions (date, voucher_type, voucher_no, party_id, amount, description, created_at) VALUES (?,?,?,?,?,?,?)",
                  ("2026-12-15", "RECEIPT", n, a, 100 + i, "long narration " * 6, db.now_iso()))
    c.commit(); c.close()
    import time, re
    t0 = time.time()
    r = client.get("/reports/pdf/daily_cashbook?date=2026-12-15")
    assert r.status_code == 200 and time.time() - t0 < 25
    pages = len(re.findall(rb"/Type\s*/Page\b", r.data))
    assert pages > 5


# ---------------- Receipt/Payment amendments ----------------
def test_sign_edit_converts_payment_to_receipt_and_renumbers(client, company):
    a = _p(client, "Sign Co")
    client.post("/recovery", data={"party_id": str(a), "date": "2026-12-15", "amount": "-500", "mode": "Cash", "voucher_type": "PAYMENT"})
    c = db.get_connection(); tid, vt, vno = c.execute("SELECT id, voucher_type, voucher_no FROM transactions").fetchone(); c.close()
    assert vt == "PAYMENT"
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-12-15", "party_id": str(a), "amount": "500", "mode": "Cash"})
    c = db.get_connection(); vt2, vno2, amt = c.execute("SELECT voucher_type, voucher_no, amount FROM transactions WHERE id=?", (tid,)).fetchone(); c.close()
    assert (vt2, amt) == ("RECEIPT", 500) and vno2 == 1
    sec = {s["code"] for s in rb.get_daily_cash_book("2026-12-15")["sections"]}
    assert sec == {"01"}                                       # moved to RECOVERY
    # and back again
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-12-15", "party_id": str(a), "amount": "-500", "mode": "Cash"})
    c = db.get_connection(); assert c.execute("SELECT voucher_type FROM transactions WHERE id=?", (tid,)).fetchone()[0] == "PAYMENT"; c.close()
    # edit page shows payments as negative
    assert '"amount": -500' in client.get(f"/transaction/{tid}/edit").get_data(as_text=True)


def test_delete_with_cheques_works_is_logged_and_admin_only(client, company):
    a = _p(client, "Chq Co")
    client.post("/recovery", data={"party_id": str(a), "date": "2026-12-15", "mode": "Cheque", "voucher_type": "RECEIPT",
                                    "cheque_date[]": ["2026-12-15"], "cheque_bank[]": ["HBL"], "cheque_no[]": ["111"], "cheque_amount[]": ["900"]})
    c = db.get_connection(); tid = c.execute("SELECT id FROM transactions").fetchone()[0]; c.close()
    # staff without delete rights: refused
    uid = master.create_user(company["id"], "staff9", "staffpass123", role="staff", full_name="S")
    s = app_module.app.test_client()
    with s.session_transaction() as sess: sess["user_id"] = uid
    s.post(f"/transaction/{tid}/delete")
    c = db.get_connection(); assert c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 1; c.close()
    assert "/delete" not in s.get("/recovery").get_data(as_text=True) or '"isAdmin": false' in s.get("/recovery").get_data(as_text=True).replace("isAdmin: false", '"isAdmin": false')
    # admin delete succeeds (cheque lines too), gone from reports, kept in history
    client.post(f"/transaction/{tid}/delete")
    c = db.get_connection()
    assert c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM transaction_cheques").fetchone()[0] == 0
    c.close()
    assert rb.get_daily_cash_book("2026-12-15")["sections"] == []
    rows, users = db.get_entry_audit()
    assert rows[0]["action"] == "deleted" and rows[0]["voucher"].startswith("RCPT-") and rows[0]["old"]["cheques"][0]["bank"] == "HBL"
    page = client.get("/admin-log?type=RECEIPT").get_data(as_text=True)
    assert "testadmin" in page and "RCPT-000001" in page
    assert s.get("/admin-log").status_code in (302, 403)       # staff can't see the history


def test_every_edit_logged_with_old_and_new(client, company):
    a = _p(client, "Log Co")
    tid = _txn("RECEIPT", "2026-12-01", a, 100)
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-12-01", "party_id": str(a), "amount": "250", "mode": "Cash", "description": "fix"})
    r = db.get_entry_audit(entry_type="RECEIPT")[0][0]
    assert r["action"] == "edited" and any(ch["field"] == "amount" and ch["old"] == 100 and ch["new"] == 250 for ch in r["changes"])
    assert db.get_entry_audit(user="nobody")[0] == []


# ---------------- Bookings / expenses / stock ----------------
def test_booking_remaining_follows_edit_and_delete(client, company):
    a = _p(client, "Book Co"); q = _q(client)
    bid = db.create_booking("SALE", "2026-12-01", a, q, 100, 50)
    tid = db.deliver_booking(bid, 40)
    assert db.get_booking(bid)["remaining_qty"] == 60
    client.post(f"/transaction/{tid}/edit", data={"date": "2026-12-02", "do_no": "", "party_id": str(a), "broker": "", "quality_id": str(q),
                                                   "qty": "70", "rate": "50", "mode": "Cash", "description": "", "credit_days": "0"})
    assert db.get_booking(bid)["remaining_qty"] == 30
    client.post(f"/transaction/{tid}/delete")
    b = db.get_booking(bid)
    assert b["remaining_qty"] == 100 and b["status"] == "Open"


def test_expense_deducts_cash_immediately(client, company):
    before = db.get_cash_opening_balance("2026-12-20")
    a = _p(client, "Exp Co")
    _txn("EXPENSE", "2026-12-15", a, 561)
    assert db.get_cash_opening_balance("2026-12-20") == before - 561


def test_opening_stock_form_has_no_sale_rate(client, company):
    js = client.get("/static/js/pages/yarn-quality.js").get_data(as_text=True)
    assert 'name: "sale_rate"' not in js and "Purchase Rate" in js
    assert 'name: "sale_rate"' not in client.get("/static/js/pages/yarn-quality-edit.js").get_data(as_text=True)
    q = _q(client, "NoSale")      # saves without any sale rate
    c = db.get_connection(); assert c.execute("SELECT purchase_rate FROM quality WHERE id=?", (q,)).fetchone()[0] == 100; c.close()
    # editing must not wipe an existing stored sale rate
    c = db.get_connection(); c.execute("UPDATE quality SET sale_rate=77 WHERE id=?", (q,)); c.commit(); c.close()
    client.post(f"/quality/{q}/edit", data={"name": "NoSale", "opening_balance": "0", "purchase_rate": "100"})
    c = db.get_connection(); assert c.execute("SELECT sale_rate FROM quality WHERE id=?", (q,)).fetchone()[0] == 77; c.close()


# ---------------- Outstanding D.O + Urdu ----------------
def test_outstanding_do_matches_ledger_and_negative_totals(client, company):
    a = _p(client, "AADIL TAHIR TEXTILE"); q = _q(client)
    asof = "2026-12-16"
    _txn("SALE", "2026-12-08", a, 542_500, quality_id=q, qty=54250, rate=10, do_no="1065")
    _txn("SALE", "2026-12-10", a, 813_750, quality_id=q, qty=81375, rate=10, do_no="1066")
    _txn("SALE", "2026-12-12", a, 810_000, quality_id=q, qty=81000, rate=10, do_no="1067")
    d = rb.get_outstanding_do(asof)
    p = d["parties"][0]
    assert p["total"] == -2_166_250
    assert [l["days"] for l in p["lines"]] == [8, 6, 4] and p["lines"][0]["code"] == "SAL"
    assert p["lines"][0]["ref"] == "DO 1065" and p["name_ur"] == "عادل طاہر ٹیکسٹائل"
    assert p["phone"] is None                                          # no bare "0300"
    ledger = {g["party_name"]: g["subtotal"] for g in db.apply_aging_view(db.get_receivable_aging(asof))["groups"]}
    assert all(-x["total"] == ledger[x["name"]] for x in d["parties"])  # equals receivable ledger
    assert client.get(f"/reports/receivable?view=do&as_of={asof}").status_code == 200
    j = client.get(f"/api/reports/outstanding-do?as_of={asof}").get_json()
    assert j["title"] == "OutStanding D.O" and j["parties"][0]["total"] == -2_166_250
    r = client.get(f"/reports/pdf/outstanding_do?as_of={asof}")
    assert r.status_code == 200 and r.data[:4] == b"%PDF"


def test_hide_zero_balance_parties(client, company):
    a = _p(client, "Zero Co")
    _txn("SALE", "2026-12-01", a, 100); _txn("RECEIPT", "2026-12-02", a, 100)
    assert rb.get_outstanding_do("2026-12-16")["parties"] == []


def test_urdu_names_auto_stored_editable_and_shown(client, company):
    a = _p(client, "AL HAMD TEXTILE")
    c = db.get_connection(); stored = c.execute("SELECT name_ur FROM parties WHERE id=?", (a,)).fetchone()[0]; c.close()
    assert stored == urdu.to_urdu("AL HAMD TEXTILE") and stored
    client.post(f"/parties/{a}/edit", data={"name": "AL HAMD TEXTILE", "party_type": "Customer", "name_ur": "الحمد ٹیکسٹائل"})
    c = db.get_connection(); assert c.execute("SELECT name_ur FROM parties WHERE id=?", (a,)).fetchone()[0] == "الحمد ٹیکسٹائل"; c.close()
    page = client.get("/parties").get_data(as_text=True)      # JSON-embedded, so unicode arrives \\u-escaped
    assert '"name_ur": "' + "الحمد ٹیکسٹائل".encode("unicode_escape").decode().replace("\\x", "\\u00") in page
    assert urdu.urdu_font_name() and urdu.shape_for_pdf("ٹیکسٹائل") != "ٹیکسٹائل"
