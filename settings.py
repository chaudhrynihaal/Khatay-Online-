"""
settings.py
------------
Per-tenant settings (company name, color theme, opening cash balance),
stored as key-value rows in the active tenant's own database (via
db.get_connection(), which is already tenant-aware - see db.py's
set_active_db_path()). A JSON file wouldn't be safe here since
multiple companies' web requests can be in flight at once; a row in
each tenant's own SQLite file is naturally isolated per-tenant and
safe for concurrent access.
"""

import db
from werkzeug.security import generate_password_hash, check_password_hash

_DEFAULTS = {
    "company_name": "Your Company Name",
    "theme": "Purple",
    "opening_cash_balance": "0",
    "opening_cash_date": "",
    "opening_cash_code_hash": "",
    "branch_name": "",
    "warehouse_address": "",
    "logo_filename": "",
    "notification_email": "",
    "hardware_tax_rate": "0",
    "hardware_gst_number": "",
}


def _ensure_table():
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
    conn.commit()
    conn.close()


def _get(key):
    _ensure_table()
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else _DEFAULTS.get(key)


def _set(key, value):
    _ensure_table()
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))
    conn.commit()
    conn.close()


def get_company_name():
    return _get("company_name") or _DEFAULTS["company_name"]


def set_company_name(name):
    _set("company_name", (name or "").strip() or _DEFAULTS["company_name"])


def get_theme():
    return _get("theme") or _DEFAULTS["theme"]


def set_theme(theme_name):
    _set("theme", theme_name)


def get_opening_cash_balance():
    amount = _get("opening_cash_balance")
    date_ = _get("opening_cash_date")
    try:
        amount = float(amount) if amount else 0.0
    except (TypeError, ValueError):
        amount = 0.0
    return amount, (date_ or None)


def set_opening_cash_balance(amount, as_of_date):
    _set("opening_cash_balance", float(amount or 0))
    _set("opening_cash_date", as_of_date or "")


def get_notification_email():
    return _get("notification_email") or ""


def set_notification_email(email):
    _set("notification_email", (email or "").strip())


def get_warehouse_address():
    return _get("warehouse_address") or ""


def set_warehouse_address(address):
    _set("warehouse_address", (address or "").strip())


def get_logo_filename():
    return _get("logo_filename") or ""


def set_logo_filename(filename):
    _set("logo_filename", filename or "")


def get_hardware_tax_rate():
    """Percentage - e.g. 17 for 17% GST. 0 means tax invoicing is off:
    bills print as a plain total with no tax breakdown."""
    try:
        return float(_get("hardware_tax_rate") or 0)
    except (TypeError, ValueError):
        return 0.0


def set_hardware_tax_rate(rate):
    _set("hardware_tax_rate", float(rate or 0))


def get_hardware_gst_number():
    return _get("hardware_gst_number") or ""


def set_hardware_gst_number(number):
    _set("hardware_gst_number", (number or "").strip())


# --- Opening Cash: one-time entry, then Admin-only changes (audited) ---
def opening_cash_is_set():
    """True once an opening cash figure/date has been recorded. After
    that, only an Admin may change it."""
    amount, date_ = get_opening_cash_balance()
    return bool(amount) or bool(date_)


def opening_cash_code_required():
    return bool(_get("opening_cash_code_hash"))


def set_opening_cash_code(code):
    """Admin sets (or clears, with a blank value) the optional security
    code required for Opening Cash changes."""
    code = (code or "").strip()
    _set("opening_cash_code_hash", generate_password_hash(code) if code else "")


def check_opening_cash_code(code):
    stored = _get("opening_cash_code_hash")
    if not stored:
        return True
    return check_password_hash(stored, (code or "").strip())


def _ensure_opening_cash_log():
    conn = db.get_connection()
    conn.execute("""CREATE TABLE IF NOT EXISTS opening_cash_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, changed_at TEXT NOT NULL, changed_by TEXT,
        old_amount REAL, new_amount REAL, old_date TEXT, new_date TEXT)""")
    conn.commit()
    conn.close()


def change_opening_cash(amount, as_of_date, username):
    """Saves the new figure and writes who/when/old/new to the log."""
    from datetime import datetime
    _ensure_opening_cash_log()
    old_amount, old_date = get_opening_cash_balance()
    set_opening_cash_balance(amount, as_of_date)
    conn = db.get_connection()
    conn.execute(
        "INSERT INTO opening_cash_log (changed_at, changed_by, old_amount, new_amount, old_date, new_date) VALUES (?,?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), username, old_amount, float(amount or 0), old_date or "", as_of_date or ""))
    conn.commit()
    conn.close()


def get_opening_cash_log(limit=50):
    _ensure_opening_cash_log()
    conn = db.get_connection()
    cur = conn.execute("SELECT changed_at, changed_by, old_amount, new_amount, old_date, new_date "
                       "FROM opening_cash_log ORDER BY id DESC LIMIT ?", (limit,))
    cols = ["changed_at", "changed_by", "old_amount", "new_amount", "old_date", "new_date"]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    conn.close()
    return rows


def get_branch_name():
    """Branch / city line printed on the Outstanding D.O report."""
    return _get("branch_name") or ""


def set_branch_name(name):
    _set("branch_name", (name or "").strip())


# --- watermark (see watermark.py) ---
def get_wm(key, default=""):
    return _get(key) or default


def set_wm(key, value):
    _set(key, value or "")
