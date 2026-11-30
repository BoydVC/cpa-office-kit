"""Page layouts. Variant A (dev): IRS-style grid (labels top-left, value under) and a provider statement table.
Variant B (held): a mirrored grid (boxes left, values bottom-right, column-major, 'Box N' prefixes) and a
dotted-leader statement with inline 'Label: value' parties. Fonts never overlap between A and B."""
from . import labels as L
from .content import fmt_money
from .render import Page, text_width

VARIANTS = {
    "A": {"labels": L.A, "families": ["grid", "grid", "list"], "lab": ["lsans", "dsans", "lnarrow"],
          "val": ["lmono", "dmono", "cprime", "lsans"], "bold": ["lsans-b", "dsans-b"], "body": ["lserif", "lsans"]},
    "B": {"labels": L.B, "families": ["grid2", "grid2", "list2"], "lab": ["lato", "ptsans"],
          "val": ["plexmono", "cousine", "spacemono", "lato"], "bold": ["lato-b", "ptsans-b"], "body": ["dserif", "ptsans"]},
    # second held set (pass 3): value-over-label cards, plus the dev grid drawn with C wording and fonts
    "C": {"labels": L.C, "families": ["cards", "cards", "grid"], "lab": ["barlow", "fira"],
          "val": ["anonpro", "barlow", "fira"], "bold": ["barlow-b", "fira-b"], "body": ["ptserif", "fira"]},
    # third held set (pass 4): a header-row ledger table and value-left-of-label rows; never read before the seal
    "D": {"labels": L.D, "families": ["ledger", "rlabel", "ledger", "rlabel", "list"], "lab": ["mukta", "ubuntu"],
          "val": ["atkinson", "hind", "ubuntu"], "bold": ["ubuntu-b", "atkinson-b"], "body": ["hind", "mukta"]},
    # fourth held set (pass 5): two label/value columns per row, and a Line | Item | Amount table; written after the
    # fix-round code froze and never read before the seal
    "E": {"labels": L.E, "families": ["twocol", "vtable", "twocol", "vtable", "grid"], "lab": ["asapc", "alegsans"],
          "val": ["dmmono", "andika", "asapc"], "bold": ["asapc-b", "alegsans-b"], "body": ["andika", "alegsans"]},
    # fifth held set (pass 6): horizontal label strips and a narrow receipt column, bilingual wording, the
    # recipient's block printed before the payer's; written after the fix-round-6 code froze, never read before the seal
    "F": {"labels": L.F, "families": ["hstrip", "receipt", "hstrip", "receipt", "list"], "lab": ["bevn", "martel"],
          "val": ["ovmono", "martel", "bevn"], "bold": ["bevn-b", "martel-b"], "body": ["martel", "bevn"]},
    # sixth held set (pass 7): tiles with the value top-right and a '#N' corner number, and an Item | Dollars | Box
    # table with the box number in its own column right of the amount; English / French wording; written after the
    # fix-round-7 code froze, never read before the seal
    "G": {"labels": L.G, "families": ["tiles", "boxcol", "tiles", "boxcol", "list"], "lab": ["baij", "albert"],
          "val": ["azeret", "albert", "baij"], "bold": ["baij-b", "baij-b"], "body": ["albert", "baij"]},
    # seventh held set (pass 8): a numbered-row table (No. | Item | USD, the number first) with the parties stacked
    # on the left, and two-column panels ('4) label' over the value) with the parties in a footer box; English
    # wording with a German gloss in parentheses; written after the fix-round-8 code froze, never read before the seal
    "H": {"labels": L.H, "families": ["numrow", "panel", "numrow", "panel", "list"], "lab": ["sarabun", "figtree"],
          "val": ["jbmono", "redhat", "figtree"], "bold": ["sarabun-b", "sarabun-b"], "body": ["redhat", "sarabun"]},
    # eighth held set (pass 9): rows whose box number follows the label in brackets ('Interest earned [1]') with
    # the parties side by side above, and a stub of column bands ('Box 4' over the label, the amount at the foot)
    # with the parties in a left sidebar; English wording with a Dutch gloss after a dash; written after the
    # fix-round-9 code froze, never read before the seal
    "I": {"labels": L.I, "families": ["suffix", "stub", "suffix", "stub", "list"], "lab": ["karla", "cabin"],
          "val": ["martian", "franklin", "cabin"], "bold": ["manrope", "franklin"], "body": ["franklin", "karla"]},
}


def _wrap(s, size, font, width):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_width(t, size, font) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


class Style:
    def __init__(self, V, rng):
        self.lab = rng.choice(V["lab"])
        self.val = rng.choice(V["val"])
        self.bold = rng.choice(V["bold"])
        self.body = rng.choice(V["body"])
        self.neg = rng.choice(["minus", "paren"])
        self.dollar = rng.random() < 0.35


def fmtv(st, field, v):
    if v == "" or field.endswith(("_name", "_tin", "_ssn", "_ein")) or field in ("offer_code",):
        return v
    try:
        x = float(v)
    except ValueError:
        return v
    s = fmt_money(x, neg=st.neg)
    return ("$" + s) if st.dollar and not s.startswith(("-", "(")) else s


def header(p, st, lab, year, x0=36, x1=576, y=30, form_left=True):
    code, title = lab["code"], lab["title"]
    if form_left:
        p.text(x0, y, code, 15, st.bold)
        p.text((x0 + x1) / 2 + 20, y + 2, title, 11, st.bold, "center")
        p.text(x1, y, str(year), 15, st.bold, "right")
    else:
        p.text(x0, y, title, 12, st.bold)
        p.text(x1, y, f"{code}   Tax year {year}", 10, st.bold, "right")
    p.text(x0, y + 22, lab.get("copy", ""), 6.5, st.lab)
    p.text(x1, y + 22, "OMB No. 1545-0000  Department of the Treasury - Internal Revenue Service", 6, st.lab, "right")
    p.line(x0, y + 32, x1, y + 32, 1.2)
    return y + 38


def _cell(p, st, x0, y0, x1, y1, label, value, valpos="under"):
    p.rect(x0, y0, x1, y1)
    lines = _wrap(label, 6.3, st.lab, x1 - x0 - 6)[:2]
    for i, ln in enumerate(lines):
        p.text(x0 + 3, y0 + 2.5 + i * 7.2, ln, 6.3, st.lab)
    if value:
        if valpos == "under":
            p.text(x0 + 8, y1 - 14, value, 9.5, st.val)
        else:
            p.text(x1 - 6, y1 - 13.5, value, 9.5, st.val, "right")


def grid(d, V, st, rng, year, mirror=False):
    """IRS-style grid. mirror=True is the held variant."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    y = header(p, st, lab, year, form_left=not mirror)
    pcol = (346, 576) if mirror else (36, 306)
    bcol = (36, 346) if mirror else (306, 576)
    pf = "Box {} " if mirror else "{} "
    # party column
    px0, px1 = pcol
    yy = y
    h_name = 70
    _block = [(lab["payer_name"], [d["payer"]["name"], d["payer"]["addr1"], d["payer"]["addr2"]], h_name)]
    for title, lines, h in _block:
        p.rect(px0, yy, px1, yy + h)
        for i, ln in enumerate(_wrap(title, 6.3, st.lab, px1 - px0 - 6)[:2]):
            p.text(px0 + 3, yy + 2.5 + i * 7.2, ln, 6.3, st.lab)
        for i, ln in enumerate(lines):
            p.text(px0 + 8, yy + 22 + i * 13, ln, 9.5, st.val)
        yy += h
    half = (px0 + px1) / 2
    if lab.get("payer_tin") and d["payer"]["tin"]:
        _cell(p, st, px0, yy, half, yy + 34, lab["payer_tin"], d["payer"]["tin"], "under" if not mirror else "right")
        _cell(p, st, half, yy, px1, yy + 34, lab["rcpt_tin"], d["recipient"]["tin"], "under" if not mirror else "right")
    else:
        _cell(p, st, px0, yy, px1, yy + 34, lab["rcpt_tin"], d["recipient"]["tin"], "under" if not mirror else "right")
    yy += 34
    p.rect(px0, yy, px1, yy + 36)
    p.text(px0 + 3, yy + 2.5, lab["rcpt_name"], 6.3, st.lab)
    p.text(px0 + 8, yy + 18, d["recipient"]["name"], 9.5, st.val)
    yy += 36
    if lab.get("rcpt_addr"):
        p.rect(px0, yy, px1, yy + 44)
        for i, ln in enumerate(_wrap(lab["rcpt_addr"], 6.3, st.lab, px1 - px0 - 6)[:2]):
            p.text(px0 + 3, yy + 2.5 + i * 7.2, ln, 6.3, st.lab)
        p.text(px0 + 8, yy + 18, d["recipient"]["addr1"], 9.5, st.val)
        p.text(px0 + 8, yy + 31, d["recipient"]["addr2"], 9.5, st.val)
        yy += 44
    # box column
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    bx0, bx1 = bcol
    cw = (bx1 - bx0) / 2
    ch = 44 if mirror else 38
    n = len(boxes)
    rows = (n + 1) // 2
    for i, (bn, f, v) in enumerate(boxes):
        if mirror:
            col, row = i // rows, i % rows
        else:
            col, row = i % 2, i // 2
        x0 = bx0 + col * cw
        y0 = y + row * ch
        _cell(p, st, x0, y0, x0 + cw, y0 + ch, pf.format(bn) + lab.get(bn, f), fmtv(st, f, v),
              "right" if mirror else "under")
    bottom = max(yy, y + rows * ch) + 14
    p.text(36, bottom, f"{lab['code']} (keep for your records)   www.irs.gov/Form{lab['code'].split()[-1]}", 6.5, st.lab)
    if d["type"] == "K-1":
        p.text(36, bottom + 12, "* See attached statement for additional information.", 6.5, st.lab)
    return [p]


def statement(d, V, st, rng, year, leaders=False):
    """Provider statement. leaders=True is the held variant (dotted leaders, inline labels)."""
    lab = L.get(V["labels"], d["type"])
    li = V["labels"]["_list"]
    p = Page()
    p.text(36, 34, d["payer"]["name"].upper(), 15, st.bold)
    p.text(36, 54, f"{d['payer']['addr1']}  ·  {d['payer']['addr2']}", 8, st.lab)
    p.text(576, 34, f"{li['head']}", 10, st.bold, "right")
    p.text(576, 50, f"{year}  {lab['code']}", 10, st.bold, "right")
    p.line(36, 68, 576, 68, 1.5)
    y = 82
    pname, ptin = lab["payer_tin"], d["payer"]["tin"]
    if leaders:
        rows = [(li["rcpt"] + ":", d["recipient"]["name"]), ("Address:", d["recipient"]["addr1"] + ", " + d["recipient"]["addr2"]),
                (li["rcpt_tin"], d["recipient"]["tin"]), (li["payer_tin"], ptin)]
        for k, v in rows:
            if not v:
                continue
            p.text(36, y, k, 9, st.lab)
            p.text(150, y, v, 9.5, st.val)
            y += 15
    else:
        p.text(36, y, li["rcpt"], 7, st.lab)
        p.text(36, y + 11, d["recipient"]["name"], 10, st.val)
        p.text(36, y + 25, d["recipient"]["addr1"], 9, st.val)
        p.text(36, y + 37, d["recipient"]["addr2"], 9, st.val)
        p.text(340, y + 11, li["rcpt_tin"], 8, st.lab)
        p.text(440, y + 11, d["recipient"]["tin"], 9.5, st.val)
        if ptin:
            p.text(340, y + 27, li["payer_tin"], 8, st.lab)
            p.text(440, y + 27, ptin, 9.5, st.val)
        y += 56
    y += 10
    p.text(36, y, f"{lab['code']}  {lab['title']}", 11, st.bold)
    y += 20
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    if not leaders:
        p.rect(36, y, 576, y + 16, 0, fill=225)
        p.text(42, y + 4, li["box"], 8, st.bold)
        p.text(90, y + 4, li["desc"], 8, st.bold)
        p.text(570, y + 4, li["amt"], 8, st.bold, "right")
        y += 20
    for bn, f, v in boxes:
        val = fmtv(st, f, v) or ("0.00" if not leaders and f in dict((ff, 1) for ff, _, _ in d["boxes"]) else "")
        if leaders:
            label = f"{bn}  {lab.get(bn, f)}"
            p.text(40, y, label, 9, st.lab)
            lw = text_width(label, 9, st.lab)
            vw = text_width(val, 9.5, st.val) if val else 0
            dots = max(0, int((570 - vw - 52 - lw) / text_width(".", 9, st.lab)))
            p.text(46 + lw, y, "." * dots, 9, st.lab, gray=110)
            if val:
                p.text(570, y, val, 9.5, st.val, "right")
            y += 17
        else:
            p.text(42, y, bn, 9, st.lab)
            p.text(90, y, lab.get(bn, f), 9, st.lab)
            if val:
                p.text(570, y, val, 9.5, st.val, "right")
            p.line(36, y + 13, 576, y + 13, 0.3, 160)
            y += 18
    y += 16
    for ln in _wrap("This is important tax information and is being furnished to the IRS. If you are required to file a "
                    "return, a negligence penalty or other sanction may be imposed on you if this income is taxable and the "
                    "IRS determines that it has not been reported.", 7.5, st.body, 540):
        p.text(36, y, ln, 7.5, st.body)
        y += 10
    pages = [p]
    if d["type"] == "1099-B":
        p2 = Page()
        p2.text(36, 34, f"{d['payer']['name']}  -  {lab['code']} transaction detail (supplemental)", 11, st.bold)
        y = 60
        p2.text(36, y, "Security", 8, st.bold)
        p2.text(300, y, "Date sold", 8, st.bold)
        p2.text(440, y, "Sale amount", 8, st.bold, "right")
        p2.text(570, y, "Cost", 8, st.bold, "right")
        y += 16
        for k in range(rng.randint(4, 10)):
            amt = rng.uniform(300, 9000)
            p2.text(36, y, f"{rng.randint(5, 300)} SH {rng.choice(['HARBOR IDX FD', 'BAYSIDE GROWTH', 'TIDEWATER BOND', 'KESTREL TECH'])}", 8.5, st.val)
            p2.text(300, y, f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{year}", 8.5, st.val)
            p2.text(440, y, f"{amt:,.2f}", 8.5, st.val, "right")
            p2.text(570, y, f"{amt * rng.uniform(0.7, 1.2):,.2f}", 8.5, st.val, "right")
            y += 14
        pages.append(p2)
    return pages


def cards(d, V, st, rng, year):
    """Variant C (held, pass 3): year-end summary. Parties as 'Label  value' pairs in two columns; each amount is a
    card with the value large on top and its label small underneath, two or three cards per row."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(36, 30, d["payer"]["name"], 14, st.bold)
    p.text(36, 49, d["payer"]["addr1"] + ", " + d["payer"]["addr2"], 8, st.lab)
    p.rect(400, 24, 576, 62, 1.0)
    p.text(488, 29, f"{lab['code']}  ·  {year}", 12, st.bold, "center")
    p.text(488, 46, lab["title"][:40], 7, st.lab, "center")
    y = 78
    left = [(lab["payer_name"], d["payer"]["name"]), (lab.get("payer_tin", ""), d["payer"]["tin"])]
    right = [(lab["rcpt_name"], d["recipient"]["name"]), (lab["rcpt_tin"], d["recipient"]["tin"]),
             (lab.get("rcpt_addr") or "Address", d["recipient"]["addr1"]), ("", d["recipient"]["addr2"])]
    for col, rows in ((36, left), (316, right)):
        yy = y
        for k, v in rows:
            if not v or (not k and col == 36):
                continue
            if k:
                p.text(col, yy, k, 7.5, st.lab, gray=70)
            p.text(col + 92, yy - 1, v, 9.5, st.val)
            yy += 15
    y += 70
    p.line(36, y, 576, y, 0.8)
    y += 10
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    per = 3 if len(boxes) > 6 else 2
    cw = (576 - 36 - (per - 1) * 10) / per
    for i, (bn, f, v) in enumerate(boxes):
        x0 = 36 + (i % per) * (cw + 10)
        y0 = y + (i // per) * 50
        p.rect(x0, y0, x0 + cw, y0 + 42, 0.6, fill=245)
        val = fmtv(st, f, v)
        if val:
            p.text(x0 + 8, y0 + 6, val, 12, st.val)
        p.text(x0 + 8, y0 + 28, f"{lab.get(bn, f)}  ({bn})", 7, st.lab, gray=60)
    y += ((len(boxes) + per - 1) // per) * 50 + 14
    for ln in _wrap("Totals above are what we reported for you this year. Keep this summary with your tax records; "
                    "it is not a substitute for the official form if one was mailed to you.", 7.5, st.body, 540):
        p.text(36, y, ln, 7.5, st.body)
        y += 10
    return [p]


def _d_header(p, d, lab, st, year):
    """Letterhead: issuer name and address left, 'Prepared for' block right, form code and title as a banner."""
    p.text(36, 30, d["payer"]["name"], 13, st.bold)
    p.text(36, 47, d["payer"]["addr1"], 8, st.lab)
    p.text(36, 58, d["payer"]["addr2"], 8, st.lab)
    p.text(360, 30, lab["rcpt_name"], 7.5, st.lab, gray=80)
    p.text(360, 42, d["recipient"]["name"], 10, st.val)
    p.text(360, 56, d["recipient"]["addr1"], 8.5, st.val)
    p.text(360, 68, d["recipient"]["addr2"], 8.5, st.val)
    p.rect(36, 88, 576, 110, 0, fill=40)
    p.text(44, 93, f"{lab['title']}  -  {year}", 11, st.bold, gray=255)
    p.text(568, 94, lab["code"], 10, st.bold, "right", gray=255)
    return 122


def _d_footer(p, d, lab, st, y):
    parts = []
    if d["payer"]["tin"] and lab.get("payer_tin"):
        parts.append(f"{lab['payer_tin']} {d['payer']['tin']}")
    parts.append(f"{lab['rcpt_tin']} {d['recipient']['tin']}")
    p.line(36, y, 576, y, 0.5, 120)
    p.text(36, y + 6, "   |   ".join(parts), 8.5, st.val)
    p.text(36, y + 22, "Keep this with your tax records. We also report these amounts to the IRS.", 7, st.body)


def ledger(d, V, st, rng, year):
    """Variant D (held, pass 4): box labels as shaded column headers of a table, each value in the row beneath its
    header, three or four columns per band; TINs in one footer line."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    y = _d_header(p, d, lab, st, year)
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    per = rng.choice([3, 4])
    cw = 540 / per
    for k in range(0, len(boxes), per):
        band = boxes[k:k + per]
        for j, (bn, f, v) in enumerate(band):
            x0 = 36 + j * cw
            p.rect(x0, y, x0 + cw, y + 26, 0.5, fill=225)
            for i, ln in enumerate(_wrap(lab.get(bn, f), 7, st.lab, cw - 8)[:2]):
                p.text(x0 + cw / 2, y + 3 + i * 8.5, ln, 7, st.lab, "center")
            p.rect(x0, y + 26, x0 + cw, y + 50, 0.5)
            val = fmtv(st, f, v)
            if val:
                p.text(x0 + cw / 2, y + 32, val, 10, st.val, "center")
        y += 62
    _d_footer(p, d, lab, st, y + 8)
    return [p]


def rlabel(d, V, st, rng, year):
    """Variant D (held, pass 4): one row per box, the amount first in a right-aligned column and its label to the
    right of it ('1,234.56   Interest you earned  (box 1)')."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    y = _d_header(p, d, lab, st, year)
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    for bn, f, v in boxes:
        val = fmtv(st, f, v) or "-"
        p.text(150, y, val, 10, st.val, "right")
        p.text(170, y + 1, f"{lab.get(bn, f)}  (box {bn})", 8.5, st.lab)
        p.line(36, y + 15, 576, y + 15, 0.3, 190)
        y += 20
    _d_footer(p, d, lab, st, y + 10)
    return [p]


def _e_header(p, d, lab, st, year):
    """Variant E: title and year left, the form code in an outlined box right; 'From' and 'To' panels side by side
    on a light grey ground, each with its TIN line under the address."""
    p.text(36, 28, lab["title"], 12.5, st.bold)
    p.text(36, 45, f"Reporting year {year}   {lab.get('copy', '')}", 8, st.lab, gray=70)
    p.rect(470, 22, 576, 50, 1.2)
    p.text(523, 30, lab["code"], 11, st.bold, "center")
    for x0, who, party, tin_lab in ((36, lab["payer_name"], d["payer"], lab.get("payer_tin")),
                                     (311, lab["rcpt_name"], d["recipient"], lab["rcpt_tin"])):
        p.rect(x0, 62, x0 + 265, 132, 0.4, fill=238)
        p.text(x0 + 8, 67, who.upper(), 6.5, st.lab, gray=60)
        p.text(x0 + 8, 78, party["name"], 9.5, st.val)
        p.text(x0 + 8, 91, party["addr1"], 8, st.val)
        p.text(x0 + 8, 102, party["addr2"], 8, st.val)
        if party.get("tin") and tin_lab:
            p.text(x0 + 8, 117, f"{tin_lab}: {party['tin']}", 8, st.val)
    return 146


def _e_boxes(d):
    boxes = [(bn, f, v) for f, bn, v in d["boxes"]] + [(bn, f, v) for bn, f, v in d["extra"]]
    boxes.sort(key=lambda t: (int("".join(c for c in t[0] if c.isdigit()) or 0), t[0]))
    return boxes


def twocol(d, V, st, rng, year):
    """Variant E (held, pass 5): two columns of rows; each row is a label with its box number in square brackets
    and the value right-aligned at the column's right edge, so a row of the page holds two label/value pairs."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    y = _e_header(p, d, lab, st, year)
    boxes = _e_boxes(d)
    half = (len(boxes) + 1) // 2
    for col, chunk in enumerate((boxes[:half], boxes[half:])):
        x0, x1 = (36, 296) if col == 0 else (316, 576)
        yy = y
        for bn, f, v in chunk:
            p.text(x0 + 2, yy + 2, f"{lab.get(bn, f)} [{bn}]", 7.5, st.lab)
            val = fmtv(st, f, v)
            if val:
                p.text(x1 - 2, yy, val, 9.5, st.val, "right")
            p.line(x0, yy + 14, x1, yy + 14, 0.3, 160)
            yy += 19
    y += half * 19 + 14
    p.text(36, y, "This is important tax information and is being furnished to the IRS.", 6.5, st.body, gray=70)
    return [p]


def vtable(d, V, st, rng, year):
    """Variant E (held, pass 5): a Line | Item | Amount table, zebra-striped, the amount at the far right."""
    lab = L.get(V["labels"], d["type"])
    li = V["labels"]["_list"]
    p = Page()
    y = _e_header(p, d, lab, st, year)
    p.rect(36, y, 576, y + 16, 0, fill=200)
    p.text(42, y + 4, li["box"], 7.5, st.bold)
    p.text(90, y + 4, li["desc"], 7.5, st.bold)
    p.text(570, y + 4, li["amt"], 7.5, st.bold, "right")
    y += 16
    for i, (bn, f, v) in enumerate(_e_boxes(d)):
        if i % 2:
            p.rect(36, y, 576, y + 17, 0, fill=243)
        p.text(42, y + 4, bn, 8.5, st.val)
        p.text(90, y + 4, lab.get(bn, f), 8.5, st.lab)
        val = fmtv(st, f, v)
        p.text(570, y + 3, val if val else "--", 9.5, st.val, "right")
        y += 17
    p.line(36, y + 2, 576, y + 2, 0.8)
    p.text(36, y + 10, "Retain for your records. Amounts are reported to the Internal Revenue Service.", 6.5, st.body)
    return [p]


def _f_parties(p, d, lab, st, x0, y, w, rcpt_first=True):
    """Variant F: the recipient's block, then the payer's (or side by side), each 'Label' over name, address, and
    a 'TIN label: number' line."""
    blocks = [(lab["rcpt_name"], d["recipient"], lab["rcpt_tin"]), (lab["payer_name"], d["payer"], lab.get("payer_tin"))]
    if not rcpt_first:
        blocks.reverse()
    for i, (who, party, tin_lab) in enumerate(blocks):
        bx = x0 + i * (w / 2 + 6)
        p.text(bx, y, who, 7, st.lab, gray=50)
        p.text(bx, y + 11, party["name"], 9.5, st.val)
        p.text(bx, y + 24, party["addr1"], 8, st.val)
        p.text(bx, y + 35, party["addr2"], 8, st.val)
        if party.get("tin") and tin_lab:
            p.text(bx, y + 49, f"{tin_lab}: {party['tin']}", 7.5, st.val)
    return y + 64


def hstrip(d, V, st, rng, year):
    """Variant F (held, pass 6): boxes in horizontal strips of four cells, a shaded header row holding each box's
    number and label (wrapped), and the values in the row under it."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(36, 28, lab["title"], 12, st.bold)
    p.text(576, 30, f"Form {lab['code']}  ·  {year}", 9, st.lab, "right")
    p.text(36, 45, lab.get("copy", ""), 7, st.lab, gray=60)
    p.line(36, 58, 576, 58, 1.0)
    y = _f_parties(p, d, lab, st, 36, 66, 540, rcpt_first=rng.random() < 0.6) + 6
    boxes = _e_boxes(d)
    cw = 540 / 4
    for k in range(0, len(boxes), 4):
        row = boxes[k:k + 4]
        p.rect(36, y, 576, y + 26, 0.5, fill=232)
        p.rect(36, y + 26, 576, y + 46, 0.5)
        for j, (bn, f, v) in enumerate(row):
            cx = 36 + j * cw
            if j:
                p.line(cx, y, cx, y + 46, 0.5)
            words = f"{bn}  {lab.get(bn, f)}"
            lines = _wrap(words, 6.8, st.lab, cw - 8)[:3]
            for li, ln in enumerate(lines):
                p.text(cx + 4, y + 3 + li * 7.6, ln, 6.8, st.lab)
            val = fmtv(st, f, v)
            if val:
                p.text(cx + cw / 2, y + 31, val, 9.5, st.val, "center")
        y += 52
    p.text(36, y + 6, "Keep for your records / Conserve para sus registros. Reported to the IRS.", 6.5, st.body, gray=70)
    return [p]


def receipt(d, V, st, rng, year):
    """Variant F (held, pass 6): a narrow receipt-style column in the middle of the page: two-digit box numbers,
    the label, the amount at the column's right edge; dashed rules; the parties at the bottom, recipient first."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    x0, x1 = 156, 456
    p.text(306, 40, lab["title"], 10.5, st.bold, "center")
    p.text(306, 56, f"{lab['code']}   {year}", 10, st.bold, "center")
    y = 76
    money = {f for f, bn, v in d["boxes"] if not f.endswith(("code", "_name", "_tin"))}
    for bn, f, v in _e_boxes(d):
        num = bn if not bn[:1].isdigit() else bn.rjust(2, "0") if bn.isdigit() else bn
        p.text(x0, y, num, 8, st.val)
        p.text(x0 + 24, y, lab.get(bn, f), 7.5, st.lab)
        val = fmtv(st, f, v)
        p.text(x1, y, val if val else "0.00" if f in money and rng.random() < 0.5 else "", 8.5, st.val, "right")
        y += 13
        for xx in range(int(x0), int(x1), 6):
            p.line(xx, y - 2, xx + 3, y - 2, 0.3, 150)
    y += 10
    _f_parties(p, d, lab, st, x0, y, x1 - x0 + 60, rcpt_first=True)
    p.text(306, 740, "Keep for your records / Conserve para sus registros", 6.5, st.body, "center", gray=70)
    return [p]


def _g_parties(p, d, lab, st, x0, y, w):
    """Variant G: 'From' block left, 'To' block right of a vertical rule; each TIN as 'label  number' (no colon)."""
    for i, (who, party, tin_lab) in enumerate([(lab["payer_name"], d["payer"], lab.get("payer_tin")),
                                                (lab["rcpt_name"], d["recipient"], lab["rcpt_tin"])]):
        bx = x0 + i * (w / 2 + 8)
        if i:
            p.line(bx - 8, y - 2, bx - 8, y + 58, 0.6)
        p.text(bx, y, who, 7.5, st.bold)
        p.text(bx, y + 12, party["name"], 9.5, st.val)
        p.text(bx, y + 25, party["addr1"], 8, st.val)
        p.text(bx, y + 36, party["addr2"], 8, st.val)
        if party.get("tin") and tin_lab:
            p.text(bx, y + 50, tin_lab, 7, st.lab)
            p.text(bx + text_width(tin_lab, 7, st.lab) + 10, y + 49, party["tin"], 8.5, st.val)
    return y + 68


def tiles(d, V, st, rng, year):
    """Variant G (held, pass 7): amount tiles three to a row; each tile has a small '#N' in its top-left corner,
    the amount large at its top-right, and the label along its bottom edge."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(36, 30, lab["title"], 11.5, st.bold)
    p.text(576, 30, f"{year} {lab['code']}", 10, st.bold, "right")
    p.text(576, 44, lab.get("copy", ""), 7, st.lab, "right", gray=70)
    p.line(36, 54, 576, 54, 1.2)
    y = _g_parties(p, d, lab, st, 36, 64, 540) + 4
    boxes = _e_boxes(d)
    tw, th = 540 / 3, 50
    for k, (bn, f, v) in enumerate(boxes):
        cx, cy = 36 + (k % 3) * tw, y + (k // 3) * (th + 6)
        p.rect(cx + 2, cy, cx + tw - 2, cy + th, 0.6)
        p.text(cx + 6, cy + 4, f"#{bn}", 6.5, st.lab, gray=60)
        val = fmtv(st, f, v)
        if val:
            p.text(cx + tw - 8, cy + 6, val, 11, st.val, "right")
        for li, ln in enumerate(_wrap(lab.get(bn, f), 6.8, st.lab, tw - 14)[:2]):
            p.text(cx + 6, cy + th - 18 + li * 8, ln, 6.8, st.lab)
    y += ((len(boxes) + 2) // 3) * (th + 6) + 10
    p.text(36, y, "Keep this record with your tax papers. This information is also sent to the IRS.", 6.8, st.body, gray=70)
    return [p]


def boxcol(d, V, st, rng, year):
    """Variant G (held, pass 7): a three-column table, Item | Dollars | Box: the label, the amount, then the box
    number in its own narrow column at the right edge ('Box 4' or 'Line 4')."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(306, 32, lab["title"], 11, st.bold, "center")
    p.text(306, 48, f"Form {lab['code']} for {year}", 9, st.lab, "center")
    y = _g_parties(p, d, lab, st, 36, 66, 540) + 6
    word = rng.choice(["Box", "Line"])
    p.rect(36, y, 576, y + 16, 0, fill=228)
    p.text(42, y + 4, "Item", 8, st.bold)
    p.text(470, y + 4, "Dollars", 8, st.bold, "right")
    p.text(570, y + 4, word, 8, st.bold, "right")
    y += 20
    for bn, f, v in _e_boxes(d):
        val = fmtv(st, f, v)
        p.text(42, y, lab.get(bn, f), 8.5, st.lab)
        if val:
            p.text(470, y, val, 9.5, st.val, "right")
        p.text(570, y, f"{word} {bn}", 8, st.lab, "right", gray=50)
        p.line(36, y + 13, 576, y + 13, 0.3, 170)
        y += 18
    p.text(36, y + 12, "Recipient record. Furnished to the Internal Revenue Service.", 6.8, st.body, gray=70)
    return [p]


def _h_party(p, st, x, y, who, party, tin_lab):
    p.text(x, y, who, 7.5, st.bold)
    p.text(x, y + 12, party["name"], 9.5, st.val)
    p.text(x, y + 25, party["addr1"] + ", " + party["addr2"], 8, st.val)
    if party.get("tin") and tin_lab:
        p.text(x, y + 38, f"{tin_lab}  {party['tin']}", 8, st.val)
    return y + 54


def numrow(d, V, st, rng, year):
    """Variant H (held, pass 8): parties stacked on the left under the title, the form code and year in a box at the
    right; then a table No. | Item | USD whose first column holds the box number ('No. 4' or '4')."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(36, 34, lab["title"], 11, st.bold)
    p.rect(456, 24, 576, 62, 0.8)
    p.text(516, 30, lab["code"], 12, st.bold, "center")
    p.text(516, 48, f"Tax year {year}", 8, st.lab, "center")
    y = _h_party(p, st, 36, 76, lab["payer_name"], d["payer"], lab.get("payer_tin"))
    y = _h_party(p, st, 36, y + 2, lab["rcpt_name"], d["recipient"], lab["rcpt_tin"]) + 6
    pre = rng.choice(["No. ", ""])
    p.line(36, y, 576, y, 1.0)
    p.text(40, y + 4, "No.", 8, st.bold)
    p.text(96, y + 4, "Item", 8, st.bold)
    p.text(572, y + 4, "USD", 8, st.bold, "right")
    p.line(36, y + 16, 576, y + 16, 0.6)
    y += 22
    for bn, f, v in _e_boxes(d):
        val = fmtv(st, f, v)
        p.text(40, y, f"{pre}{bn}", 8.5, st.lab)
        p.text(96, y, lab.get(bn, f), 8.5, st.lab)
        if val:
            p.text(572, y, val, 9.5, st.val, "right")
        y += 17
    p.line(36, y, 576, y, 0.6)
    p.text(36, y + 10, lab.get("copy", "") + ". A copy of this summary is filed with the IRS.", 6.8, st.body, gray=70)
    return [p]


def panel(d, V, st, rng, year):
    """Variant H (held, pass 8): two columns of panels; each panel's top line is '4) label', the value below it,
    right-aligned; the parties sit side by side in a box at the foot of the page."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(306, 30, lab["title"], 11.5, st.bold, "center")
    p.text(306, 46, f"{lab['code']}  |  {year}  |  {lab.get('copy', '')}", 8, st.lab, "center")
    y = 66
    boxes = _e_boxes(d)
    pw, ph = 264, 40
    for k, (bn, f, v) in enumerate(boxes):
        x0, y0 = 36 + (k % 2) * (pw + 12), y + (k // 2) * (ph + 6)
        p.rect(x0, y0, x0 + pw, y0 + ph, 0.5)
        p.text(x0 + 6, y0 + 5, f"{bn}) {lab.get(bn, f)}", 7.5, st.lab)
        val = fmtv(st, f, v)
        if val:
            p.text(x0 + pw - 8, y0 + 21, val, 10.5, st.val, "right")
    y += ((len(boxes) + 1) // 2) * (ph + 6) + 14
    p.rect(36, y, 576, y + 70, 0.8)
    _h_party(p, st, 44, y + 6, lab["payer_name"], d["payer"], lab.get("payer_tin"))
    _h_party(p, st, 314, y + 6, lab["rcpt_name"], d["recipient"], lab["rcpt_tin"])
    return [p]


def _i_party(p, st, x0, y0, x1, who, party, tin_lab):
    p.rect(x0, y0, x1, y0 + 62, 0.6)
    p.text(x0 + 6, y0 + 4, who, 7, st.lab, gray=50)
    p.text(x0 + 6, y0 + 16, party["name"], 9.5, st.val)
    p.text(x0 + 6, y0 + 29, party["addr1"], 8, st.val)
    p.text(x0 + 6, y0 + 39, party["addr2"], 8, st.val)
    if party.get("tin") and tin_lab:
        p.text(x0 + 6, y0 + 50, f"{tin_lab}: {party['tin']}", 7.5, st.val)


def suffix(d, V, st, rng, year):
    """Variant I (held, pass 9): title and 'Form CODE - YEAR' on one line, the parties side by side in boxes, then
    one row per box: the label with its box number after it in brackets ('Interest earned [1]'), the amount
    right-aligned, every other row shaded."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.text(36, 30, lab["title"], 11, st.bold)
    p.text(576, 30, f"Form {lab['code']} - {year}", 10, st.bold, "right")
    p.text(576, 44, lab.get("copy", ""), 7, st.lab, "right", gray=60)
    _i_party(p, st, 36, 58, 300, lab["payer_name"], d["payer"], lab.get("payer_tin"))
    _i_party(p, st, 312, 58, 576, lab["rcpt_name"], d["recipient"], lab["rcpt_tin"])
    y = 134
    br = rng.choice(["[{}]", "({})", "<{}>"])
    for k, (bn, f, v) in enumerate(_e_boxes(d)):
        if k % 2 == 0:
            p.rect(36, y - 3, 576, y + 13, 0, fill=235)
        p.text(42, y, f"{lab.get(bn, f)} " + br.format(bn), 8.5, st.lab)
        val = fmtv(st, f, v)
        if val:
            p.text(570, y, val, 9.5, st.val, "right")
        y += 16
    p.line(36, y + 2, 576, y + 2, 0.8)
    p.text(36, y + 10, "This record is also furnished to the Internal Revenue Service.", 6.8, st.body, gray=70)
    return [p]


def stub(d, V, st, rng, year):
    """Variant I (held, pass 9): a sidebar on the left with the title, code, year and both parties stacked; to its
    right, bands of four columns: 'Box 4' on top, the label (one or two lines) under it, the amount at the column
    foot."""
    lab = L.get(V["labels"], d["type"])
    p = Page()
    p.rect(36, 24, 196, 420, 0.8)
    for i, ln in enumerate(_wrap(lab["title"], 9.5, st.bold, 150)[:3]):
        p.text(44, 32 + i * 12, ln, 9.5, st.bold)
    p.text(44, 74, f"{lab['code']}   {year}", 11, st.bold)
    p.text(44, 92, lab.get("copy", ""), 6.8, st.lab, gray=60)
    for k, (who, party, tl) in enumerate(((lab["payer_name"], d["payer"], lab.get("payer_tin")),
                                          (lab["rcpt_name"], d["recipient"], lab["rcpt_tin"]))):
        y0 = 116 + k * 120
        p.text(44, y0, who, 7, st.lab, gray=50)
        p.text(44, y0 + 12, party["name"], 9, st.val)
        p.text(44, y0 + 25, party["addr1"], 7.5, st.val)
        p.text(44, y0 + 35, party["addr2"], 7.5, st.val)
        if party.get("tin") and tl:
            for i, ln in enumerate(_wrap(tl, 7, st.lab, 145)[:2]):
                p.text(44, y0 + 50 + i * 9, ln, 7, st.lab)
            p.text(44, y0 + 70, party["tin"], 9, st.val)
    boxes = _e_boxes(d)
    cw, bh = (576 - 206) / 4, 64
    for k, (bn, f, v) in enumerate(boxes):
        x0, y0 = 206 + (k % 4) * cw, 24 + (k // 4) * (bh + 8)
        p.rect(x0 + 1, y0, x0 + cw - 1, y0 + bh, 0.5)
        p.text(x0 + 5, y0 + 4, f"Box {bn}", 7, st.bold)
        for i, ln in enumerate(_wrap(lab.get(bn, f), 6.5, st.lab, cw - 10)[:2]):
            p.text(x0 + 5, y0 + 16 + i * 8, ln, 6.5, st.lab)
        val = fmtv(st, f, v)
        if val:
            p.text(x0 + cw - 6, y0 + bh - 16, val, 9.5, st.val, "right")
    return [p]


def f1095a(d, V, st, rng, year, mirror=False):
    lab = L.get(V["labels"], "1095-A")
    p = Page()
    y = header(p, st, lab, year, form_left=not mirror)
    w = (576 - 36) / 3
    cells = [(lab["mkt"], "MD"), (lab["pol"], d["policy"]), (lab["issuer"], d["payer"]["name"]),
             (lab["rcpt_name"], d["recipient"]["name"]), (lab["rcpt_tin"], d["recipient"]["tin"]),
             (lab["rcpt_addr"], d["recipient"]["addr1"])]
    for i, (l, v) in enumerate(cells):
        x0 = 36 + (i % 3) * w
        y0 = y + (i // 3) * 36
        _cell(p, st, x0, y0, x0 + w, y0 + 36, l, v, "right" if mirror else "under")
    y += 84
    p.text(36, y, lab["part3"], 9, st.bold)
    y += 14
    cx = [36, 170, 305, 440, 576]
    p.rect(36, y, 576, y + 30, 0.6)
    for j, key in enumerate(["colA", "colB", "colC"]):
        for i, ln in enumerate(_wrap(lab[key], 6.5, st.lab, 128)[:3]):
            p.text(cx[j + 1] + 4, y + 3 + i * 8, ln, 6.5, st.lab)
    y += 30
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
    for m, prem, slcsp, aptc in d["rows"]:
        p.rect(36, y, 576, y + 16, 0.4)
        p.text(40, y + 4, f"{20 + m} {months[m - 1]}", 8, st.lab)
        for j, v in enumerate([prem, slcsp, aptc]):
            if v:
                p.text(cx[j + 2] - 8, y + 4, f"{v:,.2f}", 9, st.val, "right")
        y += 16
    p.rect(36, y, 576, y + 18, 1.0)
    p.text(40, y + 5, lab["total"], 8.5, st.bold)
    vals = {f: v for f, _, v in d["boxes"]}
    for j, f in enumerate(["annual_premium", "annual_slcsp", "annual_aptc"]):
        p.text(cx[j + 2] - 8, y + 5, f"{float(vals[f]):,.2f}", 9, st.val, "right")
    return [p]


def instructions_page(st, lab, rng):
    p = Page()
    p.text(36, 40, f"Instructions for Recipient ({lab['code']})", 11, st.bold)
    y = 62
    txt = ("Recipient's taxpayer identification number (TIN). For your protection, this form may show only the last "
           "four digits of your TIN. However, the issuer has reported your complete TIN to the IRS. Account number. "
           "May show an account or other unique number the payer assigned to distinguish your account. Amounts shown "
           "may be subject to self-employment tax. Report the amounts on the appropriate schedule of your return. "
           "If you have questions, contact the payer at the telephone number shown on the front of this form.")
    for _ in range(2):
        for ln in _wrap(txt, 8, st.body, 540):
            p.text(36, y, ln, 8, st.body)
            y += 11
        y += 8
    return p


def render(d, V, rng, year):
    st = Style(V, rng)
    fam = rng.choice(V["families"])
    if d["type"] == "1095-A":
        pages = f1095a(d, V, st, rng, year, mirror=fam == "grid2")
        fam = "table"
    elif fam == "cards":
        pages = cards(d, V, st, rng, year)
    elif fam == "ledger":
        pages = ledger(d, V, st, rng, year)
    elif fam == "rlabel":
        pages = rlabel(d, V, st, rng, year)
    elif fam == "twocol":
        pages = twocol(d, V, st, rng, year)
    elif fam == "vtable":
        pages = vtable(d, V, st, rng, year)
    elif fam == "hstrip":
        pages = hstrip(d, V, st, rng, year)
    elif fam == "receipt":
        pages = receipt(d, V, st, rng, year)
    elif fam == "tiles":
        pages = tiles(d, V, st, rng, year)
    elif fam == "numrow":
        pages = numrow(d, V, st, rng, year)
    elif fam == "panel":
        pages = panel(d, V, st, rng, year)
    elif fam == "boxcol":
        pages = boxcol(d, V, st, rng, year)
    elif fam == "suffix":
        pages = suffix(d, V, st, rng, year)
    elif fam == "stub":
        pages = stub(d, V, st, rng, year)
    elif fam in ("grid", "grid2"):
        pages = grid(d, V, st, rng, year, mirror=fam == "grid2")
        if rng.random() < 0.25:
            pages.append(instructions_page(st, L.get(V["labels"], d["type"]), rng))
    else:
        pages = statement(d, V, st, rng, year, leaders=fam == "list2")
    return pages, {"family": fam, "label_font": st.lab, "value_font": st.val}
