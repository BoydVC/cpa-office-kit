"""On a substitute W-9, recover unlabeled fields from lines near a TIN, signature or date.

A field is filled only when US-address or structural-name grammar parses it from
the page. The payment list and prior year may confirm a parse; they never fill a
blank, and a grammatical read is not blanked because it disagrees. Not Boyd-signed.
"""
import re

from . import certmean as CM
from . import names as N
from . import usaddr as UA
from .subw9 import looks_like_label

TIN_LINE = re.compile(r"(?<!\d)(\d{3}[-\s]?\d{2}[-\s]?\d{4}|\d{2}[-\s]?\d{7}|\d{9})(?!\d)")
SIG_LINE = re.compile(r"(?i)\b(signature|sign here|signed by|signum)\b")
DATE_LINE = re.compile(r"(?i)\bdate\b|\b(20\d{2}|1[0-2][/-]\d{1,2}[/-]20\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s+20\d{2})\b")
CITYZIP = re.compile(r"(?i)\b[A-Za-z].+,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?\b")
STREET = re.compile(r"(?i)\b(\d{1,5}\s+\S+.*(st|rd|ave|dr|ln|ct|blvd|way|pike|hwy|pl|ter|cir|row|rise|close|mews|gate|hill|bank|walk|yard)\b.*)")
SKIP = re.compile(r"(?i)perjury|withholding|certify|taxpayer identification|fatca|requester|"
                  r"do not send|under penalties|u\.?s\.? person")


def _box(seg):
    return seg[1] if len(seg) > 1 else (0, 0, 0, 0)


def _cy(box):
    return (box[1] + box[3]) / 2.0


def _kind(text):
    t = (text or "").strip()
    if not t or looks_like_label(t) or SKIP.search(t) or SIG_LINE.search(t):
        return ""
    if UA.parse_csz(t):
        return "citystatezip"
    if UA.parse_street(t):
        return "address"
    if TIN_LINE.search(t) and len(re.sub(r"\D", "", t)) in (9,) and len(t) < 40:
        return "tin"
    # a short proper-looking line can be a name; long sentences are not
    words = t.split()
    if 1 <= len(words) <= 8 and not t.endswith("?") and not t.endswith(":") and not SKIP.search(t):
        if CM.certification_meaning([t]):
            return ""
        return "name"
    return ""


def candidates(segs, used=None):
    """Return unlabeled lines near a TIN, signature or date anchor."""
    used = used or set()
    anchors = []
    for i, s in enumerate(segs):
        t = s[0] or ""
        role = None
        if TIN_LINE.search(t) and len(re.sub(r"\D", "", t)) >= 9:
            role = "tin"
        elif SIG_LINE.search(t):
            role = "sig"
        elif DATE_LINE.search(t):
            role = "date"
        if role:
            anchors.append((i, role, _cy(_box(s))))
    if not anchors:
        return []
    out, seen = [], set()
    for i, s in enumerate(segs):
        if i in used:
            continue
        t = (s[0] or "").strip()
        if t in seen or not t:
            continue
        kind = _kind(t)
        if not kind or kind == "tin":
            continue
        y = _cy(_box(s))
        near = False
        for j, role, ay in anchors:
            # same neighborhood: within ~80 px, or one/two lines above a TIN or signature
            if abs(y - ay) <= 80 or (0 < ay - y <= 120 and role in ("tin", "sig")):
                near = True
                break
        if not near:
            continue
        seen.add(t)
        out.append({"kind": kind, "text": t, "near": role})
    return out


def attach_to_parse(raw, segs, used=None):
    if not raw:
        return raw
    cands = candidates(segs, used)
    sub = raw.setdefault("substitute", {})
    sub["anchor_candidates"] = cands
    return raw


def _vendor_names(v):
    names = [v.get("name") or ""] + list(v.get("names") or [])
    rec = v.get("recipient") or {}
    names += [rec.get("name") or "", rec.get("business") or ""]
    return [n for n in names if n]


def _vendor_addr(v):
    rec = v.get("recipient") or {}
    return (v.get("address") or rec.get("address") or "",
            v.get("citystatezip") or rec.get("citystatezip") or "")


def _prior_rows(v, sources):
    from . import classtype as CT
    return [row for row in (sources or {}).get("prior") or [] if CT._same_identity(v, row)]


def agrees_name(text, vendor, sources=None):
    got = N.norm_name(text)
    if not got:
        return False
    for n in _vendor_names(vendor):
        if N.similarity(got, N.norm_name(n)) >= 0.85:
            return True
    for row in _prior_rows(vendor, sources):
        if N.similarity(got, N.norm_name(row.get("name") or row.get("business") or "")) >= 0.85:
            return True
    return False


def agrees_address(street, city, vendor, sources=None):
    va, vc = _vendor_addr(vendor)
    hit = N.same_address(street or va, city or vc, va, vc)
    if hit is True:
        return True
    for row in _prior_rows(vendor, sources):
        if N.same_address(street or row.get("address"), city or row.get("citystatezip"),
                          row.get("address"), row.get("citystatezip")) is True:
            return True
    return False


def extra_names(w9):
    """Name strings that may be used to match a vendor before fields are filled."""
    out = []
    for c in ((w9 or {}).get("substitute") or {}).get("anchor_candidates") or []:
        if c.get("kind") in ("name", "business") and c.get("text"):
            out.append(c["text"])
    return out


def accept_fields(v, w9, sources=None):
    """Fill blank substitute fields from page grammar only. Agreement is confirmation, not a fill or a blank."""
    if not w9 or not w9.get("substitute"):
        return w9
    UA.fill_w9(w9)
    # Ledger/prior agreement is recorded for later proof; it does not write or
    # erase a grammatically parsed field. An unread-field gate still refuses an
    # automatic issue draft when a read field disagrees with a second source.
    sub = w9.setdefault("substitute", {})
    f = w9.get("fields") or {}
    sub["grammar_confirmed"] = {
        "name": bool((f.get("name") or f.get("business")) and agrees_name(f.get("name") or f.get("business"), v, sources)),
        "address": bool((f.get("address") or f.get("citystatezip")) and agrees_address(f.get("address"), f.get("citystatezip"), v, sources)),
    }
    return w9
