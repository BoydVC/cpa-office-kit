"""The official W-9 (Rev. March 2024) page 1 layout: field rectangles from the blank PDF's own widgets, and the
printed labels as OCR sees them (anchors for lining up a scan or photo with the form)."""
import json
import os

from pypdf import PdfReader

from .rules import ROOT

BLANK = os.path.join(ROOT, "irs", "forms", "fw9.pdf")
CACHE = os.path.join(ROOT, "irs", "w9-layout.json")
DPI = 200

# partial field name -> our key (W-9 line numbers in comments)
TEXT = {"f1_01[0]": "name",            # line 1
        "f1_02[0]": "business",        # line 2
        "f1_03[0]": "llc_code",        # line 3a LLC tax classification letter
        "f1_04[0]": "other_text",      # line 3a Other
        "f1_05[0]": "exempt_code",     # line 4 exempt payee code
        "f1_06[0]": "fatca_code",      # line 4 FATCA code
        "f1_07[0]": "address",         # line 5
        "f1_08[0]": "citystatezip",    # line 6
        "f1_09[0]": "requester",       # requester's name and address
        "f1_10[0]": "account",         # line 7
        "f1_11[0]": "ssn1", "f1_12[0]": "ssn2", "f1_13[0]": "ssn3",
        "f1_14[0]": "ein1", "f1_15[0]": "ein2"}
CLASSES = ["individual", "c_corp", "s_corp", "partnership", "trust", "llc", "other"]   # c1_1[0..6], line 3a
CLASS_LABEL = {"individual": "Individual/sole proprietor", "c_corp": "C corporation", "s_corp": "S corporation",
               "partnership": "Partnership", "trust": "Trust/estate", "llc": "LLC", "other": "Other"}
FOREIGN = "c1_2[0]"                                                                    # line 3b


def _build():
    from . import ocr
    page = PdfReader(BLANK).pages[0]
    H = float(page.mediabox[3])
    rects, boxes = {}, {}
    for a in page.get("/Annots") or []:
        o = a.get_object()
        t = str(o.get("/T") or "")
        r = [float(v) for v in o["/Rect"]]
        if t in TEXT:
            rects[TEXT[t]] = r
        elif t.startswith("c1_1["):
            boxes[CLASSES[int(t[5:-1])]] = r
        elif t == FOREIGN:
            boxes["foreign"] = r
    img = ocr.rasterize(BLANK, 1, DPI)
    s = 72.0 / DPI
    labels = []
    for text, score, (x0, y0, x1, y1), _ in ocr.ocr(img):
        labels.append({"text": text, "box": [x0 * s, H - y1 * s, x1 * s, H - y0 * s]})   # PDF points, origin bottom-left
    lay = {"page": [float(page.mediabox[2]), H], "rects": rects, "boxes": boxes, "labels": labels, "dpi": DPI}
    with open(CACHE, "w") as f:
        json.dump(lay, f, indent=1)
    return lay


_L = None


def layout():
    global _L
    if _L is None:
        if os.path.exists(CACHE):
            with open(CACHE) as f:
                _L = json.load(f)
        else:
            _L = _build()
    return _L
