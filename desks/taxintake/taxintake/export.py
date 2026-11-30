"""Per-client outputs: <Last>_<First>_<year>_Intake.xlsx, an organizer summary PDF, and a missing-documents letter
draft (text only; nothing is ever sent)."""
import datetime as dt
import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import doctypes as DT

TOTALS = [("Wages (W-2 box 1)", "W2", "wages"), ("Federal tax withheld (all forms)", None, "fed_withheld"),
          ("Interest (1099-INT box 1)", "1099-INT", "interest"), ("Ordinary dividends (1099-DIV 1a)", "1099-DIV", "ordinary_div"),
          ("Qualified dividends (1099-DIV 1b)", "1099-DIV", "qualified_div"),
          ("Capital gain distributions (1099-DIV 2a)", "1099-DIV", "cap_gain_dist"),
          ("Nonemployee compensation (1099-NEC)", "1099-NEC", "nonemployee_comp"), ("Rents (1099-MISC)", "1099-MISC", "rents"),
          ("Broker proceeds (1099-B)", "1099-B", "proceeds"), ("Broker cost basis (1099-B)", "1099-B", "cost_basis"),
          ("Mortgage interest (1098)", "1098", "mortgage_interest"), ("K-1 ordinary income", "K-1", "ordinary_income"),
          ("K-1 rental income", "K-1", "rental_income"), ("Marketplace APTC (1095-A)", "1095-A", "annual_aptc")]


def _slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def file_stem(client, year):
    p = client["people"][0] if client.get("people") else {"first": client["id"], "last": ""}
    return f"{_slug(p['last'])}_{_slug(p['first'])}_{year}"


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def client_docs(batch, client):
    return [d for d in batch["docs"] if d.get("client") == client["id"]]


def totals(docs):
    out = []
    for label, code, fid in TOTALS:
        s, n = 0.0, 0
        for d in docs:
            if d.get("duplicate_of") or (code and d["type"] != code) or d["type"] in (None, DT.OTHER):
                continue
            v = _num((d.get("fields", {}).get(fid) or {}).get("value"))
            if v is not None:
                s += v
                n += 1
        if n:
            out.append((label, round(s, 2), n))
    return out


def pending(docs, auto):
    return sum(1 for d in docs if not d.get("duplicate_of") for f in d.get("fields", {}).values()
               if f.get("status") == "review")


def field_title(code, fid):
    for f in DT.BY_CODE[code].fields:
        if f.id == fid:
            return f.title
    return fid


HEAD = Font(bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor="2B2F36")
AMBER = PatternFill("solid", fgColor="FFF1C2")


def _sheet(ws, header, rows, widths):
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HEAD, FILL
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def xlsx(batch, client, path, firm_name, est=None):
    docs = client_docs(batch, client)
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    year = batch.get("tax_year")
    miss = [it for it in client["checklist"] if it["status"] == "missing"]
    rows = [["Client", client.get("name")], ["Tax year", year], ["Prepared by", firm_name],
            ["Intake batch", batch["id"]], ["Exported", dt.datetime.now().strftime("%Y-%m-%d %H:%M")],
            ["Documents received", len([d for d in docs if not d.get("duplicate_of")])],
            ["Possible duplicates", len([d for d in docs if d.get("duplicate_of")])],
            ["Expected from last year, still missing", len(miss)],
            ["Fields still waiting for review", pending(docs, batch.get("auto_threshold"))]]
    if est:
        e = est["per_client"].get(client["id"])
        if e:
            rows += [["Estimated minutes today (manual)", e["before"]], ["Estimated minutes with the desk", e["after"]]]
    rows += [[], ["Totals at a glance", "Amount", "Forms"]] + [[l, v, n] for l, v, n in totals(docs)]
    for r in rows:
        ws.append(r)
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 8
    for row in ws.iter_rows(min_row=1, max_col=1):
        row[0].font = Font(bold=True)
    for row in ws.iter_rows():
        if len(row) > 1 and isinstance(row[1].value, float):
            row[1].number_format = "#,##0.00"
    w = wb.create_sheet("Checklist")
    cl = [[it["type"], it.get("payer", ""), it.get("person", "") or "", it["status"], it.get("doc") or ""] for it in client["checklist"]]
    _sheet(w, ["Form", "Payer", "Person", "Status", "Document"], cl, [12, 34, 22, 12, 10])
    dv = DataValidation(type="list", formula1='"received,missing,new,requested,not needed"', allow_blank=False)
    w.add_data_validation(dv)
    for i in range(2, len(cl) + 2):
        dv.add(f"D{i}")
        if w[f"D{i}"].value == "missing":
            for c in w[i]:
                c.fill = AMBER
    w = wb.create_sheet("Documents")
    rows = []
    for d in docs:
        rows.append([d["id"], d["file"], d["type"], round(d.get("type_conf", 0), 2), d.get("person") or "",
                     d.get("duplicate_of") or "", len(d.get("pages", [])), pending([d], None)])
    _sheet(w, ["Doc", "File", "Form", "Form confidence", "Person", "Duplicate of", "Pages", "Fields in review"], rows,
           [7, 30, 10, 10, 22, 12, 7, 10])
    w = wb.create_sheet("Fields")
    rows = []
    for d in docs:
        if d["type"] in (None, DT.OTHER):
            continue
        for fid, f in d.get("fields", {}).items():
            v = f.get("value", "")
            num = _num(v) if DT_kind(d["type"], fid) == "money" else None
            rows.append([d["id"], d["type"], field_title(d["type"], fid), num if num is not None else v, round(f.get("conf", 0), 2),
                         f.get("status", ""), f.get("reviewed_by", ""), (f.get("page") or 0) + 1, "; ".join(f.get("why") or [])])
    _sheet(w, ["Doc", "Form", "Field", "Value", "Confidence", "Status", "Reviewed by", "Page", "Notes"], rows,
           [7, 10, 30, 18, 10, 10, 12, 6, 50])
    for row in w.iter_rows(min_row=2):
        if isinstance(row[3].value, float):
            row[3].number_format = "#,##0.00"
        if row[5].value == "review":
            for c in row:
                c.fill = AMBER
    wb.save(path)
    return path


def DT_kind(code, fid):
    for f in DT.BY_CODE[code].fields:
        if f.id == fid:
            return f.kind
    return None


def letter(batch, client, cfg):
    miss = [it for it in client["checklist"] if it["status"] == "missing"]
    firm = cfg.get("firm", {})
    people = client.get("people") or []
    greet = " and ".join(p["first"] for p in people) or client.get("name", "")
    year = batch.get("tax_year")
    lines = ["DRAFT - NOT SENT. Review and edit before it goes to the client.", "",
             f"Subject: {year} tax documents we still need", "", f"Hi {greet},", "",
             f"Thank you for sending your {year} tax documents. We've logged everything we received. "
             f"Compared with last year, these are still missing:", ""]
    for it in miss:
        who = f" ({it['person']})" if it.get("person") and len(people) > 1 else ""
        lines.append(f"  - {DT.BY_CODE[it['type']].name if it['type'] in DT.BY_CODE else it['type']} from {it['payer']}{who}")
    lines += ["", "If one of these no longer applies (for example, an account you closed or a job you left before "
              f"{year}), just reply and let us know so we can mark it done.", "",
              "You can drop them in the portal, email a scan or a clear phone photo, or bring them by the office.", "",
              "Thank you,", firm.get("preparer", "Your preparer"), firm.get("name", ""), firm.get("phone", "")]
    return "\n".join(lines) + "\n"


def organizer_pdf(batch, client, path, cfg):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter as LETTER
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    docs = client_docs(batch, client)
    ss = getSampleStyleSheet()
    firm = cfg.get("firm", {})
    story = [Paragraph(f"{batch.get('tax_year')} Organizer Summary", ss["Title"]),
             Paragraph(f"<b>{client.get('name')}</b> &nbsp; {client.get('address', '')}", ss["Normal"]),
             Paragraph(f"{firm.get('name', '')} &middot; intake batch {batch['id']} &middot; "
                       f"{dt.datetime.now().strftime('%b %d, %Y')}", ss["Normal"]), Spacer(1, 12)]
    tstyle = TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B2F36")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                         ("FONTSIZE", (0, 0), (-1, -1), 9), ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#999999")),
                         ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])
    story.append(Paragraph("Checklist against last year", ss["Heading2"]))
    rows = [["", "Form", "Payer", "Person", "Status"]]
    marks = {"received": "OK", "missing": "MISSING", "new": "NEW", "unreadable": "HERE, UNREADABLE"}
    for it in client["checklist"]:
        rows.append([marks.get(it["status"], ""), it["type"], it.get("payer", ""), it.get("person") or "", it["status"]])
    t = Table(rows, colWidths=[0.8 * inch, 0.9 * inch, 2.6 * inch, 1.6 * inch, 0.9 * inch])
    st = TableStyle(tstyle.getCommands())
    for i, it in enumerate(client["checklist"], 1):
        if it["status"] == "missing":
            st.add("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FFF1C2"))
    t.setStyle(st)
    story += [t, Spacer(1, 12), Paragraph("Totals at a glance", ss["Heading2"])]
    tt = totals(docs)
    rows = [["Item", "Amount", "Forms"]] + [[l, f"{v:,.2f}", str(n)] for l, v, n in tt] if tt else [["Item", "Amount", "Forms"], ["(no tax forms yet)", "", ""]]
    t = Table(rows, colWidths=[3.6 * inch, 1.6 * inch, 0.8 * inch])
    t.setStyle(tstyle)
    story += [t, Spacer(1, 12), Paragraph("Documents received", ss["Heading2"])]
    rows = [["Doc", "Form", "Payer", "Key amount", "Status"]]
    from .pipeline import _party_fields, key_amount
    for d in docs:
        if d["type"] in (None,):
            continue
        payer = ""
        if d["type"] != DT.OTHER:
            pn = _party_fields(d["type"])[2]
            payer = (d["fields"].get(pn) or {}).get("value", "") if pn else ""
        ka = key_amount(d) if d["type"] != DT.OTHER else ""
        status = "duplicate" if d.get("duplicate_of") else ("in review" if pending([d], None) else "ready")
        rows.append([d["id"], d["type"], payer[:38], f"{float(ka):,.2f}" if ka else "", status])
    t = Table(rows, colWidths=[0.6 * inch, 0.9 * inch, 2.9 * inch, 1.2 * inch, 1.0 * inch])
    t.setStyle(tstyle)
    story += [t, Spacer(1, 10),
              Paragraph("Amounts were read from scans by the intake desk. Fields marked in review were not yet checked by "
                        "a person. Verify against the source documents before filing.", ss["Italic"])]
    SimpleDocTemplate(path, pagesize=LETTER, leftMargin=0.6 * inch, rightMargin=0.6 * inch, topMargin=0.6 * inch,
                      bottomMargin=0.6 * inch, title=f"Organizer summary {client.get('name')}").build(story)
    return path


def export_client(batch, client, out_dir, cfg, est=None):
    os.makedirs(out_dir, exist_ok=True)
    stem = file_stem(client, batch.get("tax_year"))
    paths = {"xlsx": xlsx(batch, client, os.path.join(out_dir, stem + "_Intake.xlsx"), cfg.get("firm", {}).get("name", ""), est),
             "pdf": organizer_pdf(batch, client, os.path.join(out_dir, stem + "_Organizer.pdf"), cfg)}
    if any(it["status"] == "missing" for it in client["checklist"]):
        p = os.path.join(out_dir, stem + "_Missing_Docs_Letter_DRAFT.txt")
        with open(p, "w") as f:
            f.write(letter(batch, client, cfg))
        paths["letter"] = p
    return paths
