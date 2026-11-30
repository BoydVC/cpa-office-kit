"""Official IRS fillable forms as the page source (variant R, pass 10).

The blank forms are the public-domain PDFs from irs.gov kept in irs/forms/ (URLs and SHA-256 in irs/SOURCES.md).
A document from content.MAKERS is written into the Copy B page through the PDF's own form fields with pypdf; the
filled page is then rasterised with poppler (pdftoppm) and degraded by the same damage functions as every other
variant. 'digital' keeps the filled page as a PDF with the fields flattened into the page text.
"""
import io
import os
import re
import subprocess
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FORMS_DIR = os.path.join(os.path.dirname(HERE), "irs", "forms")
URL = "https://www.irs.gov/pub/irs-pdf/{}.pdf"

# doc type -> (file stem, 0-based Copy B page)
FORMS = {"W2": ("fw2", 3), "1099-NEC": ("f1099nec", 3), "1099-MISC": ("f1099msc", 3), "1099-INT": ("f1099int", 3),
         "1099-DIV": ("f1099div", 3), "1099-B": ("f1099b", 3), "1098": ("f1098", 2), "K-1": ("f1065sk1", 0),
         "1095-A": ("f1095a", 0), "1095-C": ("f1095c", 0)}


def split_city(addr2):
    """'Towson, MD 21204' -> ('Towson', 'MD', '21204')."""
    m = re.match(r"\s*(.*?),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)\s*$", addr2 or "")
    return (m.group(1), m.group(2), m.group(3)) if m else (addr2 or "", "", "")


def _num(name):
    m = re.match(r"f\d_0*(\d+)\[", name)
    return int(m.group(1)) if m else None


def _page_fields(page):
    """partial field name -> (MaxLen or None) for the text widgets on one page."""
    out = {}
    for a in page.get("/Annots") or []:
        o = a.get_object()
        tgt = o if o.get("/T") is not None else (o["/Parent"].get_object() if o.get("/Parent") else o)
        if tgt.get("/FT") not in (None, "/Tx") and o.get("/FT") != "/Tx":
            continue
        out[str(tgt.get("/T"))] = tgt.get("/MaxLen")
    return out


def _money(v):
    if v in ("", None):
        return ""
    x = float(v)
    s = f"{abs(x):,.2f}"
    return f"-{s}" if x < 0 else s


def values(d, rng):
    """Map a content document onto the official form's fields: {field number or literal name: text}."""
    t = d["type"]
    py, rc = d["payer"], d["recipient"]
    bx = {f: v for f, _, v in d["boxes"]}
    ex = {f: v for _, f, v in d.get("extra", [])}
    pc, ps, pz = split_city(py.get("addr2"))
    rcity, rs, rz = split_city(rc.get("addr2"))
    phone = f"({rng.randint(200, 989)}) 555-{rng.randint(100, 199):04d}"
    acct = f"{rng.randint(10, 99)}-{rng.randint(100000, 999999)}" if rng.random() < 0.6 else ""
    first, _, last = rc["name"].partition(" ")
    v = {}
    if t == "W2":
        for off in (0, 44):     # the Copy B sheet carries the same W-2 twice
            v.update({1 + off: rc["tin"], 2 + off: py["tin"], 3 + off: "\n".join([py["name"], py["addr1"], py["addr2"]]),
                      4 + off: f"{rng.randint(1000, 99999)}" if rng.random() < 0.4 else "",
                      5 + off: first, 6 + off: last, 8 + off: "\n".join([rc["addr1"], rc["addr2"]]),
                      9 + off: _money(bx["wages"]), 10 + off: _money(bx["fed_withheld"]), 11 + off: _money(bx["ss_wages"]),
                      12 + off: _money(bx["ss_tax"]), 13 + off: _money(bx["medicare_wages"]), 14 + off: _money(bx["medicare_tax"]),
                      20 + off: (ex.get("codes") or " ").split()[0], 21 + off: _money((ex.get("codes") or "0 0").split()[1].replace(",", "")),
                      31 + off: rs or "MD", 32 + off: f"{rng.randint(10000000, 99999999)}",
                      35 + off: _money(bx["state_wages"]), 37 + off: _money(bx["state_tax"])})
    elif t in ("1099-NEC", "1099-MISC"):
        v.update({1: "25", 2: py["name"], 3: py["addr1"], 5: pc, 6: phone, 7: ps, 8: "US", 9: pz, 10: py["tin"], 11: rc["tin"],
                  12: rc["name"], 13: rc["addr1"], 15: rcity, 16: rs, 17: "US", 18: rz, 19: acct})
        if t == "1099-NEC":
            v.update({20: _money(bx["nonemployee_comp"]), 26: _money(bx["fed_withheld"])})
        else:
            v.update({20: _money(bx["rents"]), 22: _money(bx["other_income"]), 23: _money(bx["fed_withheld"])})
    elif t == "1099-INT":
        v.update({"CalendarYear2_1[0]": "2025", 1: "\n".join([py["name"], py["addr1"], py["addr2"], phone]), 2: py["tin"],
                  3: rc["tin"], 4: rc["name"], 5: rc["addr1"], 6: rc["addr2"], 7: acct, 9: _money(bx["interest"]),
                  11: _money(bx["savings_bond_interest"]), 12: _money(bx["fed_withheld"])})
    elif t == "1099-DIV":
        v.update({1: "25", 2: "\n".join([py["name"], py["addr1"], py["addr2"], phone]), 3: py["tin"], 4: rc["tin"], 5: rc["name"],
                  6: rc["addr1"], 7: rc["addr2"], 8: acct, 9: _money(bx["ordinary_div"]), 10: _money(bx["qualified_div"]),
                  11: _money(bx["cap_gain_dist"]), 18: _money(bx["fed_withheld"])})
    elif t == "1099-B":
        v.update({1: py["name"], 2: py["addr1"], 4: pc, 5: phone, 6: ps, 7: "US", 8: pz, 9: py["tin"], 10: rc["tin"],
                  11: rc["name"], 12: rc["addr1"], 14: rcity, 15: rs, 16: "US", 17: rz, 18: acct,
                  21: ex.get("description", ""), 22: "VARIOUS", 23: ex.get("date_sold", "VARIOUS"),
                  24: _money(bx["proceeds"]), 25: _money(bx["cost_basis"]), 28: _money(bx["fed_withheld"])})
    elif t == "1098":
        v.update({1: "2025", 2: "\n".join([py["name"], py["addr1"], py["addr2"], phone]), 3: py["tin"], 4: rc["tin"],
                  5: rc["name"], 6: rc["addr1"], 7: rc["addr2"], 8: "1", 10: acct,
                  11: _money(bx["mortgage_interest"]), 12: _money(bx["outstanding_principal"]),
                  13: ex.get("origination_date", ""), 15: _money(bx["mortgage_insurance"]), 16: _money(bx["points_paid"]),
                  17: ex.get("property_address", "")})
    elif t == "K-1":
        pct = f"{rng.uniform(1, 40):.4f}"
        v.update({6: py["tin"], 7: "\n".join([py["name"], py["addr1"], py["addr2"]]), 8: "e-file", 9: rc["tin"],
                  10: "\n".join([rc["name"], rc["addr1"], rc["addr2"]]), 13: "Individual",
                  14: pct, 15: pct, 16: pct, 17: pct, 18: pct, 19: pct,
                  34: _money(bx["ordinary_income"]), 35: _money(bx["rental_income"]), 40: _money(bx["interest_income"])})
        if bx.get("distributions"):
            v.update({"Line19[0]": "A", 89: _money(bx["distributions"])})
        v.update({"Line20[0]": "Z", 92: "* STMT"})
    elif t == "1095-A":
        dob = f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(1955, 2000)}"
        rows = d.get("rows") or []
        months = [r for r in rows if r[1]]
        v.update({1: "MD", 2: d["policy"], 3: py["name"], 4: rc["name"], 5: rc["tin"], 6: dob,
                  10: "01/01/2025", 11: f"{len(months):02d}/{[31,28,31,30,31,30,31,31,30,31,30,31][max(0, len(months) - 1)]}/2025",
                  12: rc["addr1"], 13: rcity, 14: rs, 15: f"US {rz}",
                  16: rc["name"], 17: rc["tin"], 18: dob, 19: "01/01/2025", 20: f"{len(months):02d}/28/2025"})
        for m, a, b_, c in rows:
            base = 41 + (m - 1) * 3
            if a:
                v.update({base: _money(a), base + 1: _money(b_), base + 2: _money(c)})
        v.update({77: _money(bx["annual_premium"]), 78: _money(bx["annual_slcsp"]), 79: _money(bx["annual_aptc"])})
    elif t == "1095-C":
        v.update({1: first, 3: last, 4: rc["tin"], 5: rc["addr1"], 6: rcity, 7: rs, 8: f"US {rz}", 9: py["name"], 10: py["tin"],
                  11: py["addr1"], 12: phone, 13: pc, 14: ps, 15: f"US {pz}", 16: str(rng.randint(24, 63)), 17: "01",
                  18: bx["offer_code"], 31: _money(ex.get("lowest_cost", "")), 44: ex.get("safe_harbor", "")})
    return v


def fill(d, rng, flatten=False):
    """Return the filled Copy B page as PDF bytes (one page)."""
    import pypdf
    stem, pg = FORMS[d["type"]]
    r = pypdf.PdfReader(os.path.join(FORMS_DIR, stem + ".pdf"))
    w = pypdf.PdfWriter()
    w.append(r, pages=[pg])
    page = w.pages[0]
    names = _page_fields(page)
    bynum = {}
    for n in names:
        k = _num(n)
        if k is not None and k not in bynum:
            bynum[k] = n
    vals = {}
    for k, s in values(d, rng).items():
        n = k if isinstance(k, str) else bynum.get(k)
        if n is None or n not in names or s in (None, ""):
            continue
        ml = names[n]
        s = str(s)
        if ml and len(s) > int(ml):
            s = s[-int(ml):] if s.isdigit() else s[:int(ml)]
        vals[n] = s
    if flatten:
        w.update_page_form_field_values(page, vals, auto_regenerate=True, flatten=True)
        # drop the widgets so a text reader sees only the page content
        if "/Annots" in page:
            del page["/Annots"]
    else:
        w.update_page_form_field_values(page, vals, auto_regenerate=False)
        w.set_need_appearances_writer(True)
    bio = io.BytesIO()
    w.write(bio)
    return bio.getvalue()


class IRSPage:
    """A filled official form page; render.raster() and render.digital_pdf() know how to draw it."""

    def __init__(self, d, rng):
        self.kind = d["type"]
        self.form = FORMS[d["type"]][0]
        state = rng.getstate()
        self.pdf = fill(d, rng)
        rng.setstate(state)            # the flattened copy gets the same invented values
        self.flat = fill(d, rng, flatten=True)
        self.items = []

    def image(self, dpi=200):
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "p.pdf")
            with open(src, "wb") as f:
                f.write(self.pdf)
            subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-singlefile", src, os.path.join(td, "o")],
                           check=True, capture_output=True)
            return Image.open(os.path.join(td, "o.png")).convert("L").copy()


def render(d, rng):
    page = IRSPage(d, rng)
    return [page], {"family": "irs-official", "layout": page.form}


def sources():
    """(stem, url, sha256) for every blank form used."""
    import hashlib
    out = []
    for t, (stem, _) in FORMS.items():
        with open(os.path.join(FORMS_DIR, stem + ".pdf"), "rb") as f:
            out.append((stem, URL.format(stem), hashlib.sha256(f.read()).hexdigest()))
    return out
