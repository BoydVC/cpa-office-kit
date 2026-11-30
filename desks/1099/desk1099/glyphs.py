"""Classify one isolated character (a W-9 comb digit or the LLC letter) by comparing it with the same character
drawn in a few permissively licensed fonts (Liberation: OFL-1.1; DejaVu: Bitstream Vera). A cross-check for the
OCR recogniser, which is weak on single characters."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
SIZE = 28
_T = {}


def _norm(ink):
    """Scale the character to a fixed height, keep its width (a "1" stays thin), centre it in a square."""
    ys, xs = np.where(ink)
    if not len(ys):
        return None
    g = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = g.shape
    H = SIZE
    W = max(2, min(H, int(round(w * H / h))))
    im = Image.fromarray(g.astype(np.uint8) * 255).resize((W, H), Image.BILINEAR)
    v = np.zeros((H, H), np.float32)
    v[:, (H - W) // 2:(H - W) // 2 + W] = np.asarray(im, np.float32) / 255.0
    v -= v.mean()
    n = np.linalg.norm(v)
    return v / n if n else None


def _form_glyphs():
    """The digits and C/S/P as the official W-9 itself draws them: typed into the blank form's line-1 field with
    pypdf and rasterised by poppler, the same path a filled form takes. Cached in irs/glyphs.npz."""
    from .rules import ROOT
    cache = os.path.join(ROOT, "irs", "glyphs.npz")
    text = "0 1 2 3 4 5 6 7 8 9 C S P"
    if os.path.exists(cache):
        z = np.load(cache)
        return [(k.split("_")[0], z[k]) for k in z.files]
    import cv2
    from . import ocr, pdffill
    out = {}
    for flat in (False, True):
        pdf = pdffill.fill("fw9", [0], {0: {"f1_01[0]": text}}, flatten=flat)
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tf:
            tf.write(pdf)
            tf.flush()
            for dpi in (150, 200, 300):
                img = np.asarray(ocr.rasterize(tf.name, 1, dpi))
                s = dpi / 72.0
                H = img.shape[0]
                x0, y0, x1, y1 = 59, 660, 576, 674
                crop = img[int(H - y1 * s):int(H - y0 * s), int(x0 * s):int(x1 * s)] < 150
                n, lab, st, _ = cv2.connectedComponentsWithStats(crop.astype(np.uint8), 8)
                comps = sorted([i for i in range(1, n) if st[i][4] > 3], key=lambda i: st[i][0])
                chars = [c for c in text.split()]
                if len(comps) != len(chars):
                    continue
                for ch, i in zip(chars, comps):
                    x, y, w, h, _ = st[i]
                    v = _norm(lab[y:y + h, x:x + w] == i)
                    if v is not None:
                        out[f"{ch}_{int(flat)}_{dpi}"] = v
    np.savez(cache, **out)
    return [(k.split("_")[0], v) for k, v in out.items()]


def _templates(chars):
    key = chars
    if key not in _T:
        out = [(ch, v) for ch, v in _form_glyphs() if ch in chars]
        for f in FONTS:
            if not os.path.exists(f):
                continue
            font = ImageFont.truetype(f, 64)
            for ch in chars:
                im = Image.new("L", (96, 96), 0)
                ImageDraw.Draw(im).text((16, 8), ch, fill=255, font=font)
                v = _norm(np.asarray(im) > 127)
                if v is not None:
                    out.append((ch, v))
        _T[key] = out
    return _T[key]


def classify(ink, chars):
    """ink: bool array of one character. Returns (best char, score 0..1, margin over the next other char)."""
    v = _norm(ink)
    if v is None:
        return "", 0.0, 0.0
    best = {}
    for ch, t in _templates(chars):
        s = float((v * t).sum())
        if s > best.get(ch, -1):
            best[ch] = s
    order = sorted(best.items(), key=lambda kv: -kv[1])
    if not order:
        return "", 0.0, 0.0
    m = order[0][1] - (order[1][1] if len(order) > 1 else 0.0)
    return order[0][0], order[0][1], m
