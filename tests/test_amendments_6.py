"""Change Request (7 items): admin-only Opening Cash icon, report look,
Outstanding D.O sorting, mobile fonts, sorting in every report, booking edit,
watermark on vouchers and delivery orders."""
import io
import re

import fitz
import pytest

import db
import master
import settings
import watermark
import voucher_print
import report_builders as rb
import app as app_module
from test_amendments_4 import _p, _q, _txn


def _staff(company, name="st1", can_edit=False):
    uid = master.create_user(company["id"], name, "staffpass123", role="staff", full_name=name)
    if can_edit:
        master.set_can_edit(uid, True)
    c = app_module.app.test_client()
    with c.session_transaction() as sess:
        sess["user_id"] = uid
    return c


# ---------- 1. Opening Cash: Admin only, via the icon on the Daily Cash Book ----------
def test_opening_cash_admin_only_even_first_entry_and_icon_only_for_admin(client, company):
    staff = _staff(company, can_edit=True)                       # even with edit rights
    staff.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "10", "opening_cash_date": "2026-01-01"})
    assert settings.opening_cash_is_set() is False
    html = staff.get("/reports/daily-cashbook").get_data(as_text=True)
    assert '"is_admin": false' in html and '"log": []' in html
    client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "500", "opening_cash_date": "2026-01-01",
                                                         "return_to": "/reports/daily-cashbook?date=2026-12-01"})
    assert settings.get_opening_cash_balance() == (500.0, "2026-01-01")
    r = client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "600", "opening_cash_date": "2026-01-01",
                                                             "return_to": "/reports/daily-cashbook?date=2026-12-01"})
    assert r.headers["Location"].endswith("/reports/daily-cashbook?date=2026-12-01")   # back to the Daily Cash Book
    assert '"is_admin": true' in client.get("/reports/daily-cashbook").get_data(as_text=True)
    js = client.get("/static/js/pages/yarn-report-daily-cashbook.js").get_data(as_text=True)
    assert "OpeningCashIcon" in js and "o.is_admin" in js
    # no open redirect
    r = client.post("/reports/cashbook/opening-cash", data={"opening_cash_balance": "1", "opening_cash_date": "2026-01-01", "return_to": "//evil.com"})
    assert "evil.com" not in r.headers["Location"]


# ---------- 2/4. Look + mobile fonts ----------
def test_report_theme_and_mobile_font_rules(client, company):
    css = client.get("/static/ds/mobile.css").get_data(as_text=True)
    for token in (".k-report", "#000080", "#008080", "#8B0000", "Times New Roman", "--text-body-size: 14px", ".k-do-cols { column-count: 1"):
        assert token in css, token
    shell = client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)
    assert 'startsWith("report")' in shell and "k-report" in shell


# ---------- 3. Receivable = Outstanding D.O only, with sorting ----------
def _seed_do(client):
    q = _q(client)
    rows = [("ZULFI TEXTILE", "Delhi", 300), ("AMIR TRADERS", "Delhi", 100), ("MONA MILLS", "Lahore", 900), ("NOCITY CO", "", 50)]
    for n, city, amt in rows:
        pid = _p(client, n, city)
        _txn("SALE", "2026-12-10", pid, amt, quality_id=q, qty=10, rate=amt / 10, do_no="D" + n[:2])
    return rows


def test_receivable_is_outstanding_do_only_with_five_sort_options(client, company):
    _seed_do(client)
    names = lambda d: [p["name"] for p in d["parties"]]
    f = lambda **k: rb.get_outstanding_do("2026-12-16", **k)
    assert names(f(sort="alpha_asc")) == ["AMIR TRADERS", "MONA MILLS", "NOCITY CO", "ZULFI TEXTILE"]
    assert names(f(sort="alpha_desc")) == ["ZULFI TEXTILE", "NOCITY CO", "MONA MILLS", "AMIR TRADERS"]
    assert names(f(sort="num_asc")) == ["NOCITY CO", "AMIR TRADERS", "ZULFI TEXTILE", "MONA MILLS"]
    assert names(f(sort="num_desc")) == ["MONA MILLS", "ZULFI TEXTILE", "AMIR TRADERS", "NOCITY CO"]
    d = f(sort="num_desc", by_city=True)                                  # city-wise, largest first inside each city
    assert [c["city"] for c in d["cities"]] == ["Delhi", "Lahore", db.NO_CITY_LABEL]
    assert [c["total"] for c in d["cities"]] == [-400, -900, -50]
    assert names(d) == ["ZULFI TEXTILE", "AMIR TRADERS", "MONA MILLS", "NOCITY CO"]
    assert names(f(city="Delhi", sort="alpha_asc")) == ["AMIR TRADERS", "ZULFI TEXTILE"]          # sorting + city together
    assert names(f(city=db.NO_CITY_LABEL)) == ["NOCITY CO"]
    # page: only the Outstanding D.O view, no Ledger view switch left
    page = "".join(app_module.app.test_client().get("/").get_data(as_text=True) for _ in [])
    html = client.get("/reports/receivable?sort=num_desc&by_city=1").get_data(as_text=True)
    assert "doData:" in html and 'view: "do"' in html
    js = client.get("/static/js/pages/yarn-report-receivable.js").get_data(as_text=True)
    assert "Ledger view" not in js and "OutstandingDO" in js
    shell = client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)
    for label in ("Alphabetical", "Numerical", "Ascending", "Descending", "City-wise"):
        assert label in shell, label
    j = client.get("/api/reports/outstanding-do?as_of=2026-12-16&sort=alpha_desc&city=Delhi").get_json()
    assert [p["name"] for p in j["parties"]] == ["ZULFI TEXTILE", "AMIR TRADERS"]
    r = client.get("/reports/pdf/outstanding_do?as_of=2026-12-16&sort=num_desc&by_city=1")
    assert r.status_code == 200
    t = fitz.open(stream=r.data, filetype="pdf")[0].get_text()
    assert "City: Delhi" in t and "City: Lahore" in t and "City: City not set" in t and "Delhi total" in t


def test_payable_page_city_wise_and_sort(client, company):
    q = _q(client)
    for n, city, amt in (("SUP B", "Delhi", 100), ("SUP A", "Lahore", 500)):
        _txn("PURCHASE", "2026-12-10", _p(client, n, city, ptype="Supplier"), amt, quality_id=q, qty=1, rate=amt)
    html = client.get("/reports/payable?by_city=1&sort=num_desc").get_data(as_text=True)
    assert "cityGroups:" in html and "byCity: true" in html
    # city-wise: cities A-Z (Delhi before Lahore), each city's parties sorted inside it
    assert html.index('"party_name": "SUP B"') < html.index('"party_name": "SUP A"')
    plain = client.get("/reports/payable?sort=num_desc").get_data(as_text=True)     # not city-wise: largest first overall
    seg = plain[plain.index("\n      groups:"):plain.index("\n      total:")]        # the flat list, not the per-city copy
    assert seg.index('"party_name": "SUP A"') < seg.index('"party_name": "SUP B"')


# ---------- 5. Sorting in every report ----------
@pytest.mark.parametrize("page", ["yarn-report-trial-balance", "yarn-report-balance-sheet", "yarn-report-profit", "yarn-report-stock",
                                    "yarn-report-quality-ledger", "yarn-report-brokerage", "yarn-report-ledger", "yarn-report-cashbook",
                                    "yarn-report-daily-cashbook", "yarn-report-payable", "yarn-report-receivable"])
def test_every_report_page_has_the_four_sort_options(client, company, page):
    js = client.get(f"/static/js/pages/{page}.js").get_data(as_text=True)
    assert "useReportSort" in js or "AgingControls" in js, page
    shell = client.get("/static/js/pages/ds-shell.js").get_data(as_text=True)
    for label in ("Alphabetical", "Numerical", "Ascending", "Descending"):
        assert label in shell


# ---------- 6. Booking edit ----------
def _post_edit(c, bid, **kw):
    data = {"voucher_type": "SALE", "date": "2026-12-02", "party_id": "", "quality_id": "", "qty": "100", "rate": "50", "delivery_terms": ""}
    data.update({k: str(v) for k, v in kw.items()})
    return c.post(f"/bookings/{bid}/edit", data=data)


def test_booking_edit_sale_and_purchase_without_deliveries(client, company):
    a = _p(client, "Bk A"); b = _p(client, "Bk B", ptype="Supplier"); q1 = _q(client, "ITEM 1"); q2 = _q(client, "ITEM 2")
    sale = db.create_booking("SALE", "2026-12-01", a, q1, 100, 50)
    pur = db.create_booking("PURCHASE", "2026-12-01", b, q1, 200, 40)
    _post_edit(client, sale, voucher_type="SALE", party_id=b, quality_id=q2, qty=150, rate=55, delivery_terms="ex-mill", date="2026-12-05")
    bk = db.get_booking(sale)
    assert (bk["party_id"], bk["quality_id"], bk["qty"], bk["rate"], bk["delivery_terms"], bk["date"]) == (b, q2, 150, 55, "ex-mill", "2026-12-05")
    assert bk["amount"] == 150 * 55 and bk["remaining_qty"] == 150
    _post_edit(client, pur, voucher_type="PURCHASE", party_id=a, quality_id=q1, qty=250, rate=41)    # purchase booking too
    assert db.get_booking(pur)["qty"] == 250 and db.get_booking(pur)["voucher_type"] == "PURCHASE"
    _post_edit(client, pur, voucher_type="SALE", party_id=a, quality_id=q1, qty=250, rate=41)         # type can change while undelivered
    assert db.get_booking(pur)["voucher_type"] == "SALE"
    rows = db.get_entry_audit(entry_type="BOOKING")[0]
    assert len(rows) == 3 and rows[0]["user"] == "testadmin" and any(c["field"] == "qty" for c in rows[-1]["changes"])


def test_booking_edit_rules_with_deliveries_cancelled_and_permissions(client, company):
    a = _p(client, "Bk C"); b = _p(client, "Bk D"); q = _q(client)
    bid = db.create_booking("SALE", "2026-12-01", a, q, 100, 50)
    db.deliver_booking(bid, 60)
    _post_edit(client, bid, party_id=b, quality_id=q, qty=100)                                       # party locked
    assert db.get_booking(bid)["party_id"] == a
    _post_edit(client, bid, party_id=a, quality_id=q, qty=40)                                        # below delivered
    assert db.get_booking(bid)["qty"] == 100
    _post_edit(client, bid, party_id=a, quality_id=q, qty=60, rate=60)                               # fully delivered now
    bk = db.get_booking(bid); assert bk["status"] == "Delivered" and bk["rate"] == 60
    _post_edit(client, bid, party_id=a, quality_id=q, qty=80)                                        # raise qty -> Open again
    assert db.get_booking(bid)["status"] == "Open" and db.get_booking(bid)["remaining_qty"] == 20
    c2 = db.create_booking("SALE", "2026-12-01", a, q, 10, 5); db.cancel_booking(c2)
    _post_edit(client, c2, party_id=a, quality_id=q, qty=99)
    assert db.get_booking(c2)["qty"] == 10                                                           # cancelled: untouched
    staff = _staff(company, "nopriv")
    _post_edit(staff, bid, party_id=a, quality_id=q, qty=77)
    assert db.get_booking(bid)["qty"] == 80                                                          # no edit rights
    ed = _staff(company, "editor9", can_edit=True)
    _post_edit(ed, bid, party_id=a, quality_id=q, qty=90)
    assert db.get_booking(bid)["qty"] == 90                                                          # edit rights ok
    page = client.get(f"/bookings?status=All&edit={bid}")                 # arriving from a booking's detail page
    assert page.status_code == 200 and f"editId: {bid}" in page.get_data(as_text=True)
    assert client.get("/bookings").status_code == 200
    js = client.get("/static/js/pages/yarn-bookings.js").get_data(as_text=True)
    assert "EditDialog" in js and "Edit booking" in client.get("/static/js/pages/yarn-booking-detail.js").get_data(as_text=True)


# ---------- 7. Watermark ----------
def _png(path, color=(200, 30, 30)):
    from PIL import Image
    Image.new("RGB", (120, 60), color).save(path)


def _vouchers(client):
    a = _p(client, "WM Co"); q = _q(client)
    ids = {"RECEIPT": _txn("RECEIPT", "2026-12-15", a, 1000), "PAYMENT": _txn("PAYMENT", "2026-12-15", a, 500),
           "EXPENSE": _txn("EXPENSE", "2026-12-15", a, 70),
           "SALE": _txn("SALE", "2026-12-15", a, 900, quality_id=q, qty=9, rate=100, do_no="77")}
    return ids


def _text(path):
    return "".join(p.get_text() for p in fitz.open(path))


def test_watermark_text_on_all_four_documents_and_all_designs(client, company, tmp_path):
    ids = _vouchers(client)
    settings.set_company_name("SS OFFICE")
    for design in [d["id"] for d in watermark.DESIGNS]:
        client.post("/settings", data={"company_name": "SS OFFICE", "theme": "Purple", "wm_source": "text", "wm_text": "ORIGINAL COPY",
                                       "wm_design": design, "wm_strength": "medium"})
        assert settings.get_wm("wm_design") == design
        for kind, tid in ids.items():
            r = client.get(f"/transaction/{tid}/print")
            assert r.status_code == 200 and r.data[:4] == b"%PDF", (design, kind)
            doc = fitz.open(stream=r.data, filetype="pdf")
            assert "ORIGINAL COPY" in "".join(p.get_text() for p in doc), (design, kind)
    # company-name source
    client.post("/settings", data={"company_name": "SS OFFICE", "theme": "Purple", "wm_source": "name", "wm_design": "center", "wm_strength": "bold"})
    t = _text_of(client, ids["RECEIPT"])
    assert t.count("SS OFFICE") >= 2                                  # watermark + normal header
    # off => nothing extra
    client.post("/settings", data={"company_name": "SS OFFICE", "theme": "Purple", "wm_source": "off"})
    assert "ORIGINAL COPY" not in _text_of(client, ids["PAYMENT"])


def _text_of(client, tid):
    return "".join(p.get_text() for p in fitz.open(stream=client.get(f"/transaction/{tid}/print").data, filetype="pdf"))


def test_watermark_image_upload_validation_and_preview(client, company, tmp_path):
    ids = _vouchers(client)
    png = tmp_path / "logo.png"; _png(png)
    before = len(fitz.open(stream=client.get(f"/transaction/{ids['RECEIPT']}/print").data, filetype="pdf")[0].get_images())
    r = client.post("/settings", data={"company_name": "X", "theme": "Purple", "wm_source": "image", "wm_design": "tiled", "wm_strength": "light",
                                       "wm_image": (io.BytesIO(png.read_bytes()), "logo.png")}, content_type="multipart/form-data")
    assert settings.get_wm("wm_filename") == "watermark.png"
    after = len(fitz.open(stream=client.get(f"/transaction/{ids['SALE']}/print").data, filetype="pdf")[0].get_images())
    assert after > before                                              # the image is on the page
    client.post("/settings", data={"company_name": "X", "theme": "Purple", "wm_source": "image", "wm_image": (io.BytesIO(b"x"), "bad.exe")},
                content_type="multipart/form-data")
    assert settings.get_wm("wm_filename") == "watermark.png"          # bad type rejected, old image kept
    p = client.get("/settings/watermark-preview?source=text&text=PREVIEW&design=diagonal")
    assert p.status_code == 200 and p.data[:4] == b"%PDF" and "PREVIEW" in fitz.open(stream=p.data, filetype="pdf")[0].get_text()
    html = client.get("/settings").get_data(as_text=True)
    assert "wmDesigns" in html and "Diagonal" in html and "Repeating pattern" in html
    js = client.get("/static/js/pages/yarn-settings.js").get_data(as_text=True)
    assert "Watermark on printed documents" in js and "Preview on a sample voucher" in js


def test_watermark_failure_never_blocks_a_voucher(client, company, monkeypatch):
    ids = _vouchers(client)
    client.post("/settings", data={"company_name": "X", "theme": "Purple", "wm_source": "text", "wm_text": "ABC", "wm_design": "center"})
    monkeypatch.setattr(watermark, "draw", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = client.get(f"/transaction/{ids['RECEIPT']}/print")
    assert r.status_code == 200 and r.data[:4] == b"%PDF"
