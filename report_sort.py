"""
report_sort.py - the sort chosen on screen (Alphabetical / Numerical,
Ascending / Descending) carried into the PDF and Excel output.

The Print / PDF / Excel buttons send `sort=alpha_asc|alpha_desc|num_asc|
num_desc` (nothing = the report's own order). The export routes wrap report
generation in `with report_sort.use(code):` and the report builders call
`apply(rows, name_of, num_of)`, so only the ORDER of rows changes - the print
layout and format stay exactly as they were.
"""
import contextlib
import contextvars

_current = contextvars.ContextVar("report_sort", default=None)


def parse(code):
    if not code or code in ("default", "none"):
        return None
    by, _, order = str(code).partition("_")
    if by not in ("alpha", "num"):
        return None
    return (by, "desc" if order == "desc" else "asc")


@contextlib.contextmanager
def use(code):
    token = _current.set(parse(code))
    try:
        yield
    finally:
        _current.reset(token)


def current():
    return _current.get()


def apply(rows, name_of, num_of):
    """rows sorted per the active choice (a new list); untouched when none."""
    sel = _current.get()
    if not sel:
        return rows
    by, order = sel
    rev = order == "desc"
    if by == "num":
        return sorted(rows, key=lambda r: ((num_of(r) or 0), str(name_of(r) or "").lower()), reverse=rev)
    return sorted(rows, key=lambda r: str(name_of(r) or "").lower(), reverse=rev)
