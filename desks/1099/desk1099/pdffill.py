"""Fill the official IRS PDFs through their own form fields (pypdf), optionally flattening the result."""
import io
import os

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject

from .rules import ROOT

FORMS = os.path.join(ROOT, "irs", "forms")


def _partial(o):
    return str(o.get("/T")) if o.get("/T") is not None else None


def widgets(page):
    """[(partial name, annotation object)] for the widgets on one page."""
    out = []
    for a in page.get("/Annots") or []:
        o = a.get_object()
        if o.get("/Subtype") == "/Widget" and _partial(o):
            out.append((_partial(o), o))
    return out


def on_state(o):
    ap = o.get("/AP")
    if ap and "/N" in ap:
        for k in ap["/N"].keys():
            if k != "/Off":
                return k
    return None


def fill(form, pages, values_by_page, flatten=False):
    """Copy `pages` (indexes into the blank form) and fill them. values_by_page: {output page index: {partial field
    name: str | bool}}. Text fields get appearance streams from pypdf; checkboxes are set to their own 'on' state.
    flatten=True bakes the values into the page content and drops every widget (a 'printed to PDF' copy)."""
    r = PdfReader(os.path.join(FORMS, form + ".pdf"))
    w = PdfWriter()
    w.append(r, pages=list(pages))
    for pi, vals in values_by_page.items():
        page = w.pages[pi]
        names = {n for n, _ in widgets(page)}
        texts = {k: str(v) for k, v in vals.items() if not isinstance(v, bool) and k in names and v not in (None, "")}
        if texts:
            w.update_page_form_field_values(page, texts, auto_regenerate=flatten, flatten=flatten)
        for name, o in widgets(page):
            if name in vals and isinstance(vals[name], bool):
                st = on_state(o) if vals[name] else NameObject("/Off")
                if st is None:
                    continue
                o[NameObject("/AS")] = NameObject(st)
                o[NameObject("/V")] = NameObject(st)
    if flatten:
        _flatten_checkboxes(w, values_by_page)
    else:
        w.set_need_appearances_writer(True)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def _flatten_checkboxes(w, values_by_page):
    """Turn checked boxes into page content and drop every widget (a 'printed to PDF' copy)."""
    from pypdf.generic import ArrayObject, ContentStream, DecodedStreamObject, DictionaryObject, FloatObject
    for pi in values_by_page:
        page = w.pages[pi]
        marks = []
        for name, o in widgets(page):
            if o.get("/AS") not in (None, "/Off") and on_state(o):
                x0, y0, x1, y1 = (float(v) for v in o["/Rect"])
                marks.append((x0, y0, x1, y1))
        if marks:
            ops = ["q 0 g 1.2 w"]
            for x0, y0, x1, y1 in marks:      # a drawn check mark, like a printed checked box
                ops.append(f"{x0+1.5:.2f} {(y0+y1)/2:.2f} m {(x0+x1)/2-0.5:.2f} {y0+1.2:.2f} l {x1-0.8:.2f} {y1-0.8:.2f} l S")
            ops.append("Q")
            s = DecodedStreamObject()
            s.set_data(("\n".join(ops)).encode())
            ref = w._add_object(s)
            c = page.get("/Contents")
            arr = ArrayObject()
            if c is not None:
                c = c.get_object()
                if isinstance(c, ArrayObject):
                    arr.extend(c)
                else:
                    arr.append(page.raw_get("/Contents"))
            arr.append(ref)
            page[NameObject("/Contents")] = arr
        if "/Annots" in page:
            del page["/Annots"]
    if "/AcroForm" in w._root_object:
        del w._root_object["/AcroForm"]
