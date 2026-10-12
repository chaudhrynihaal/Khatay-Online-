"""Second round of Yarn amendments: brokerage kept out of the party
ledgers, user-opened expense accounts (Capital & Expense category, Profit
& Loss, Receipt & Payment), contra edit/delete and Jama/Banam, booking
selection from the Purchase & Sale entry form, and the stock ledger by
count."""
from datetime import date

import db


def _today():
    return date.today().isoformat()


def _add_party(client, name, party_type="Customer", **kwargs):
    data = {"name": name, "party_type": party_type, "opening_balance": "0"}
    data.update({k: str(v) for k, v in kwargs.items()})
    client.post("/parties", data=data)
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM parties WHERE name = ?", (name,))
    row = cur.fetchone()
    conn.close()
    return row[0]


def _add_quality(client, name, sale_rate=100):
    client.post("/quality", data={"name": name, "sale_rate": str(sale_rate)})
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM quality WHERE name = ?", (name,))
    row = cur.fetchone()
    conn.close()
    return row[0]


def _assert_balance_sheet_balances():
    bs = db.get_balance_sheet()
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01


# --- 1. brokerage kept separate ----------------------------------------
def test_broker_not_offered_as_party_and_brokerage_not_in_party_ledger(client, company):
    broker_id = _add_party(client, "Sep Broker", party_type="Broker",
                           brokerage_type="percentage", brokerage_rate="1")
    db.record_brokerage_payment(broker_id, _today(), 50, "settled")

    for path in ("/transactions", "/recovery", "/reports/ledger"):
        html = client.get(path).get_data(as_text=True)
        assert '"name": "Sep Broker", "type": "Broker"' not in html, path

    r = client.get(f"/reports/ledger?party_id={broker_id}")
    assert "BROK-" not in r.get_data(as_text=True)

    parties_html = client.get("/parties").get_data(as_text=True)
    assert '"status": "Brokerage"' in parties_html


# --- 2. new expense account shows in the expense column ----------------
def test_new_expense_account_is_an_expense_category(client, company):
    acct_id = _add_party(client, "Electricity", party_type="Expense")
    html = client.get("/capital-expense").get_data(as_text=True)
    assert '"name": "Electricity"' in html

    r = client.post("/capital-expense", data={
        "kind": "expense", "category": f"account:{acct_id}", "amount": "700", "date": _today(),
    }, follow_redirects=True)
    assert b"Expense saved" in r.data
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT party_id, amount FROM transactions WHERE voucher_type = 'EXPENSE'")
    assert cur.fetchall() == [(acct_id, 700)]
    conn.close()

    profit = db.get_profit_summary(_today(), _today())
    assert [(e["name"], e["amount"]) for e in profit["other_expenses"]] == [("Electricity", 700)]
    assert profit["net_profit"] == -700
    _assert_balance_sheet_balances()


def test_expense_category_rejects_non_expense_party(client, company):
    customer_id = _add_party(client, "Not An Expense")
    client.post("/capital-expense", data={
        "kind": "expense", "category": f"account:{customer_id}", "amount": "100", "date": _today(),
    })
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT party_id FROM transactions WHERE voucher_type = 'EXPENSE'")
    assert cur.fetchone()[0] == db.get_gl_party_id(db.GL_HOME_EXPENSE)
    conn.close()


# --- 3. payment against an expense account hits Profit & Loss ----------
def test_payment_to_expense_account_reduces_net_profit(client, company):
    acct_id = _add_party(client, "Rent", party_type="Expense")
    client.post("/recovery", data={"party_id": str(acct_id), "mode": "Cash", "amount": "-2500",
                                   "date": _today(), "voucher_type": "RECEIPT"})
    profit = db.get_profit_summary(_today(), _today())
    assert profit["other_expense_total"] == 2500
    assert profit["net_profit"] == -2500
    # not shown as money owed by the expense account on the balance sheet
    bs = db.get_balance_sheet()
    assert all(r["name"] != "Rent" for r in bs["receivables"])
    _assert_balance_sheet_balances()

    # a refund (receipt) from the same account reduces it again
    client.post("/recovery", data={"party_id": str(acct_id), "mode": "Cash", "amount": "500",
                                   "date": _today(), "voucher_type": "RECEIPT"})
    assert db.get_profit_summary(_today(), _today())["other_expense_total"] == 2000
    _assert_balance_sheet_balances()


# --- 4/5. contra edit, delete, Jama/Banam ------------------------------
def _contra(client, legs, url="/contra", description="move"):
    data = {"date": _today(), "description": description,
            "party_id[]": [str(l[0]) for l in legs], "direction[]": [l[1] for l in legs],
            "amount[]": [str(l[2]) for l in legs]}
    return client.post(url, data=data, follow_redirects=True)


def test_contra_jama_banam_sides(client, company):
    a = _add_party(client, "Contra A")
    b = _add_party(client, "Contra B")
    _contra(client, [(a, "DR", 1000), (b, "CR", 1000)])
    assert db.get_party_balance(a) == 1000    # Banam - owes us more
    assert db.get_party_balance(b) == -1000   # Jama - we owe them
    # cash book: Jama leg is money in, Banam leg money out - nets to zero
    t = db.get_cash_taccount(_today(), _today())
    assert [e["party"] for e in t["credit_entries"] if e["ref"].startswith("CONTRA")] == ["Contra B"]
    assert [e["party"] for e in t["debit_entries"] if e["ref"].startswith("CONTRA")] == ["Contra A"]
    assert t["closing_balance"] == t["opening_balance"]

    # the unbalanced / one-sided cases are still rejected
    r = _contra(client, [(a, "DR", 0), (b, "CR", 0)])
    assert b"more than zero" in r.data


def test_contra_entry_can_be_edited_and_deleted(client, company):
    a = _add_party(client, "Edit A")
    b = _add_party(client, "Edit B")
    c = _add_party(client, "Edit C")
    _contra(client, [(a, "DR", 1000), (b, "CR", 1000)])
    vno = db.list_contra_entries()[0]["voucher_no"]

    html = client.get(f"/recovery?edit_contra={vno}").get_data(as_text=True)
    assert '"voucher_no": %d' % vno in html

    r = _contra(client, [(a, "CR", 400), (c, "DR", 400)], url=f"/contra/{vno}/edit", description="fixed")
    assert b"updated" in r.data
    entry = db.get_contra_entry(vno)
    assert entry["description"] == "fixed"
    assert sorted((l["party_id"], l["direction"], l["amount"]) for l in entry["legs"]) == \
        sorted([(a, "CR", 400), (c, "DR", 400)])
    assert db.get_party_balance(b) == 0
    assert db.get_party_balance(a) == -400

    # unbalanced edit is rejected and leaves the entry untouched
    _contra(client, [(a, "CR", 400), (c, "DR", 300)], url=f"/contra/{vno}/edit")
    assert db.get_party_balance(a) == -400

    client.post(f"/contra/{vno}/delete")
    assert db.get_contra_entry(vno) is None
    assert db.get_party_balance(a) == 0


# --- 6/7. booking picked from the Purchase & Sale entry ----------------
def test_entry_against_booking_saves_delivery_with_description(client, company):
    supplier = _add_party(client, "Bk Supplier", party_type="Supplier")
    item = _add_quality(client, "Bk Yarn")
    booking_id = db.create_booking("PURCHASE", _today(), supplier, item, 100, 50)

    r = client.post("/transactions", data={
        "voucher_type": "PURCHASE", "booking_id": str(booking_id), "qty": "40", "rate": "999",
        "date": _today(), "mode": "Cash", "description": "First lot, 40 bags", "do_no": "77",
    }, follow_redirects=True)
    assert b"saved against BK-" in r.data
    deliveries = db.get_booking_deliveries(booking_id)
    assert len(deliveries) == 1
    d = deliveries[0]
    assert (d["qty"], d["rate"], d["description"], d["do_no"]) == (40, 50, "First lot, 40 bags", "77")
    assert db.get_booking(booking_id)["remaining_qty"] == 60


def test_entry_against_booking_of_other_type_is_rejected(client, company):
    customer = _add_party(client, "Bk Customer")
    item = _add_quality(client, "Bk Yarn 2")
    booking_id = db.create_booking("SALE", _today(), customer, item, 10, 50)
    client.post("/transactions", data={
        "voucher_type": "PURCHASE", "booking_id": str(booking_id), "qty": "5",
        "date": _today(), "mode": "Cash",
    })
    assert db.get_booking_deliveries(booking_id) == []


def test_open_bookings_carry_type_party_and_item_for_the_entry_form(client, company):
    customer = _add_party(client, "Bk Cust 3")
    item = _add_quality(client, "Bk Yarn 3")
    db.create_booking("SALE", _today(), customer, item, 10, 50)
    b = db.list_bookings("Open")[0]
    assert (b["voucher_type"], b["party_id"], b["quality_id"]) == ("SALE", customer, item)


# --- 10. stock ledger by count ------------------------------------------
def test_stock_ledger_by_count_and_print(client, company):
    supplier = _add_party(client, "Stk Supplier", party_type="Supplier")
    customer = _add_party(client, "Stk Customer")
    item = _add_quality(client, "Stk Yarn")
    client.post("/transactions", data={"voucher_type": "PURCHASE", "party_id": str(supplier),
                                       "quality_id": str(item), "qty": "100", "rate": "10",
                                       "date": "2026-01-05", "mode": "Cash"})
    client.post("/transactions", data={"voucher_type": "SALE", "party_id": str(customer),
                                       "quality_id": str(item), "qty": "30", "rate": "12",
                                       "date": "2026-02-10", "mode": "Cash"})
    rows = {r["name"]: r for r in db.get_stock_ledger_by_count("2026-02-01", "2026-02-28")}
    r = rows["Stk Yarn"]
    assert (r["opening"], r["qty_in"], r["qty_out"], r["closing"]) == (100, 0, 30, 70)

    page = client.get("/reports/stock?view=ledger&from=2026-02-01&to=2026-02-28")
    assert page.status_code == 200
    assert 'view: "ledger"' in page.get_data(as_text=True)
    pdf = client.get("/reports/pdf/stock_ledger?from=2026-02-01&to=2026-02-28")
    assert pdf.status_code == 200
    assert pdf.data[:4] == b"%PDF"
