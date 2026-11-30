"""Turn a file into pages of text tokens with boxes.

Digital PDFs (a text layer) are read with pdftotext -bbox-layout: exact text, confidence 1.0. Scans and photos are
rasterized and read with RapidOCR (Apache-2.0, ONNX, CPU). Skewed scans and phone photos are straightened from the
angle of the text lines, then read again, so the review desk shows an upright page.

A token: {"t": text, "c": confidence 0-1, "x0","y0","x1","y1": box in page pixels}."""
import hashlib
import html
import io
import math
import os
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageOps

IMG_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}
PDF_EXT = {".pdf"}
DISPLAY_DPI = 150
OCR_TARGET_W = 1700
_OCR = None
READ_VERSION = 6


class ReadError(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def ocr_engine():
    global _OCR
    if _OCR is None:
        import logging
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        n = int(os.environ.get("TAXINTAKE_OCR_THREADS", "0") or 0)
        if n > 0:       # several readers at once: cap each one's thread pool so they do not thrash
            import onnxruntime as ort
            import rapidocr_onnxruntime.utils as U
            base = ort.SessionOptions

            def capped():
                o = base()
                o.intra_op_num_threads = n
                o.inter_op_num_threads = 1
                return o
            U.SessionOptions = capped
        from rapidocr_onnxruntime import RapidOCR
        _OCR = RapidOCR()
    return _OCR


def supported(path):
    return os.path.splitext(path)[1].lower() in IMG_EXT | PDF_EXT


# ------------------------------------------------------------------ digital text layer
def _pdf_pages(path):
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ReadError(f"pdfinfo failed: {e}")
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    if not m:
        raise ReadError("not a readable PDF (pdfinfo found no pages)")
    return int(m.group(1))


_WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
_LINE = re.compile(r"<line [^>]*>(.*?)</line>", re.S)
_PAGE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.S)


def text_layer(path):
    """[(width_pt, height_pt, tokens_in_points)] or [] if the PDF has no usable text layer."""
    try:
        out = subprocess.run(["pdftotext", "-bbox-layout", path, "-"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    pages = []
    total = 0
    for pm in _PAGE.finditer(out):
        w, h, body = float(pm.group(1)), float(pm.group(2)), pm.group(3)
        toks = []
        for lm in _LINE.finditer(body):
            words = [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in _WORD.findall(lm.group(1))]
            if not words:
                continue
            # split a line where the gap between words is wide (two cells or label ... value)
            seg = [words[0]]
            for wd in words[1:]:
                prev = seg[-1]
                charw = max(1.0, (prev[2] - prev[0]) / max(1, len(prev[4])))
                if wd[0] - prev[2] > 2.6 * charw:
                    toks.append(_merge(seg))
                    seg = [wd]
                else:
                    seg.append(wd)
            toks.append(_merge(seg))
        total += sum(len(t["t"]) for t in toks)
        pages.append((w, h, toks))
    return pages if total >= 40 else []


def _merge(seg):
    return {"t": " ".join(s[4] for s in seg), "c": 1.0, "x0": min(s[0] for s in seg), "y0": min(s[1] for s in seg),
            "x1": max(s[2] for s in seg), "y1": max(s[3] for s in seg)}


def rasterize(path, page, dpi):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "p")
        r = subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", path, base],
                           capture_output=True, timeout=120)
        files = sorted(f for f in os.listdir(td) if f.endswith(".png"))
        if r.returncode != 0 or not files:
            raise ReadError(f"could not render page {page}: {r.stderr.decode(errors='replace')[:200]}")
        img = Image.open(os.path.join(td, files[0]))
        img.load()
        return img


# ------------------------------------------------------------------ OCR
def _ocr(img):
    arr = np.asarray(img.convert("RGB"))
    res, _ = ocr_engine()(arr)
    toks = []
    for quad, text, conf in res or []:
        xs = [p[0] for p in quad]
        ys = [p[1] for p in quad]
        toks.append({"t": text, "c": float(conf), "x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys),
                     "quad": [[round(a, 1), round(b, 1)] for a, b in quad]})
    return toks


def text_angle(toks):
    """Median slope of the top edge of long text boxes, in degrees (positive = text rises to the right)."""
    angs = []
    for t in toks:
        q = t.get("quad")
        if not q:
            continue
        (x0, y0), (x1, y1) = q[0], q[1]
        if x1 - x0 > 3 * max(1.0, abs(q[3][1] - q[0][1])) and len(t["t"]) >= 6:
            angs.append(math.degrees(math.atan2(y0 - y1, x1 - x0)))
    if len(angs) < 3:
        return 0.0
    return float(np.median(angs))


def orientation(img, toks):
    """Degrees to turn the page (PIL, counter-clockwise) so its text is upright: 0, 90, 180 or 270. A fax fed
    upside down, or a page scanned sideways. Text lines standing on end (taller than wide) mean a quarter turn;
    the OCR engine's own line classifier says which way up the lines read. Needs 5 or more lines of text."""
    lines = [t for t in toks if len(t["t"].strip()) >= 4]
    if len(lines) < 5:
        return 0
    lines.sort(key=lambda t: -len(t["t"]))
    lines = lines[:30]
    tall = sum((t["y1"] - t["y0"]) > 1.5 * (t["x1"] - t["x0"]) for t in lines) / len(lines)
    quads = [t.get("quad") or [[t["x0"], t["y0"]], [t["x1"], t["y0"]], [t["x1"], t["y1"]], [t["x0"], t["y1"]]]
             for t in lines]
    e = ocr_engine()
    try:
        crops = e.get_crop_img_list(np.asarray(img.convert("RGB")), np.array(quads, dtype=np.float32))
        _, res, _ = e.text_cls(crops)
    except Exception:
        return 0
    flipped = sum(1 for lab, s in res if str(lab) == "180" and s > 0.8) / max(1, len(res))
    if tall > 0.5:
        return 270 if flipped > 0.5 else 90
    return 180 if flipped >= 0.6 else 0


def crop_document(img):
    """Phone photos: crop to the bright paper area so the background table is not part of the page."""
    g = np.asarray(img.convert("L"), dtype=np.float32)
    thr = max(150.0, float(np.percentile(g, 75)) * 0.8)
    mask = g > thr
    rows = np.where(mask.mean(axis=1) > 0.35)[0]
    cols = np.where(mask.mean(axis=0) > 0.35)[0]
    if len(rows) < 10 or len(cols) < 10:
        return img
    y0, y1, x0, x1 = rows[0], rows[-1], cols[0], cols[-1]
    if (y1 - y0) * (x1 - x0) < 0.3 * g.size:
        return img
    return img.crop((int(x0), int(y0), int(x1) + 1, int(y1) + 1))


def prepare(img):
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    w, h = img.size
    if w < OCR_TARGET_W * 0.9:
        k = OCR_TARGET_W / w
        img = img.resize((int(w * k), int(h * k)), Image.LANCZOS)
    elif w > OCR_TARGET_W * 1.5:
        k = OCR_TARGET_W * 1.2 / w
        img = img.resize((int(w * k), int(h * k)), Image.LANCZOS)
    return img


def image_meta(path):
    """{page: {"ppi": (x, y), "bilevel": bool}} for the images embedded in a scanned PDF (pdfimages -list); {} if
    unknown. bilevel is a 1-bit image (CCITT or JBIG2), which is how fax machines and fax servers store pages."""
    try:
        out = subprocess.run(["pdfimages", "-list", path], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    res = {}
    for ln in out.splitlines()[2:]:
        c = ln.split()
        if len(c) >= 14 and c[0].isdigit():
            try:
                res.setdefault(int(c[0]), {"ppi": (float(c[12]), float(c[13])),
                                           "bilevel": c[7] == "1" or c[8] in ("ccitt", "jbig2")})
            except ValueError:
                pass
    return res


def native_ppi(path):
    """{page: (x ppi, y ppi)}; see image_meta."""
    return {k: v["ppi"] for k, v in image_meta(path).items()}


LOWRES_MODES = {"m1": (300, 1.0), "m2": (300, 0.6), "m3": (400, 1.4), "m4": (300, 0.0)}


def _stretch(img):
    """Grey fax: paper to white and strokes to black (the e-fax JPEG leaves both mid-grey)."""
    return ImageOps.autocontrast(img, cutoff=(1, 2))


def _sharp(img):
    from PIL import ImageFilter
    return ImageOps.autocontrast(img, cutoff=(1, 2)).filter(ImageFilter.UnsharpMask(2, 120, 3))


def _median(img):
    from PIL import ImageFilter
    return ImageOps.autocontrast(img.filter(ImageFilter.MedianFilter(3)), cutoff=(1, 2))


def _thin(img, size=3):
    """Bold, blotted strokes (a fax of a photocopy): the dark strokes are thinned by one pixel each side."""
    from PIL import ImageFilter
    return img.filter(ImageFilter.MaxFilter(size))


def _thin_stretch(img):
    return ImageOps.autocontrast(_thin(img), cutoff=(1, 2))


# grey (not 1-bit) low-resolution pages: an e-fax service's JPEG. Dev lab modes (TAXINTAKE_GREYMODE).
GREY_MODES = {"g0": (300, 1.0, None), "g1": (300, 0.0, None), "g2": (400, 0.6, None), "g3": (300, 0.6, _stretch),
              "g4": (300, 0.0, _sharp), "g5": (300, 0.0, _median), "g6": (400, 0.0, _stretch),
              "g7": (300, 0.8, _thin), "g8": (400, 1.0, _thin), "g9": (300, 0.8, _thin_stretch), "g10": (300, 0.4, _thin)}


def _ocr_scanned(path, page, ppi, bilevel=False):
    """A page at 150 ppi or less (a fax) is rendered at 300 dpi and its jagged black/white edges softened before
    OCR (mode m1, chosen on the dev fax lab; TAXINTAKE_FAXMODE=plain turns it off)."""
    from PIL import ImageFilter
    mode = os.environ.get("TAXINTAKE_FAXMODE", "m1")
    low = (bool(ppi) and min(ppi) <= 150) or bilevel
    if not low or mode not in LOWRES_MODES:
        img, toks, info = ocr_page(rasterize(path, page, 200))
    else:
        dpi, blur = LOWRES_MODES[mode]
        gmode = os.environ.get("TAXINTAKE_GREYMODE", "")
        if not bilevel and gmode in GREY_MODES:
            dpi, blur = GREY_MODES[gmode][:2]
        img = rasterize(path, page, dpi).convert("L")
        if not bilevel and gmode in GREY_MODES and GREY_MODES[gmode][2]:
            img = GREY_MODES[gmode][2](img)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        global OCR_TARGET_W
        old = OCR_TARGET_W
        OCR_TARGET_W = img.size[0]
        try:
            img, toks, info = ocr_page(img)
        finally:
            OCR_TARGET_W = old
        info["lowres_mode"] = mode
    if ppi:
        info["native_ppi"] = list(ppi)
    if bilevel:
        info["bilevel"] = True
    return img, toks, info


def fax_frame(img):
    """An image page stored the way fax machines and fax servers store it: 1-bit or CCITT-compressed. (A dpi tag
    alone proves nothing: phone photos and scans often say 72.)"""
    comp = str(img.info.get("compression", "")).lower()
    return img.mode == "1" or comp in ("group3", "group4", "tiff_ccitt", "tiff_raw_16")


def _ocr_fax_image(img):
    """A fax page from an image file, read like a fax PDF page: brought to 300 dpi on each axis (fine and standard
    mode are not square), softened, then OCR'd."""
    from PIL import ImageFilter
    dpi = img.info.get("dpi") or (200, 200)
    dx, dy = (float(dpi[0]) or 200.0), (float(dpi[1] if len(dpi) > 1 else dpi[0]) or 200.0)
    mode = os.environ.get("TAXINTAKE_FAXMODE", "m1")
    _, blur = LOWRES_MODES.get(mode, (300, 1.0))
    g = img.convert("L")
    g = g.resize((max(1, int(g.size[0] * 300 / dx)), max(1, int(g.size[1] * 300 / dy))), Image.LANCZOS)
    if blur:
        g = g.filter(ImageFilter.GaussianBlur(blur))
    global OCR_TARGET_W
    old = OCR_TARGET_W
    OCR_TARGET_W = g.size[0]
    try:
        out, toks, info = ocr_page(g)
    finally:
        OCR_TARGET_W = old
    info.update(lowres_mode=mode, native_ppi=[round(dx), round(dy)], bilevel=img.mode == "1", fax_image=True)
    return out, toks, info


def image_frames(path, limit=6):
    """Every page of an image file (a multi-page TIFF from a fax server has the cover sheet first)."""
    try:
        img = Image.open(path)
        n = getattr(img, "n_frames", 1)
        frames = []
        for i in range(min(n, limit)):
            img.seek(i)
            f = img.copy()
            f.info = dict(img.info)
            f.load()
            frames.append(f)
        return frames
    except Exception as e:
        raise ReadError(f"not a readable image: {e}")


def squash_text(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def dark_bands(img):
    """Boxes (x0, y0, x1, y1) of wide dark bands with light paper above and below: a title banner printed
    white-on-dark. OCR reads light text on a dark ground poorly, so these are read again inverted."""
    g = np.asarray(img.convert("L"), dtype=np.float32)
    H, W = g.shape
    dark = g < 110
    rowf = dark.mean(axis=1)
    out, y = [], int(0.03 * H)
    while y < int(0.97 * H):
        if rowf[y] > 0.35:
            y0 = y
            while y < H and rowf[y] > 0.2:
                y += 1
            h = y - y0
            above, below = rowf[max(0, y0 - 6):max(1, y0 - 2)], rowf[min(H - 1, y + 2):min(H, y + 6)]
            if 0.008 * H <= h <= 0.08 * H and len(above) and len(below) and above.max() < 0.1 and below.max() < 0.1:
                cols = np.where(dark[y0:y].mean(axis=0) > 0.5)[0]
                if len(cols) and cols[-1] - cols[0] > 0.3 * W:
                    out.append((int(cols[0]), y0, int(cols[-1]) + 1, y))
        y += 1
    return out


def banner_tokens(img, toks):
    """Re-read each dark band inverted and enlarged; its tokens are added to the ones read on the dark ground
    (text read the same both ways is kept once)."""
    bands = dark_bands(img)
    if not bands:
        return toks
    grey = img.convert("L")
    for x0, y0, x1, y1 in bands:
        crop = ImageOps.invert(grey.crop((x0, max(0, y0 - 3), x1, y1 + 3)))
        crop = crop.resize((crop.size[0] * 2, crop.size[1] * 2), Image.LANCZOS)
        new = [t for t in _ocr(crop) if t["c"] >= 0.6 and t["t"].strip()]
        if not new:
            continue
        have = {squash_text(t["t"]) for t in toks}
        new = [t for t in new if squash_text(t["t"]) not in have]
        for t in new:
            t.pop("quad", None)
            toks.append({"t": t["t"], "c": t["c"], "x0": x0 + t["x0"] / 2, "y0": max(0, y0 - 3) + t["y0"] / 2,
                         "x1": x0 + t["x1"] / 2, "y1": max(0, y0 - 3) + t["y1"] / 2, "inv": True})
    return toks


CODE_RX = re.compile(r"^[1Il|!\]JT]\s?[A-HJ-U][.,:;']?$")
CODE_LETTERS = "ABCDEFGHJKLMNOPQRSTU"


def _ink_box(g):
    """Bounding box of the characters in a table cell: dark connected blobs that do not touch the crop edge and are
    not ruling lines. None if the cell is empty."""
    import cv2
    a = np.asarray(g, dtype=np.uint8)
    _, bw = cv2.threshold(a, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, _, st, _ = cv2.connectedComponentsWithStats(bw, 8)
    H, W = a.shape
    keep = [(x, y, w, h) for x, y, w, h, ar in st[1:]
            if ar >= 6 and x > 0 and y > 0 and x + w < W and y + h < H and w <= 0.6 * W and h <= 0.85 * H]
    if not keep:
        return None
    mh = max(k[3] for k in keep)
    keep = [k for k in keep if k[3] >= 0.45 * mh]
    return min(k[0] for k in keep), min(k[1] for k in keep), max(k[0] + k[2] for k in keep), max(k[1] + k[3] for k in keep)


def code_tokens(img, toks):
    """1095-C line 14 carries a two-character code ('1A') that the page-wide text finder misses more often than not
    (too short, boxed in by ruling lines). The 'All 12 months' cell is cut out, trimmed to its ink, and given to
    the recogniser six ways (three margins, two sizes); a code at least two of the six agree on is added as a token
    flagged 'reread'. Every line-14 code starts with 1, so a lone letter reads as 1 plus that letter. Other pages
    are left alone."""
    sq = [squash_text(t["t"]) for t in toks]
    if not any("offerofcoverage" in s or "1095c" in s for s in sq):
        return toks
    if any(CODE_RX.match(t["t"].strip()) for t in toks):
        return toks
    W = img.size[0]
    heads = [t for t, s in zip(toks, sq) if re.search(r"al+12mon|12months", s)]
    labs = [t for t, s in zip(toks, sq) if re.match(r"^14(off|ofl|oft|ofer|0ff)", s) and t["x0"] < 0.2 * W]
    if heads:
        H = min(heads, key=lambda t: t["x0"])
        h, w = H["y1"] - H["y0"], H["x1"] - H["x0"]
        cx = (H["x0"] + H["x1"]) / 2
        box = (cx - 0.6 * w, H["y1"] + 0.25 * h, cx + 0.6 * w, H["y1"] + 3.3 * h)
    elif labs:
        L = min(labs, key=lambda t: t["x0"])
        h = L["y1"] - L["y0"]
        jan = [t for t, s in zip(toks, sq) if s == "jan" and t["x0"] > L["x1"]]
        x1 = min(t["x0"] for t in jan) - 0.3 * h if jan else L["x1"] + 0.11 * W
        box = (L["x1"] + 0.8 * h, L["y0"] - 0.2 * h, x1, L["y1"] + 2.4 * h)
    else:
        return toks
    x0, y0, x1, y1 = (max(0, int(box[0])), max(0, int(box[1])), min(W, int(box[2])), min(img.size[1], int(box[3])))
    if x1 - x0 < 10 or y1 - y0 < 10:
        return toks
    cell = img.convert("L").crop((x0, y0, x1, y1))
    ib = _ink_box(cell)
    if not ib:
        return toks
    bx0, by0, bx1, by1 = (int(v) for v in ib)
    crops = []
    for padf in (0.15, 0.4, 0.8):
        pd = int((by1 - by0) * padf) + 2
        c = ImageOps.autocontrast(cell.crop((max(0, bx0 - pd), max(0, by0 - pd), bx1 + pd, by1 + pd)))
        for k in (1, 2):
            crops.append(np.asarray(c.resize((c.size[0] * k, c.size[1] * k), Image.LANCZOS).convert("RGB")))
    try:
        res, _ = ocr_engine().text_recognizer(crops)
    except Exception:
        return toks
    votes = {}
    for txt, sc in res:
        t = re.sub(r"[\s.,:;']", "", str(txt)).upper()
        if len(t) == 2 and t[0] in "1IL|!]JT":
            t = "1" + t[1]
        elif len(t) == 1 and t in CODE_LETTERS:
            t = "1" + t
        if len(t) == 2 and t[0] == "1" and t[1] in CODE_LETTERS:
            votes.setdefault(t, []).append(float(sc))
    if not votes:
        return toks
    code, scs = max(votes.items(), key=lambda kv: (len(kv[1]), sum(kv[1])))
    if len(scs) < 2:
        return toks
    toks.append({"t": code, "c": float(max(scs)), "x0": x0 + bx0, "y0": y0 + by0, "x1": x0 + bx1, "y1": y0 + by1,
                 "reread": True})
    return toks


def ocr_page(img, photo=False):
    """(upright image, tokens, info). Straightens skew > 0.4 degrees and reads again."""
    info = {"engine": "rapidocr"}
    if photo:
        img = crop_document(img)
    img = prepare(img)
    toks = _ocr(img)
    turn = orientation(img, toks)
    if turn:
        img = img.rotate(turn, expand=True)
        toks = _ocr(img)
        info["turned"] = turn
    ang = text_angle(toks)
    info["skew_deg"] = round(ang, 2)
    if abs(ang) > 0.4:
        fill = (255, 255, 255) if img.mode == "RGB" else 255
        img = img.rotate(-ang, resample=Image.BICUBIC, expand=True, fillcolor=fill)
        if photo:
            img = crop_document(img)
        toks = _ocr(img)
        info["straightened"] = True
    return img, toks, info


def read_file(path, cache_dir=None, page_dir=None, key=None):
    """{"pages": [{"w","h","tokens","image","source","info"}], "sha256"} for one file."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMG_EXT | PDF_EXT:
        raise ReadError(f"unsupported file type {ext or '(none)'}")
    digest = sha256(path)
    key = key or digest[:16]
    pages = []
    if ext in PDF_EXT:
        n = _pdf_pages(path)
        layer = text_layer(path)
        meta = image_meta(path) if not layer or len(layer) < n else {}
        for i in range(1, min(n, 6) + 1):
            if layer and i <= len(layer):
                wpt, hpt, toks = layer[i - 1]
                img = rasterize(path, i, DISPLAY_DPI)
                k = img.size[0] / wpt
                for t in toks:
                    for a in ("x0", "y0", "x1", "y1"):
                        t[a] *= k
                pages.append({"img": img, "tokens": toks, "source": "text-layer", "info": {"engine": "pdftotext"}})
            else:
                m = meta.get(i) or {}
                img, toks, info = _ocr_scanned(path, i, m.get("ppi"), m.get("bilevel", False))
                pages.append({"img": img, "tokens": toks, "source": "ocr", "info": info})
    else:
        for fr in image_frames(path):
            if fax_frame(fr):
                img, toks, info = _ocr_fax_image(fr)
                pages.append({"img": img, "tokens": toks, "source": "ocr", "info": info})
            else:
                img, toks, info = ocr_page(fr, photo=True)
                pages.append({"img": img, "tokens": toks, "source": "ocr-photo", "info": info})
    out = []
    for i, p in enumerate(pages):
        img = p["img"]
        rec = {"w": img.size[0], "h": img.size[1], "tokens": p["tokens"], "source": p["source"], "info": p["info"]}
        if page_dir:
            os.makedirs(page_dir, exist_ok=True)
            fn = f"{key}-p{i + 1}.jpg"
            disp = img.convert("RGB")
            if disp.size[0] > 1400:
                k = 1400 / disp.size[0]
                disp = disp.resize((1400, int(disp.size[1] * k)), Image.LANCZOS)
                for t in rec["tokens"]:
                    for a in ("x0", "y0", "x1", "y1"):
                        t[a] = t[a] * k
                    t.pop("quad", None)
                rec["w"], rec["h"] = disp.size
            disp.save(os.path.join(page_dir, fn), "JPEG", quality=82)
            rec["image"] = fn
        if p["source"] != "text-layer":     # tokens are in rec's (display) coordinates here
            base = img if tuple(img.size) == (rec["w"], rec["h"]) else img.resize((rec["w"], rec["h"]), Image.LANCZOS)
            rec["tokens"] = banner_tokens(base, rec["tokens"])
            rec["tokens"] = code_tokens(base, rec["tokens"])
        for t in rec["tokens"]:
            t.pop("quad", None)
            for a in ("x0", "y0", "x1", "y1"):
                t[a] = round(t[a], 1)
            t["c"] = round(t["c"], 3)
        out.append(rec)
    return {"pages": out, "sha256": digest, "v": READ_VERSION}
