"""Vendor-style layouts for W-2s and 1099s: the kind payroll services, brokerages and small-business bookkeeping tools
print instead of the official IRS form. Every layout here is invented for this generator (no vendor's design is
copied); they share only what any such print must carry: the box numbers, the parties and the amounts.

Two family sets, never mixed:
- set T (pass 12 held office, then the round-12 dev offices): a 4-up W-2 sheet, a 2-up W-2, a combined brokerage
  statement (1099-DIV / 1099-INT / 1099-B sections on one page) and a 1099-NEC / 1099-MISC from a small-business tool.
- set U (pass 13 held office only): a side-by-side 2-up W-2 with labels left of the values, an employee self-service
  W-2 print, a year-end brokerage tax package with a transactions table, a 3-up 1099-NEC / 1099-MISC sheet from an
  accounting suite, and a bank's interest statement.
- set V (pass 14 held office only, written before round-13 tuning): a W-2 tile summary (amount above its label), a
  one-column W-2 ledger with a masked SSN and the employer in the footer, a company's 1099-NEC / MISC letter, a
  two-column brokerage composite with a category summary, and a credit union's interest notice. Variant V mixes
  these with the T and U layouts.

The reader (taxintake/) never imports this module.
"""
from . import render as R

W, H = R.W, R.H
YEAR = 2025


# ---------------------------------------------------------------------------------------------------------- helpers
def _f(v, cur="", blank=""):
    """Money as printed: '' stays blank (or the vendor's zero), else 12,345.67 with an optional $."""
    if v in ("", None):
        return blank
    x = float(v)
    s = f"{abs(x):,.2f}"
    return f"-{cur}{s}" if x < 0 else f"{cur}{s}"


def _fit(text, size, font, width):
    """Shrink a label until it fits its cell (vendors use tiny type rather than wrap)."""
    while size > 4.2 and R.text_width(text, size, font) > width:
        size -= 0.3
    return size


def _box(d, k):
    return next((v for f, b, v in d["boxes"] if b == k), "")


def _cell(p, x0, y0, x1, y1, label, value="", st=None, align="right", lines=None, lw=0.6):
    st = st or {}
    p.rect(x0, y0, x1, y1, width=lw)
    if label:
        ls = _fit(label, st.get("lab", 5.6), st.get("labf", "lsans"), x1 - x0 - 4)
        p.text(x0 + 2, y0 + 1.5, label, ls, st.get("labf", "lsans"))
    vs, vf = st.get("val", 8), st.get("valf", "lmono")
    if lines:
        for i, ln in enumerate(lines):
            p.text(x0 + 4, y0 + 10 + i * (vs + 2), ln, _fit(ln, vs, vf, x1 - x0 - 8), vf)
    elif value != "":
        vs = _fit(value, vs, vf, x1 - x0 - 8)
        if align == "right":
            p.text(x1 - 4, y1 - vs - 3, value, vs, vf, align="right")
        else:
            p.text(x0 + 4, y1 - vs - 3, value, vs, vf)


def _style(rng, vals=("lmono", "cprime", "dmono", "plexmono", "lsans", "cousine"),
           labs=("lsans", "lnarrow", "dsans", "ptsans", "fira", "barlow")):
    return {"valf": rng.choice(vals), "labf": rng.choice(labs), "lab": rng.uniform(5.2, 6.0), "val": rng.uniform(7.4, 8.6),
            "cur": rng.choice(["", "", "$"])}


# ------------------------------------------------------------------------------------------------ set T: W-2 labels
W2_LAB_T = {
    "a": ["Employee's social security number", "Employee's SSN", "Employee SSA number"],
    "b": ["Employer identification number (EIN)", "Employer ID number (EIN)", "Employer's FED ID number"],
    "c": ["Employer's name, address, and ZIP code", "Employer name, address, ZIP"],
    "d": ["Control number", "Control no."],
    "e": ["Employee's name, address, and ZIP code", "Employee name and address"],
    "1": ["Wages, tips, other comp.", "Wages, tips, other compensation", "Wages/tips/other comp"],
    "2": ["Federal income tax withheld", "Fed. income tax w/h", "Federal tax withheld"],
    "3": ["Social security wages", "Soc. sec. wages", "SS wages"],
    "4": ["Social security tax withheld", "Soc. sec. tax w/h", "SS tax withheld"],
    "5": ["Medicare wages and tips", "Medicare wages & tips"],
    "6": ["Medicare tax withheld", "Medicare tax w/h"],
    "7": ["Social security tips", "SS tips"], "8": ["Allocated tips"],
    "10": ["Dependent care benefits", "Dep. care benefits"], "11": ["Nonqualified plans"],
    "12a": ["See instructions for box 12", "Code | Amount"], "12b": ["Code | Amount"],
    "13": ["Stat. emp. | Ret. plan | 3rd party sick"], "14": ["Other"],
    "15": ["State | Employer's state ID no.", "State / ID number"],
    "16": ["State wages, tips, etc.", "State wages"], "17": ["State income tax", "State inc. tax"],
    "18": ["Local wages, tips, etc.", "Local wages"], "19": ["Local income tax", "Local tax"], "20": ["Locality name"],
}
COPIES_T = ["Copy B  To Be Filed With Employee's FEDERAL Tax Return",
            "Copy C  For EMPLOYEE'S RECORDS",
            "Copy 2  To Be Filed With Employee's State, City, or Local Income Tax Return",
            "Copy 2  To Be Filed With Employee's State, City, or Local Income Tax Return"]


def _w2_vals(d, cur):
    v = {k: _f(_box(d, k), cur) for k in ("1", "2", "3", "4", "5", "6", "16", "17")}
    ex = {b: val for b, _, val in d["extra"]}
    v["12a"] = ex.get("12a", "")
    v["15"] = "MD  " + d["payer"]["tin"].replace("00-", "MD")[:9] if ex.get("15") else ""
    return v


def _w2_copy_4up(p, x0, y0, w, h, d, st, lab, copy, parties_left):
    v = _w2_vals(d, st["cur"])
    p.text(x0 + 2, y0, copy, _fit(copy, 5.4, st["labf"], w - 4), st["labf"])
    top, bot = y0 + 9, y0 + h - 16
    rh = (bot - top) / 10.0
    half = w / 2.0
    px = x0 if parties_left else x0 + half
    ax = x0 + half if parties_left else x0
    pr, er = d["payer"], d["recipient"]
    cells = [("a", 1, [er["tin"]]), ("b", 1, [pr["tin"]]), ("c", 3, [pr["name"], pr["addr1"], pr["addr2"]]),
             ("d", 1, [""]), ("e", 3, [er["name"], er["addr1"], er["addr2"]]), ("15", 1, [v["15"]])]
    r = 0
    for k, n, lines in cells:
        label = f"{k} {lab[k]}"
        if n == 1:
            _cell(p, px, top + r * rh, px + half, top + (r + 1) * rh, label, lines[0], st, align="left")
        else:
            _cell(p, px, top + r * rh, px + half, top + (r + n) * rh, label, st=st, lines=lines)
        r += n
    rows = [("1", "2"), ("3", "4"), ("5", "6"), ("7", "8"), ("10", "11"), ("12a", "13"), ("14", "12b"), ("16", "17"),
            ("18", "19"), ("20", None)]
    q = half / 2.0
    for i, (k1, k2) in enumerate(rows):
        for j, k in enumerate((k1, k2)):
            if k is None:
                p.rect(ax + j * q, top + i * rh, ax + (j + 1) * q, top + (i + 1) * rh, width=0.6)
                continue
            _cell(p, ax + j * q, top + i * rh, ax + (j + 1) * q, top + (i + 1) * rh, f"{k} {lab[k]}", v.get(k, ""), st,
                  align="left" if k == "12a" else "right")
    p.text(x0 + 2, bot + 3, f"Form W-2  Wage and Tax Statement  {YEAR}", 6.4, st["labf"] + ("-b" if st["labf"] in ("lsans", "dsans", "ptsans", "fira", "barlow") else ""))
    p.text(x0 + w - 2, bot + 4, "Dept. of the Treasury - IRS", 5.2, st["labf"], align="right")


def w2_4up(d, rng):
    st = _style(rng)
    st["lab"] = rng.uniform(4.8, 5.4)
    st["val"] = rng.uniform(6.8, 7.8)
    lab = {k: rng.choice(v) for k, v in W2_LAB_T.items()}
    parties_left = rng.random() < 0.6
    p = R.Page()
    m, g = 18, 10
    w, h = (W - 2 * m - g) / 2, (H - 2 * m - g) / 2
    for i, copy in enumerate(COPIES_T):
        x0 = m + (i % 2) * (w + g)
        y0 = m + (i // 2) * (h + g)
        _w2_copy_4up(p, x0, y0, w, h, d, st, lab, copy, parties_left)
    for x in range(int(m), int(W - m), 6):          # perforations between the copies
        p.line(x, m + h + g / 2, x + 3, m + h + g / 2, width=0.4, gray=120)
    for y in range(int(m), int(H - m), 6):
        p.line(m + w + g / 2, y, m + w + g / 2, y + 3, width=0.4, gray=120)
    return [p], {"family": "vendor-T", "layout": "w2-4up"}


def w2_2up(d, rng):
    st = _style(rng)
    lab = {k: rng.choice(v) for k, v in W2_LAB_T.items()}
    v = _w2_vals(d, st["cur"])
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 30
    w = W - 2 * m
    hh = (H - 2 * m - 24) / 2
    for half, copy in enumerate([COPIES_T[0], COPIES_T[1]]):
        y0 = m + half * (hh + 24)
        p.text(m, y0, copy, 6.2, st["labf"])
        p.text(W - m, y0, f"{YEAR}  W-2", 9, st["valf"], align="right")
        top = y0 + 12
        rh = (hh - 30) / 8.0
        third = w / 3.0
        for j, k in enumerate(("a", "b", "d")):
            val = er["tin"] if k == "a" else pr["tin"] if k == "b" else ""
            _cell(p, m + j * third, top, m + (j + 1) * third, top + rh, f"{k} {lab[k]}", val, st, align="left")
        lw = w * 0.46
        _cell(p, m, top + rh, m + lw, top + 4 * rh, f"c {lab['c']}", st=st, lines=[pr["name"], pr["addr1"], pr["addr2"]])
        _cell(p, m, top + 4 * rh, m + lw, top + 7 * rh, f"e {lab['e']}", st=st, lines=[er["name"], er["addr1"], er["addr2"]])
        cw = (w - lw) / 2
        rows = [("1", "2"), ("3", "4"), ("5", "6"), ("7", "8"), ("10", "11"), ("12a", "14")]
        for i, (k1, k2) in enumerate(rows):
            for j, k in enumerate((k1, k2)):
                _cell(p, m + lw + j * cw, top + (i + 1) * rh, m + lw + (j + 1) * cw, top + (i + 2) * rh, f"{k} {lab[k]}",
                      v.get(k, ""), st, align="left" if k in ("12a", "14") else "right")
        bw = w / 6.0
        for j, k in enumerate(("15", "16", "17", "18", "19", "20")):
            _cell(p, m + j * bw, top + 7 * rh, m + (j + 1) * bw, top + 8 * rh, f"{k} {lab[k]}", v.get(k, ""), st,
                  align="left" if k == "15" else "right")
        p.text(m, top + 8 * rh + 3, f"Form W-2 Wage and Tax Statement {YEAR}   OMB No. 1545-0008", 6, st["labf"])
    yy = m + hh + 12
    for x in range(m, W - m, 7):
        p.line(x, yy, x + 4, yy, width=0.5, gray=110)
    p.text(W / 2, yy - 8, "Fold and detach along perforation", 5.5, st["labf"], align="center")
    return [p], {"family": "vendor-T", "layout": "w2-2up"}


# ---------------------------------------------------------------------------------- set T: combined broker statement
DIV_LINES = [("1a", "Total ordinary dividends", "ordinary_div"), ("1b", "Qualified dividends", "qualified_div"),
             ("2a", "Total capital gain distributions", "cap_gain_dist"), ("2b", "Unrecap. Sec. 1250 gain", None),
             ("3", "Nondividend distributions", None), ("4", "Federal income tax withheld", "fed_withheld"),
             ("5", "Section 199A dividends", None), ("7", "Foreign tax paid", None)]
INT_LINES = [("1", "Interest income", "interest"), ("2", "Early withdrawal penalty", None),
             ("3", "Interest on U.S. Savings Bonds & Treasury obligations", "savings_bond_interest"),
             ("4", "Federal income tax withheld", "fed_withheld"), ("8", "Tax-exempt interest", None)]


def _vals(d):
    return {f: v for f, _, v in d["boxes"]}


def _leader_rows(p, x0, y, x1, rows, vals, st, zero):
    for bx, text, fid in rows:
        v = _f(vals.get(fid, ""), st["cur"], blank=zero) if fid else zero
        lab = f"{bx}- {text}" if st["dash"] else f"{bx}  {text}"
        p.text(x0, y, lab, st["row"], st["labf"])
        tw = R.text_width(lab, st["row"], st["labf"])
        dots = "." * max(3, int((x1 - x0 - tw - 70) / max(1.5, R.text_width(".", st["row"], st["labf"]))))
        p.text(x0 + tw + 3, y, dots, st["row"], st["labf"], gray=90)
        p.text(x1, y, v, st["row"] + 0.6, st["valf"], align="right")
        y += st["row"] + 4.2
    return y


def broker_comp(d, parts, rng):
    """d is the first form of the statement; parts the other forms (same payer, same recipient)."""
    st = _style(rng, vals=("lmono", "dmono", "plexmono", "lsans", "ptsans"), labs=("lsans", "ptsans", "fira", "dsans"))
    st["row"] = rng.uniform(7.0, 8.0)
    st["dash"] = rng.random() < 0.5
    zero = rng.choice(["0.00", "0.00", ""])
    forms = {x["type"]: x for x in [d] + parts}
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 34
    title = rng.choice([f"{YEAR} Consolidated Form 1099", f"{YEAR} Tax Information Statement", f"Tax Reporting Statement {YEAR}"])
    p.text(m, 30, pr["name"], 13, st["labf"] + ("-b" if st["labf"] in ("lsans", "ptsans", "fira", "dsans") else ""))
    p.text(W - m, 30, title, 11, st["labf"], align="right")
    acct = f"Account {rng.randint(100, 999)}-{rng.randint(10000, 99999)}"
    p.text(W - m, 46, acct, 8, st["valf"], align="right")
    p.text(m, 50, pr["addr1"], 7.5, st["labf"])
    p.text(m, 60, pr["addr2"], 7.5, st["labf"])
    p.text(m, 76, f"PAYER'S TIN: {pr['tin']}", 8, st["valf"])
    p.text(W / 2 + 20, 76, f"RECIPIENT'S TIN: {er['tin']}", 8, st["valf"])
    p.rect(W / 2 + 14, 90, W - m, 140, width=0.6)
    p.text(W / 2 + 20, 94, "RECIPIENT", 6, st["labf"])
    for i, ln in enumerate([er["name"], er["addr1"], er["addr2"]]):
        p.text(W / 2 + 22, 104 + i * 11, ln, 8.5, st["valf"])
    p.text(m, 100, "This is important tax information and is being furnished", 6.5, st["labf"])
    p.text(m, 109, "to the Internal Revenue Service. Copy B for Recipient.", 6.5, st["labf"])
    y = 156
    order = [t for t in ("1099-DIV", "1099-INT", "1099-B") if t in forms]
    hb = "-b" if st["labf"] in ("lsans", "ptsans", "fira", "dsans") else ""
    for t in order:
        x = forms[t]
        vals = _vals(x)
        head = {"1099-DIV": f"{YEAR} 1099-DIV  Dividends and Distributions", "1099-INT": f"{YEAR} 1099-INT  Interest Income",
                "1099-B": f"{YEAR} 1099-B  Proceeds From Broker and Barter Exchange Transactions"}[t]
        omb = {"1099-DIV": "OMB No. 1545-0110", "1099-INT": "OMB No. 1545-0112", "1099-B": "OMB No. 1545-0715"}[t]
        p.rect(m, y - 3, W - m, y + 11, width=0, fill=225)
        p.text(m + 3, y - 1, head, 8.5, st["labf"] + hb)
        p.text(W - m - 3, y, omb, 6.5, st["labf"], align="right")
        y += 18
        if t == "1099-DIV":
            y = _leader_rows(p, m + 6, y, W - m - 6, DIV_LINES, vals, st, zero)
        elif t == "1099-INT":
            y = _leader_rows(p, m + 6, y, W - m - 6, INT_LINES, vals, st, zero)
        else:
            cols = ["Term", "Proceeds (1d)", "Cost basis (1e)", "Market discount", "Wash sale loss", "Gain or loss"]
            cx = [m + 6, m + 150, m + 245, m + 330, m + 410, W - m - 6]
            for c, xx in zip(cols, cx):
                p.text(xx, y, c, 6.6, st["labf"] + hb, align="left" if c == "Term" else "right")
            y += 12
            proc, basis = float(vals["proceeds"]), float(vals["cost_basis"])
            short = next((v for _, f, v in x["extra"] if f == "term"), "Short-term").startswith("Short")
            rows = [("Short-term, basis reported (A)", proc, basis) if short else ("Short-term, basis reported (A)", 0.0, 0.0),
                    ("Long-term, basis reported (D)", proc, basis) if not short else ("Long-term, basis reported (D)", 0.0, 0.0)]
            for name, a, b_ in rows + [("Total", proc, basis)]:
                p.text(cx[0], y, name, st["row"], st["labf"] + (hb if name == "Total" else ""))
                for xx, val in zip(cx[1:], [a, b_, 0.0, 0.0, round(a - b_, 2)]):
                    p.text(xx, y, _f(f"{val:.2f}", st["cur"], blank=zero) if val else "0.00", st["row"], st["valf"], align="right")
                y += st["row"] + 5
            p.text(m + 6, y, "Federal income tax withheld (4) ... " + (_f(vals.get("fed_withheld", ""), st["cur"], blank=zero) or "0.00"),
                   st["row"], st["labf"])
            y += st["row"] + 5
        y += 12
    p.text(m, H - 40, "Retain this statement for your records. Amounts may be adjusted by later corrected statements.", 6.2, st["labf"])
    return [p], {"family": "vendor-T", "layout": "broker-comp-" + "".join(t[-1].lower() if t != "1099-INT" else "i" for t in order)}


# ------------------------------------------------------------------------------ set T: small-business tool 1099s
TOOLS_T = ["LedgerLoom", "Tallyfield Books", "Copperline Accounts", "Brightledger"]


def smb_1099(d, rng):
    st = _style(rng, vals=("lsans", "ptsans", "dsans", "fira", "lmono"), labs=("lsans", "ptsans", "dsans", "fira"))
    hb = "-b" if st["labf"] in ("lsans", "ptsans", "dsans", "fira") else ""
    t = d["type"]
    pr, er = d["payer"], d["recipient"]
    tool = rng.choice(TOOLS_T)
    p = R.Page()
    m = 40
    title = {"1099-NEC": "Nonemployee Compensation", "1099-MISC": "Miscellaneous Information"}[t]
    p.text(m, 36, f"Form {t}", 16, st["labf"] + hb)
    p.text(m + R.text_width(f"Form {t}", 16, st["labf"] + hb) + 14, 40, title, 11, st["labf"])
    p.text(W - m, 36, f"Tax Year {YEAR}", 10, st["labf"], align="right")
    p.text(W - m, 50, "Copy B - For Recipient", 7.5, st["labf"], align="right")
    p.line(m, 66, W - m, 66, width=1.2)
    bw = (W - 2 * m - 16) / 2
    tinlab_p = rng.choice(["TIN", "Federal ID", "Payer TIN"])
    tinlab_r = rng.choice(["TIN", "Taxpayer ID", "Recipient TIN"])
    for i, (head, party, tl) in enumerate([("PAYER", pr, tinlab_p), ("RECIPIENT", er, tinlab_r)]):
        x0 = m + i * (bw + 16)
        p.rect(x0, 78, x0 + bw, 160, width=0.7)
        p.text(x0 + 6, 82, head, 7, st["labf"] + hb)
        p.text(x0 + 6, 96, party["name"], 9.5, st["valf"])
        p.text(x0 + 6, 110, party["addr1"], 8.5, st["valf"])
        p.text(x0 + 6, 122, party["addr2"], 8.5, st["valf"])
        p.text(x0 + 6, 140, f"{tl}: {party['tin']}", 8.5, st["valf"])
    rows = {"1099-NEC": [("1", "Nonemployee compensation", "nonemployee_comp"), ("2", "Payer made direct sales totaling $5,000 or more", None),
                         ("4", "Federal income tax withheld", "fed_withheld"), ("5", "State tax withheld", None),
                         ("6", "State / Payer's state no.", None), ("7", "State income", None)],
            "1099-MISC": [("1", "Rents", "rents"), ("2", "Royalties", None), ("3", "Other income", "other_income"),
                          ("4", "Federal income tax withheld", "fed_withheld"), ("6", "Medical and health care payments", None),
                          ("10", "Gross proceeds paid to an attorney", None), ("16", "State tax withheld", None)]}[t]
    vals = _vals(d)
    y = 182
    p.rect(m, y, W - m, y + 16, width=0, fill=230)
    p.text(m + 6, y + 4, "Box", 7.5, st["labf"] + hb)
    p.text(m + 50, y + 4, "Description", 7.5, st["labf"] + hb)
    p.text(W - m - 6, y + 4, "Amount", 7.5, st["labf"] + hb, align="right")
    y += 20
    zero = rng.choice(["$0.00", "0.00", ""])
    for bx, text, fid in rows:
        v = _f(vals.get(fid, ""), "$" if zero.startswith("$") else st["cur"], blank=zero) if fid else ("" if bx == "2" else zero)
        p.text(m + 8, y, bx, 9, st["valf"])
        p.text(m + 50, y, text, 9, st["labf"])
        p.text(W - m - 6, y, v, 9.5, st["valf"], align="right")
        p.line(m, y + 15, W - m, y + 15, width=0.3, gray=150)
        y += 20
    p.text(m, y + 16, f"Account number: {rng.randint(1000, 9999)}-{rng.randint(100, 999)}", 8, st["labf"])
    p.text(m, H - 70, "This is important tax information and is being furnished to the IRS. If you are required to file a",
           6.5, st["labf"])
    p.text(m, H - 61, "return, a negligence penalty or other sanction may be imposed on you if this income is taxable.", 6.5, st["labf"])
    p.text(m, H - 44, f"Prepared with {tool}", 6.5, st["labf"], gray=90)
    return [p], {"family": "vendor-T", "layout": f"smb-{t[-4:].lower().strip('-')}"}


# ======================================================================== set U (held for pass 13 only)
W2_LAB_U = {
    "a": ["Employee SSN", "Social security no."], "b": ["Employer FEIN", "Employer federal ID"],
    "c": ["Employer", "Employer name/address"], "e": ["Employee", "Employee name/address"],
    "1": ["Gross taxable wages", "Taxable wages, tips & other comp", "Federal taxable wages"],
    "2": ["Federal withholding", "Federal income tax", "Fed tax withheld"],
    "3": ["FICA wages", "Social security taxable wages"], "4": ["FICA tax", "Social security tax"],
    "5": ["Medicare taxable wages", "Medicare wages"], "6": ["Medicare tax", "Medicare withholding"],
    "16": ["State taxable wages", "State wages"], "17": ["State withholding", "State income tax"],
    "12a": ["Box 12 codes"], "15": ["State / ID"],
}


def w2_side(d, rng):
    """Two copies side by side, every box a row: box number, label, amount on one line."""
    st = _style(rng)
    lab = {k: rng.choice(v) for k, v in W2_LAB_U.items()}
    v = _w2_vals(d, st["cur"])
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m, g = 22, 14
    cw = (W - 2 * m - g) / 2
    for i, copy in enumerate(["Copy B - Federal", "Copy C - Employee records"]):
        x0 = m + i * (cw + g)
        y = 30
        p.text(x0, y, f"W-2 {YEAR}  {copy}", 8, st["labf"])
        y += 16
        for k, val in (("a", er["tin"]), ("b", pr["tin"])):
            p.text(x0, y, f"{k}  {lab[k]}", st["lab"] + 1, st["labf"])
            p.text(x0 + cw, y, val, st["val"], st["valf"], align="right")
            y += 15
        for k, party in (("c", pr), ("e", er)):
            p.text(x0, y, f"{k}  {lab[k]}", st["lab"] + 1, st["labf"])
            y += 10
            for ln in (party["name"], party["addr1"], party["addr2"]):
                p.text(x0 + 10, y, ln, st["val"], st["valf"])
                y += st["val"] + 3
            y += 6
        p.line(x0, y, x0 + cw, y, width=0.6)
        y += 6
        for k in ("1", "2", "3", "4", "5", "6", "12a", "15", "16", "17"):
            p.text(x0, y, f"{k:>3}  {lab[k]}", st["lab"] + 1.2, st["labf"])
            p.text(x0 + cw, y, v.get(k, ""), st["val"], st["valf"], align="right")
            p.line(x0, y + 13, x0 + cw, y + 13, width=0.25, gray=160)
            y += 18
    for yy in range(m, H - m, 7):
        p.line(W / 2, yy, W / 2, yy + 4, width=0.4, gray=120)
    return [p], {"family": "vendor-U", "layout": "w2-side"}


def w2_portal(d, rng):
    """An employee self-service year-end print: masked SSN, Box | Description | Amount table in two columns."""
    st = _style(rng, vals=("lsans", "ptsans", "fira", "dsans"), labs=("lsans", "ptsans", "fira", "dsans"))
    lab = {k: rng.choice(v) for k, v in W2_LAB_U.items()}
    d["recipient"]["tin"] = "XXX-XX-" + d["recipient"]["tin"][-4:]
    v = _w2_vals(d, st["cur"])
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 40
    p.text(m, 34, "Employee Self Service", 9, st["labf"], gray=80)
    p.text(m, 48, f"Year-End Statement (Form W-2) - {YEAR}", 14, st["labf"])
    p.line(m, 70, W - m, 70, width=1)
    p.text(m, 82, f"Employer: {pr['name']}", 9, st["valf"])
    p.text(m, 94, f"{pr['addr1']}, {pr['addr2']}", 8, st["valf"])
    p.text(m, 108, f"{lab['b']}: {pr['tin']}", 9, st["valf"])
    p.text(W / 2 + 10, 82, f"Employee: {er['name']}", 9, st["valf"])
    p.text(W / 2 + 10, 94, f"{er['addr1']}, {er['addr2']}", 8, st["valf"])
    p.text(W / 2 + 10, 108, f"{lab['a']}: {er['tin']}", 9, st["valf"])
    y0 = 136
    colw = (W - 2 * m - 20) / 2
    keys = ["1", "2", "3", "4", "5", "6", "12a", "15", "16", "17"]
    for c in range(2):
        x0 = m + c * (colw + 20)
        p.rect(x0, y0, x0 + colw, y0 + 14, width=0, fill=228)
        p.text(x0 + 4, y0 + 3, "Box", 7.5, st["labf"])
        p.text(x0 + 30, y0 + 3, "Description", 7.5, st["labf"])
        p.text(x0 + colw - 4, y0 + 3, "Amount", 7.5, st["labf"], align="right")
        for i, k in enumerate(keys[c * 5:(c + 1) * 5]):
            y = y0 + 20 + i * 18
            p.text(x0 + 4, y, k, 8.5, st["valf"])
            p.text(x0 + 30, y, lab[k], 8, st["labf"])
            p.text(x0 + colw - 4, y, v.get(k, ""), 8.5, st["valf"], align="right")
    p.text(m, H - 60, "This statement is provided for your records. The official W-2 was also mailed to your address.", 7, st["labf"])
    return [p], {"family": "vendor-U", "layout": "w2-portal"}


def broker_comp2(d, parts, rng):
    """A year-end tax package: summary panels (box number in a right-hand column) and a transactions table for 1099-B."""
    st = _style(rng, vals=("lmono", "plexmono", "lsans", "ptsans"), labs=("lsans", "ptsans", "fira"))
    forms = {x["type"]: x for x in [d] + parts}
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 32
    p.text(m, 28, f"Year-End Tax Package {YEAR}", 14, st["labf"])
    p.text(m, 46, f"{pr['name']}  |  {pr['addr1']}, {pr['addr2']}", 7.5, st["labf"])
    p.text(m, 58, f"Payer's Federal ID No. {pr['tin']}", 7.5, st["valf"])
    p.text(W - m, 28, er["name"], 9, st["valf"], align="right")
    p.text(W - m, 40, er["addr1"], 7.5, st["valf"], align="right")
    p.text(W - m, 50, er["addr2"], 7.5, st["valf"], align="right")
    p.text(W - m, 62, f"Taxpayer ID {er['tin']}", 7.5, st["valf"], align="right")
    y = 84
    for t in [t for t in ("1099-INT", "1099-DIV", "1099-B") if t in forms]:
        vals = _vals(forms[t])
        p.line(m, y, W - m, y, width=1.0)
        p.text(m, y + 4, {"1099-INT": "Interest Income - Form 1099-INT", "1099-DIV": "Dividends and Distributions - Form 1099-DIV",
                          "1099-B": "Proceeds from Broker Transactions - Form 1099-B"}[t], 9, st["labf"])
        y += 20
        if t in ("1099-INT", "1099-DIV"):
            rows = INT_LINES if t == "1099-INT" else DIV_LINES
            for bx, text, fid in rows:
                p.text(m + 4, y, text, 7.5, st["labf"])
                p.text(W - m - 110, y, f"Box {bx}", 7, st["labf"], gray=70)
                p.text(W - m - 4, y, _f(vals.get(fid, ""), "$", blank="$0.00") if fid else "$0.00", 8, st["valf"], align="right")
                y += 12
        else:
            proc, basis = float(vals["proceeds"]), float(vals["cost_basis"])
            n = rng.randint(2, 4)
            cuts = sorted(rng.uniform(0.15, 0.85) for _ in range(n - 1))
            shares = [b - a for a, b in zip([0] + cuts, cuts + [1])]
            ps = [round(proc * s, 2) for s in shares]
            ps[-1] = round(proc - sum(ps[:-1]), 2)
            bs = [round(basis * s, 2) for s in shares]
            bs[-1] = round(basis - sum(bs[:-1]), 2)
            hdr = ["Description", "Acquired", "Sold", "Proceeds", "Cost basis", "Gain/loss"]
            cx = [m + 4, m + 210, m + 270, m + 380, m + 465, W - m - 4]
            for c, xx in zip(hdr, cx):
                p.text(xx, y, c, 7, st["labf"], align="left" if c in ("Description", "Acquired", "Sold") else "right")
            y += 12
            for k in range(n):
                desc = f"{rng.randint(5, 400)} SH {rng.choice(['HARBOR INDEX FD', 'NORTHGATE GROWTH', 'TIDEMARK BOND ETF', 'CEDAR VALUE TR'])}"
                cells = [desc, f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(2015, 2024)}",
                         f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/2025", _f(f"{ps[k]:.2f}"), _f(f"{bs[k]:.2f}"),
                         _f(f"{ps[k] - bs[k]:.2f}")]
                for c, xx, i in zip(cells, cx, range(6)):
                    p.text(xx, y, c, 7.2, st["valf"], align="left" if i < 3 else "right")
                y += 11
            p.line(m + 300, y, W - m, y, width=0.5)
            y += 3
            p.text(m + 4, y, "Totals (Box 1d proceeds / Box 1e cost basis)", 7.5, st["labf"])
            for c, xx in zip([_f(f"{proc:.2f}"), _f(f"{basis:.2f}"), _f(f"{proc - basis:.2f}")], cx[3:]):
                p.text(xx, y, c, 7.8, st["valf"], align="right")
            y += 14
        y += 10
    return [p], {"family": "vendor-U", "layout": "broker-comp2"}


def acct_3up(d, rng):
    """Three copies of a 1099-NEC or 1099-MISC on one sheet; amounts on the left, parties on the right."""
    st = _style(rng)
    t = d["type"]
    pr, er = d["payer"], d["recipient"]
    vals = _vals(d)
    p = R.Page()
    m, g = 20, 10
    h = (H - 2 * m - 2 * g) / 3
    w = W - 2 * m
    boxes = {"1099-NEC": [("1", "Nonemployee comp", "nonemployee_comp"), ("4", "Federal tax withheld", "fed_withheld"),
                          ("5", "State tax withheld", None), ("7", "State income", None)],
             "1099-MISC": [("1", "Rents", "rents"), ("2", "Royalties", None), ("3", "Other income", "other_income"),
                           ("4", "Federal tax withheld", "fed_withheld")]}[t]
    for i, copy in enumerate(["Copy B For Recipient", "Copy 2 To be filed with recipient's state income tax return",
                              "Copy C For Payer"]):
        y0 = m + i * (h + g)
        p.text(m, y0, f"{t}  {YEAR}  {copy}", 6.5, st["labf"])
        top = y0 + 10
        aw = w * 0.38
        rh = (h - 14) / len(boxes)
        for j, (bx, text, fid) in enumerate(boxes):
            _cell(p, m, top + j * rh, m + aw, top + (j + 1) * rh, f"{bx} {text}", _f(vals.get(fid, ""), st["cur"]) if fid else "", st)
        bx0 = m + aw
        ph = (h - 14) / 2
        _cell(p, bx0, top, m + w, top + ph, "PAYER'S name, address, TIN", st=st,
              lines=[pr["name"], pr["addr1"] + ", " + pr["addr2"], "TIN " + pr["tin"]])
        _cell(p, bx0, top + ph, m + w, top + 2 * ph, "RECIPIENT'S name, address, TIN", st=st,
              lines=[er["name"], er["addr1"] + ", " + er["addr2"], "TIN " + er["tin"]])
    return [p], {"family": "vendor-U", "layout": f"acct3-{t[-4:].lower().strip('-')}"}


def bank_int(d, rng):
    """A bank's interest statement: a letter-style page with the 1099-INT figures in a short list."""
    st = _style(rng, vals=("lsans", "ptsans", "lserif", "dserif"), labs=("lsans", "ptsans", "lserif", "dserif"))
    pr, er = d["payer"], d["recipient"]
    vals = _vals(d)
    p = R.Page()
    m = 54
    p.text(m, 40, pr["name"], 15, st["labf"])
    p.text(m, 60, f"{pr['addr1']}  {pr['addr2']}", 8, st["labf"])
    p.text(W - m, 40, f"Interest Income Statement {YEAR}", 10, st["labf"], align="right")
    p.text(W - m, 54, "Form 1099-INT (Copy B for Recipient)", 7.5, st["labf"], align="right")
    for i, ln in enumerate([er["name"], er["addr1"], er["addr2"]]):
        p.text(m, 110 + i * 13, ln, 10, st["valf"])
    p.text(m, 170, f"Recipient's identification number: {er['tin']}", 9, st["valf"])
    p.text(m, 184, f"Payer's federal identification number: {pr['tin']}", 9, st["valf"])
    p.text(m, 214, "The interest we paid or credited to your accounts during the year is shown below.", 9, st["labf"])
    y = 240
    for bx, text, fid in INT_LINES:
        p.text(m + 10, y, f"{text} (Box {bx})", 9.5, st["labf"])
        p.text(W - m - 10, y, _f(vals.get(fid, ""), "$", blank="$0.00") if fid else "$0.00", 10, st["valf"], align="right")
        y += 20
    p.text(m, y + 20, "Keep this statement with your tax records.", 8, st["labf"])
    return [p], {"family": "vendor-U", "layout": "bank-int"}


# ======================================================================== set V (held for pass 14 only)
# Written 2026-11-21 before any round-13 tuning; generated only by the pass-14 held script.
W2_LAB_V = {
    "1": ["Wages, tips, other compensation", "Federal wages", "Taxable compensation"],
    "2": ["Federal income tax withheld", "Federal tax", "FIT withheld"],
    "3": ["Social security wages", "OASDI wages"], "4": ["Social security tax withheld", "OASDI tax"],
    "5": ["Medicare wages and tips", "Medicare wages"], "6": ["Medicare tax withheld", "Medicare tax"],
    "16": ["State wages, tips, etc.", "State wages"], "17": ["State income tax", "SIT withheld"],
}


def w2_tiles(d, rng):
    """A payroll provider's W-2 summary: employer letterhead centred, employee in an envelope window, each box a tile
    with the amount large on top and the box number and label small underneath."""
    st = _style(rng, vals=("lsans", "ptsans", "fira", "dsans", "plexmono"), labs=("lsans", "ptsans", "fira", "barlow"))
    lab = {k: rng.choice(v) for k, v in W2_LAB_V.items()}
    v = _w2_vals(d, st["cur"])
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 44
    p.text(W / 2, 34, pr["name"].upper(), 13, st["labf"], align="center")
    p.text(W / 2, 52, f"{pr['addr1']}  -  {pr['addr2']}", 7.5, st["labf"], align="center")
    p.text(W / 2, 64, f"Federal EIN {pr['tin']}", 7.5, st["valf"], align="center")
    p.rect(m, 92, m + 230, 150, width=0.4)
    for i, ln in enumerate([er["name"], er["addr1"], er["addr2"]]):
        p.text(m + 10, 100 + i * 13, ln, 9.5, st["valf"])
    p.text(W - m, 100, f"Form W-2 Summary {YEAR}", 11, st["labf"], align="right")
    p.text(W - m, 116, f"SSN {er['tin']}", 8.5, st["valf"], align="right")
    keys = ["1", "2", "3", "4", "5", "6", "16", "17"]
    cols, tw, th, g = 4, (W - 2 * m - 3 * 10) / 4, 54, 10
    for i, k in enumerate(keys):
        x0, y0 = m + (i % cols) * (tw + g), 180 + (i // cols) * (th + g)
        p.rect(x0, y0, x0 + tw, y0 + th, width=0.5)
        p.text(x0 + tw - 6, y0 + 10, v.get(k, "") or "0.00", 11, st["valf"], align="right")
        p.text(x0 + 6, y0 + th - 18, f"Box {k}", 6, st["labf"], gray=70)
        p.text(x0 + 6, y0 + th - 10, lab[k], _fit(lab[k], 6.2, st["labf"], tw - 12), st["labf"])
    p.text(m, 330, "Keep this summary. Copies B, C and 2 of your Form W-2 follow on the next pages if printed.", 7, st["labf"])
    return [p], {"family": "vendor-V", "layout": "w2-tiles"}


def w2_ledger(d, rng):
    """A one-column W-2 print: employee and masked SSN at the top, a ledger of boxes with box numbers at the right
    margin, the employer in a footer block."""
    st = _style(rng)
    lab = {k: rng.choice(v) for k, v in W2_LAB_V.items()}
    d["recipient"]["tin"] = "***-**-" + d["recipient"]["tin"][-4:]
    v = _w2_vals(d, st["cur"])
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 50
    p.text(m, 36, f"Wage and Tax Statement {YEAR}", 12, st["labf"])
    p.text(m, 56, f"Prepared for: {er['name']}", 9, st["valf"])
    p.text(m, 68, f"{er['addr1']}, {er['addr2']}", 8, st["valf"])
    p.text(W - m, 56, f"Employee SSN: {er['tin']}", 9, st["valf"], align="right")
    y = 100
    p.line(m, y - 6, W - m, y - 6, width=0.8)
    for k in ["1", "2", "3", "4", "5", "6", "16", "17"]:
        p.text(m, y, lab[k], 8.5, st["labf"])
        p.text(W - m - 60, y, v.get(k, ""), 8.5, st["valf"], align="right")
        p.text(W - m, y, f"[{k}]", 7, st["labf"], align="right", gray=80)
        y += 17
    p.line(m, y, W - m, y, width=0.8)
    y += 16
    p.text(m, y, "Issued by", 7, st["labf"], gray=80)
    p.text(m, y + 11, pr["name"], 9, st["valf"])
    p.text(m, y + 23, f"{pr['addr1']}, {pr['addr2']}", 8, st["valf"])
    p.text(m, y + 35, f"Employer identification number {pr['tin']}", 8, st["valf"])
    return [p], {"family": "vendor-V", "layout": "w2-ledger"}


def nec_letter(d, rng):
    """A small company's letter to a contractor or landlord with the 1099 figures in a short table."""
    st = _style(rng, vals=("lserif", "dserif", "lsans", "ptsans"), labs=("lserif", "dserif", "lsans", "ptsans"))
    t = d["type"]
    pr, er = d["payer"], d["recipient"]
    vals = _vals(d)
    p = R.Page()
    m = 60
    p.text(W / 2, 40, pr["name"], 14, st["labf"], align="center")
    p.text(W / 2, 58, f"{pr['addr1']} | {pr['addr2']} | TIN {pr['tin']}", 7.5, st["labf"], align="center")
    p.line(m, 72, W - m, 72, width=0.6)
    p.text(m, 100, "January 26, 2026", 9, st["labf"])
    for i, ln in enumerate([er["name"], er["addr1"], er["addr2"]]):
        p.text(m, 124 + i * 12, ln, 9.5, st["valf"])
    first = er["name"].split()[0]
    p.text(m, 176, f"Dear {first},", 9.5, st["labf"])
    p.text(m, 194, f"Enclosed is your Form {t} for {YEAR}. The amounts we reported to the IRS are:", 9.5, st["labf"])
    rows = {"1099-NEC": [("1", "Nonemployee compensation", "nonemployee_comp"), ("4", "Federal income tax withheld", "fed_withheld")],
            "1099-MISC": [("1", "Rents", "rents"), ("3", "Other income", "other_income"),
                          ("4", "Federal income tax withheld", "fed_withheld")]}[t]
    y = 222
    for bx, text, fid in rows:
        p.text(m + 20, y, f"Box {bx}  {text}", 9.5, st["labf"])
        p.text(W - m - 20, y, _f(vals.get(fid, ""), "$", blank="$0.00"), 9.5, st["valf"], align="right")
        y += 16
    p.text(m, y + 14, f"Your taxpayer identification number on file: {er['tin']}", 9, st["labf"])
    p.text(m, y + 50, "Sincerely,", 9.5, st["labf"])
    p.text(m, y + 80, "Accounts Payable", 9.5, st["labf"])
    return [p], {"family": "vendor-V", "layout": f"letter-{t[-4:].lower().strip('-')}"}


def broker_comp3(d, parts, rng):
    """A brokerage statement in two columns: the payer in a header band, 1099-DIV left and 1099-INT right, then a
    1099-B summary by reporting category with a Total row."""
    st = _style(rng, vals=("lsans", "ptsans", "plexmono", "dmono"), labs=("lsans", "ptsans", "barlow", "fira"))
    forms = {x["type"]: x for x in [d] + parts}
    pr, er = d["payer"], d["recipient"]
    p = R.Page()
    m = 30
    p.rect(m, 22, W - m, 62, width=0, fill=215)
    p.text(m + 8, 28, pr["name"].upper(), 12, st["labf"])
    p.text(m + 8, 46, f"{pr['addr1']}, {pr['addr2']}   Payer TIN {pr['tin']}", 7.5, st["labf"])
    p.text(W - m - 8, 30, f"{YEAR} Form 1099 Composite", 10, st["labf"], align="right")
    p.text(m, 76, er["name"], 9, st["valf"])
    p.text(m, 88, f"{er['addr1']}, {er['addr2']}", 7.5, st["valf"])
    p.text(W - m, 76, f"Recipient TIN {er['tin']}", 8, st["valf"], align="right")
    colw = (W - 2 * m - 16) / 2
    y0 = 112
    for c, t in enumerate(("1099-DIV", "1099-INT")):
        if t not in forms:
            continue
        x0 = m + c * (colw + 16)
        vals = _vals(forms[t])
        p.line(x0, y0, x0 + colw, y0, width=1.2)
        p.text(x0, y0 + 4, {"1099-DIV": "Form 1099-DIV Dividends", "1099-INT": "Form 1099-INT Interest"}[t], 8.5, st["labf"])
        y = y0 + 20
        for bx, text, fid in (DIV_LINES if t == "1099-DIV" else INT_LINES):
            p.text(x0, y, f"{bx} {text}", 7, st["labf"])
            p.text(x0 + colw, y, _f(vals.get(fid, ""), blank="0.00") if fid else "0.00", 7.5, st["valf"], align="right")
            y += 11
    if "1099-B" in forms:
        vals = _vals(forms["1099-B"])
        proc, basis = float(vals["proceeds"]), float(vals["cost_basis"])
        y = y0 + 130
        p.line(m, y, W - m, y, width=1.2)
        p.text(m, y + 4, "Form 1099-B Summary of Proceeds, Gains & Losses", 8.5, st["labf"])
        y += 22
        cx = [m, m + 260, m + 360, m + 450, W - m]
        for c, xx in zip(["Category", "Proceeds", "Cost basis", "Wash sale", "Gain/loss"], cx):
            p.text(xx, y, c, 7, st["labf"], align="left" if c == "Category" else "right")
        y += 12
        long_ = rng.random() < 0.5
        cats = [("Box A short-term, basis reported", 0 if long_ else 1), ("Box D long-term, basis reported", 1 if long_ else 0)]
        for name, on in cats:
            pv, bv = (proc, basis) if on else (0.0, 0.0)
            for c, xx in zip([name, _f(f"{pv:.2f}"), _f(f"{bv:.2f}"), "0.00", _f(f"{pv - bv:.2f}")], cx):
                p.text(xx, y, c, 7.3, st["valf"], align="left" if c == name else "right")
            y += 11
        for c, xx in zip(["Total", _f(f"{proc:.2f}"), _f(f"{basis:.2f}"), "0.00", _f(f"{proc - basis:.2f}")], cx):
            p.text(xx, y, c, 7.6, st["valf"], align="left" if c == "Total" else "right")
    return [p], {"family": "vendor-V", "layout": "broker-comp3"}


def cu_int(d, rng):
    """A credit union's year-end interest notice: one line per account, a total that is box 1."""
    st = _style(rng, vals=("lsans", "ptsans", "lmono"), labs=("lsans", "ptsans", "lserif"))
    pr, er = d["payer"], d["recipient"]
    vals = _vals(d)
    total = float(vals.get("interest") or 0)
    n = rng.randint(2, 3)
    cuts = sorted(rng.uniform(0.2, 0.8) for _ in range(n - 1))
    amts = [round(total * (b - a), 2) for a, b in zip([0] + cuts, cuts + [1])]
    amts[-1] = round(total - sum(amts[:-1]), 2)
    p = R.Page()
    m = 50
    p.text(m, 36, pr["name"], 14, st["labf"])
    p.text(m, 54, f"{pr['addr1']}, {pr['addr2']}", 8, st["labf"])
    p.text(W - m, 36, f"{YEAR} Year-End Interest Notice", 10, st["labf"], align="right")
    p.text(W - m, 50, "This is your Form 1099-INT", 7.5, st["labf"], align="right")
    p.text(m, 90, "Member", 7, st["labf"], gray=80)
    for i, ln in enumerate([er["name"], er["addr1"], er["addr2"]]):
        p.text(m, 101 + i * 12, ln, 9.5, st["valf"])
    p.text(W - m, 101, f"Member TIN {er['tin']}", 8.5, st["valf"], align="right")
    p.text(W - m, 113, f"Credit union TIN {pr['tin']}", 8.5, st["valf"], align="right")
    y = 170
    for c, xx, al in (("Account", m, "left"), ("Type", m + 160, "left"), ("Interest paid", W - m, "right")):
        p.text(xx, y, c, 7.5, st["labf"], align=al)
    y += 14
    for k, a in enumerate(amts):
        p.text(m, y, f"****{rng.randint(1000, 9999)}", 8.5, st["valf"])
        p.text(m + 160, y, rng.choice(["Share savings", "Money market", "Share certificate", "Checking"]), 8.5, st["valf"])
        p.text(W - m, y, _f(f"{a:.2f}"), 8.5, st["valf"], align="right")
        y += 13
    p.line(m + 300, y, W - m, y, width=0.6)
    y += 4
    p.text(m, y, "Total interest (Box 1)", 9, st["labf"])
    p.text(W - m, y, _f(f"{total:.2f}"), 9, st["valf"], align="right")
    y += 16
    p.text(m, y, "Federal income tax withheld (Box 4)", 8.5, st["labf"])
    p.text(W - m, y, _f(vals.get("fed_withheld", ""), blank="0.00"), 8.5, st["valf"], align="right")
    return [p], {"family": "vendor-V", "layout": "cu-int"}


def _comp_v(d, parts, rng):
    return rng.choice([broker_comp, broker_comp2, broker_comp3, broker_comp3])(d, parts, rng)


# --------------------------------------------------------------------------------------------------------- choice
FAMILIES = {
    "T": {"W2": [w2_4up, w2_2up], "1099-NEC": [smb_1099], "1099-MISC": [smb_1099], "1099-DIV": ["comp"], "1099-B": ["comp"]},
    "U": {"W2": [w2_side, w2_portal], "1099-NEC": [acct_3up], "1099-MISC": [acct_3up], "1099-DIV": ["comp"],
          "1099-B": ["comp"], "1099-INT": [bank_int]},
    # V (pass 14): the new set V families, plus the known T and U layouts the desk has been tuned on
    "V": {"W2": [w2_tiles, w2_ledger, w2_tiles, w2_ledger, w2_4up, w2_side, w2_portal],
          "1099-NEC": [nec_letter, nec_letter, smb_1099, acct_3up], "1099-MISC": [nec_letter, nec_letter, smb_1099, acct_3up],
          "1099-DIV": ["comp"], "1099-B": ["comp"], "1099-INT": [cu_int, cu_int, bank_int]},
}
SHARE = {"T": 0.85, "U": 0.85, "V": 0.85}
COMPOSITE = {"T": broker_comp, "U": broker_comp2, "V": _comp_v}


def choose(variant, t, rng):
    """The vendor layout for a form of type t in this variant, or None (the official IRS form is used)."""
    fams = FAMILIES.get(variant, {}).get(t)
    if not fams or rng.random() >= SHARE[variant]:
        return None
    return rng.choice(fams)


def part_types(t, rng):
    """The other forms a composite statement carries besides its first form t."""
    out = []
    if t == "1099-DIV":
        if rng.random() < 0.7:
            out.append("1099-B")
        if rng.random() < 0.5:
            out.append("1099-INT")
    else:  # 1099-B first
        if rng.random() < 0.8:
            out.append("1099-DIV")
        if rng.random() < 0.4:
            out.append("1099-INT")
    return out
