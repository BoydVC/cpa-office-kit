"""Read a W-9 (official Rev. March 2024 layout) from a fillable PDF, a flattened PDF, a scan, a fax or a photo.

Order: (1) the PDF's own form fields; (2) the PDF text layer, placed on the field rectangles; (3) OCR (RapidOCR) of a
page image lined up with the blank form through the printed labels, then placed on the field rectangles. Check
boxes are read from pixels inside each box. Every value carries a confidence; low ones go to review."""
import difflib
import os
import re
import subprocess
import unicodedata

import numpy as np
from PIL import Image

from . import glyphs as G
from . import ocr as O
from . import spell as SP
from . import subw9 as SUB
from . import formstruct as FS
from . import w9layout as WL
from .rules import digits

PDF_EXT = (".pdf",)
IMG_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".heic", ".heif")


def supported(path):
    return os.path.splitext(path)[1].lower() in PDF_EXT + IMG_EXT


def _key(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


# ---------------------------------------------------------------- (1) fillable fields
def _from_fields(path):
    from pypdf import PdfReader
    try:
        r = PdfReader(path)
    except Exception:
        return None
    if not r.pages:
        return None
    for page in r.pages[:3]:
        vals, checks, seen = {}, {}, False
        for a in page.get("/Annots") or []:
            o = a.get_object()
            t = str(o.get("/T") or "")
            if t in WL.TEXT:
                seen = True
                v = o.get("/V")
                vals[WL.TEXT[t]] = "" if v is None else str(v)
            elif t.startswith("c1_1[") or t == WL.FOREIGN:
                seen = True
                st = o.get("/AS") or o.get("/V")
                key = "foreign" if t == WL.FOREIGN else WL.CLASSES[int(t[5:-1])]
                checks[key] = st not in (None, "/Off")
        if seen and (any(v.strip() for v in vals.values()) or any(checks.values())):
            return {"source": "fields", "text": vals, "conf": {k: 1.0 for k in vals}, "checks": checks,
                    "check_conf": 1.0}
    return None


# ---------------------------------------------------------------- (2) text layer
def _words(path, page=1):
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), path, "-"], capture_output=True,
                         text=True).stdout
    H = None
    m = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', out)
    if m:
        H = float(m.group(2))
    ws = []
    for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out):
        x0, y0, x1, y1 = (float(m.group(i)) for i in range(1, 5))
        t = (m.group(5).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
             .replace("&apos;", "'"))
        ws.append((t, [x0, H - y1, x1, H - y0]))
    return ws, H


_BLANK_WORDS = None


def _blank_words():
    global _BLANK_WORDS
    if _BLANK_WORDS is None:
        _BLANK_WORDS, _ = _words(WL.BLANK, 1)
    return _BLANK_WORDS


def _is_blank_word(t, b):
    for bt, bb in _blank_words():
        if bt == t and abs(bb[0] - b[0]) < 1.5 and abs(bb[1] - b[1]) < 1.5:
            return True
    return False


def _from_text(path):
    words, H = _words(path, 1)
    if not words or H is None:
        return None
    official = any("Taxpayer" in w for w, _ in words) or FS.is_official_structure([w for w, _ in words])
    if not official:
        return None
    toks = [(t, 0.995, b) for t, b in words if not _is_blank_word(t, b)]
    if not toks:
        return None
    if len(words) - len(toks) < 25 and not FS.is_official_structure([w for w, _ in words]):
        # too few of the official form's own words where they belong, and no structure marks either
        return None
    img = O.rasterize(path, 1, 100)
    s = 100 / 72.0
    to_px = lambda x, y: (x * s, (H - y) * s)
    checks, cconf = _checks(img, to_px)
    text, conf = _place(toks)
    return {"source": "text", "text": text, "conf": conf, "checks": checks, "check_conf": cconf}


# ---------------------------------------------------------------- (2b) substitute forms (desk1099/subw9.py)
def _substitute_from_text(path):
    words, H = _words(path, 1)
    if not words or H is None:
        return None
    ws = [(t, (b[0], H - b[3], b[2], H - b[1])) for t, b in words]
    segs = SUB.segments_from_words(ws)
    if not SUB.looks_like([x[0] for x in segs]):
        return None
    img = O.rasterize(path, 1, 100)
    return SUB.parse(segs, img=img, scale=100 / 72.0, source="text")


OFFICIAL_MARKS = ("department of the treasury", "internal revenue service", "irs.gov/formw9", "10231x",
                  "print or type", "give form to the")


def _official(lines):
    """The IRS form's own printing (a substitute form does not carry the Treasury/IRS header block)."""
    low = re.sub(r"\s+", " ", " ".join(l[0] for l in lines).lower())
    flat_ = low.replace(" ", "")
    if sum(1 for m in OFFICIAL_MARKS if m.replace(" ", "") in flat_) >= 2:
        return True
    return FS.is_official_structure([l[0] for l in lines])


def _substitute_from_ocr(img, lines):
    if len(lines) < 8 or not SUB.looks_like([l[0] for l in lines]):
        return None
    segs, _ = SUB.segments_from_ocr(lines)
    r = SUB.parse(segs, img=img, scale=1.0, source="ocr")
    t = (r or {}).get("text", {})
    if r is not None and (not (t.get("ssn") or t.get("ein")) or not r["substitute"]["certification"]
                          or not t.get("name")):
        # the line finder sometimes skips whole lines on a full page: look again at each half and add what was missed
        more = list(lines)
        W, H = img.size
        for top, bot in ((0, int(H * 0.55)), (int(H * 0.45), H)):
            for text, score, (x0, y0, x1, y1), quad in O.ocr(img.crop((0, top, W, bot))):
                box = (x0, y0 + top, x1, y1 + top)
                q = [(px, py + top) for px, py in quad]
                if not any(_overlap(box, l[2]) > 0.5 for l in more):
                    more.append((text, score, box, q))
        segs2, _ = SUB.segments_from_ocr(more)
        r2 = SUB.parse(segs2, img=img, scale=1.0, source="ocr")
        if r2 is not None:
            t2 = r2["text"]
            better = (bool(t2.get("ssn") or t2.get("ein")), r2["substitute"]["certification"], bool(t2.get("name")))
            worse = (bool(t.get("ssn") or t.get("ein")), r["substitute"]["certification"], bool(t.get("name")))
            if sum(better) > sum(worse):
                r = r2
    return r


def _overlap(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1.0
    return inter / small


# ---------------------------------------------------------------- (3) OCR + registration
def _fit(lines, lay):
    """Similarity transform px -> pt from printed labels found in both the scan and the blank form."""
    import cv2
    blank = {}
    for lb in lay["labels"]:
        k = _key(lb["text"])
        if len(k) >= 6:
            blank.setdefault(k, []).append(lb["box"])
    src, dst, used = [], [], []
    for i, (text, score, (x0, y0, x1, y1), quad) in enumerate(lines):
        k = _key(text)
        if len(k) < 6:
            continue
        cands = blank.get(k)
        if cands is None:
            best, bk = 0.0, None
            for kk in blank:
                if abs(len(kk) - len(k)) <= max(2, len(k) // 8):
                    r = difflib.SequenceMatcher(None, k, kk).ratio()
                    if r > best:
                        best, bk = r, kk
            if best < 0.9:
                continue
            cands = blank[bk]
        if len(cands) != 1:
            continue
        bx0, by0, bx1, by1 = cands[0]
        # quad: tl, tr, br, bl in px (y down). Blank box in pt (y up).
        tl, tr, br, bl = quad
        src += [(x, -y) for x, y in (tl, tr, br, bl)]     # y flipped so px -> pt is a plain similarity
        dst += [(bx0, by1), (bx1, by1), (bx1, by0), (bx0, by0)]
        used.append(i)
    if len(used) < 3:
        return None, used, None
    M, inl = cv2.estimateAffinePartial2D(np.float32(src), np.float32(dst), method=cv2.RANSAC,
                                         ransacReprojThreshold=4.0, maxIters=4000, confidence=0.995)
    if M is None or inl is None or int(inl.sum()) < 8:
        return None, used, None
    return M, used, (np.float32(src), np.float32(dst))


PAGE_PT = (612.0, 792.0)
RECT_DPI = 200.0


def _rectify(img, M, pairs):
    """A tilted or keystoned photo: fit a full homography on the same label anchors, warp the page square onto the
    blank form at 200 dpi, and even out the lighting. Returns the new image, or None when it is not needed or fails."""
    import cv2
    src, dst = pairs if pairs else (None, None)
    if src is None or len(src) < 16:
        return None
    Hm, inl = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if Hm is None or int(inl.sum()) < 12:
        return None
    angle = abs(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
    corners = [(0, 0), (PAGE_PT[0], 0), (0, PAGE_PT[1]), PAGE_PT]
    to_px = _to_px(M)
    worst = 0.0
    for X, Y in corners:                 # where the similarity and the homography disagree about the page corners
        u, v = to_px(X, Y)
        q = Hm @ np.array([u, -v, 1.0])
        worst = max(worst, float(np.hypot(q[0] / q[2] - X, q[1] / q[2] - Y)))
    if angle < 0.4 and worst < 2.0:
        return None
    k = RECT_DPI / 72.0
    T = np.array([[k, 0, 0], [0, -k, PAGE_PT[1] * k], [0, 0, 1]]) @ Hm @ np.diag([1.0, -1.0, 1.0])
    g = np.asarray(img.convert("L"), dtype=np.uint8)
    size = (int(PAGE_PT[0] * k), int(PAGE_PT[1] * k))
    w = cv2.warpPerspective(g, T, size, flags=cv2.INTER_CUBIC, borderValue=255)
    bg = cv2.morphologyEx(w, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (41, 41)))
    norm = np.clip(w.astype(np.float32) / np.maximum(bg.astype(np.float32), 1) * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(norm)


def _apply(M, x, y):
    """px (y down) -> pt (y up)."""
    y = -y
    return (M[0, 0] * x + M[0, 1] * y + M[0, 2], M[1, 0] * x + M[1, 1] * y + M[1, 2])


def _to_px(M):
    """pt -> px, the inverse of _apply."""
    Mi = np.linalg.inv(np.vstack([M, [0, 0, 1]]))[:2]

    def f(x, y):
        u, v = Mi[0, 0] * x + Mi[0, 1] * y + Mi[0, 2], Mi[1, 0] * x + Mi[1, 1] * y + Mi[1, 2]
        return (u, -v)
    return f


def _label_like(text, center_pt, lay):
    """Is this OCR line one of the form's printed labels (at about the same place)? Returns (is_label, value tail)."""
    k = _key(text)
    for lb in lay["labels"]:
        bk = _key(lb["text"])
        if len(bk) < 2:
            continue
        x0, y0, x1, y1 = lb["box"]
        near = (x0 - 30 <= center_pt[0] <= x1 + 60) and (y0 - 10 <= center_pt[1] <= y1 + 10)
        if not near:
            continue
        if k == bk or (len(k) >= 4 and difflib.SequenceMatcher(None, k, bk).ratio() >= 0.85):
            return True, ""
        if len(bk) >= 6 and k.startswith(bk[: max(6, len(bk) - 2)]):
            return True, "tail"
    return False, ""


def _split_tail(text, lay):
    """'Exempt payee code (if any) 5' -> '5': drop the longest printed label the line starts with."""
    best = 0
    t = text.strip()
    for lb in lay["labels"]:
        lt = lb["text"].strip()
        if len(lt) >= 6 and t.lower().startswith(lt.lower()[: len(lt)]) and len(lt) > best:
            best = len(lt)
    if not best:
        # fuzzy: compare prefixes of each length
        for lb in lay["labels"]:
            lt = lb["text"].strip()
            if len(lt) >= 8 and len(t) > len(lt):
                if difflib.SequenceMatcher(None, t[: len(lt)].lower(), lt.lower()).ratio() >= 0.88 and len(lt) > best:
                    best = len(lt)
    return t[best:].strip(" .:-") if best else ""


def _from_image(img, rectified=False):
    lay = WL.layout()
    tries = [0, 180, 90, 270]
    M = None
    for rot in tries:
        im = img if rot == 0 else img.rotate(rot, expand=True)
        lines = O.ocr(im)
        if not rectified and not _official(lines):
            sub = _substitute_from_ocr(im, lines)
            if sub is not None:
                return sub
        M, used, pairs = _fit(lines, lay)
        if M is None:
            Ms, tags = FS.fit(lines)
            if Ms is not None:
                M, used, pairs = Ms, list(range(len(tags))), None
                lines = list(lines)  # structure anchors stay in `used` as indices only when they came from _fit
                # do not drop structure tokens from value placement: they are short chrome, _place ignores them
                used = set()
        if M is not None:
            img = im
            break
    if M is None:
        return {"source": "ocr", "error": "could not line the page up with the official W-9 (not a W-9, or unreadable)"}
    if not rectified:
        flat_img = _rectify(img, M, pairs)
        if flat_img is not None:
            again = _from_image(flat_img, rectified=True)
            if not again.get("error"):
                again["registration"]["rectified"] = True
                return again
    scale = float(np.hypot(M[0, 0], M[1, 0]))       # pt per px
    toks = []
    for i, (text, score, (x0, y0, x1, y1), quad) in enumerate(lines):
        if i in used:
            continue
        cx, cy = _apply(M, (x0 + x1) / 2, (y0 + y1) / 2)
        is_lab, tail = _label_like(text, (cx, cy), lay)
        if is_lab and not tail:
            continue
        if tail:
            rest = _split_tail(text, lay)
            if not rest:
                continue
            frac = 1 - len(rest) / max(1, len(text))
            nx0 = x0 + (x1 - x0) * frac
            text, x0 = rest, nx0
        if len(text) > 6:
            text = respace(img, (x0, y0, x1, y1), text)
        p0 = _apply(M, x0, y1)
        p1 = _apply(M, x1, y0)
        toks.append((text, score, [min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])]))
    to_px = _to_px(M)
    checks, cconf = _checks(img, to_px)
    text, conf = _place(toks)
    _merge_small(text, conf, _small_fields(img, to_px))
    return {"source": "ocr", "text": text, "conf": conf, "checks": checks, "check_conf": cconf,
            "registration": {"anchors": len(used), "pt_per_px": round(scale, 4)}}


# Small boxes (one letter, comb digits) that the line detector tends to skip: read each from its own crop.
DEBUG = []
SMALL = ("llc_code", "exempt_code", "fatca_code", "ssn1", "ssn2", "ssn3", "ein1", "ein2")


def crop_read(g, to_px, rect, digits_only=False, letters=None):
    """Read one small field: crop, drop the printed rules, re-space the characters, recognise. (text, score)."""
    import cv2
    x0, y0, x1, y1 = rect
    a, b = to_px(x0 + 0.6, y1 - 0.6), to_px(x1 - 0.6, y0 + 0.6)
    xa, xb = sorted((int(round(a[0])), int(round(b[0]))))
    ya, yb = sorted((int(round(a[1])), int(round(b[1]))))
    c = g[max(ya, 0):max(yb, 0), max(xa, 0):max(xb, 0)]
    if c.size == 0 or c.shape[0] < 6 or c.shape[1] < 4:
        return "", 0.0
    ink = (c < 150).astype(np.uint8)
    h, w = ink.shape
    hl = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(8, int(w * 0.5)), 1)))
    vl = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(8, int(h * 0.8)))))
    ink[(hl > 0) | (vl > 0)] = 0
    # printed rules that survive (broken by blur or JPEG): columns / rows that are mostly ink
    cols = np.where(ink.mean(axis=0) > 0.85)[0]
    for x in cols:
        ink[:, max(0, x - 1):x + 2] = 0
    rows = np.where(ink.mean(axis=1) > 0.8)[0]
    for y in rows:
        ink[max(0, y - 1):y + 2, :] = 0
    n, lab, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    comps = [stats[i] for i in range(1, n) if stats[i][4] >= max(4, h * h // 400) and stats[i][3] >= h * 0.18
             and stats[i][2] < w * 0.9]
    # pieces of a printed rule left after the openings (a slanted or broken comb line): one or two pixels wide and
    # tall; drop them first so they never set the character height
    comps = [st for st in comps if st[2] >= 3 and st[3] <= st[2] * 8]
    if comps:                 # characters share a height; drop specks and rule fragments much shorter than the rest
        tall = max(st[3] for st in comps)
        comps = [st for st in comps if st[3] >= tall * 0.55 and st[2] >= max(3, tall * 0.16)]   # rule slivers are thin
    if not comps:
        return "", 0.99
    comps.sort(key=lambda st: st[0])
    # merge components that overlap in x (pieces of one character)
    chars = []
    for x, y, cw, ch, _ in comps:
        if chars and x <= chars[-1][2] + 1:
            c0 = chars[-1]
            chars[-1] = [c0[0], min(c0[1], y), max(c0[2], x + cw), max(c0[3], y + ch)]
        else:
            chars.append([x, y, x + cw, y + ch])
    top = min(cc[1] for cc in chars)
    bot = max(cc[3] for cc in chars)
    H = bot - top
    gap = max(2, int(H * 0.3))
    width = sum(cc[2] - cc[0] for cc in chars) + gap * (len(chars) + 1)
    canvas = np.full((H + 2 * gap, width), 255, np.uint8)
    xo = gap
    src = np.where(ink > 0, 0, 255).astype(np.uint8)
    for cx0, _, cx1, _ in chars:
        canvas[gap:gap + H, xo:xo + (cx1 - cx0)] = np.minimum(canvas[gap:gap + H, xo:xo + (cx1 - cx0)],
                                                              src[top:bot, cx0:cx1])
        xo += (cx1 - cx0) + gap
    scale = 48.0 / canvas.shape[0]
    canvas = cv2.resize(canvas, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    canvas = cv2.copyMakeBorder(canvas, 8, 8, 16, 16, cv2.BORDER_CONSTANT, value=255)
    res, _ = O.engine().text_recognizer([cv2.cvtColor(canvas, cv2.COLOR_GRAY2RGB)])
    text, score = res[0][0], float(res[0][1])
    text = unicodedata.normalize("NFKC", text).strip()
    # cross-check each character against drawn glyphs
    alphabet = "0123456789" if digits_only else (letters or "")
    if alphabet:
        tpl = ""
        tpl_ok = True
        DEBUG.clear()
        for cx0, _, cx1, _ in chars:
            ch, sc, mg = G.classify(ink[top:bot, cx0:cx1] > 0, alphabet)
            DEBUG.append((ch, round(sc, 3), round(mg, 3)))
            tpl += ch
            if sc < 0.6 or mg < 0.04:
                tpl_ok = False
        DEBUG.append(("rec", text))
        if digits_only:
            fix = {"O": "0", "o": "0", "D": "0", "Q": "0", "I": "1", "l": "1", "|": "1", "S": "5", "B": "8", "Z": "2",
                   "g": "9", "q": "9", "A": "4", "T": "7"}
            text = re.sub(r"\D", "", "".join(fix.get(ch, ch) for ch in text))
        else:
            text = re.sub(r"[^" + re.escape(alphabet) + "]", "", text.upper())
        if text == tpl and len(tpl) == len(chars):
            score = max(score, 0.97 if tpl_ok else 0.9)
        elif tpl_ok and len(tpl) == len(chars) and (not text or len(text) != len(chars)):
            text, score = tpl, 0.85          # recogniser lost characters; drawn glyphs agree with each other
        else:
            score = min(score, 0.5)
    return text, score


def _small_fields(img, to_px):
    g = np.asarray(img.convert("L"), dtype=np.uint8)
    lay = WL.layout()
    out = {}
    for k in SMALL:
        out[k] = crop_read(g, to_px, lay["rects"][k], digits_only=k.startswith(("ssn", "ein")) or k == "exempt_code",
                           letters="CSP" if k == "llc_code" else None)
    return out


def _merge_small(text, conf, small):
    for k in ("llc_code", "exempt_code", "fatca_code"):
        t, sc = small[k]
        if t or not text.get(k):
            text[k], conf[k] = t, sc
    for grp, keys in (("ssn", ("ssn1", "ssn2", "ssn3")), ("ein", ("ein1", "ein2"))):
        parts = [small[k] for k in keys]
        t = "".join(p[0] for p in parts)
        if t:
            text[grp], conf[grp] = t, min(p[1] for p in parts)
        elif not text.get(grp):
            text[grp], conf[grp] = "", min(p[1] for p in parts)


def respace(img, box, text):
    """The recogniser often drops the spaces between words. Split the line image at wide ink gaps, read each word
    on its own, and keep the spaced reading only when it has the same letters as the line reading."""
    import cv2
    g = np.asarray(img.convert("L"), dtype=np.uint8)
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    crop = g[max(0, y0):y1, max(0, x0):x1]
    if crop.size == 0:
        return text
    h = crop.shape[0]
    ink = (crop < 150).mean(axis=0) > 0
    gaps, run, start = [], 0, None
    for x, v in enumerate(ink):
        if not v:
            if run == 0:
                start = x
            run += 1
        else:
            if run and start > 0:
                gaps.append((start, run))
            run = 0
    if not gaps:
        return text
    widths = sorted(r for _, r in gaps)
    # a word gap is clearly wider than the gaps between letters
    thr = max(h * 0.22, widths[len(widths) // 2] * 2.2)
    cuts = [st + r // 2 for st, r in gaps if r >= thr]
    if not cuts:
        return text
    edges = [0] + cuts + [crop.shape[1]]
    pieces = []
    for a, b in zip(edges, edges[1:]):
        c = crop[:, a:b]
        if c.shape[1] < 3 or not (c < 150).any():
            continue
        c = cv2.copyMakeBorder(c, 4, 4, 6, 6, cv2.BORDER_CONSTANT, value=255)
        pieces.append(cv2.cvtColor(c, cv2.COLOR_GRAY2RGB))
    if len(pieces) < 2:
        return text
    res, _ = O.engine().text_recognizer(pieces)
    words = [unicodedata.normalize("NFKC", r[0]).strip() for r in res]
    spaced = " ".join(w for w in words if w)
    if _key(spaced) == _key(text) and spaced.count(" ") > text.count(" "):
        return spaced
    return _split_like(text, [w for w in words if w]) or text


def _split_like(text, words):
    """When the word-by-word reading differs from the line reading only by a letter here and there, keep the line's
    letters and put spaces where the word lengths say. Only for an unspaced line and word lengths that add up."""
    if " " in text.strip() or len(words) < 2:
        return None
    lens = [len(_key(w)) for w in words]
    if 0 in lens or sum(lens) != len(_key(text)):
        return None
    out, i, n = [], 0, 0
    for ch in text:
        if _key(ch):
            if n and i < len(lens) - 1 and n == lens[i]:
                out.append(" ")
                i, n = i + 1, 0
            n += 1
        out.append(ch)
    return "".join(out)


# ---------------------------------------------------------------- shared
SSN_KEYS, EIN_KEYS = ("ssn1", "ssn2", "ssn3"), ("ein1", "ein2")


def _union(rs):
    return [min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)]


def _place(toks):
    """Put tokens (text, score, [x0,y0,x1,y1] pt) into the W-9 field rectangles."""
    lay = WL.layout()
    rects = dict(lay["rects"])
    for k in SSN_KEYS + EIN_KEYS:
        rects.pop(k, None)
    rects["ssn"] = _union([lay["rects"][k] for k in SSN_KEYS])
    rects["ein"] = _union([lay["rects"][k] for k in EIN_KEYS])
    got = {k: [] for k in rects}
    for text, score, (x0, y0, x1, y1) in toks:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        best, bd = None, 1e9
        for k, (rx0, ry0, rx1, ry1) in rects.items():
            padx, pady = (6, 6) if k in ("ssn", "ein") else (3, 4)
            if rx0 - padx <= cx <= rx1 + padx and ry0 - pady <= cy <= ry1 + pady:
                d = abs(cy - (ry0 + ry1) / 2)
                if d < bd:
                    best, bd = k, d
        if best:
            got[best].append((text, score, x0, y1))
    text, conf = {}, {}
    for k, ts in got.items():
        ts.sort(key=lambda t: (-round(t[3] / 6), t[2]))
        if k in ("ssn", "ein"):
            v = digits("".join(t[0] for t in ts))
        elif k == "requester":
            v = ", ".join(t[0].strip() for t in ts)
        else:
            v = " ".join(t[0].strip() for t in ts)
        text[k] = re.sub(r"\s+", " ", v).strip()
        conf[k] = min([t[1] for t in ts], default=1.0)
    return text, conf


def _checks(img, to_px):
    """Darkness inside each line-3a/3b box -> which box is checked, and a confidence."""
    lay = WL.layout()
    g = np.asarray(img.convert("L"), dtype=np.uint8)
    dark = {}
    for k, (x0, y0, x1, y1) in lay["boxes"].items():
        ins = 1.6
        pts = [to_px(x0 + ins, y0 + ins), to_px(x1 - ins, y1 - ins), to_px(x0 + ins, y1 - ins), to_px(x1 - ins, y0 + ins)]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        a, b = int(round(min(xs))), int(round(max(xs)))
        c, d = int(round(min(ys))), int(round(max(ys)))
        a, c = max(a, 0), max(c, 0)
        crop = g[c:d, a:b]
        dark[k] = float((crop < 140).mean()) if crop.size else 0.0
    cls = {k: v for k, v in dark.items() if k != "foreign"}
    order = sorted(cls.items(), key=lambda kv: -kv[1])
    checks = {k: False for k in dark}
    top, second = order[0], order[1]
    conf = 1.0
    if top[1] >= 0.05:
        checks[top[0]] = True
        if second[1] >= 0.05:
            conf = 0.5             # two boxes look checked
        elif top[1] < 0.09:
            conf = 0.8
    checks["foreign"] = dark.get("foreign", 0) >= 0.06
    return checks, conf


ADDR_DOT = re.compile(r"(?<=[a-z])[.,](?=(St|Pl|Rd|Ave|Dr|Ln|Ct|Way|Ter|Blvd|Cir|Row|Pkwy|Hwy|Ste|Apt|Unit)\b)")


def _ocr_clean(s, digits=True):
    """OCR debris: stray '!' or '|', and spaces the word splitter put inside a number ('21 1 14')."""
    s = re.sub(r"[!|]", "", s or "")
    s = re.sub(r"\b([A-Z])\.(?=[A-Z][a-z])", r"\1. ", s)        # 'Ulric P.Galloway' -> 'Ulric P. Galloway'
    if digits:
        s = re.sub(r"(?<=\d) (?=\d+\b)", "", s)     # only when the next piece is all digits ('12 3rd St' stays)
    return re.sub(r"\s+", " ", s).strip()


def _finish(raw, path):
    if raw is None:
        return {"file": os.path.basename(path), "error": "no W-9 found"}
    if raw.get("error"):
        return {"file": os.path.basename(path), "source": raw.get("source"), "error": raw["error"]}
    t, c = raw["text"], raw["conf"]
    if raw["source"] != "fields" and not raw.get("substitute"):
        # lined up with the official form, but the name box holds printed words ('FEIN: 98-...', 'City, State: ...')
        # or a TIN: most likely a substitute W-9 in a layout the label reader did not know. Not a reading.
        nm = t.get("name", "")
        if (SUB.label_ish(nm) or len(re.sub(r"\D", "", nm)) >= 7 or
                any(SUB.CERT_WORDS.search(t.get(k, "") or "") for k in ("address", "citystatezip", "business"))):
            return {"file": os.path.basename(path), "source": raw.get("source"),
                    "error": "the name line reads as printed form text, not a name (a substitute W-9 in an unfamiliar "
                             "layout?); read this W-9 by hand"}
    if raw["source"] == "fields":
        ssn = "".join(t.get(k, "") for k in SSN_KEYS)
        ein = "".join(t.get(k, "") for k in EIN_KEYS)
        sc = ec = 1.0
    else:
        ssn, ein = t.get("ssn", ""), t.get("ein", "")
        sc, ec = c.get("ssn", 1.0), c.get("ein", 1.0)
    picked = [k for k, v in raw["checks"].items() if v and k != "foreign"]
    cls = picked[0] if len(picked) == 1 else ("" if not picked else "multiple")
    llc = (t.get("llc_code") or "").strip().upper()
    llc = re.sub(r"[^CSP]", "", llc)[:1] if llc else ""
    addr, csz = t.get("address", ""), t.get("citystatezip", "")
    spelled = []
    if raw["source"] == "ocr":
        addr = _ocr_clean(re.sub(r"\bP[I|]\b", "Pl", addr))
        addr = ADDR_DOT.sub(" ", addr)
        addr = re.sub(r"^(\d{1,6})[.,'`:](?=[A-Z])", r"\1 ", addr)          # round 10: '2848.Fiddlehead Way'
        # round 10: the city line glued on by OCR ('... Ave Ste 329 Oakhollow, MD 21149'), cut after a street word
        m = re.match(r"^(.*\b(?:St|Rd|Ave|Dr|Ln|Ct|Way|Pl|Ter|Blvd|Cir|Row|Pkwy|Hwy|\d+)\.?)\s+"
                     r"([A-Z][A-Za-z .'-]+,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?)\s*$", addr)
        if m and not csz:
            addr, csz = m.group(1).strip(), m.group(2)
        csz = _ocr_clean(csz)
        csz = re.sub(r"\s*[,;]\s*(?=[A-Z]{2}\b)", ", ", csz)          # 'Towson; MD' -> 'Towson, MD'
        csz = re.sub(r"\s*,\s*", ", ", csz)
        csz = re.sub(r"\b([A-Z]{2})[\s.:]*(\d{5})", r"\1 \2", csz)    # 'MD.21228' -> 'MD 21228'
        for k in ("name", "business"):
            t[k] = _ocr_clean(t.get(k, ""), digits=False)
        lex = SP.base_lexicon()
        for k, val in (("name", t.get("name", "")), ("business", t.get("business", "")), ("address", addr),
                       ("citystatezip", csz)):
            new, ch = SP.fix_text(val, lex)
            if ch:
                new = _ocr_clean(new, digits=k in ("address", "citystatezip"))
                spelled.append({"field": k, "was": val, "now": new})
                if k == "address":
                    addr = new
                elif k == "citystatezip":
                    csz = new
                else:
                    t[k] = new
    f = {"name": t.get("name", ""), "business": t.get("business", ""), "classification": cls, "llc_code": llc,
         "other_text": t.get("other_text", ""), "foreign_partners": bool(raw["checks"].get("foreign")),
         "exempt_code": digits(t.get("exempt_code", "")) or (t.get("exempt_code", "") or "").strip(),
         "fatca_code": (t.get("fatca_code") or "").strip(), "address": addr,
         "citystatezip": csz, "requester": t.get("requester", ""),
         "account": t.get("account", ""), "ssn": digits(ssn), "ein": digits(ein)}
    conf = {"name": c.get("name", 1.0), "business": c.get("business", 1.0), "classification": raw["check_conf"],
            "llc_code": c.get("llc_code", 1.0), "exempt_code": c.get("exempt_code", 1.0),
            "address": c.get("address", 1.0), "citystatezip": c.get("citystatezip", 1.0), "ssn": sc, "ein": ec}
    if cls == "multiple":
        conf["classification"] = 0.3
    out = {"file": os.path.basename(path), "source": raw["source"], "fields": f, "conf": conf, "error": None,
           "spelled": spelled}
    if raw.get("substitute"):
        out["substitute"] = raw["substitute"]
    if raw.get("registration"):
        out["registration"] = raw["registration"]
    return out


def read(path):
    out = _read(path)
    if (out.get("substitute") or {}).get("label_mode") == "model":
        out["substitute"]["label_model_s"] = round(SUB.LM.stats()["seconds"] - _t0, 3)   # all model time, this page
    return out


_t0 = 0.0


def _read(path):
    global _t0
    _t0 = SUB.LM.stats()["seconds"]
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in PDF_EXT:
            raw = _from_fields(path)
            if raw is None:
                raw = _from_text(path)
            if raw is None:
                raw = _substitute_from_text(path)
            if raw is None:
                raw = _from_image(O.rasterize(path, 1, 200))
        else:
            raw = _from_image(O.load_image(path))
    except Exception as e:                         # a bad file must never stop the batch
        return {"file": os.path.basename(path), "error": f"{type(e).__name__}: {e}"}
    return _finish(raw, path)
