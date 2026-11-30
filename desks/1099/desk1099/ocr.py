"""RapidOCR (Apache-2.0, ONNX on the CPU) and page rasterizing with poppler's pdftoppm."""
import logging
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageOps

_OCR = None


def engine():
    global _OCR
    if _OCR is None:
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        from rapidocr_onnxruntime import RapidOCR
        _OCR = RapidOCR()
    return _OCR


def bilevel(g):
    """A fax or other 1-bit page: almost every pixel pure black or pure white."""
    a = np.asarray(g)
    return a.size > 0 and float(((a == 0) | (a == 255)).mean()) > 0.985


def prep(img):
    """(image fed to OCR, px scale back to the input). Faxes only; anything else passes through untouched.
    Round 10 dev (logs/r10-faxprep-variants.txt): a 3x3 median despeckle after a 1.5x cubic upscale read the most fax
    fields (substitute faxes 74/114 vs 64/114 untouched; blur and plain upscales less). DESK_FAXPREP=none turns it off."""
    v = os.environ.get("DESK_FAXPREP", "despeck_up15")
    g = img.convert("L")
    if v == "none" or not bilevel(g):
        return img, 1.0
    import cv2
    a = np.asarray(g, np.float32)
    up = 1.0
    if "blur" in v:
        a = cv2.GaussianBlur(a, (0, 0), 0.9)
    if "up15" in v:
        up = 1.5
    if "up2" in v:
        up = 2.0
    if up != 1.0:
        a = cv2.resize(a, None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    if "close" in v:
        a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))    # light-on-dark open = close gaps in ink
    if "despeck" in v:
        a = cv2.medianBlur(np.clip(a, 0, 255).astype(np.uint8), 3).astype(np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), 1.0 / up


def ocr(img):
    """[(text, score, (x0, y0, x1, y1) px)] for a PIL image (boxes in the input image's pixels)."""
    im, k = prep(img)
    arr = np.array(im.convert("RGB"))
    res, _ = engine()(arr)
    out = []
    for box, text, score in res or []:
        box = [(p[0] * k, p[1] * k) for p in box]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        out.append((text, float(score), (min(xs), min(ys), max(xs), max(ys)), [tuple(p) for p in box]))
    return out


def rasterize(pdf, page=1, dpi=200):
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "p")
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", "-png", "-singlefile",
                        pdf, base], check=True, capture_output=True)
        return Image.open(base + ".png").convert("L").copy()


def load_image(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".heic", ".heif"):
        import pillow_heif
        pillow_heif.register_heif_opener()
    img = Image.open(path)
    if getattr(img, "n_frames", 1) > 1:
        img.seek(0)
    img = ImageOps.exif_transpose(img)
    return img.convert("L")
