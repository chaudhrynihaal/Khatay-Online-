"""Urgent fix: Payable / Receivable ledgers must use each party's NET balance
(the same calculation as the party ledger), so a settled party never shows."""
import re

import fitz
import pytest

import db
import report_builders as rb
import app as app_module
from test_amendments_4 import _p, _q, _txn

M = 1_000_000
AS_OF = "2026-12-31"


def _set_opening(pid, amount, detailed=None):
    c = db.get_connection()
    c.execute("UPDATE parties SET opening_balance = ? WHERE id = ?", (amount, pid))
    c.commit(); c.close()


def _shown(kind, name):
    rows = db.get_receivable_aging(AS_OF) if kind == "receivable" else db.get_payable_aging(AS_OF)
    return sum(r["outstanding"] for r in rows if r["party_name"] == name)


def _everywhere(client, name, pid, expect):
    """expect = signed net balance (+ Dr / receivable, - Cr / payable). Every screen must agree."""
    led = db.get_party_ledger(pid)
    assert abs(led["closing_balance"] - expect) < 0.01
    assert abs(db.get_party_net_balance(pid) - expect) < 0.01
    assert abs(db.get_party_balance(pid) - expect) < 0.01
    assert abs(_shown("receivable", name) - max(expect, 0)) < 0.01
    assert abs(_shown("payable", name) - max(-expect, 0)) < 0.01
    # balance sheet lines
    bs = db.get_balance_sheet()
    assert abs(sum(r["amount"] for r in bs["receivables"] if r["name"] == name) - max(expect, 0)) < 0.01
    assert abs(sum(r["amount"] for r in bs["payables"] if r["name"] == name) - max(-expect, 0)) < 0.01
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01
    # trial balance row
    tb = [r for r in db.get_trial_balance()[0] if r["name"] == name]
    assert abs((tb[0]["balance"] if tb else 0) - expect) < 0.01
    # Outstanding D.O (receivable only) + the page's own payload
    do = {x["name"]: x for x in rb.get_outstanding_do(AS_OF)["parties"]}
    assert (name in do) == (expect > 0.005)
    if expect > 0.005:
        assert abs(-do[name]["total"] - expect) < 0.01
    # parties list page
    page = client.get("/parties").get_data(as_text=True)
    if abs(expect) > 0.005:
        obj = re.search(r'\{[^{}]*"name": "%s"[^{}]*\}' % re.escape(name), page).group(0)      # tojson sorts keys
        bal = float(re.search(r'"balance": ([0-9.]+)', obj).group(1)); st = re.search(r'"status": "(\w+)"', obj).group(1)
        assert abs(bal - abs(expect)) < 0.01 and st == ("Receivable" if expect > 0 else "Payable")


def test_opening_8m_dr_purchase_8m_is_settled_and_in_neither_ledger(client, company):
    pid = _p(client, "Mode Textile", opening="0"); q = _q(client)
    _set_opening(pid, 8 * M)                                              # 8 million Debit
    _txn("PURCHASE", "2026-12-05", pid, 8 * M, quality_id=q, qty=100, rate=80_000)
    assert _shown("payable", "Mode Textile") == 0 and _shown("receivable", "Mode Textile") == 0
    _everywhere(client, "Mode Textile", pid, 0)


def test_opening_8m_dr_purchase_10m_payable_2m(client, company):
    pid = _p(client, "Mode Textile"); q = _q(client)
    _set_opening(pid, 8 * M)
    _txn("PURCHASE", "2026-12-05", pid, 10 * M, quality_id=q, qty=100, rate=100_000)
    assert _shown("payable", "Mode Textile") == 2 * M                      # net, not the gross 10 million
    _everywhere(client, "Mode Textile", pid, -2 * M)


def test_opening_8m_dr_purchase_5m_receivable_3m(client, company):
    pid = _p(client, "Mode Textile"); q = _q(client)
    _set_opening(pid, 8 * M)
    _txn("PURCHASE", "2026-12-05", pid, 5 * M, quality_id=q, qty=50, rate=100_000)
    assert _shown("receivable", "Mode Textile") == 3 * M and _shown("payable", "Mode Textile") == 0
    _everywhere(client, "Mode Textile", pid, 3 * M)


def test_opening_8m_cr_sale_8m_settled(client, company):
    pid = _p(client, "Cr Party"); q = _q(client)
    _set_opening(pid, -8 * M)                                             # 8 million Credit
    _txn("SALE", "2026-12-05", pid, 8 * M, quality_id=q, qty=100, rate=80_000)
    _everywhere(client, "Cr Party", pid, 0)
    assert "Cr Party" not in [r["party_name"] for r in db.get_payable_aging(AS_OF) + db.get_receivable_aging(AS_OF)]


def test_detailed_opening_entries_count_everywhere(client, company):
    """Imported invoice-level openings: the ledger already used them; the summaries/BS/TB must too."""
    pid = _p(client, "Detail Co"); q = _q(client)
    c = db.get_connection()
    c.execute("INSERT INTO opening_entries (party_id, entry_type, date, reference, item_name, amount, credit_days) VALUES (?,?,?,?,?,?,?)",
              (pid, "receivable", "2026-01-10", "OLD-1", "x", 800, 5))
    c.execute("INSERT INTO opening_entries (party_id, entry_type, date, reference, item_name, amount, credit_days) VALUES (?,?,?,?,?,?,?)",
              (pid, "receivable", "2026-02-10", "OLD-2", "x", 200, 5))
    c.commit(); c.close()
    _txn("RECEIPT", "2026-03-01", pid, 300)
    _everywhere(client, "Detail Co", pid, 700)
    lines = [(r["voucher_display"], r["outstanding"]) for r in db.get_receivable_aging(AS_OF) if r["party_name"] == "Detail Co"]
    assert sum(a for _, a in lines) == 700 and lines[0] == ("OLD-1", 500)  # oldest invoice absorbs the receipt first
    _txn("PURCHASE", "2026-03-05", pid, 700, quality_id=q, qty=1, rate=700)
    _everywhere(client, "Detail Co", pid, 0)                               # settled -> in neither ledger


def test_advance_receipt_before_sale_and_mixed_postings(client, company):
    pid = _p(client, "Adv Co"); q = _q(client)
    _txn("RECEIPT", "2026-01-01", pid, 500)                                # advance before any sale
    _txn("SALE", "2026-02-01", pid, 800, quality_id=q, qty=8, rate=100)
    _everywhere(client, "Adv Co", pid, 300)                                # 800 sale - 500 advance
    _txn("PAYMENT", "2026-02-10", pid, 50)                                 # we paid them: more receivable
    _txn("CONTRA_CR", "2026-02-11", pid, 100)
    _everywhere(client, "Adv Co", pid, 250)


def test_totals_match_parties_and_balance_sheet(client, company):
    q = _q(client)
    data = [("A1", 8 * M, "PURCHASE", 8 * M), ("B1", 8 * M, "PURCHASE", 10 * M), ("C1", 8 * M, "PURCHASE", 5 * M),
            ("D1", -8 * M, "SALE", 8 * M), ("E1", 0, "SALE", 1000), ("F1", 0, "PURCHASE", 400)]
    for n, ob, vt, amt in data:
        pid = _p(client, n); _set_opening(pid, ob)
        _txn(vt, "2026-12-05", pid, amt, quality_id=q, qty=1, rate=amt)
    rec = sum(r["outstanding"] for r in db.get_receivable_aging(AS_OF))
    pay = sum(r["outstanding"] for r in db.get_payable_aging(AS_OF))
    bs = db.get_balance_sheet(AS_OF)
    assert abs(rec - sum(r["amount"] for r in bs["receivables"])) < 0.01
    assert abs(pay - sum(r["amount"] for r in bs["payables"])) < 0.01
    assert rec == 3 * M + 1000 and pay == 2 * M + 400
    # every party: summary line == Parties Ledger balance
    c = db.get_connection(); ids = dict(c.execute("SELECT name, id FROM parties WHERE is_gl = 0").fetchall()); c.close()
    for name, pid in ids.items():
        bal = db.get_party_ledger(pid)["closing_balance"]
        assert abs(_shown("receivable", name) - max(bal, 0)) < 0.01 and abs(_shown("payable", name) - max(-bal, 0)) < 0.01
    assert abs(bs["total_assets"] - bs["total_liabilities_and_equity"]) < 0.01


def test_printed_pdf_and_excel_equal_screen(client, company):
    q = _q(client)
    p1 = _p(client, "Mode Textile", city="Faisalabad"); _set_opening(p1, 8 * M)
    _txn("PURCHASE", "2026-12-05", p1, 10 * M, quality_id=q, qty=100, rate=100_000)        # payable 2M
    p2 = _p(client, "Sale Cust", city="Lahore"); _set_opening(p2, 8 * M)
    _txn("PURCHASE", "2026-12-05", p2, 5 * M, quality_id=q, qty=50, rate=100_000)          # receivable 3M
    p3 = _p(client, "Settled Co"); _set_opening(p3, 8 * M)
    _txn("PURCHASE", "2026-12-05", p3, 8 * M, quality_id=q, qty=80, rate=100_000)           # settled
    for kind, name, amt, absent in (("payable", "Mode Textile", "2,000,000", ("Sale Cust", "Settled Co")),
                                     ("receivable", "Sale Cust", "3,000,000", ("Mode Textile", "Settled Co"))):
        pdf = client.get(f"/reports/pdf/{kind}?as_of={AS_OF}")
        t = "".join(pg.get_text() for pg in fitz.open(stream=pdf.data, filetype="pdf"))
        assert name in t and amt in t and all(a not in t for a in absent), kind
        import io, openpyxl
        ws = openpyxl.load_workbook(io.BytesIO(client.get(f"/reports/excel/{kind}?as_of={AS_OF}").data)).active
        flat = [c for r in ws.iter_rows(values_only=True) for c in r if c is not None]
        assert name in flat and (2 * M if kind == "payable" else 3 * M) in flat
        assert all(a not in flat for a in absent)
    do = fitz.open(stream=client.get(f"/reports/pdf/outstanding_do?as_of={AS_OF}").data, filetype="pdf")
    t = "".join(pg.get_text() for pg in do)
    assert "Sale Cust" in t and "-3,000,000" in t and "Mode Textile" not in t and "Settled Co" not in t
    # party ledger PDF / Excel carry the same closing balance as the screen
    for pid, closing in ((p1, -2 * M), (p2, 3 * M), (p3, 0)):
        t = "".join(pg.get_text() for pg in fitz.open(stream=client.get(f"/reports/pdf/ledger?party_id={pid}").data, filetype="pdf"))
        assert (f"{abs(closing):,.2f}" in t) if closing else ("Settled" in t)
        ws = openpyxl.load_workbook(io.BytesIO(client.get(f"/reports/excel/ledger?party_id={pid}").data)).active
        last = [r for r in ws.iter_rows(values_only=True) if r and r[0] is not None][-1]
        assert abs(last[-1] - closing) < 0.01


def test_pages_show_net_amounts(client, company):
    q = _q(client)
    pid = _p(client, "Mode Textile"); _set_opening(pid, 8 * M)
    _txn("PURCHASE", "2026-12-05", pid, 10 * M, quality_id=q, qty=1, rate=10 * M)
    pay = client.get(f"/reports/payable?as_of={AS_OF}").get_data(as_text=True)
    assert '"party_name": "Mode Textile"' in pay and '"subtotal": 2000000.0' in pay
    assert '"party_name": "Mode Textile"' not in client.get(f"/reports/receivable?as_of={AS_OF}").get_data(as_text=True).split("groups:")[1].split("doData")[0]
