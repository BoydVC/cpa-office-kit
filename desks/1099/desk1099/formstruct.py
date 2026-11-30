"""Official IRS W-9 (Rev. March 2024) form structure.

Field labels change; the form's skeleton does not. This module lines a page up with the
public fillable PDF (irs/forms/fw9.pdf) using line numbers 1-7, the Part I TIN boxes,
the Part II certification band, the revision date, and the checkbox geometry -- not the
wording of the field labels.

Not Boyd-signed. Not tax, accounting, or legal advice.
"""
import re

import numpy as np

from . import w9layout as WL

# Centers (PDF points, origin bottom-left) taken from the fillable official form's
# widgets and from OCR of the blank page's printed chrome (title, Part I/II, revision).
# Line-number x is the left margin; y is the row of that line's entry.
LINES = {
    "1":  (36.0, 667.0),
    "2":  (36.0, 643.0),
    "3a": (60.0, 630.0),
    "3b": (60.0, 541.0),
    "4":  (457.0, 630.0),
    "5":  (36.0, 499.0),
    "6":  (36.0, 475.0),
    "7":  (36.0, 451.0),
}

# Printed chrome that is the form itself, not a field label.
CHROME = [
    ("title",   [35.3, 737.6, 96.8, 757.0], re.compile(r"(?i)^(form\s*)?w-?9$|^form$")),
    ("rev",     [35.6, 727.9, 94.0, 736.2], re.compile(r"(?i)rev\.?\s*(march\s*)?20?24|rev\.?\s*3-?20?24")),
    ("part_i",  [36.4, 432.0, 73.1, 444.6], re.compile(r"(?i)^part\s*(i|1|l)\b")),
    ("part_ii", [35.3, 336.9, 73.1, 347.7], re.compile(r"(?i)^part\s*(ii|2|ll|il|11)\b")),
    ("cat",     [235.8, 36.3, 290.2, 45.7], re.compile(r"(?i)10231x|cat\.?\s*no")),
    ("footer",  [493.6, 35.6, 577.1, 47.1], re.compile(r"(?i)form\s*w-?9.*rev|rev\.?\s*3-?20?24")),
    ("ssn_cap", [421.2, 423.7, 498.2, 430.9], re.compile(r"(?i)social\s*sec")),
    ("ein_cap", [420.8, 375.4, 526.3, 382.6], re.compile(r"(?i)employer\s*ident")),
    ("sign",    [34.6, 193.6, 60.1, 215.2], re.compile(r"(?i)^sign(ature)?$|^here$|^sign here$")),
    ("date",    [383.8, 193.6, 403.2, 203.7], re.compile(r"(?i)^date$")),
]

LINE_TOKEN = re.compile(r"(?i)^(3a|3b|[1-7])(?:[\.):\s]|$)")
LINE_ONLY = re.compile(r"(?i)^(3a|3b|[1-7])$")
# OCR of "Part I" / "Part II" with common I/l/1 confusions
PART = re.compile(r"(?i)part\s*(ii|i|2|1|ll|il|11|l)\b")
REV = re.compile(r"(?i)rev\.?\s*((march|mar)\.?\s*)?20?24|rev\.?\s*3-?20?24|10231x")
TITLE = re.compile(r"(?i)\bform\s*w-?9\b|\bw-?9\b")


def _key(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _center(box):
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


def structure_hits(texts):
    """How many official-form structure marks appear in these strings (no field labels required).

    A substitute W-9's Part II-style numbered certifications (1. The number shown...) must not
    count as official line numbers, and the words 'taxpayer identification' in those sentences
    must not count as Part I.
    """
    low = " ".join(texts or []).lower()
    flat = re.sub(r"\s+", " ", low)
    n = 0
    if re.search(r"(?i)\bform\s+w-?9\b", flat) and not re.search(r"(?i)substitut", flat):
        n += 1
    elif re.search(r"(?i)\bform\s+w-?9\s*\(rev", flat):
        n += 1
    if REV.search(flat):
        n += 1
    if re.search(r"(?i)\bpart\s*(i|1|l)\b(?!i)", flat) and re.search(r"(?i)part\s*(i|1|l)\b(?!i).{0,80}(tin|taxpayer ident)?", flat):
        # 'Part I' as a heading, not 'Part II' and not a sentence about a TIN
        if re.search(r"(?i)\bpart\s*(i|1|l)\s*(taxpayer|tin|\b|$)", flat) or re.search(r"(?i)\bpart\s*(i|1|l)\b", flat):
            if not re.search(r"(?i)\bpart\s*(ii|2|ll|il)\b", flat) or True:
                n += 1 if re.search(r"(?i)\bpart\s*(i|1|l)\s+(taxpayer|tin)\b|\bpart\s*(i|1|l)\s*$", flat) or re.search(r"(?i)^part\s*(i|1|l)\b", flat) else 0
    if re.search(r"(?i)\bpart\s*(ii|2|ll|il)\s*(certif|\b|$)", flat) or re.search(r"(?i)\bpart\s*(ii|2|ll|il)\b", flat):
        n += 1
    # official line numbers include 3a/3b; bare 1-4 in a certification list do not
    found = set(re.findall(r"(?i)(?:^|\s)(3a|3b)(?:[\.):\s]|$)", flat))
    if found & {"3a", "3b"}:
        n += 1
    elif len(set(re.findall(r"(?i)(?:^|\n)\s*(3a|3b|[1-7])(?:[\s]+[A-Za-z])", "\n".join(texts or [])))) >= 3:
        # '1 Name', '2 Business', '5 Address' -- a letter after the number, not '1. The number shown'
        n += 1
    if re.search(r"(?i)department of the treasury|internal revenue service|irs\.gov/formw9|10231x", flat):
        n += 1
    return n


def is_official_structure(texts):
    """True when the page carries the official form's skeleton, even if field labels are damaged."""
    low = " ".join(texts or []).lower()
    distinctive = bool(
        REV.search(low)
        or re.search(r"(?i)department of the treasury|internal revenue service|irs\.gov/formw9|10231x", low)
        or re.search(r"(?i)\bpart\s*(i|1|l)\b", low) and re.search(r"(?i)\bpart\s*(ii|2|ll|il)\b", low)
        or re.search(r"(?i)\b3a\b", low)
    )
    return structure_hits(texts) >= 3 and distinctive


def _line_id(text):
    t = (text or "").strip()
    m = LINE_ONLY.match(t) or LINE_TOKEN.match(t)
    if not m:
        return None
    tok = m.group(1).lower()
    return tok if tok in LINES else None


def _ocr_box_to_px(box):
    """OCR box is (x0, y0, x1, y1) with y down. Return center in px (y down)."""
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


def correspondences(lines):
    """lines: iterable of (text, score, box, quad?) as in w9read OCR. Returns (src_px_yup, dst_pt) lists.

    src is in px with y flipped up so a similarity maps px -> official PDF points, same as w9read._fit.
    """
    src, dst, tags = [], [], []
    used_line, used_chrome = set(), set()
    # left-column line numbers first (most stable)
    # Part II also numbers its certifications 1-4; those sit in the lower half. Official
    # lines 1-7 are in the upper half, above Part I.
    ys = [item[2][3] for item in lines if len(item) > 2]
    page_h = max(ys) if ys else 800.0
    cands = []
    for item in lines:
        text = item[0]
        box = item[2]
        lid = _line_id(text)
        if not lid or lid in used_line:
            continue
        cx, cy = _ocr_box_to_px(box)
        if cy > 0.58 * page_h:
            continue
        if LINE_ONLY.match((text or "").strip()):
            px, py = cx, cy
        else:
            px, py = box[0] + 8.0, cy
        cands.append((lid, px, py))
    # keep a vertically ordered, unique set
    cands.sort(key=lambda r: r[2])  # top of page first (y down)
    for lid, px, py in cands:
        if lid in used_line:
            continue
        X, Y = LINES[lid]
        src.append((px, -py))
        dst.append((X, Y))
        tags.append("line:" + lid)
        used_line.add(lid)
    for item in lines:
        text = (item[0] or "").strip()
        box = item[2]
        cx, cy = _ocr_box_to_px(box)
        for name, rbox, rx in CHROME:
            if name in used_chrome or not rx.search(text):
                continue
            src.append((cx, -cy))
            dst.append(_center(rbox))
            tags.append("chrome:" + name)
            used_chrome.add(name)
            break
    return src, dst, tags


def fit(lines):
    """Similarity transform px (y down) -> official PDF points (y up), or (None, tags)."""
    import cv2
    src, dst, tags = correspondences(lines)
    if len(src) < 3:
        return None, tags
    M, inl = cv2.estimateAffinePartial2D(np.float32(src), np.float32(dst), method=cv2.RANSAC,
                                         ransacReprojThreshold=8.0, maxIters=4000, confidence=0.995)
    if M is None or inl is None or int(inl.sum()) < 3:
        return None, tags
    return M, tags


def field_rects():
    """Official widget rectangles, PDF points. Same keys as w9layout."""
    return dict(WL.layout()["rects"]), dict(WL.layout()["boxes"])
