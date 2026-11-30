"""Draw a page from a list of primitives, two ways: a raster image (PIL) or a digital PDF with a text layer
(reportlab). Coordinates are PDF points, origin top-left, page 612 x 792 (US Letter). Then optional scan damage."""
import io
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 612, 792
G = "/usr/share/fonts/truetype/sand-box/google/"
FONTS = {
    # dev set (variant A)
    "lsans": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "lsans-b": "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "lnarrow": "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Regular.ttf",
    "lmono": "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "dsans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "dsans-b": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "dmono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "cprime": G + "Courier Prime/CourierPrime-Regular.ttf",
    "lserif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    # held set (variant B): none of these appear in the dev set
    "lato": G + "Lato/Lato-Regular.ttf",
    "lato-b": G + "Lato/Lato-Bold.ttf",
    "ptsans": G + "PT Sans/PTSans-Regular.ttf",
    "ptsans-b": G + "PT Sans/PTSans-Bold.ttf",
    "plexmono": G + "IBM Plex Mono/IBMPlexMono-Regular.ttf",
    "cousine": G + "Cousine/Cousine-Regular.ttf",
    "spacemono": G + "Space Mono/SpaceMono-Regular.ttf",
    "dserif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "hand": G + "Patrick Hand/PatrickHand-Regular.ttf",
    # second held set (variant C, pass 3): none of these appear in A or B
    "barlow": G + "Barlow/Barlow-Regular.ttf",
    "barlow-b": G + "Barlow/Barlow-Bold.ttf",
    "fira": G + "Fira Sans/FiraSans-Regular.ttf",
    "fira-b": G + "Fira Sans/FiraSans-Bold.ttf",
    "anonpro": G + "Anonymous Pro/AnonymousPro-Regular.ttf",
    "ptserif": G + "PT Serif/PTSerif-Regular.ttf",
    # third held set (variant D, pass 4): none of these appear in A, B or C
    "ubuntu": G + "Ubuntu/Ubuntu-Regular.ttf",
    "ubuntu-b": G + "Ubuntu/Ubuntu-Bold.ttf",
    "hind": G + "Hind/Hind-Regular.ttf",
    "hind-b": G + "Hind/Hind-Bold.ttf",
    "mukta": G + "Mukta/Mukta-Regular.ttf",
    "atkinson": G + "Atkinson Hyperlegible/AtkinsonHyperlegible-Regular.ttf",
    "atkinson-b": G + "Atkinson Hyperlegible/AtkinsonHyperlegible-Bold.ttf",
    # variant E (pass 5)
    "asapc": G + "Asap Condensed/AsapCondensed-Regular.ttf",
    "asapc-b": G + "Asap Condensed/AsapCondensed-Bold.ttf",
    "alegsans": G + "Alegreya Sans/AlegreyaSans-Regular.ttf",
    "alegsans-b": G + "Alegreya Sans/AlegreyaSans-Bold.ttf",
    "dmmono": G + "DM Mono/DMMono-Regular.ttf",
    "andika": G + "Andika/Andika-Regular.ttf",
    # variant F (pass 6)
    "bevn": G + "Be Vietnam Pro/BeVietnamPro-Regular.ttf",
    "bevn-b": G + "Be Vietnam Pro/BeVietnamPro-Bold.ttf",
    "martel": G + "Martel Sans/MartelSans-Regular.ttf",
    "martel-b": G + "Martel Sans/MartelSans-Bold.ttf",
    "ovmono": G + "Overpass Mono/OverpassMono-VariableFont_wght.ttf",
    # variant G (pass 7)
    "baij": G + "Bai Jamjuree/BaiJamjuree-Regular.ttf",
    "baij-b": G + "Bai Jamjuree/BaiJamjuree-Bold.ttf",
    "albert": G + "Albert Sans/AlbertSans-VariableFont_wght.ttf",
    "azeret": G + "Azeret Mono/AzeretMono-VariableFont_wght.ttf",
    # variant H (pass 8)
    "sarabun": G + "Sarabun/Sarabun-Regular.ttf",
    "sarabun-b": G + "Sarabun/Sarabun-Bold.ttf",
    "figtree": G + "Figtree/Figtree-VariableFont_wght.ttf",
    "jbmono": G + "JetBrains Mono/JetBrainsMono-VariableFont_wght.ttf",
    "redhat": G + "Red Hat Text/RedHatText-VariableFont_wght.ttf",
    # variant I (pass 9)
    "karla": G + "Karla/Karla-VariableFont_wght.ttf",
    "cabin": G + "Cabin/Cabin-VariableFont_wdth,wght.ttf",
    "martian": G + "Martian Mono/MartianMono-VariableFont_wdth,wght.ttf",
    "franklin": G + "Libre Franklin/LibreFranklin-VariableFont_wght.ttf",
    "manrope": G + "Manrope/Manrope-VariableFont_wght.ttf",
}
_PIL_CACHE = {}


def pil_font(key, px):
    k = (key, px)
    if k not in _PIL_CACHE:
        _PIL_CACHE[k] = ImageFont.truetype(FONTS[key], px)
    return _PIL_CACHE[k]


class Page:
    def __init__(self):
        self.items = []

    def text(self, x, y, s, size=8, font="lsans", align="left", gray=0):
        """y is the top of the text line."""
        self.items.append(("text", x, y, str(s), size, font, align, gray))

    def rect(self, x0, y0, x1, y1, width=0.8, fill=None):
        self.items.append(("rect", x0, y0, x1, y1, width, fill))

    def line(self, x0, y0, x1, y1, width=0.8, gray=0):
        self.items.append(("line", x0, y0, x1, y1, width, gray))


def text_width(s, size, font):
    f = pil_font(font, 100)
    return f.getlength(s) * size / 100.0


def raster(pages, dpi=200):
    out = []
    k = dpi / 72.0
    for p in pages:
        if hasattr(p, "image"):       # an official IRS form page filled through its fields (synth/irs.py)
            out.append(p.image(dpi))
            continue
        img = Image.new("L", (int(W * k), int(H * k)), 255)
        d = ImageDraw.Draw(img)
        for it in p.items:
            if it[0] == "rect":
                _, x0, y0, x1, y1, w, fill = it
                d.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=0 if w else None,
                            width=max(1, int(w * k)) if w else 0, fill=fill)
            elif it[0] == "line":
                _, x0, y0, x1, y1, w, gray = it
                d.line([x0 * k, y0 * k, x1 * k, y1 * k], fill=gray, width=max(1, int(w * k)))
            else:
                _, x, y, s, size, font, align, gray = it
                f = pil_font(font, max(6, int(size * k)))
                tw = f.getlength(s)
                xx = x * k - (tw if align == "right" else tw / 2 if align == "center" else 0)
                d.text((xx, y * k), s, font=f, fill=gray)
        out.append(img)
    return out


def digital_pdf(pages, path):
    if any(hasattr(p, "flat") for p in pages):   # official IRS form pages: the filled PDF, fields flattened
        import io as _io
        import pypdf
        w = pypdf.PdfWriter()
        for p in pages:
            w.append(pypdf.PdfReader(_io.BytesIO(p.flat)))
        w.add_metadata({"/Title": "document"})
        with open(path, "wb") as f:
            w.write(f)
        return
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(W, H))
    c.setTitle("document")
    c.setAuthor("")
    c.setCreator("")
    for p in pages:
        for it in p.items:
            if it[0] == "rect":
                _, x0, y0, x1, y1, w, fill = it
                if fill is not None:
                    c.setFillGray(fill / 255.0)
                c.setLineWidth(w or 0)
                c.rect(x0, H - y1, x1 - x0, y1 - y0, stroke=1 if w else 0, fill=1 if fill is not None else 0)
                c.setFillGray(0)
            elif it[0] == "line":
                _, x0, y0, x1, y1, w, gray = it
                c.setLineWidth(w)
                c.line(x0, H - y0, x1, H - y1)
            else:
                _, x, y, s, size, font, align, gray = it
                name = "F_" + font
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, FONTS[font]))
                c.setFont(name, size)
                c.setFillGray(gray / 255.0)
                base = H - y - size * 0.8
                if align == "right":
                    c.drawRightString(x, base, s)
                elif align == "center":
                    c.drawCentredString(x, base, s)
                else:
                    c.drawString(x, base, s)
                c.setFillGray(0)
        c.showPage()
    c.save()


# ------------------------------------------------------------------ damage
def scan(img, rng, skew=1.5, dpi_out=200, noise=6, blur=0.4):
    """Flatbed scan: small skew, speckle, slight blur, optional low DPI."""
    a = rng.uniform(-skew, skew)
    img = img.rotate(a, resample=Image.BICUBIC, fillcolor=250, expand=False)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    arr = np.asarray(img).astype(np.int16)
    arr = arr + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, noise, arr.shape).astype(np.int16)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    if dpi_out != 200:
        w, h = img.size
        img = img.resize((int(w * dpi_out / 200), int(h * dpi_out / 200)), Image.BILINEAR)
    return img, {"skew_deg": round(a, 2), "dpi": dpi_out}


def fax(img, rng):
    """Fax-like: 100 dpi, hard threshold."""
    w, h = img.size
    img = img.rotate(rng.uniform(-1, 1), fillcolor=255).resize((w // 2, h // 2), Image.BILINEAR)
    img = img.point(lambda v: 0 if v < 150 else 255)
    return img, {"dpi": 100, "fax": True}


def phone(img, rng, max_rot=7.0, persp=0.03, shade=0.35, bg=None):
    """Phone photo on a table: rotation, mild perspective, uneven light, background, JPEG."""
    w, h = img.size
    pad = int(0.08 * w)
    bgc = bg if bg is not None else rng.choice([(92, 74, 58), (140, 128, 112), (60, 64, 70), (180, 170, 150)])
    rgb = Image.merge("RGB", [img] * 3)
    canvas = Image.new("RGB", (w + 2 * pad, h + 2 * pad), bgc)
    canvas.paste(rgb, (pad, pad))
    a = rng.uniform(-max_rot, max_rot)
    canvas = canvas.rotate(a, resample=Image.BICUBIC, fillcolor=bgc)
    W2, H2 = canvas.size
    j = lambda: rng.uniform(-persp, persp)
    quad = [W2 * j(), H2 * j(), W2 * j(), H2 * (1 + j()), W2 * (1 + j()), H2 * (1 + j()), W2 * (1 + j()), H2 * j()]
    canvas = canvas.transform((W2, H2), Image.QUAD, quad, resample=Image.BICUBIC, fillcolor=bgc)
    arr = np.asarray(canvas).astype(np.float32)
    yy, xx = np.mgrid[0:H2, 0:W2]
    cx, cy = rng.uniform(0, W2), rng.uniform(0, H2)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / math.hypot(W2, H2)
    light = 1.0 - shade * dist
    arr = np.clip(arr * light[..., None] * rng.uniform(0.9, 1.05), 0, 255).astype(np.uint8)
    out = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
    scale = rng.uniform(0.55, 0.75)
    out = out.resize((int(W2 * scale), int(H2 * scale)), Image.BILINEAR)
    return out, {"rot_deg": round(a, 2), "phone": True}


def fax_c(img, rng, sender, page, pages):
    """Variant C fax, the way fax servers store pages: 1-bit (CCITT) images with a transmit header line, either
    'fine' (200 x 200) or 'standard' (200 x 100, every scan line sent once and doubled on print), with streaks from a
    dirty scanner bar, dropped lines and speckle. Ordered dithering on part of them turns grey into dot patterns."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.rotate(rng.uniform(-1.5, 1.5), fillcolor=255)
    std = rng.random() < 0.6
    if std:
        img = img.resize((w, h // 2), Image.BILINEAR).resize((w, h), Image.NEAREST)
    a = np.asarray(img).astype(np.int16)
    a = a + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, 10, a.shape).astype(np.int16)
    dither = rng.random() < 0.35
    if dither:
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) * 16 + 8
        thr = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w]
        a = np.where(a < np.minimum(thr, 200), 0, 255)
    else:
        a = np.where(a < rng.randint(130, 175), 0, 255)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    for _ in range(rng.randint(1, 4)):  # vertical streak from the scanner bar
        x = rng.randrange(w)
        a[:, x:x + rng.randint(1, 3)] = 0
    for _ in range(rng.randint(2, 8)):  # dropped / smeared scan lines
        y = rng.randrange(h)
        a[y:y + rng.randint(1, 3), :] = 255 if rng.random() < 0.6 else 0
    sp = nrng.random(a.shape) < 0.002
    a[sp] = 0
    out = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(out)
    f = pil_font("anonpro", 22)
    d.text((30, 8), f"{rng.randint(10, 12):02d}/{rng.randint(1, 28):02d}/2026 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"
           f"   FROM: {sender[:28].upper()}   410-555-{rng.randint(1000, 9999)}", fill=0, font=f)
    d.text((w - 30, 8), f"P.{page:03d}/{pages:03d}", fill=0, font=f, anchor="ra")
    return out.convert("1"), {"dpi": 200, "fax": True, "fax_style": ("standard" if std else "fine") + ("+dither" if dither else "")}


def fax_d(img, rng):
    """Variant D fax: an e-fax service's grey PDF of a fax of a photocopy. The photocopy darkens and thickens strokes
    and adds toner specks and a dark edge; the fax is sent in standard mode (about 204 x 98 dpi, so the stored image
    is half height) and stored as a grey JPEG with banding. Returns the image and its (x, y) resolution."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.rotate(rng.uniform(-2.0, 2.0), fillcolor=255)
    img = img.filter(ImageFilter.MinFilter(3)) if rng.random() < 0.6 else img
    a = np.asarray(img).astype(np.float32)
    a = 255 - (255 - a) * rng.uniform(1.0, 1.25) - rng.uniform(5, 25)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    specks = nrng.random(a.shape) < 0.0015
    a[specks] = nrng.uniform(0, 120, specks.sum())
    edge = int(w * rng.uniform(0.01, 0.03))
    a[:, :edge] *= 0.35
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out = out.resize((int(w * 1.02), h // 2), Image.BILINEAR)  # 204 x 98 standard mode
    b = np.asarray(out).astype(np.float32)
    for _ in range(rng.randint(2, 6)):  # transmission banding
        y = rng.randrange(b.shape[0])
        b[y:y + rng.randint(2, 6), :] += rng.uniform(-60, 40)
    b = np.where(b < rng.randint(120, 160), b * 0.3, np.minimum(255, b * 1.08))
    out = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    d.text((20, 2), f"Received {rng.randint(10, 12)}/{rng.randint(1, 28)}/2026  {rng.randint(1, 12)}:{rng.randint(10, 59)} PM"
           f"   Pg {1}  via eFax", fill=0, font=pil_font("mukta", 12))
    return out, (204, 98)


def fax_j(img, rng):
    """Variant S plain e-fax: an e-fax service's grey PDF of a page faxed straight from the printer (no photocopy):
    standard mode (204 x 98 dpi, so the stored image is half height), a light grey JPEG with mild line noise and one
    or two faint transmission bands, a 'Received' line on top. Returns the image and its (x, y) resolution."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.rotate(rng.uniform(-1.2, 1.2), fillcolor=255)
    out = img.resize((int(w * 1.02), h // 2), Image.BILINEAR)  # 204 x 98 standard mode
    b = np.asarray(out).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    b = b + nrng.normal(0, rng.uniform(4, 10), b.shape)
    for _ in range(rng.randint(1, 2)):
        y = rng.randrange(b.shape[0])
        b[y:y + rng.randint(1, 3), :] += rng.uniform(-35, 25)
    out = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    d.text((20, 2), f"From: {rng.randint(200, 989)}-555-{rng.randint(1000, 9999)}   {rng.randint(10, 12)}/{rng.randint(1, 28)}/2026"
           f"  {rng.randint(1, 12)}:{rng.randint(10, 59)} AM   Page 1", fill=0, font=pil_font("mukta", 12))
    return out, (204, 98)


def fax_e(img, rng, sender, page, pages):
    """Variant E fax: a fax server's TIFF (CCITT G4, 1-bit, fine mode 204 x 196 dpi) received from an old thermal
    machine: the print fades across the page, a few scan lines drop out, the rollers leave thin vertical streaks,
    salt noise; a receive header line on top. Returns a 1-bit image."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.convert("L").rotate(rng.uniform(-1.2, 1.2), fillcolor=255)
    d = ImageDraw.Draw(img)
    d.text((24, 6), f"RX {rng.randint(10, 12):02d}-{rng.randint(1, 28):02d}-26 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"
           f"  {sender[:24].upper()}  #{rng.randint(100, 999)}  P{page}/{pages}", fill=0, font=pil_font("dmmono", 15))
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32)
    lo = rng.uniform(0.45, 0.7)
    grad = np.linspace(1.0, lo, a.shape[1] if rng.random() < 0.5 else a.shape[0])
    a = 255 - (255 - a) * (grad[None, :] if len(grad) == a.shape[1] else grad[:, None])
    b = a < rng.randint(150, 190)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    for _ in range(rng.randint(1, 3)):          # dropped scan lines
        y = rng.randrange(b.shape[0])
        b[y:y + rng.randint(1, 3), :] = False
    for _ in range(rng.randint(1, 3)):          # roller streaks
        x = rng.randrange(b.shape[1])
        y0 = rng.randrange(b.shape[0] // 2)
        b[y0:y0 + rng.randint(200, b.shape[0]), x] = True
    b |= nrng.random(b.shape) < 0.0008
    out = Image.fromarray(np.where(b, 0, 255).astype(np.uint8))
    out = out.resize((int(w * 1.02), int(h * 0.98)), Image.NEAREST)
    return out.convert("1")


def fax_f(img, rng, sender, page, pages):
    """Variant F fax: an office machine in standard mode (204 x 98 dpi: half the lines of fine mode) delivered as a
    Group 3 TIFF; light dither speckle where grey was, a transmit footer line at the bottom of each page. Returns a
    1-bit image whose pixels are twice as tall as wide."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.convert("L").rotate(rng.uniform(-0.8, 0.8), fillcolor=255)
    d = ImageDraw.Draw(img)
    d.text((30, h - 34), f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2026 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"
           f"   FROM {sender[:22].upper()}   TO TAX OFFICE   PAGE {page:02d} OF {pages:02d}", fill=0, font=pil_font("ovmono", 17))
    a = np.asarray(img.resize((int(w * 204 / 200), int(h * 98 / 200)), Image.BILINEAR)).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    a = a + nrng.normal(0, rng.uniform(14, 26), a.shape)
    b = a < rng.randint(135, 165)
    b |= nrng.random(b.shape) < 0.0005
    return Image.fromarray(np.where(b, 0, 255).astype(np.uint8)).convert("1")


def fax_report(rng, sender, pages):
    """The sending machine's transmission report, sometimes sent along as the last page."""
    p = Page()
    p.text(36, 40, "TRANSMISSION VERIFICATION REPORT", 14, "ovmono")
    rows = [("TIME", f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2026 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"),
            ("NAME", sender[:30].upper()), ("DATE,TIME", "OK"), ("PAGES", f"{pages:02d}"), ("RESULT", "OK"),
            ("MODE", "STANDARD ECM"), ("DURATION", f"00:0{rng.randint(1, 9)}:{rng.randint(10, 59)}")]
    y = 90
    for k, v in rows:
        p.text(36, y, k, 11, "ovmono")
        p.text(220, y, v, 11, "ovmono")
        y += 20
    return p


def fax_g(img, rng, sender, page, pages):
    """Variant G fax: a fax server in fine mode (204 x 196 dpi) delivered as a Group 4 TIFF; a receive header line
    across the top ('RCVD date time  FROM ...  P.n/m'), salt-and-pepper speckle, a slightly heavier threshold.
    Returns a 1-bit image."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.convert("L").rotate(rng.uniform(-0.6, 0.6), fillcolor=255)
    d = ImageDraw.Draw(img)
    d.text((24, 8), f"RCVD {rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}-2026 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"
           f"  FROM {sender[:24].upper()}  P.{page}/{pages}", fill=0, font=pil_font("azeret", 16))
    a = np.asarray(img.resize((int(w * 204 / 200), int(h * 196 / 200)), Image.BILINEAR)).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    a = a + nrng.normal(0, rng.uniform(8, 18), a.shape)
    b = a < rng.randint(150, 175)
    b |= nrng.random(b.shape) < 0.0012
    b &= ~(nrng.random(b.shape) < 0.01)
    return Image.fromarray(np.where(b, 0, 255).astype(np.uint8)).convert("1")


def photocopy(img, rng):
    """Variant H: a photocopy of a printout, scanned: grey speckled background, a toner streak or two down the
    page, edges a little dark, the copy slightly enlarged and off-square. Returns an 8-bit grey image."""
    g = np.asarray(img.convert("L").rotate(rng.uniform(-1.2, 1.2), fillcolor=255)).astype(np.float32)
    h, w = g.shape
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    g = 255 - (255 - g) * rng.uniform(0.85, 1.0)
    g = g - rng.uniform(15, 35) - nrng.normal(0, 9, g.shape)
    for _ in range(rng.randint(1, 2)):
        x = rng.randint(int(0.1 * w), int(0.9 * w))
        g[:, x:x + rng.randint(2, 5)] -= rng.uniform(40, 90)
    xx = np.abs(np.arange(w) - w / 2) / (w / 2)
    g = g - 30 * np.clip(xx - 0.8, 0, 1)[None, :] * 5
    out = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    s = rng.uniform(1.01, 1.04)
    out = out.resize((int(w * s), int(h * s)), Image.BILINEAR).crop((0, 0, w, h))
    return out.filter(ImageFilter.GaussianBlur(0.5))


def faded(img, rng):
    """Variant H: a faded print scanned light: text grey (contrast cut to a third or less), paper not white."""
    g = np.asarray(img.convert("L").rotate(rng.uniform(-0.8, 0.8), fillcolor=255)).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    lo = rng.uniform(150, 175)
    g = lo + (g / 255.0) * (rng.uniform(228, 240) - lo) + nrng.normal(0, 4, g.shape)
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def fax_h(img, rng, sender, page, pages):
    """Variant H fax: an e-fax service's 1-bit PDF at 200 dpi with a 'Received' footer line at the bottom edge
    ('Received 11/04/2026 14:22 from ... Page 1 of 2'); threshold with light speckle. Returns a 1-bit image."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.convert("L").rotate(rng.uniform(-0.7, 0.7), fillcolor=255)
    d = ImageDraw.Draw(img)
    d.text((40, h - 30), f"Received {rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2026 {rng.randint(7, 18):02d}:"
           f"{rng.randint(0, 59):02d} from {sender[:26]}   Page {page} of {pages}", fill=0, font=pil_font("jbmono", 16))
    a = np.asarray(img).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    a = a + nrng.normal(0, rng.uniform(10, 20), a.shape)
    b = a < rng.randint(140, 170)
    b |= nrng.random(b.shape) < 0.0008
    return Image.fromarray(np.where(b, 0, 255).astype(np.uint8)).convert("1")


def fax_i(img, rng, sender, page, pages):
    """Variant I fax: a fax-server PDF page at 200 dpi, 1-bit, whose transmit header is printed white on a black bar
    across the top edge ('11/04/2026 14:22  SENDER  #0412  P.001/002'), with a dropout band (a few lines lost in
    transmission, the rows below shifted) and edge noise. Returns a 1-bit image."""
    from PIL import ImageDraw
    w, h = img.size
    img = img.convert("L").rotate(rng.uniform(-0.9, 0.9), fillcolor=255)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 30), fill=0)
    d.text((24, 6), f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2026 {rng.randint(7, 18):02d}:{rng.randint(0, 59):02d}"
           f"   {sender[:24].upper()}   #{rng.randint(100, 9999):04d}   P.{page:03d}/{pages:03d}", fill=255,
           font=pil_font("martian", 15))
    a = np.asarray(img).astype(np.float32)
    nrng = np.random.default_rng(rng.randint(0, 1 << 30))
    y0 = rng.randint(int(0.25 * h), int(0.8 * h))
    k = rng.randint(3, 9)
    a[y0:-k] = a[y0 + k:].copy()            # lines lost in transmission: the page below moves up
    a = a + nrng.normal(0, rng.uniform(8, 16), a.shape)
    b = a < rng.randint(135, 165)
    b[:, :rng.randint(2, 6)] = True          # dark left edge from the scanner feed
    b |= nrng.random(b.shape) < 0.0010
    return Image.fromarray(np.where(b, 0, 255).astype(np.uint8)).convert("1")


def stamp(img, rng):
    """Variant I: a scan of a page that was date-stamped 'RECEIVED' on arrival: the stamp's box and words in grey ink,
    tilted, over part of the page (often across a value or label). Returns an 8-bit grey image."""
    from PIL import ImageDraw
    w, h = img.size
    s = Image.new("L", (520, 170), 255)
    d = ImageDraw.Draw(s)
    ink = rng.randint(90, 150)
    d.rectangle((4, 4, 515, 165), outline=ink, width=6)
    d.text((40, 22), "RECEIVED", fill=ink, font=pil_font("franklin", 64))
    d.text((70, 108), f"{rng.choice(['JAN', 'FEB', 'MAR'])} {rng.randint(1, 28):02d} 2026", fill=ink, font=pil_font("franklin", 40))
    s = s.rotate(rng.uniform(-18, 18), expand=True, fillcolor=255)
    x, y = rng.randint(int(0.25 * w), int(0.65 * w)), rng.randint(int(0.12 * h), int(0.5 * h))
    base = img.convert("L")
    base.paste(Image.fromarray(np.minimum(np.asarray(base.crop((x, y, x + s.size[0], y + s.size[1]))), np.asarray(s))), (x, y))
    out, _ = scan(base, rng, skew=0.8)
    return out


def crumple(img, rng):
    """Variant I: a phone photo of a page that was folded in thirds and crumpled: two fold lines (a dark crease and a
    light band), a gentle wave across the page, then the usual phone damage. Returns an RGB image."""
    g = np.asarray(img.convert("L")).astype(np.float32)
    h, w = g.shape
    yy, xx = np.mgrid[0:h, 0:w]
    amp, per = rng.uniform(3, 7), rng.uniform(0.6, 1.2) * w
    src = np.clip(yy + amp * np.sin(2 * np.pi * xx / per + rng.uniform(0, 6.3)), 0, h - 1).astype(np.int32)
    g = g[src, xx]
    for f in (h / 3, 2 * h / 3):
        f = int(f + rng.uniform(-0.03, 0.03) * h)
        band = np.exp(-((np.arange(h) - f) ** 2) / (2 * rng.uniform(4, 9) ** 2))
        g = g - rng.uniform(25, 60) * band[:, None]
        g = g + rng.uniform(5, 15) * np.exp(-((np.arange(h) - f - 30) ** 2) / (2 * 40 ** 2))[:, None]
    out = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    return phone(out, rng, max_rot=6.0, persp=0.04)[0]


def save_fax_tiff_std(imgs, path):
    """Multi-page CCITT Group 3 TIFF at fax standard resolution."""
    imgs[0].save(path, "TIFF", compression="group3", dpi=(204, 98), save_all=True, append_images=imgs[1:])


def appscan(img, rng):
    """A phone scanner app's 'black and white' PDF page: the photo flattened, a shadow across one corner, then an
    adaptive threshold to 1 bit at 200 dpi (strokes thin out where the shadow was)."""
    g = np.asarray(img.convert("L")).astype(np.float32)
    h, w = g.shape
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = rng.choice([0, w]), rng.choice([0, h])
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / np.hypot(w, h)
    shade = 1.0 - rng.uniform(0.25, 0.45) * np.clip(1.0 - dist * 1.6, 0, 1)
    g = g * shade
    bg = np.asarray(Image.fromarray(g.astype(np.uint8)).filter(ImageFilter.GaussianBlur(25))).astype(np.float32)
    b = g < bg - rng.uniform(18, 30)
    out = Image.fromarray(np.where(b, 0, 255).astype(np.uint8)).convert("1")
    return out.rotate(rng.uniform(-0.7, 0.7), fillcolor=1)


def save_fax_tiff(imgs, path):
    """Multi-page CCITT G4 TIFF at fax fine resolution, as fax servers deliver by e-mail."""
    imgs[0].save(path, "TIFF", compression="group4", dpi=(204, 196), save_all=True, append_images=imgs[1:])


def fax_cover(rng, sender, to_name, pages):
    """A fax cover sheet page (variant D sends one before about half its faxes)."""
    p = Page()
    p.text(36, 40, "FAX", 36, "ubuntu-b")
    rows = [("To:", to_name), ("From:", sender), ("Pages:", f"{pages + 1} including cover"),
            ("Re:", "Tax documents you requested"), ("Date:", f"{rng.randint(10, 12)}/{rng.randint(1, 28)}/2026")]
    y = 110
    for k, v in rows:
        p.text(36, y, k, 12, "ubuntu-b")
        p.text(120, y, v, 12, "hind")
        y += 24
    p.line(36, y + 6, 576, y + 6, 1.0)
    p.text(36, y + 22, "Please find the requested form attached. Call us with any questions.", 11, "hind")
    p.text(36, 740, "CONFIDENTIAL: intended only for the recipient named above.", 8, "hind")
    return p


def save_aniso_pdf(imgs, path, xy_dpi):
    """Image pages whose pixels are not square (fax standard mode), placed on letter pages with ReportLab."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(path, pagesize=(W, H))
    c.setTitle("fax")
    for im in imgs:
        bio = io.BytesIO()
        im.convert("L").save(bio, "JPEG", quality=40)
        bio.seek(0)
        c.drawImage(ImageReader(bio), 0, 0, width=W, height=H)  # pixels per inch differ across and down
        c.showPage()
    c.save()


def save_image_pdf(imgs, path, dpi=200):
    imgs = [i.convert("RGB") if i.mode not in ("1", "L", "RGB") else i for i in imgs]
    imgs[0].save(path, "PDF", resolution=dpi, save_all=True, append_images=imgs[1:])


def save_jpeg(img, path, rng):
    img.convert("RGB").save(path, "JPEG", quality=rng.randint(60, 85))
