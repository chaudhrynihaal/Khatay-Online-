"""Third round (Change Requirements PDF): one-time Admin-only Opening
Cash with audit log + optional security code, city-wise Receivable /
Payable ledgers with sorting, and the global Enter / shortcut / mobile
assets being wired into every page."""
from datetime import date

import db
import master
import settings
import app as app_module


def _today():
    return date.today().isoformat()


def _party(client, name, city="", ptype="Customer", opening="0"):
    client.post("/parties", data={"name": name, "city": city, "party_type": ptype, "opening_balance": opening})
    conn = db.get_connection()
    pid = conn.execute("SELECT id FROM parties WHERE name = ?", (name,)).fetchone()[0]
    conn.close()
    return pid


# --- Opening Cash -------------------------------------------------------
def test_opening_cash_removed_from_settings(client, company):
    html = client.get("/settings").get_data(as_text=True)
    assert "openingCashBalance" not in html
    assert "Opening Cash Balance" not in client.get("/static/js/pages/yarn-settings.js").get_data(as_text=True)


def test_opening_cash_first_entry_then_locked_for_non_admin(client, company):
    r = client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "5000", "opening_cash_date": "2026-01-01"})
    assert r.status_code == 302
    assert settings.get_opening_cash_balance() == (5000.0, "2026-01-01")

    # a regular (non-admin) staff user can no longer change it
    uid = master.create_user(company["id"], "staff1", "staffpass123", role="staff", full_name="Staff")
    c2 = app_module.app.test_client()
    with c2.session_transaction() as sess:
        sess["user_id"] = uid
    c2.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "1", "opening_cash_date": "2026-02-01"})
    assert settings.get_opening_cash_balance() == (5000.0, "2026-01-01")
    page = c2.get("/reports/cashbook").get_data(as_text=True)
    assert '"can_change": false' in page and '"log": []' in page


def test_opening_cash_admin_change_logged_and_code_enforced(client, company):
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "100", "opening_cash_date": "2026-01-01"})
    # admin sets a security code while changing
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "200", "opening_cash_date": "2026-01-01",
                                                         "new_security_code": "9911"})
    assert settings.get_opening_cash_balance()[0] == 200.0
    assert settings.opening_cash_code_required()
    # wrong code -> refused, right code -> accepted
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "300", "opening_cash_date": "2026-01-01", "security_code": "0000"})
    assert settings.get_opening_cash_balance()[0] == 200.0
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "300", "opening_cash_date": "2026-01-01", "security_code": "9911"})
    assert settings.get_opening_cash_balance()[0] == 300.0
    log = settings.get_opening_cash_log()
    assert [(l["old_amount"], l["new_amount"]) for l in log] == [(200.0, 300.0), (100.0, 200.0), (0.0, 100.0)]
    assert all(l["changed_by"] == "testadmin" for l in log)


# --- City-wise ledgers ----------------------------------------------------
def _seed_receivables(client):
    qid = None
    a = _party(client, "Amir", "Delhi", opening="1000")
    z = _party(client, "Zaid", "Delhi", opening="5000")
    m = _party(client, "Mona", "Lahore", opening="300")
    n = _party(client, "Nocity", "", opening="70")
    return a, z, m, n


def test_city_filter_sort_and_totals(client, company):
    _seed_receivables(client)
    rows = db.get_receivable_aging(_today())
    assert {r["party_name"]: r["party_city"] for r in rows} == {"Amir": "Delhi", "Zaid": "Delhi", "Mona": "Lahore", "Nocity": ""}

    v = db.apply_aging_view(rows, city="Delhi", sort="num_desc")
    assert [g["party_name"] for g in v["groups"]] == ["Zaid", "Amir"]
    assert v["total"] == 6000

    v = db.apply_aging_view(rows, sort="alpha_desc")
    assert [g["party_name"] for g in v["groups"]] == ["Zaid", "Nocity", "Mona", "Amir"]

    v = db.apply_aging_view(rows, sort="num_asc", group_by_city=True)
    assert [c["city"] for c in v["cities"]] == ["Delhi", "Lahore", db.NO_CITY_LABEL]
    assert [c["total"] for c in v["cities"]] == [6000, 300, 70]
    assert [g["party_name"] for g in v["groups"]] == ["Amir", "Zaid", "Mona", "Nocity"]

    v = db.apply_aging_view(rows, city=db.NO_CITY_LABEL)
    assert [g["party_name"] for g in v["groups"]] == ["Nocity"]
    assert db.list_party_cities() == ["Delhi", "Lahore", db.NO_CITY_LABEL]


def test_receivable_page_and_exports_accept_city_and_sort(client, company):
    _seed_receivables(client)
    page = client.get("/reports/receivable?city=Delhi&sort=num_desc").get_data(as_text=True)
    assert '"party_name": "Zaid"' in page and '"party_name": "Mona"' not in page
    assert 'cityTotals:' in page and '"city": "Lahore"' in page
    assert client.get("/reports/payable?city=Delhi").status_code == 200
    for kind in ("pdf", "excel"):
        r = client.get(f"/reports/{kind}/receivable?city=Delhi&sort=alpha_desc&by_city=1")
        assert r.status_code == 200, kind
        assert r.headers["Content-Type"].startswith("application/")


# --- global behaviour wired into every page -------------------------------
def test_global_script_and_mobile_css_loaded(client, company):
    html = client.get("/reports/receivable").get_data(as_text=True)
    assert "js/khatay-global.js" in html
    css = client.get("/static/ds/styles.css").get_data(as_text=True)
    assert "mobile.css" in css
    js = client.get("/static/js/khatay-global.js").get_data(as_text=True)
    for k in ("F2", "F3", "F4", "F6", "F7"):
        assert k in js
    assert '"F5"' not in js
