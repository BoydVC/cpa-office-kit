"""Small parsers for the money and date strings found in bank exports and statements."""
import re
from datetime import date, datetime

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

_AMT = re.compile(r"^\(?\s*([+-])?\s*\$?\s*([+-])?\s*(\d{1,3}(?:,\d{3})+|\d+)?(\.\d{1,2})?\s*\)?\s*([+-])?\s*(CR|DR|CREDIT|DEBIT)?$",
                  re.I)


def cents(text):
    """'$1,234.56' -> 123456; '(12.00)', '12.00-', '-$12', '12.00 CR' are handled. Returns None if not money."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(round(float(text) * 100))
    s = str(text).strip().replace("\u2212", "-").replace(" ", "")
    if not s or s in ("-", "--"):
        return None
    m = _AMT.match(s)
    if not m or (m.group(3) is None and m.group(4) is None):
        return None
    whole = (m.group(3) or "0").replace(",", "")
    frac = (m.group(4) or ".00")[1:].ljust(2, "0")
    v = int(whole) * 100 + int(frac)
    neg = s.startswith("(") and s.endswith(")")
    if "-" in (m.group(1), m.group(2), m.group(5)):
        neg = not neg
    if (m.group(6) or "").upper() in ("DR", "DEBIT"):
        neg = True
    return -v if neg else v


def fmt(c, sign=True):
    if c is None:
        return ""
    s = f"{abs(c) / 100:,.2f}"
    return ("-" if c < 0 and sign else "") + s


_DATE_PATTERNS = [
    (re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})"), "ymd"),
    (re.compile(r"^(\d{4})(\d{2})(\d{2})"), "ymd"),
    (re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$"), "mdy"),
    (re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2})$"), "mdy2"),
    (re.compile(r"^(\d{1,2})-(\d{1,2})-(\d{4})$"), "mdy"),
    (re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$"), "mdy"),
    (re.compile(r"^(\d{1,2})[- ]([A-Za-z]{3})[A-Za-z]*[- ,]+(\d{2,4})$"), "dmony"),
    (re.compile(r"^([A-Za-z]{3})[A-Za-z]*\.? (\d{1,2}),? (\d{4})$"), "mondy"),
    (re.compile(r"^(\d{1,2})/(\d{1,2})$"), "md"),
    (re.compile(r"^([A-Za-z]{3})[A-Za-z]*\.? (\d{1,2})$"), "mond"),
]


def to_date(text, year_hint=None, period=None):
    """US-style dates. 'MM/DD' without a year takes the year that puts it inside (or nearest) the statement period."""
    if text is None:
        return None
    if isinstance(text, datetime):
        return text.date()
    if isinstance(text, date):
        return text
    s = str(text).strip()
    for rx, kind in _DATE_PATTERNS:
        m = rx.match(s)
        if not m:
            continue
        try:
            if kind == "ymd":
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if kind == "mdy":
                return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
            if kind == "mdy2":
                return date(2000 + int(m.group(3)), int(m.group(1)), int(m.group(2)))
            if kind == "dmony":
                y = int(m.group(3))
                return date(y + 2000 if y < 100 else y, MONTHS[m.group(2).lower()[:3]], int(m.group(1)))
            if kind == "mondy":
                return date(int(m.group(3)), MONTHS[m.group(1).lower()[:3]], int(m.group(2)))
            if kind in ("md", "mond"):
                mo = int(m.group(1)) if kind == "md" else MONTHS[m.group(1).lower()[:3]]
                d = int(m.group(2))
                return _place_year(mo, d, year_hint, period)
        except (ValueError, KeyError):
            return None
    return None


def _place_year(mo, d, year_hint, period):
    if period:
        start, end = period
        best = None
        for y in {start.year, end.year, start.year - 1, end.year + 1}:
            try:
                c = date(y, mo, d)
            except ValueError:
                continue
            gap = 0 if start <= c <= end else min(abs((c - start).days), abs((c - end).days))
            if best is None or gap < best[0]:
                best = (gap, c)
        return best[1] if best else None
    return date(year_hint or date.today().year, mo, d)
