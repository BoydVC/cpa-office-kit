"""US address and structural name grammar for substitute and messy W-9 pages.

A field is read only when this grammar parses it from the page. The payment
list and prior-year register may confirm a parse; they never fill a blank.
State codes and ZIP format are language-independent. Not Boyd-signed.
"""
import re

USPS = set("""
    AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS
    MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV
    WI WY DC
""".split())

# Full words first so "Street" is not eaten as "St" in the middle of a token.
# Include the invented-street suffixes used on this desk (Lane, Walk, Row, ...).
SUFF_ALT = (
    "street|avenue|boulevard|highway|parkway|terrace|circle|court|drive|lane|"
    "place|road|walk|row|close|rise|yard|mews|gate|hill|bank|"
    "pkwy|blvd|hwy|ave|dr|ln|ct|rd|st|ter|cir|pl|way"
)
UNIT_ALT = r"(?:suite|ste|apartment|apt|unit|floor|fl|#)\s*-?\s*[A-Za-z0-9]+"
SKIP = re.compile(
    r"(?i)\b(perjury|withholding|certify|taxpayer identification|fatca|"
    r"requester|do not send|under penalties|u\.?s\.? person|signature|"
    r"sign here|signed by|form w-?9|department of the treasury|"
    r"internal revenue|request for taxpayer|bin-|slot-|tag-|stock-tag)\b"
)
ENTITY = re.compile(
    r"(?i)\b(inc|llc|l\.l\.c|corp|co|ltd|llp|lp|pllc|pc|p\.c|"
    r"incorporated|corporation|company|group|trust|estate|partners|"
    r"partnership|associates|services|studio|clinic)\.?\s*$"
)


def _unglue(text):
    """Insert a space at a lower-to-Upper boundary and around a glued unit."""
    t = re.sub(r"^(\s*\d{1,6})(?=[A-Za-z])", r"\1 ", text or "")
    t = re.sub(r"([a-z])([A-Z])", r"\1 \2", t)
    t = re.sub(r"(?i)(?<=[a-z])(ste|suite|apt|unit|fl)(?=\d)", r" \1 ", t)
    return re.sub(r"\s+", " ", t).strip()


def parse_csz(text):
    """A 'City, ST 12345' (or 12345-6789) line, spaces optional, USPS state only."""
    t = (text or "").strip().rstrip(":")
    if not t or len(t) > 80:
        return ""
    m = re.match(
        r"^\s*([A-Za-z][A-Za-z .'\-]{1,60}?),\s*([A-Za-z]{2})\s*-?\s*(\d{5}(?:-\d{4})?)\s*$",
        t,
    )
    if not m:
        # fully glued: Quillhaven,MD21197
        m = re.match(
            r"^\s*([A-Za-z][A-Za-z.'\-]{1,60}),([A-Za-z]{2})(\d{5}(?:-\d{4})?)\s*$",
            t,
        )
    if not m:
        return ""
    city, st, zip_ = m.group(1).strip(), m.group(2).upper(), m.group(3)
    if st not in USPS:
        return ""
    if re.search(r"\d", city):
        return ""
    city = _unglue(city)
    return f"{city}, {st} {zip_}"


def parse_street(text):
    """House number + street name + USPS (or desk) suffix, optional unit; spaces optional."""
    raw = (text or "").strip().rstrip(":")
    if not raw or len(raw) > 80 or SKIP.search(raw):
        return ""
    t = _unglue(raw)
    # If unglue did nothing useful, still try the original (already spaced) line.
    for cand in (t, raw):
        m = re.match(
            rf"^\s*(\d{{1,6}})\s+([A-Za-z][A-Za-z0-9.'\-]*(?:\s+[A-Za-z][A-Za-z0-9.'\-]*){{0,6}})\s+"
            rf"({SUFF_ALT})\.?(?:\s+({UNIT_ALT}))?\s*$",
            cand,
            re.I,
        )
        if not m:
            # glued number+name+suffix, optional glued unit: 4457StaveethRise, 1337LeechwinWalkSte133
            m = re.match(
                rf"^\s*(\d{{1,6}})([A-Za-z][A-Za-z0-9.'\-]*)({SUFF_ALT})\.?"
                rf"(?:\s*({UNIT_ALT}))?\s*$",
                cand,
                re.I,
            )
        if not m:
            continue
        num, name, suff, unit = m.group(1), m.group(2).strip(), m.group(3), m.group(4) or ""
        name = _unglue(name)
        if not name or parse_csz(cand):
            continue
        # Street name should look like a proper noun, not a sentence.
        if SKIP.search(name):
            continue
        parts = [num, name, suff[0].upper() + suff[1:] if suff else suff]
        if unit:
            unit = re.sub(r"\s+", " ", unit).strip()
            unit = re.sub(r"(?i)^(ste|suite|apt|unit|fl)\s*(\S+)$",
                          lambda m: m.group(1)[0].upper() + m.group(1)[1:].lower() + " " + m.group(2),
                          unit)
            unit = unit[0].upper() + unit[1:] if unit and not unit[0].isupper() else unit
            parts.append(unit)
        return " ".join(p for p in parts if p)
    return ""


def looks_like_name(text):
    """A short proper-looking name or trade name, not an address, TIN, or form caption."""
    t = (text or "").strip()
    if not t or len(t) > 80 or t.endswith(":") or t.endswith("?"):
        return False
    if SKIP.search(t) or parse_street(t) or parse_csz(t):
        return False
    if re.search(r"\d{5}", t):
        return False
    if re.search(r",\s*[A-Z0-9]{1,2}\b(?!\.)", t) and not ENTITY.search(t):
        return False                    # a garbled 'City, ST 2l I69' / 'Cross, I' line, not a name
    if re.search(r"(?i)\bW\s?-?\s?[9g]\b|W-[9g]", t):
        return False                    # a form title ('... korvaava W-9')
    if any(len(w) >= 18 and not re.search(r"[a-z][A-Z]", w) for w in re.split(r"[\s\-]+", t)):
        return False                    # a glued caption, not a name
    digits = re.sub(r"\D", "", t)
    if len(digits) == 9 and len(t) <= 20:
        return False
    # Take the part after a same-line label, if any.
    if ":" in t:
        t = t.split(":")[-1].strip()
        if not t:
            return False
    words = re.split(r"[\s,]+", t.replace("&", " ").replace(".", " "))
    words = [w for w in words if w]
    if not (1 <= len(words) <= 8):
        return False
    letters = sum(ch.isalpha() or ch.isspace() or ch in ".'&-" for ch in t)
    if letters < 0.7 * max(len(t), 1):
        return False
    # Classification options and foreign sentences usually start lowercase.
    if t[0].islower():
        return False
    if not any(w[:1].isupper() for w in words):
        return False
    # A single glued token is a name only with an entity suffix or internal caps
    # (HeadbankFamilyTrust), not a long caption (Danepodatkowedostawcy).
    if len(words) == 1:
        token = words[0]
        if ENTITY.search(token):
            return True
        internals = sum(1 for a, b in zip(token, token[1:]) if a.islower() and b.isupper())
        return internals >= 1 and len(token) <= 48
    # Two or more capitalized tokens, or an entity suffix, or an ampersand firm.
    if ENTITY.search(t) or "&" in (text or ""):
        return True
    caps = sum(1 for w in words if w[:1].isupper())
    return caps >= 2 and caps >= len(words) - 1


def is_label_line(text):
    t = (text or "").strip()
    if not t:
        return False
    if t.endswith(":") or t.endswith("?"):
        return True
    # Unseen-language label with a trailing colon already handled; a same-line
    # label is "Caption: Value".
    if ":" in t and not looks_like_name(t.split(":")[-1]) and not parse_street(t.split(":")[-1]) and not parse_csz(t.split(":")[-1]):
        return True
    return False


def _after_colon(text):
    if ":" not in (text or ""):
        return ""
    return (text or "").split(":")[-1].strip()


def page_lines(w9=None, leftover=None, segs=None):
    """Unique leftover / unread / anchor / segment strings, in page order."""
    seen = set()
    out = []

    def add(text):
        t = (text or "").strip()
        if not t or t in seen:
            return
        seen.add(t)
        out.append(t)

    for t in leftover or []:
        add(t)
        extra = _after_colon(t)
        if extra and extra != t:
            add(extra)
    if w9:
        sub = w9.get("substitute") or {}
        for key in ("leftover", "unread"):
            for t in sub.get(key) or []:
                add(t)
                extra = _after_colon(t)
                if extra and extra != t:
                    add(extra)
        for c in sub.get("anchor_candidates") or []:
            add(c.get("text") or "")
        # w9["spelled"] is typo-correction records, not page lines; do not parse it.
    if segs:
        for s in segs:
            add(s[0] if isinstance(s, (list, tuple)) else s)
    return out


def _values_before_labels(lines):
    """True when this page prints each value above its label (more values sit right before a label than after)."""
    def val(t):
        return bool(parse_street(t) or parse_csz(t) or looks_like_name(t))
    def lab(t):
        return t.rstrip().endswith(":") and not val(t)
    before = sum(1 for a, b in zip(lines, lines[1:]) if val(a) and lab(b))
    after = sum(1 for a, b in zip(lines, lines[1:]) if lab(a) and val(b))
    return before >= 2 and before > after


def name_candidates(lines):
    """Name-shaped lines in structural positions: after a colon label, or before a street/CSZ."""
    if _values_before_labels(lines):
        out = []
        for a, b in zip(lines, lines[1:]):
            if looks_like_name(a) and b.rstrip().endswith(":"):
                out.append(a)
        if out:
            return out
    after = []
    prev_label = False
    first_addr = None
    for i, t in enumerate(lines):
        if parse_street(t) or parse_csz(t):
            if first_addr is None:
                first_addr = i
            prev_label = False
            continue
        value = _after_colon(t) if ":" in t and _after_colon(t) else t
        if is_label_line(t) and not looks_like_name(value) and not parse_street(value) and not parse_csz(value):
            prev_label = True
            continue
        if looks_like_name(value) and (prev_label or (":" in t and _after_colon(t))):
            after.append(value)
        prev_label = False
    if after:
        return after
    # No after-label names: only a tight person or entity shape above the address
    # cluster (never a 3-word caption like "Some Unrelated Phrase").
    loose = []
    for i, line in enumerate(lines):
        value = _after_colon(line) if ":" in line and looks_like_name(_after_colon(line)) else line
        if not looks_like_name(value):
            continue
        if first_addr is not None and i > first_addr:
            continue
        words = [w for w in re.split(r"[\s,]+", value.replace("&", " ")) if w]
        if ENTITY.search(value) or "&" in value:
            loose.append(value)
        elif len(words) == 1 and re.search(r"[a-z][A-Z]", value):
            loose.append(value)
        elif len(words) == 2 and all(w[:1].isupper() for w in words):
            loose.append(value)
        elif len(words) == 3 and all(w[:1].isupper() for w in words) and re.fullmatch(r"[A-Za-z]\.", words[1]):
            loose.append(value)
    return loose


def fill_fields(fields, leftover=None, segs=None, w9=None):
    """Fill blank name / business / street / city-state-ZIP from grammar only."""
    f = fields if fields is not None else {}
    lines = page_lines(w9=w9, leftover=leftover, segs=segs)
    if not (f.get("address") or "").strip():
        for t in lines:
            got = parse_street(t)
            if got:
                f["address"] = got
                break
    if not (f.get("citystatezip") or "").strip():
        for t in lines:
            got = parse_csz(t)
            if got:
                f["citystatezip"] = got
                break
    names = name_candidates(lines)
    if not (f.get("name") or "").strip() and names:
        f["name"] = names[0]
    if not (f.get("business") or "").strip() and len(names) >= 2 and names[1] != f.get("name"):
        f["business"] = names[1]
    return f


def fill_w9(w9, leftover=None, segs=None):
    """Apply grammar fill to a W-9 record's fields. Never copies an outside source."""
    if not w9:
        return w9
    f = dict(w9.get("fields") or w9.get("text") or {})
    fill_fields(f, leftover=leftover, segs=segs, w9=w9)
    if "fields" in w9 or "text" not in w9:
        w9["fields"] = f
    if "text" in w9:
        w9["text"] = f
    return w9
