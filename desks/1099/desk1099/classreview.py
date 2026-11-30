"""Fast human review for an unread tax classification: group those vendors, crop the class area, one key per class.

A class is never inferred from the name, an Inc suffix, the ledger or the prior year — same rule as the reader.
Setting a class here is a review fix only: it does not approve the line, change the desk's issue/hold/no-form
call, or relax partnership, medical-corporation or unread-field gates. Not Boyd-signed.
"""
from __future__ import annotations

import io
import os

from . import review

# Vendors whose class was not read from the page. Already-read classes that still need judgment
# (LLC taxed as partnership, medical corporation) stay on the ordinary queue, not this screen.
UNREAD_CODES = frozenset({"class_unclear", "line3_unread", "llc_no_code", "class_other"})
JUDGED_READ = frozenset({"llc_partnership", "medical_corp"})

# One keystroke per class. 6–8 include the LLC letter so a second press is not required.
KEYS = {
    "1": {"classification": "individual", "llc_code": "", "label": "Individual / sole proprietor"},
    "2": {"classification": "c_corp", "llc_code": "", "label": "C corporation"},
    "3": {"classification": "s_corp", "llc_code": "", "label": "S corporation"},
    "4": {"classification": "partnership", "llc_code": "", "label": "Partnership"},
    "5": {"classification": "trust", "llc_code": "", "label": "Trust / estate"},
    "6": {"classification": "llc", "llc_code": "C", "label": "LLC taxed as C"},
    "7": {"classification": "llc", "llc_code": "S", "label": "LLC taxed as S"},
    "8": {"classification": "llc", "llc_code": "P", "label": "LLC taxed as P"},
}


def flag_codes(v):
    out = set()
    for f in v.get("flags") or []:
        out.add(f["code"] if isinstance(f, dict) else str(f))
    return out


def page_class(v):
    f = v.get("w9_fields") or (v.get("fields") if "w9_file" not in v and v.get("fields") else None) or {}
    return f.get("classification") or ""


def is_unread_class(v):
    """True when the matched page's class was not read and the vendor is still open for review."""
    if not v.get("review") or v.get("status") in ("approved", "fixed", "auto"):
        return False
    codes = flag_codes(v)
    cls = page_class(v) or (v.get("recipient") or {}).get("classification") or ""
    if cls and (codes & JUDGED_READ) and not (codes & UNREAD_CODES):
        return False
    if codes & UNREAD_CODES:
        return True
    if "entity_judgment" in codes and not cls:
        return True
    return False


def unread_vendors(b):
    """Open vendors in this batch whose class was not read from the page, in batch order."""
    return [v for v in b["vendors"] if is_unread_class(v)]


def apply_key(batch, vid, key, note=""):
    """Log a classification fix for this vendor. Does not approve and does not change the decision."""
    k = str(key).strip()
    if k not in KEYS:
        raise ValueError("class key must be 1–8")
    fx = {"classification": KEYS[k]["classification"], "llc_code": KEYS[k]["llc_code"]}
    return review.log(batch, vid, "fix", fx, note=note or f"class key {k}: {KEYS[k]['label']}")


def crop_class(img):
    """A horizontal band of the page that covers official line 3 and a substitute class row.

    Official Federal tax classification sits in the upper third; table-style substitutes print the
    class on a mid-form row. A slightly wide band is better than missing the marks.
    """
    w, h = img.size
    top, bot = int(h * 0.16), max(int(h * 0.52), int(h * 0.16) + 40)
    return img.crop((0, top, w, min(h, bot)))


def class_png(src, dest):
    """Rasterize a W-9 (or load an image), crop the class area, and write PNG to dest."""
    from . import ocr
    img = ocr.rasterize(src, 1, 110) if src.lower().endswith(".pdf") else ocr.load_image(src)
    crop = crop_class(img)
    crop.save(dest, "PNG")
    return dest
