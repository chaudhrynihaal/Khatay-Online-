"""
report_builders.py - the data behind the Daily Cash Book (SS Brokerage
format) and the Outstanding D.O view of the Receivable Ledger.

Everything is computed here, on the server, once; the web page, the
JSON API, the PDF and the Excel export all read these same structures so
they can never disagree.
"""
from datetime import date, datetime, timedelta

import db

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _iso(d):
    if d is None:
        return date.today().isoformat()
    if hasattr(d, "isoformat"):
        return d.isoformat()[:10]
    return str(d)[:10]


# ------------------------------------------------------------------
# Daily Cash Book
# ------------------------------------------------------------------
def _entry(r, debit=None, credit=None, qty=None, rate=None, days=None):
    ref = db.format_voucher_no(r["voucher_type"], r["voucher_no"])
    desc = (r["description"] or "").strip()
    return {
        "id": r["id"], "ref": ref, "name": r["party_name"] or desc or "-",
        "name_ur": r.get("name_ur") or "", "quality": desc, "qty": qty, "rate": rate,
        "debit": debit, "credit": credit, "detail": (ref + (" " + desc if desc else "")).strip(),
        "days": days, "mode": r["cash_or_cheque"] or "", "zero": (debit == 0 or credit == 0),
        "voucher_type": r["voucher_type"],
    }


def get_daily_cash_book(report_date=None, print_date=None):
    day = _iso(report_date)
    d = date.fromisoformat(day)
    opening = db.get_cash_opening_balance(day)

    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT t.id, t.voucher_type, t.voucher_no, t.date, t.amount, t.description, t.cash_or_cheque,
                  t.qty, t.rate, t.credit_days, t.do_no, p.name, p.name_ur, q.name
           FROM transactions t LEFT JOIN parties p ON p.id = t.party_id
           LEFT JOIN quality q ON q.id = t.quality_id
           WHERE t.date = ? ORDER BY t.id""", (day,))
    cols = ["id", "voucher_type", "voucher_no", "date", "amount", "description", "cash_or_cheque", "qty", "rate",
            "credit_days", "do_no", "party_name", "name_ur", "item_name"]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    conn.close()

    rec, pay, exp, other_in, other_out, pur, sal = [], [], [], [], [], [], []
    cheque_net = 0.0
    for r in rows:
        vt, amt = r["voucher_type"], r["amount"] or 0.0
        if vt == "RECEIPT":
            rec.append(_entry(r, credit=amt))
            if (r["cash_or_cheque"] or "").lower() == "cheque":
                cheque_net += amt
        elif vt == "PAYMENT":
            pay.append(_entry(r, debit=amt))
            if (r["cash_or_cheque"] or "").lower() == "cheque":
                cheque_net -= amt
        elif vt == "EXPENSE":
            exp.append(_entry(r, debit=amt))
        elif vt in ("CAPITAL_IN", "CONTRA_CR"):
            other_in.append(_entry(r, credit=amt))
        elif vt in ("CAPITAL_OUT", "CONTRA_DR"):
            other_out.append(_entry(r, debit=amt))
        elif vt == "PURCHASE":
            e = _entry(r, credit=amt, qty=r["qty"], rate=r["rate"], days=r["credit_days"])
            e["name"] = r["party_name"] or "-"
            e["quality"] = r["item_name"] or r["description"] or ""
            e["detail"] = (e["ref"] + (" " + (r["do_no"] or "") if r["do_no"] else "")).strip()
            pur.append(e)
        elif vt == "SALE":
            e = _entry(r, debit=amt, qty=r["qty"], rate=r["rate"], days=r["credit_days"])
            e["quality"] = r["item_name"] or r["description"] or ""
            e["detail"] = (e["ref"] + (" " + (r["do_no"] or "") if r["do_no"] else "")).strip()
            sal.append(e)

    def total(entries, key):
        return sum((e[key] or 0.0) for e in entries)

    t_rec = total(rec, "credit")
    t_pay = -total(pay, "debit")
    t_exp = -total(exp, "debit")
    t_other = total(other_in, "credit") - total(other_out, "debit")

    import report_sort
    sections = []
    def add(code, title, entries, tot, kind="cash"):
        entries = report_sort.apply(entries, lambda e: e["name"], lambda e: e["credit"] if e["credit"] is not None else e["debit"])
        if entries:                                  # empty sections are hidden
            sections.append({"code": code, "title": title, "entries": entries, "total": tot, "kind": kind})
    add("01", "RECOVERY", rec, t_rec)
    add("02", "PAYMENTS", pay, t_pay)
    add("EXP", "EXPENSES", exp, t_exp)
    add("03", "PURCHASE", pur, total(pur, "qty"), "record")
    add("04", "SALE", sal, -total(sal, "qty"), "record")
    add("05", "CAPITAL & CONTRA", other_in + other_out, t_other)

    closing = opening + t_rec + t_pay + t_exp + t_other
    return {
        "company": None, "report_date": day, "weekday": WEEKDAYS[d.weekday()],
        "print_date": _iso(print_date), "opening_balance": round(opening, 2),
        "sections": sections,
        "summary": {"cheque": round(cheque_net, 2) if cheque_net else None,
                    "net_cash": round(closing - cheque_net, 2), "total": round(closing, 2)},
        "prev_date": (d - timedelta(days=1)).isoformat(), "next_date": (d + timedelta(days=1)).isoformat(),
    }


# ------------------------------------------------------------------
# Outstanding D.O (old-software layout of the Receivable Ledger)
# ------------------------------------------------------------------
def _days_between(a, b):
    try:
        return (date.fromisoformat(str(b)[:10]) - date.fromisoformat(str(a)[:10])).days
    except (ValueError, TypeError):
        return 0


def get_outstanding_do(as_of=None, hide_zero=True, sort="alpha_asc", city="", by_city=False):
    """sort: alpha_asc / alpha_desc (by party name) or num_asc / num_desc (by
    amount outstanding). city filters to one city ("City not set" for
    parties without one); by_city groups the blocks under city headings
    (cities A-Z, "City not set" last), each with its own total."""
    as_of = _iso(as_of)
    rows = db.get_receivable_aging(as_of)

    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, name_ur, phone, city FROM parties")
    info = {r[0]: {"name_ur": r[2], "phone": (r[3] or "").strip(), "city": r[4]} for r in cur.fetchall()}
    cur.execute("SELECT id, sale_rate FROM quality")
    std_rate = {r[0]: r[1] for r in cur.fetchall()}
    # rate difference = invoice rate minus the booking's rate (when the sale
    # came from a booking) or the item's standard sale rate
    cur.execute("SELECT t.id, b.rate FROM transactions t JOIN bookings b ON b.id = t.booking_id WHERE t.voucher_type = 'SALE'")
    booking_rate = dict(cur.fetchall())
    conn.close()

    import urdu
    parties, order = {}, []
    for r in rows:
        pid = r["party_id"]
        if pid not in parties:
            order.append(pid)
            i = info.get(pid, {})
            parties[pid] = {"party_id": pid, "name": r["party_name"],
                            "name_ur": i.get("name_ur") or urdu.to_urdu(r["party_name"]),
                            "phone": i.get("phone") or None, "lines": []}
        vt = r.get("voucher_type")
        is_opening = r["voucher_no"] is None
        is_sale = vt == "SALE"
        code = {"SALE": "SAL", "PAYMENT": "PYM", "CONTRA_DR": "CTR"}.get(vt, "OPN" if is_opening else "SAL")
        do = (r["do_no"] or str(r["voucher_no"] if r["voucher_no"] is not None else "")).strip()
        ref = r["voucher_display"] if (is_opening or not is_sale) else (do if do.upper().startswith("DO") else "DO " + do)
        base = booking_rate.get(r.get("txn_id")) or std_rate.get(r.get("quality_id")) or None
        rate_diff = round(r["rate"] - base, 2) if (r["rate"] and base) else None
        parties[pid]["lines"].append({
            "ref": ref, "amount": r["outstanding"], "full_amount": r["full_amount"],
            "qty": r["qty"] or None, "rate": r["rate"] or None, "rate_diff": rate_diff,
            "quality": r["item_name"] if r["item_name"] and r["item_name"] != "-" else "",
            "days": _days_between(r["date"], as_of), "code": code, "date": r["date"],
            "is_overdue": r["is_overdue"], "voucher_no": r["voucher_no"], "txn_id": r.get("txn_id"),
            # credit days complete = the due date (entry date + credit days) has been reached or passed
            "due_date": r["due_date"], "status": r["status"], "is_due": bool(r["is_overdue"] or r["status"] == "Due today"),
            "credit_days": r["credit_days"],
        })
    out = []
    for pid in order:
        p = parties[pid]
        total = sum(l["amount"] for l in p["lines"])
        if hide_zero and abs(total) < 0.005:
            continue
        last = max(p["lines"], key=lambda l: (l["date"] or "", l["voucher_no"] or 0))
        p["dues_last_item"] = last["amount"]
        # "Red" = credit days complete (due date reached or passed), so "Dues From All Red"
        # is the sum of the party's red lines.
        p["dues_all_red"] = sum(l["amount"] for l in p["lines"] if l.get("is_due"))
        p["total"] = -total                      # receivables print as negatives
        p["ledger_subtotal"] = total
        out.append(p)
    sort = sort if sort in db.SORT_OPTIONS else "alpha_asc"
    want = (city or "").strip()
    for p in out:
        p["city"] = (info.get(p["party_id"], {}).get("city") or "").strip() or db.NO_CITY_LABEL
    if want and want.lower() != "all":
        out = [p for p in out if p["city"].lower() == want.lower()]
    if sort.startswith("num"):
        key = lambda p: (p["ledger_subtotal"], p["name"].lower())
    else:
        key = lambda p: p["name"].lower()
    rev = sort.endswith("desc")
    out.sort(key=key, reverse=rev)
    cities = {}
    for p in out:
        cities.setdefault(p["city"], []).append(p)
    city_list = [{"city": c, "parties": cities[c], "total": -sum(x["ledger_subtotal"] for x in cities[c])}
                 for c in sorted(cities, key=lambda c: (c == db.NO_CITY_LABEL, c.lower()))]
    if by_city:
        out = [p for c in city_list for p in c["parties"]]
    return {"title": "OutStanding D.O", "as_of": as_of, "branch": None, "parties": out, "sort": sort,
            "by_city": bool(by_city), "city_filter": want, "cities": [{"city": c["city"], "total": c["total"]} for c in city_list],
            "grand_total": -sum(p["ledger_subtotal"] for p in out)}
