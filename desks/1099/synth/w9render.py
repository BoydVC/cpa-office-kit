"""Write invented W-9 data onto the official form (irs/forms/fw9.pdf) and turn it into the file a shop receives:
the fillable PDF itself, a flattened 'printed to PDF' copy, or a scan (image PDF, PNG or JPEG)."""
import io
import os
import random
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from desk1099 import ocr, pdffill

CLS_INDEX = {"individual": 0, "c_corp": 1, "s_corp": 2, "partnership": 3, "trust": 4, "llc": 5, "other": 6}


def values(w):
    v = {"f1_01[0]": w["name"], "f1_02[0]": w.get("business", ""), "f1_07[0]": w["address"],
         "f1_08[0]": w["citystatezip"]}
    if w.get("classification") in CLS_INDEX:
        v[f"c1_1[{CLS_INDEX[w['classification']]}]"] = True
    if w.get("llc_code"):
        v["f1_03[0]"] = w["llc_code"]
    if w.get("other_text"):
        v["f1_04[0]"] = w["other_text"]
    if w.get("exempt_code"):
        v["f1_05[0]"] = w["exempt_code"]
    if w.get("requester"):
        v["f1_09[0]"] = w["requester"]
    t = w.get("tin", "")
    if t and w.get("tin_type") == "EIN":
        v["f1_14[0]"], v["f1_15[0]"] = t[:2], t[2:]
    elif t:
        v["f1_11[0]"], v["f1_12[0]"], v["f1_13[0]"] = t[:3], t[3:5], t[5:]
    return v


def fillable(w, all_pages=True):
    pages = list(range(6)) if all_pages else [0]
    return pdffill.fill("fw9", pages, {0: values(w)})


def flat(w):
    return pdffill.fill("fw9", [0], {0: values(w)}, flatten=True)


def scan_image(w, rng, dpi=200, rot=0.4, noise=4.0):
    pdf = w["_pdf"] if w.get("_pdf") else flat(w)       # a substitute form brings its own page
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tf:
        tf.write(pdf)
        tf.flush()
        img = ocr.rasterize(tf.name, 1, dpi)
    # scanner: small rotation, a shifted margin, a little blur and sensor noise
    a = rng.uniform(-rot, rot)
    img = img.rotate(a, resample=Image.BICUBIC, expand=False, fillcolor=255)
    dx, dy = rng.randint(-int(dpi * 0.08), int(dpi * 0.08)), rng.randint(-int(dpi * 0.08), int(dpi * 0.08))
    canvas = Image.new("L", img.size, 255)
    canvas.paste(img, (dx, dy))
    if rng.random() < 0.5:
        canvas = canvas.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.2, 0.6)))
    arr = np.asarray(canvas, np.float32)
    arr += np.random.default_rng(rng.randint(0, 2**31)).normal(0, noise, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def fax_image(w, rng):
    """A received fax: 'fine' 204x196 or 'standard' 204x98 lines per inch, 1-bit, a header line, speckle and the odd
    dropped scan line."""
    fine = rng.random() < 0.6
    img = scan_image(w, rng, dpi=200, rot=0.8, noise=6.0)
    if not fine:                                     # standard mode: half the vertical lines, stretched back
        img = img.resize((img.width, img.height // 2), Image.BILINEAR).resize(img.size, Image.NEAREST)
    arr = np.asarray(img, np.float32)
    g = np.random.default_rng(rng.randint(0, 2**31))
    bw = np.where(arr < rng.uniform(150, 185), 0, 255).astype(np.uint8)
    speck = g.random(bw.shape) < 0.0012
    bw[speck] = 255 - bw[speck]
    for _ in range(rng.randint(0, 3)):               # a dropped or doubled line
        y = rng.randint(0, bw.shape[0] - 2)
        bw[y] = 255 if rng.random() < 0.5 else bw[y + 1]
    out = Image.fromarray(bw)
    d = ImageDraw.Draw(out)
    d.text((40, 6), f"FROM: {rng.choice(['FAX', 'Fax', 'E-FAX'])} 410-555-01{rng.randint(10, 99)}  "
                    f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}  P.001/001", fill=0)
    return out.convert("1")


def photo_image(w, rng):
    """A phone photo of a printed W-9 on a desk: tilt, mild keystone, uneven light, a darker border, JPEG."""
    import cv2
    img = scan_image(w, rng, dpi=rng.choice([150, 200]), rot=0.1, noise=2.0)
    a = np.asarray(img, np.float32)
    h, wd = a.shape
    pad = int(0.06 * max(h, wd))
    bg = rng.uniform(70, 130)
    big = np.full((h + 2 * pad, wd + 2 * pad), bg, np.float32)
    big[pad:pad + h, pad:pad + wd] = a
    H, W = big.shape
    j = lambda: rng.uniform(-0.012, 0.012) * W
    src = np.float32([[pad, pad], [pad + wd, pad], [pad + wd, pad + h], [pad, pad + h]])
    dst = src + np.float32([[j(), j()] for _ in range(4)])
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(big, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=float(bg))
    c = (W / 2, H / 2)
    R = cv2.getRotationMatrix2D(c, rng.uniform(-3.5, 3.5), 1.0)
    warped = cv2.warpAffine(warped, R, (W, H), flags=cv2.INTER_LINEAR, borderValue=float(bg))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gx, gy = rng.uniform(-1, 1), rng.uniform(-1, 1)
    light = 1.0 - rng.uniform(0.08, 0.22) * ((xx / W - 0.5) * gx + (yy / H - 0.5) * gy + 0.5)
    out = warped * light + np.random.default_rng(rng.randint(0, 2**31)).normal(0, 3.0, warped.shape)
    if rng.random() < 0.5:
        out = cv2.GaussianBlur(out, (0, 0), rng.uniform(0.4, 0.9))
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def write(w, kind, path_base, rng):
    """kind: fields | flat | scan_pdf | scan_png | scan_jpg. Returns the file path written."""
    if kind == "fields":
        p = path_base + ".pdf"
        with open(p, "wb") as f:
            f.write(fillable(w))
    elif kind == "flat":
        p = path_base + ".pdf"
        with open(p, "wb") as f:
            f.write(flat(w))
    elif kind == "fax":
        img = fax_image(w, rng)
        if rng.random() < 0.5:
            p = path_base + ".pdf"
            img.save(p, "PDF", resolution=200)
        else:
            p = path_base + ".tif"
            img.save(p, compression="group4", dpi=(204, 196))
    elif kind == "photo":
        img = photo_image(w, rng)
        if rng.random() < 0.2:
            import pillow_heif
            pillow_heif.register_heif_opener()
            p = path_base + ".heic"
            img.convert("RGB").save(p, quality=85)
        else:
            p = path_base + ".jpg"
            img.convert("RGB").save(p, quality=rng.choice([72, 82, 90]))
    else:
        dpi = rng.choice([150, 200, 300])
        img = scan_image(w, rng, dpi=dpi)
        if kind == "scan_pdf":
            p = path_base + ".pdf"
            img.convert("L").save(p, "PDF", resolution=dpi)
        elif kind == "scan_png":
            p = path_base + ".png"
            img.save(p, dpi=(dpi, dpi))
        else:
            p = path_base + ".jpg"
            img.save(p, quality=rng.choice([80, 88, 94]), dpi=(dpi, dpi))
    return p
