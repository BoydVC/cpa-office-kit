"""Name and address normalization for matching payments to W-9s."""
import difflib
import re

SUFFIXES = {"llc", "l l c", "inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "pllc",
            "pc", "pa", "lp", "llp", "lllp", "plc"}
STOP = {"the"}
ABBR = {"svc": "service", "svcs": "services", "srvcs": "services", "mgmt": "management", "assoc": "associates",
        "assocs": "associates", "bros": "brothers", "intl": "international", "natl": "national", "mfg": "manufacturing",
        "ctr": "center", "dept": "department", "eng": "engineering", "engr": "engineering", "hvac": "hvac", "and": "and"}


PERSON_COMMA = re.compile(r"^\s*([A-Za-z][A-Za-z'-]+)\s*,\s*([A-Za-z][A-Za-z.'\s-]*?)\s*$")


def norm_name(s):
    s = (s or "").strip()
    # "Galloway, Kofi" -> "Kofi Galloway" (only when the part after the comma is not a business suffix)
    m = PERSON_COMMA.match(s)
    if m and re.sub(r"[^a-z ]", "", m.group(2).lower()).strip() not in SUFFIXES:
        s = f"{m.group(2)} {m.group(1)}"
    s = s.lower().replace("&", " and ").replace("+", " and ")
    # ledger account numbers: "Ortega Painting #4471", "Ortega Painting acct 4471"
    s = re.sub(r"\s*(#|\bacct\.?\s*#?|\baccount\s*#?|\bvendor\s*#)\s*\w*\d\w*\s*$", "", s)
    s = re.sub(r"\b(d/?b/?a|doing business as|t/a|aka)\b.*$", "", s)
    s = re.sub(r"[.,'’`]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    toks = [ABBR.get(t, t) for t in s.split() if t not in STOP]
    while toks and toks[-1] in SUFFIXES:
        toks.pop()
    # "l l c" spelled with spaces
    j = " ".join(toks)
    j = re.sub(r"\s+l l c$", "", j)
    return j


def dba_part(s):
    m = re.search(r"\b(?:d/?b/?a|doing business as|t/a)\b\s*(.*)$", (s or "").lower())
    return norm_name(m.group(1)) if m else ""


def similarity(a, b):
    """0..1 similarity of two normalized names: max of sequence ratio and token-set overlap."""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    seq = difflib.SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / len(ta | tb)
    # "Ortega Painting" vs "Jaime Ortega Painting": one name contains the other
    contain = 0.0
    if ta <= tb or tb <= ta:
        contain = min(len(ta), len(tb)) / max(len(ta), len(tb))
    return max(seq, jac, contain * 0.95)


def norm_street(s):
    s = (s or "").lower()
    s = re.sub(r"[.,#]", " ", s)
    rep = {"street": "st", "avenue": "ave", "road": "rd", "drive": "dr", "boulevard": "blvd", "lane": "ln",
           "court": "ct", "place": "pl", "suite": "ste", "highway": "hwy", "parkway": "pkwy", "circle": "cir",
           "north": "n", "south": "s", "east": "e", "west": "w", "apartment": "apt", "unit": "unit", "terrace": "ter"}
    return " ".join(rep.get(t, t) for t in s.split())


def zip5(s):
    m = re.search(r"\b(\d{5})(?:-\d{4})?\b\s*$", (s or "").strip())
    return m.group(1) if m else ""


def same_address(a_street, a_cityzip, b_street, b_cityzip):
    """True/False, or None when either side is blank (nothing to compare)."""
    if not (a_street or a_cityzip) or not (b_street or b_cityzip):
        return None
    sa, sb = norm_street(a_street), norm_street(b_street)
    za, zb = zip5(a_cityzip), zip5(b_cityzip)
    if za and zb and za != zb:
        return False
    if sa and sb:
        if difflib.SequenceMatcher(None, sa, sb).ratio() >= 0.85:
            return True
        # the same building with and without a suite or unit
        cut = lambda x: re.split(r"\s(?:ste|apt|unit|fl|rm|bldg)\b", x)[0].strip()
        ca, cb = cut(sa), cut(sb)
        return bool(ca) and ca == cb and (ca != sa or cb != sb) and (sa.startswith(sb) or sb.startswith(sa))
    return True


def compact(n):
    """A normalized name with its spaces removed, for OCR that runs words together."""
    c = (n or "").replace(" ", "")
    # a business suffix OCR ran into the name ('mistletoeglassrepaircorporation')
    for suf in ("corporation", "incorporated", "company", "pllc", "corp", "llc", "inc", "ltd"):
        if c.endswith(suf) and len(c) >= len(suf) + 5:
            return c[: -len(suf)]
    return c
