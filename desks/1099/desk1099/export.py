"""Draft outputs for the preparer: filled official 1099-NEC / 1099-MISC PDFs, a _1099.xlsx control workbook and
W-9 request letters. Every artifact says it is a draft. Nothing is filed, e-filed, mailed or emailed."""
import datetime as dt
import io
import os
import re

from pypdf import PdfReader, PdfWriter

from . import pdffill, pipeline, proof
from . import rules as R

DRAFT = "DRAFT FOR PREPARER REVIEW - NOT FILED - NOT FURNISHED"
SHORT = "Draft by 1099 Desk for preparer review. Not filed or sent. Not tax or legal advice."
NOTICE = ("Draft prepared by 1099 Desk for the preparer's review. Not filed with the IRS, not sent to anyone, and "
          "not tax or legal advice. Check every entry against the official instructions and your tax software.")
# official page indexes: Copy B (recipient), its instructions, Copy 1 (state), Copy 2
PAGES = [3, 4, 2, 5]
NEC_BOX = {"1a": "f2_20[0]", "3": "f2_25[0]", "4": "f2_26[0]"}
MISC_BOX = {"1": "f2_20[0]", "2": "f2_21[0]", "3": "f2_22[0]", "4": "f2_23[0]", "6": "f2_25[0]", "10": "f2_28[0]"}


def _safe(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s or "").strip("-")[:40] or "vendor"


def _money(x):
    return f"{x:,.2f}"


def split_csz(s):
    m = re.match(r"\s*(.*?),?\s+([A-Z]{2})\s+(\d{5}(?:-\d{4})?)\s*$", s or "")
    return (m.group(1).rstrip(","), m.group(2), m.group(3)) if m else (s or "", "", "")


def form_values(form, client, v, year):
    rc = v["recipient"]
    pc, ps, pz = split_csz(client.get("citystatezip", ""))
    rcity, rs, rz = split_csz(rc.get("citystatezip", ""))
    name = rc.get("name", "")
    if rc.get("business"):
        name = f"{name}\n{rc['business']}"
    vals = {"f2_1[0]": str(year), "f2_2[0]": client.get("name", ""),
            "f2_3[0]": client.get("address", ""), "f2_5[0]": pc, "f2_6[0]": client.get("phone", ""), "f2_7[0]": ps,
            "f2_8[0]": "US", "f2_9[0]": pz, "f2_10[0]": R.fmt_tin(client.get("tin", ""), "EIN"),
            "f2_11[0]": R.fmt_tin(rc.get("tin", ""), rc.get("tin_type") or "SSN"), "f2_12[0]": name,
            "f2_13[0]": rc.get("address", ""), "f2_15[0]": rcity, "f2_16[0]": rs, "f2_17[0]": "US" if rs else "",
            "f2_18[0]": rz, "f2_19[0]": v["id"]}
    boxes = NEC_BOX if form == "1099-NEC" else MISC_BOX
    for bx, amt in v_form(v, form)["boxes"].items():
        if bx in boxes:
            vals[boxes[bx]] = _money(amt)
    return vals


def v_form(v, form):
    return next(f for f in v["forms"] if f["form"] == form)


def _stamp(w):
    from reportlab.lib.colors import Color
    from reportlab.pdfgen import canvas
    for page in w.pages:
        W, H = float(page.mediabox[2]), float(page.mediabox[3])
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(W, H))
        c.setFillColor(Color(0.75, 0.1, 0.1, alpha=0.9))
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(W / 2, H - 14, DRAFT)
        c.setFont("Helvetica", 6.5)
        c.drawCentredString(W / 2, 10, SHORT)
        c.saveState()
        c.setFillColor(Color(0.75, 0.1, 0.1, alpha=0.13))
        c.setFont("Helvetica-Bold", 54)
        c.translate(W / 2, H / 2)
        c.rotate(30)
        c.drawCentredString(0, 0, "DRAFT - NOT FILED")
        c.restoreState()
        c.save()
        page.merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])


def draft_form(form, client, v, year, path):
    stem = "f1099nec" if form == "1099-NEC" else "f1099msc"
    vals = form_values(form, client, v, year)
    pdf = pdffill.fill(stem, PAGES, {0: vals, 2: vals, 3: vals})
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    _stamp(w)
    w.add_metadata({"/Title": f"DRAFT {form} {year} - {v['recipient'].get('name', '')}", "/Subject": DRAFT})
    with open(path, "wb") as f:
        w.write(f)
    return path


def letter(client, v, year, folder):
    """W-9 request letter (PDF and plain text) from the client to the vendor. Draft only; the preparer sends it."""
    from reportlab.lib.pagesizes import letter as LETTER
    from reportlab.pdfgen import canvas
    rc = v["recipient"]
    today = dt.date.today().strftime("%B %-d, %Y")
    body = [
        today, "", rc.get("name") or v["name"], rc.get("address") or v.get("address") or "[vendor address]",
        rc.get("citystatezip") or v.get("citystatezip") or "", "",
        f"Re: Form W-9 needed for {year} information reporting", "",
        f"Our records show payments from {client.get('name', '[client]')} to you during {year}. To prepare any",
        "required information returns, we need a completed and signed Form W-9 (Request for Taxpayer",
        "Identification Number and Certification). The current form is at www.irs.gov/FormW9.",
        "",
        "Please return the completed form to us at the address above or as we arrange with you. Do not send",
        "the form to the IRS.",
        "",
        "Thank you,", "", client.get("name", "[client]"), client.get("address", ""), client.get("citystatezip", ""),
        "", "[Preparer: review, sign and send this letter yourself. 1099 Desk does not send anything.]",
    ]
    stem = os.path.join(folder, f"W9-request_{v['id']}_{_safe(rc.get('name') or v['name'])}")
    with open(stem + ".txt", "w") as f:
        f.write(DRAFT + "\n\n" + "\n".join(body) + "\n")
    c = canvas.Canvas(stem + ".pdf", pagesize=LETTER)
    W, H = LETTER
    c.setFont("Helvetica-Bold", 8)
    c.drawString(54, H - 36, DRAFT)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(54, H - 72, client.get("name", ""))
    c.setFont("Helvetica", 10.5)
    y = H - 110
    for line in body:
        c.drawString(54, y, line)
        y -= 15
    c.setFont("Helvetica", 7)
    c.drawString(54, 40, SHORT)
    c.save()
    return stem + ".pdf"


def workbook(b, path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    t = pipeline.totals(b)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    bold = Font(bold=True)
    red = Font(bold=True, color="AA2222")
    rows = [[DRAFT], [NOTICE], [], ["Client", b["client"].get("name", "")], ["Tax year", b["tax_year"]],
            ["Batch", b["batch"]], ["Prepared", b["created"]], [], ["Control totals", ""],
            ["Payment rows imported", t["rows"]], ["Vendors", t["vendors"]], ["Total paid (all rows)", t["paid_total"]],
            ["Paid by card or payment app (1099-K, not drafted)", t["card_total"]]]
    for k, a in sorted(t["by_kind"].items()):
        rows.append([f"  paid as {k}", a])
    rows += [["1099-NEC drafts", t["forms"]["1099-NEC"]], ["1099-MISC drafts", t["forms"]["1099-MISC"]]]
    for k, a in sorted(t["boxes"].items()):
        rows.append([f"  {k} total", a])
    rows += [["Vendors on hold (missing W-9 or TIN)", t["hold"]], ["  amount on hold", t["hold_amount"]],
             ["Vendors with no form", t["no_form"]], ["Review items still open", t["review_open"]],
             ["W-9 files read", t["w9_files"]], ["W-9 files unreadable", t["w9_unread"]], [],
             ["Calendar (facts from the IRS instructions, not advice)", ""]]
    for d in b["due"]:
        rows.append([d["label"], d["date"] + (f" (moved: {d['why']})" if d["moved"] else "")])
    rows.append(["Weekends and DC legal holidays roll a date forward (IRC 7503); confirm with the current IRS instructions.", ""])
    for r in rows:
        ws.append(r)
    ws["A1"].font = red
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 40
    for r in ws.iter_rows(min_row=4, max_col=1):
        for c in r:
            if c.value in ("Control totals", "Calendar (facts from the IRS instructions, not advice)"):
                c.font = bold
    for r in ws.iter_rows(min_col=2, max_col=2):
        for c in r:
            if isinstance(c.value, float):
                c.number_format = "#,##0.00"
    vs = wb.create_sheet("Vendors")
    head = ["Vendor ID", "Name on payment list", "Recipient (W-9 line 1)", "Business (line 2)", "TIN", "TIN type",
            "Classification", "W-9 file", "Match", "Decision", "Forms", "NEC 1a", "MISC 1 rents", "MISC 2 royalties",
            "MISC 6 medical", "MISC 10 attorney", "Review status", "Flags"]
    vs.append(head)
    for c in vs[1]:
        c.font = bold
        c.fill = PatternFill("solid", fgColor="DDDDDD")
    wmap = {w["id"]: w for w in b["w9s"]}
    for v in b["vendors"]:
        rc = v["recipient"]
        box = {}
        if v["decision"] != "no_form":
            for fm in v["forms"]:
                for bx, a in fm["boxes"].items():
                    box[(fm["form"], bx)] = a
        vs.append([v["id"], v["name"], rc.get("name"), rc.get("business"), R.fmt_tin(rc.get("tin", ""), rc.get("tin_type") or "SSN"),
                   rc.get("tin_type"), rc.get("classification"), (wmap.get(v["w9"]) or {}).get("file", ""),
                   v["match"]["how"], v["decision"], ", ".join(f["form"] for f in v["forms"]) if v["decision"] != "no_form" else "",
                   box.get(("1099-NEC", "1a")), box.get(("1099-MISC", "1")), box.get(("1099-MISC", "2")),
                   box.get(("1099-MISC", "6")), box.get(("1099-MISC", "10")), v["status"],
                   " | ".join(f"{f['code']}: {f['text']}" for f in v["flags"])])
    for col, wdt in zip("ABCDEFGHIJKLMNOPQR", [9, 30, 28, 24, 13, 7, 12, 26, 7, 9, 18, 11, 11, 11, 11, 11, 10, 90]):
        vs.column_dimensions[col].width = wdt
    for r in vs.iter_rows(min_row=2, min_col=12, max_col=16):
        for c in r:
            c.number_format = "#,##0.00"
    vs.freeze_panes = "C2"
    ws2 = wb.create_sheet("W-9s")
    ws2.append(["W-9 ID", "File", "Read from", "Line 1 name", "Line 2 business", "Classification", "LLC code",
                "Exempt payee code", "Address", "City, state, ZIP", "SSN/ITIN", "EIN", "Used by vendor", "Error"])
    for c in ws2[1]:
        c.font = bold
    for w in b["w9s"]:
        f = w.get("fields") or {}
        ws2.append([w["id"], w.get("file"), w.get("source"), f.get("name"), f.get("business"), f.get("classification"),
                    f.get("llc_code"), f.get("exempt_code"), f.get("address"), f.get("citystatezip"),
                    R.fmt_tin(f.get("ssn", ""), "SSN") if f.get("ssn") else "", R.fmt_tin(f.get("ein", ""), "EIN") if f.get("ein") else "",
                    ", ".join(w.get("used_by") or []), w.get("error") or ""])
    ws3 = wb.create_sheet("Flags")
    ws3.append(["Vendor ID", "Vendor", "Level", "Code", "Text"])
    for c in ws3[1]:
        c.font = bold
    for v in b["vendors"]:
        for f in v["flags"]:
            ws3.append([v["id"], v["name"], f["level"], f["code"], f["text"]])
    ws3.column_dimensions["E"].width = 110
    wb.save(path)
    return path


def export(batch, out=None):
    b = pipeline.load(batch)
    proof.assert_export_allowed(b)
    out = out or os.path.join(pipeline.RUNS, batch, "export")
    os.makedirs(os.path.join(out, "forms"), exist_ok=True)
    os.makedirs(os.path.join(out, "letters"), exist_ok=True)
    # drafts from an earlier export of this batch go first, so a renamed vendor never leaves a stale form behind
    for sub, pre in (("forms", "DRAFT_"), ("letters", "W9-request_")):
        for f in os.listdir(os.path.join(out, sub)):
            if f.startswith(pre):
                os.remove(os.path.join(out, sub, f))
    made = {"forms": [], "letters": [], "workbook": None}
    for v in b["vendors"]:
        if v["decision"] == "issue":
            for fm in v["forms"]:
                p = os.path.join(out, "forms", f"DRAFT_{fm['form']}_{v['id']}_{_safe(v['recipient'].get('name'))}.pdf")
                draft_form(fm["form"], b["client"], v, b["tax_year"], p)
                made["forms"].append({"vendor": v["id"], "form": fm["form"], "path": p})
        if any(f["code"] in ("missing_w9", "w9_said_on_file", "no_tin", "substitute_no_cert", "substitute_unconfirmed") for f in v["flags"]):
            made["letters"].append({"vendor": v["id"], "path": letter(b["client"], v, b["tax_year"], os.path.join(out, "letters"))})
    cname = _safe(b["client"].get("name") or batch)
    made["workbook"] = workbook(b, os.path.join(out, f"{cname}_1099.xlsx"))
    with open(os.path.join(out, "README-DRAFTS.txt"), "w") as f:
        f.write(DRAFT + "\n\n" + NOTICE + "\n\nforms/    filled official 1099-NEC / 1099-MISC pages (Copy B, its instructions, "
                "Copy 1, Copy 2). Copy A is not produced: file through your e-file system or software.\nletters/  W-9 "
                "request letters to review and send yourself.\n" + os.path.basename(made["workbook"]) +
                "  control workbook: summary and control totals, vendors, W-9s, flags.\n")
    return made
