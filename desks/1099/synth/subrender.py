"""Invented substitute Form W-9s: a requester's or vendor's own layout instead of the IRS form.

Four layouts (table, inline with text check marks, stacked boxes with drawn check marks, and a letter-style
'vendor information' sheet), label wording drawn from pools, typed values. Most carry the certification wording of
the official form; some do not (those are not valid W-9s and should be held). Invented data only."""
import io

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

CLS_TEXT = {"individual": "Individual/sole proprietor", "c_corp": "C corporation", "s_corp": "S corporation",
            "partnership": "Partnership", "trust": "Trust/estate", "llc": "Limited liability company", "other": "Other"}
CLS_WRITTEN = {"individual": ["Individual / sole proprietor", "Sole proprietor", "Individual"],
               "c_corp": ["C corporation", "C Corp"], "s_corp": ["S corporation", "S Corp"],
               "partnership": ["Partnership"], "trust": ["Trust/estate", "Trust"],
               "llc": ["Limited liability company", "LLC"], "other": ["Other"]}

# label pools. 'dev' is used for name sets 1-4; 'held' only for name set 5 (pass 4). 'dev2' (round 3) is a second
# dev pool for tuning the meaning-based reader; pass 5 (name set 6) uses synth/wording5.py, never these.
POOLS = {
    "dev": {
        "name": ["Name (as shown on your income tax return)", "Legal name", "Payee name"],
        "business": ["Business name/disregarded entity name", "DBA / trade name", "Business name (if different)"],
        "address": ["Address (number, street, and apt. or suite no.)", "Street address", "Mailing address"],
        "citystatezip": ["City, state, and ZIP code", "City / State / ZIP"],
        "ssn": ["Social security number", "SSN"], "ein": ["Employer identification number", "EIN"],
        "tin": ["Taxpayer Identification Number (TIN)"],
        "classification": ["Federal tax classification", "Entity type"],
        "llc_code": ["LLC tax classification (C, S, or P)"],
        "exempt_code": ["Exempt payee code (if any)"],
        "title": ["Request for Taxpayer Identification Number and Certification (substitute Form W-9)",
                  "Vendor W-9 Information Form"],
    },
    "held": {
        "name": ["Full legal name of payee", "Vendor legal name", "Name of individual or entity"],
        "business": ["Doing business as", "Trade / assumed name", "Company name, if other than above"],
        "address": ["Remittance address", "Street", "Permanent address"],
        "citystatezip": ["City, State & ZIP", "Town, state, ZIP"],
        "ssn": ["Social Security No.", "Individual SSN"], "ein": ["Federal Tax ID No. (EIN)", "FEIN"],
        "tin": ["Tax ID (SSN or EIN)", "Federal tax ID number"],
        "classification": ["Tax status", "Type of entity", "Organized as"],
        "llc_code": ["If LLC, tax classification (C/S/P)"],
        "exempt_code": ["Exempt payee code"],
        "title": ["Supplier Setup: Taxpayer Certification", "Substitute W-9 / Vendor Profile"],
    },
}
DEV2 = {
    "name": ["Name of contractor/vendor", "Legal entity or individual name", "Payee (legal name)", "Name per tax filing",
             "Recipient's name", "Name of person or company paid"],
    "business": ["Assumed business name", "D/B/A", "Business name (DBA)", "Name of business, if different from above",
                 "Tradename"],
    "address": ["Address (street)", "Street & number", "Mailing address line", "Payment address",
                "Home or business address"],
    "citystatezip": ["City / ST / ZIP", "City, State, Zip", "Town / State / Zip code", "Post town, state, ZIP code"],
    "ssn": ["Social Sec. #", "SSN (individuals only)", "Social security no."],
    "ein": ["Federal EIN", "Employer identification no.", "EIN #", "FED ID #"],
    "tin": ["Tax ID #", "Taxpayer ID (SSN/EIN)", "Federal taxpayer ID"],
    "classification": ["Type of business", "Entity", "Organization type", "Tax entity type", "Kind of entity"],
    "llc_code": ["LLC classification (C, S, P)", "If an LLC, tax classification"],
    "exempt_code": ["Exempt payee code (optional)", "Exemption from backup withholding code"],
    "title": ["Vendor Tax Information Form", "Taxpayer ID & Certification (in lieu of W-9)"],
    "options": {"individual": ["Individual/Sole Prop", "Sole proprietorship", "Individual"],
                "c_corp": ["C Corp.", "Corp - C", "C corporation"], "s_corp": ["S Corp.", "Corp - S", "S corporation"],
                "partnership": ["Partnership/LLP", "Partnership"], "trust": ["Trust/Estate", "Estate"],
                "llc": ["L.L.C.", "LLC (limited liability company)", "Limited liability company"]},
}


def dev2_pool(rng):
    """One page's dev2 wording with a house style (case, numbering, a hint), as synth/wording5.py does for pass 5."""
    how = rng.choice(["as is", "as is", "title", "upper"])
    number = rng.random() < 0.35
    hint = rng.choice(["", "", " (print clearly)", " - required"])
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = rng.choice(DEV2[key])
        p = p.upper() if how == "upper" else (" ".join(w[:1].upper() + w[1:] for w in p.split(" ")) if how == "title"
                                              else p)
        if number:
            p = f"Line {n + 1}: {p}" if rng.random() < 0.3 else f"{n + 1}) {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(DEV2["title"])]
    out["options"] = {k: rng.choice(v) for k, v in DEV2["options"].items()}
    return out


CERT = ["Under penalties of perjury, I certify that:",
        "1. The number shown on this form is my correct taxpayer identification number (or I am waiting for a number",
        "to be issued to me); and",
        "2. I am not subject to backup withholding because (a) I am exempt from backup withholding, or (b) I have not",
        "been notified by the IRS that I am subject to backup withholding as a result of a failure to report all",
        "interest or dividends, or (c) the IRS has notified me that I am no longer subject to backup withholding; and",
        "3. I am a U.S. citizen or other U.S. person; and",
        "4. The FATCA code(s) entered on this form (if any) indicating that I am exempt from FATCA reporting is correct."]
NO_CERT = ["I confirm that the information above is complete and accurate.",
           "Please notify Accounts Payable of any change of address or banking details."]
FONTS = [("Helvetica", "Helvetica-Bold"), ("Times-Roman", "Times-Bold")]
TYPED = ["Courier", "Helvetica", "Times-Roman"]


def _tin_text(w, rng):
    t = w.get("tin", "")
    if not t:
        return ""
    if w.get("tin_type") == "EIN":
        return rng.choice([f"{t[:2]}-{t[2:]}", f"{t[:2]} - {t[2:]}"])
    return rng.choice([f"{t[:3]}-{t[3:5]}-{t[5:]}", f"{t[:3]} {t[3:5]} {t[5:]}"])


def render(w, rng, pool="dev", cert=True, style=None):
    """PDF bytes of a substitute W-9 for W-9 data w (same keys as the official renderer)."""
    P = pool if isinstance(pool, dict) else (dev2_pool(rng) if pool == "dev2" else POOLS[pool])
    opts = P.get("options") or {}
    if P.get("_layouts"):          # round 7: a wording that brings its own layouts (synth/wording9.py)
        style = style or rng.choice(P["_layouts"])
    style = style or rng.choice(["table", "inline", "stacked", "letter"])
    lab = {k: rng.choice(v) for k, v in P.items() if k != "options" and not k.startswith("_")}
    reg, bold = rng.choice(FONTS)
    typed = rng.choice(TYPED)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    W, H = letter
    y = H - 60
    c.setFont(bold, 13)
    c.drawString(54, y, lab["title"])
    y -= 16
    c.setFont(reg, 8.5)
    c.drawString(54, y, "Form W-9 substitute. Give this form to the requester. Do not send to the IRS.")
    y -= 30
    tin_kind = "ein" if w.get("tin_type") == "EIN" else "ssn"
    tin_label = lab[tin_kind] if rng.random() < 0.6 else lab["tin"]
    rows = [("name", lab["name"], w["name"]), ("business", lab["business"], w.get("business", ""))]
    cls = w.get("classification", "")
    rows += [("address", lab["address"], w["address"]), ("citystatezip", lab["citystatezip"], w["citystatezip"]),
             ("tin", tin_label, _tin_text(w, rng)), ("exempt_code", lab["exempt_code"], w.get("exempt_code", ""))]
    written_cls = style in ("table", "letter", "twoacross", "grid")
    if written_cls:
        val = opts.get(cls) or rng.choice(CLS_WRITTEN.get(cls, [""]))
        if cls == "llc" and w.get("llc_code"):
            val += rng.choice([f" (tax classification: {w['llc_code']})", f", taxed as {w['llc_code']}"])
        rows.insert(2, ("classification", lab["classification"], val))
    if style == "table":
        for key, l, v in rows:
            c.setLineWidth(0.6)
            c.rect(54, y - 8, 200, 22)
            c.rect(254, y - 8, 304, 22)
            c.setFont(reg, 9)
            c.drawString(60, y, l)
            c.setFont(typed, 11)
            c.drawString(262, y, v)
            y -= 22
    elif style == "letter":
        c.setFont(bold, 10)
        c.drawString(54, y, "Taxpayer information")
        y -= 20
        for key, l, v in rows:
            c.setFont(reg, 9.5)
            c.drawString(54, y, l + ":")
            c.setFont(typed, 11)
            c.drawString(250, y, v)
            c.setLineWidth(0.4)
            c.line(246, y - 3, 560, y - 3)
            y -= 21
    elif style == "inline":
        for key, l, v in rows:
            c.setFont(reg, 9.5)
            c.drawString(54, y, l + ":")
            lw = c.stringWidth(l + ":", reg, 9.5)
            c.setFont(typed, 11)
            c.drawString(54 + lw + 8, y, v)
            c.setLineWidth(0.4)
            c.line(54 + lw + 4, y - 3, 560, y - 3)
            y -= 22
    elif style == "caption":   # round 7: value on a rule, the label as a small caption under it
        for key, l, v in rows:
            c.setFont(typed, 11)
            c.drawString(58, y, v)
            c.setLineWidth(0.5)
            c.line(54, y - 4, 558, y - 4)
            c.setFont(reg, 7)
            c.drawString(56, y - 13, l)
            y -= 34
    elif style == "twoacross":  # round 7: two label/value pairs per row
        for i in range(0, len(rows), 2):
            for j, (key, l, v) in enumerate(rows[i:i + 2]):
                x0 = 54 + j * 256
                c.setFont(reg, 8)
                c.drawString(x0, y, l + ":")
                c.setFont(typed, 10.5)
                c.drawString(x0, y - 14, v)
                c.setLineWidth(0.4)
                c.line(x0, y - 17, x0 + 240, y - 17)
            y -= 36
    elif style == "grid":  # round 8 (pass 10 only): a table, labels as column headers, the values in the row under
        for i in range(0, len(rows), 3):
            cells = rows[i:i + 3]
            for j, (key, l, v) in enumerate(cells):
                x0 = 54 + j * 168
                c.setLineWidth(0.6)
                c.rect(x0, y - 4, 168, 14)
                c.rect(x0, y - 24, 168, 20)
                fs = min(7.5, 7.5 * 158 / max(1.0, c.stringWidth(l, bold, 7.5)))   # a header fits its cell
                c.setFont(bold, fs)
                c.drawString(x0 + 4, y, l)
                c.setFont(typed, 9.5)
                c.drawString(x0 + 4, y - 18, v)
            y -= 40
    elif style == "leaders":  # round 9 (pass 11 only): label left, dot leaders, value right-aligned at the far edge
        for key, l, v in rows:
            c.setFont(reg, 9.5)
            c.drawString(54, y, l)
            lw = c.stringWidth(l, reg, 9.5)
            c.setFont(typed, 11)
            vw = c.stringWidth(v, typed, 11) if v else 0.0
            if v:
                c.drawRightString(558, y, v)
            c.setFont(reg, 9.5)
            dw = c.stringWidth(". ", reg, 9.5)
            x0, x1 = 54 + lw + 6, 558 - vw - 8
            if x1 > x0:
                c.drawString(x0, y, ". " * int((x1 - x0) / dw))
            y -= 22
    elif style == "gutter":  # round 10 (pass 12 only): the instruction right-aligned to a centre gutter, the value
        for key, l, v in rows:   # left-aligned beyond it over a thin rule
            fs = min(8.5, 8.5 * 236 / max(1.0, c.stringWidth(l, reg, 8.5)))
            c.setFont(reg, fs)
            c.drawRightString(300, y, l)
            c.setLineWidth(0.5)
            c.line(312, y - 3, 558, y - 3)
            if v:
                c.setFont(typed, 10.5)
                c.drawString(314, y, v)
            y -= 24
    else:   # stacked: small label above a boxed value
        for key, l, v in rows:
            c.setFont(reg, 7.5)
            c.drawString(56, y + 4, l)
            c.setLineWidth(0.6)
            c.rect(54, y - 18, 504, 18)
            c.setFont(typed, 11)
            c.drawString(60, y - 13, v)
            y -= 34
    if not written_cls:
        y -= 6
        c.setFont(reg, 9.5)
        c.drawString(54, y, lab["classification"] + " (check one):")
        y -= 18
        x = 60
        for k in ("individual", "c_corp", "s_corp", "partnership", "trust", "llc"):
            text = opts.get(k) or CLS_TEXT[k]
            if k == "llc":
                code = w.get("llc_code", "") if cls == "llc" else ""
                text += f" - tax classification (C, S, P): {code or '___'}"
            tw = c.stringWidth(text, reg, 9)
            if x + tw + 24 > 570:
                x, y = 60, y - 18
            on = (k == cls)
            if style == "inline":
                c.setFont(reg, 9)
                c.drawString(x, y, ("[X] " if on else "[  ] ") + text)
                x += tw + 40
            else:
                c.setLineWidth(0.8)
                c.rect(x, y - 2, 9, 9)
                if on:
                    c.setLineWidth(1.6)
                    c.line(x + 1.5, y + 2.5, x + 4, y)
                    c.line(x + 4, y, x + 8.5, y + 7)
                c.setFont(reg, 9)
                c.drawString(x + 14, y, text)
                x += tw + 34
        y -= 26
    y -= 14
    c.setFont(bold, 9)
    lines = CERT if cert else NO_CERT
    for i, ln in enumerate(lines):
        c.setFont(bold if i == 0 else reg, 8.5)
        c.drawString(54, y, ln)
        y -= 12
    y -= 22
    c.setLineWidth(0.6)
    c.line(54, y, 300, y)
    c.line(340, y, 520, y)
    c.setFont(reg, 8)
    c.drawString(54, y - 10, "Signature of U.S. person")
    c.drawString(340, y - 10, "Date")
    c.setFont(typed, 10)
    c.drawString(345, y + 4, f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2026")
    c.showPage()
    c.save()
    return buf.getvalue()
