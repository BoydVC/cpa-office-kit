from bankrec.proof import ExportRefused, assert_export_allowed
"""The reconciliation packet: <client>_<period>_Rec.xlsx, a PDF summary and a clean general-ledger CSV. Drafts only."""
import csv
import os
import re

from bankrec import DRAFT_LABEL, desk, rules
from bankrec.parse import fmt


def postable(t):
    return t["status"] == "auto" or (t["status"] == "done" and (t.get("final") or {}).get("mark") != "duplicate")


def final_lines(t):
    """[(code, cents)] for a posted line, from the review result or the automatic code."""
    f = t.get("final")
    if f and f.get("splits"):
        return [(s["code"], s["amount"]) for s in f["splits"]]
    code = f["code"] if f else t["sugg"]["code"]
    return [(code, abs(t["amount"]))]


def journal(state):
    """Balanced journal lines. Money in debits the account's own GL; money out credits it."""
    accts = {a["id"]: a for a in state["client"]["accounts"]}
    names = {a["code"]: a["name"] for a in state["chart"]}
    by_id = {t["id"]: t for t in state["txns"]}
    lines, held, j = [], [], 0
    for t in sorted(state["txns"], key=lambda x: (x["date"], x["id"])):
        if not postable(t):
            held.append(t)
            continue
        p = by_id.get(t.get("pair")) if t.get("pair") else None
        is_xfer = (t.get("final") or {}).get("mark") == "transfer" or (not t.get("final") and t["sugg"]["source"] == "transfer" and p)
        if is_xfer and p and postable(p) and t["amount"] > 0:
            continue  # a transfer pair is posted once, from its money-out side
        j += 1
        own = accts[t["account"]]["gl"]
        status = "reviewed" if t["status"] == "done" else "auto"
        for code, amt in final_lines(t):
            dr, cr = (own, code) if t["amount"] > 0 else (code, own)
            for acct, d, c in ((dr, amt, 0), (cr, 0, amt)):
                lines.append({"journal": f"J{j:04d}", "date": t["date"], "account": acct, "account_name": names.get(acct, "?"),
                              "debit": d, "credit": c, "payee": t["desc"], "memo": (t.get("final") or {}).get("note") or t["memo"],
                              "source": f"{t['source']}#{t['line']}", "txn": t["id"], "status": status})
    return lines, held


def ask_lines(state):
    """Lines to send the client: parked as Ask My Accountant, or a new payee the desk cannot place."""
    ask_codes = {a["code"] for a in state["chart"] if a.get("role") == "ask"}
    out = []
    for t in state["txns"]:
        final = t.get("final") or {}
        code = final.get("code") or (t.get("sugg") or {}).get("code")
        if final.get("mark") == "ask" or code in ask_codes or (t["status"] == "review" and (t.get("sugg") or {}).get("source") in ("none", "sign") and "unmatched" in (t.get("flags") or {})):
            if t.get("dup_of"):
                continue
            out.append(t)
    return out


def write_ask(state, path):
    """A client-facing CSV: date, account, description, amount, a blank 'What was this?', and our guess."""
    accts = {a["id"]: a["name"] for a in state["client"]["accounts"]}
    names = {a["code"]: a["name"] for a in state["chart"]}
    rows = ask_lines(state)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["# DRAFT — a list of charges to ask the client about. Not filed, not sent. Not Boyd-signed. Not tax, accounting or legal advice."])
        w.writerow(["Date", "Account", "Description", "Amount", "What was this?", "Our guess"])
        for t in rows:
            guess = names.get((t.get("final") or {}).get("code") or t["sugg"]["code"], "")
            note = (t.get("final") or {}).get("note") or t.get("why_held") or ""
            w.writerow([t["date"], accts.get(t["account"], t["account"]), t["desc"], f"{t['amount']/100:.2f}",
                        note if (t.get("final") or {}).get("mark") == "ask" else "", guess])
    return path, len(rows)


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")


def time_saved(state, R=None):
    R = R or rules.load()
    ts = R["time_saved"]
    tx = state["txns"]
    auto = sum(t["status"] == "auto" for t in tx)
    rev = len(tx) - auto
    pairs = len(state.get("pairs", []))
    dups = sum(1 for t in tx if t.get("dup_of"))
    accts = len(state.get("statements", []))
    manual = len(tx) * ts["manual_code_min"] + pairs * ts["manual_transfer_pair_min"] + \
        dups * ts["manual_duplicate_hunt_min"] + accts * ts["manual_tieout_per_account_min"]
    with_desk = auto * ts["desk_glance_auto_min"] + rev * ts["desk_review_item_min"]
    return {"manual_min": round(manual, 1), "desk_min": round(with_desk, 1), "saved_min": round(manual - with_desk, 1),
            "auto": auto, "review": rev, "pairs": pairs, "dups": dups, "statements": accts,
            "assumptions": {k: v for k, v in ts.items()}}


def variance(state):
    """Category totals this period vs the prior period's GL (when one was loaded)."""
    from bankrec import chart as chartmod, desk as d
    c = state["client"]
    if not c.get("prior_gl") or not os.path.exists(c["prior_gl"]):
        return []
    ch = chartmod.Chart(state["chart"])
    mem = d.client_memory({**c, "id": "__none__"}, ch)
    cur = {}
    for t in state["txns"]:
        if postable(t) and (t.get("final") or {}).get("mark") != "transfer" and t["sugg"]["source"] != "transfer":
            for code, amt in final_lines(t):
                cur[code] = cur.get(code, 0) + (amt if t["amount"] > 0 else -amt)
    out = []
    for code in sorted(set(cur) | set(mem.prior)):
        if ch.kind(code) not in ("income", "expense", "cogs"):
            continue
        a, b = cur.get(code, 0), mem.prior.get(code, 0)
        chg = None if b == 0 else round((abs(a) - abs(b)) / abs(b) * 100)
        out.append({"code": code, "name": ch.name_of(code), "current": a, "prior": b, "change_pct": chg})
    return out


def export(state, outdir=None):
    assert_export_allowed(state)
    c = state["client"]
    outdir = outdir or os.path.join(desk.batch_dir(state["batch"]), "packet")
    os.makedirs(outdir, exist_ok=True)
    for fn in os.listdir(outdir):  # a fresh packet each time; nothing stale left behind
        os.remove(os.path.join(outdir, fn))
    base = f"{slug(c['name'])}_{c['period'][0][:7]}"
    lines, held = journal(state)
    dr, cr = sum(l["debit"] for l in lines), sum(l["credit"] for l in lines)
    if dr != cr:
        raise RuntimeError(f"journal does not balance: debits {dr} credits {cr}")
    gl = os.path.join(outdir, f"{base}_GL.csv")
    with open(gl, "w", newline="") as f:
        f.write(f"# {DRAFT_LABEL}\n")
        w = csv.writer(f)
        w.writerow(["Journal", "Date", "Account", "Account Name", "Debit", "Credit", "Payee", "Memo", "Source", "Txn", "Status"])
        for l in lines:
            w.writerow([l["journal"], l["date"], l["account"], l["account_name"], fmt(l["debit"]) if l["debit"] else "",
                        fmt(l["credit"]) if l["credit"] else "", l["payee"], l["memo"], l["source"], l["txn"], l["status"]])
    ts, var = time_saved(state), variance(state)
    xl = os.path.join(outdir, f"{base}_Rec.xlsx")
    _xlsx(state, xl, lines, held, ts, var)
    pdf = os.path.join(outdir, f"{base}_Rec-Summary.pdf")
    _pdf(state, pdf, lines, held, ts, var)
    ask = os.path.join(outdir, f"{base}_Ask-My-Accountant.csv")
    _, n_ask = write_ask(state, ask)
    state["exported"] = {"gl": gl, "xlsx": xl, "pdf": pdf, "ask": ask, "lines": len(lines), "held": [t["id"] for t in held],
                         "debits": dr, "credits": cr, "ask_n": n_ask}
    desk.save(state)
    return state["exported"]


def _flags(t):
    return "; ".join(f"{k}: {v}" for k, v in (t.get("flags") or {}).items() if k != "has_twin")


def _xlsx(state, path, lines, held, ts, var):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    names = {a["code"]: a["name"] for a in state["chart"]}
    wb = openpyxl.Workbook()
    bold, grey = Font(bold=True), PatternFill("solid", fgColor="DDDDDD")

    def sheet(title, head, rows, first=False):
        ws = wb.active if first else wb.create_sheet(title)
        ws.title = title
        ws.append([DRAFT_LABEL])
        ws["A1"].font = Font(bold=True, color="AA0000")
        ws.append(head)
        for cell in ws[2]:
            cell.font, cell.fill = bold, grey
        for r in rows:
            ws.append(r)
        for col in ws.columns:
            width = max(len(str(c.value or "")) for c in list(col)[1:60]) if ws.max_row > 1 else 10
            ws.column_dimensions[col[0].column_letter].width = min(60, max(9, width + 2))
        ws.freeze_panes = "A3"
        return ws

    c = state["client"]
    summ = [["Client", c["name"]], ["Period", f"{c['period'][0]} to {c['period'][1]}"], ["Batch", state["batch"]],
            ["Transactions", len(state["txns"])], ["Coded automatically", ts["auto"]], ["Reviewed or waiting", ts["review"]],
            ["Held out of the GL (waiting or duplicate)", len(held)], ["Transfer pairs", ts["pairs"]],
            ["Possible duplicates flagged", ts["dups"]], ["GL lines", len(lines)],
            ["Estimated minutes by hand", ts["manual_min"]], ["Estimated minutes with the desk", ts["desk_min"]],
            ["Estimated minutes saved", ts["saved_min"]]]
    sheet("Summary", ["Item", "Value"], summ, first=True)
    sheet("Tie-out", ["Statement file", "Account", "Beginning", "Activity", "Ending", "Status", "Difference", "How"],
          [[s["file"], s["account"], _n(s["tie"]["begin"]), _n(s["tie"]["activity"]), _n(s["tie"]["end"]), s["tie"]["status"],
            _n(s["tie"]["diff"]), "; ".join(s["tie"]["how"])] for s in state["statements"]])
    sheet("Transactions", ["Txn", "Date", "Account", "Description", "Amount", "Suggested", "Why", "Status", "Final", "Mark", "Flags", "Source"],
          [[t["id"], t["date"], t["account"], t["desc"], t["amount"] / 100, f"{t['sugg']['code']} {names.get(t['sugg']['code'], '')}",
            t["sugg"]["why"], t["status"], ((t.get("final") or {}).get("code") or ""), (t.get("final") or {}).get("mark", ""),
            _flags(t), f"{t['source']}#{t['line']}"] for t in state["txns"]])
    ask = ask_lines(state)
    names = {a["code"]: a["name"] for a in state["chart"]}
    accts = {a["id"]: a["name"] for a in state["client"]["accounts"]}
    sheet("Ask My Accountant", ["Date", "Account", "Description", "Amount", "What was this?", "Our guess"],
          [[t["date"], accts.get(t["account"], t["account"]), t["desc"], t["amount"]/100,
            (t.get("final") or {}).get("note") or "", names.get((t.get("final") or {}).get("code") or t["sugg"]["code"], "")]
           for t in ask])
    sheet("Held for review", ["Txn", "Date", "Account", "Description", "Amount", "Why held"],
          [[t["id"], t["date"], t["account"], t["desc"], t["amount"] / 100,
            "marked duplicate" if (t.get("final") or {}).get("mark") == "duplicate" else (t.get("why_held") or _flags(t) or t["sugg"]["why"])] for t in held])
    by_id = {t["id"]: t for t in state["txns"]}
    sheet("Transfers", ["Out txn", "Out account", "In txn", "In account", "Amount", "Days apart", "Automatic"],
          [[p["out"], by_id[p["out"]]["account"], p["in"], by_id[p["in"]]["account"], abs(by_id[p["out"]]["amount"]) / 100,
            p["gap"], "yes" if p["auto"] else "review"] for p in state.get("pairs", [])])
    sheet("Duplicates", ["Txn", "Twin", "Kind", "Description", "Amount", "Decision"],
          [[t["id"], t["dup_of"], t.get("dup_kind"), t["desc"], t["amount"] / 100,
            (t.get("final") or {}).get("mark") or ("not a duplicate" if t.get("dup_cleared") else "waiting")]
           for t in state["txns"] if t.get("dup_of")])
    sheet("Variance", ["Code", "Account", "This period", "Prior period", "Change %"],
          [[v["code"], v["name"], v["current"] / 100, v["prior"] / 100, v["change_pct"]] for v in var])
    sheet("GL", ["Journal", "Date", "Account", "Account Name", "Debit", "Credit", "Payee", "Memo", "Source", "Txn", "Status"],
          [[l["journal"], l["date"], l["account"], l["account_name"], l["debit"] / 100 or None, l["credit"] / 100 or None,
            l["payee"], l["memo"], l["source"], l["txn"], l["status"]] for l in lines])
    wb.save(path)


def _n(c):
    return None if c is None else c / 100


def _pdf(state, path, lines, held, ts, var):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    ss = getSampleStyleSheet()
    c = state["client"]
    doc = SimpleDocTemplate(path, pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40,
                            title=f"{c['name']} reconciliation summary (DRAFT)")
    red = ss["Normal"].clone("red", textColor=colors.HexColor("#AA0000"), fontSize=8)
    st = [Paragraph(DRAFT_LABEL, red), Spacer(1, 6),
          Paragraph(f"{c['name']}: bank and card reconciliation, {c['period'][0]} to {c['period'][1]}", ss["Title"]),
          Paragraph(f"Batch {state['batch']}. {len(state['txns'])} transactions from {len(state['statements'])} statements. "
                    f"{ts['auto']} coded automatically, {ts['review']} through review, {len(held)} held out of the GL. "
                    f"Estimated time: {ts['manual_min']:.0f} min by hand, {ts['desk_min']:.0f} min with the desk.", ss["Normal"]),
          Spacer(1, 10), Paragraph("Statement tie-out", ss["Heading2"])]
    tstyle = TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 7.5), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
                         ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDDDDD")),
                         ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#999999")), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    rows = [["Statement", "Account", "Beginning", "Activity", "Ending", "Result"]]
    for s in state["statements"]:
        tt = s["tie"]
        res = "ties" if tt["status"] == "ties" else (f"off by {fmt(tt['diff'])}" if tt["status"] == "off" else "no balances")
        rows.append([s["file"][:38], s["account"], fmt(tt["begin"]), fmt(tt["activity"]), fmt(tt["end"]), res])
    st += [Table(rows, style=tstyle, repeatRows=1), Spacer(1, 10)]
    if state.get("problems"):
        st.append(Paragraph("Files not read", ss["Heading2"]))
        st.append(Table([["File", "Problem"]] + [[p["file"], Paragraph(p["problem"], ss["Normal"])] for p in state["problems"]],
                        style=tstyle, colWidths=[150, 380]))
    st.append(Paragraph(f"Held out of the GL ({len(held)})", ss["Heading2"]))
    small = ss["Normal"].clone("small", fontSize=7.5, leading=9)
    hr = [["Txn", "Date", "Account", "Description", "Amount", "Why"]]
    for t in held[:60]:
        why = "marked duplicate" if (t.get("final") or {}).get("mark") == "duplicate" else (t.get("why_held") or _flags(t) or t["sugg"]["why"])
        hr.append([t["id"], t["date"], t["account"], Paragraph(t["desc"][:60], small), fmt(t["amount"]), Paragraph(why[:160], small)])
    if len(held) > 60:
        hr.append(["", "", "", f"... {len(held) - 60} more in the workbook", "", ""])
    st += [Table(hr, style=tstyle, repeatRows=1, colWidths=[38, 52, 50, 150, 55, 190]), Spacer(1, 10)]
    if var:
        st.append(Paragraph("Category totals vs prior period", ss["Heading2"]))
        vr = [["Account", "This period", "Prior", "Change"]] + [[f"{v['code']} {v['name']}", fmt(v["current"]), fmt(v["prior"]),
                                                               "" if v["change_pct"] is None else f"{v['change_pct']}%"] for v in var]
        st.append(Table(vr, style=tstyle, repeatRows=1))
    st += [Spacer(1, 10), Paragraph(
        "This packet is a draft for the preparer. Bank Rec Desk does not file, post to a ledger, send anything to a bank "
        "or a tax agency, or give tax, accounting or legal advice. The time estimate uses the minutes in config/rules.toml.", small)]
    doc.build(st)
