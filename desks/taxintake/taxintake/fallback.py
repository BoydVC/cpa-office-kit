"""When labels cannot be read (a fax at 100 dpi turns 6 pt labels into specks) the values often still can. This
fills fields whose label was not found from what the values are and how they relate:

- TINs by format: an EIN (12-3456789) is the payer's, an SSN (123-45-6789 or masked) the recipient's.
- W-2 money by arithmetic: Social Security tax is 6.2% of SS wages, Medicare tax 1.45% of Medicare wages; wages
  and state wages are usually the same figure; withholding sits beside the wages it belongs to.
- Other forms: one main amount takes the only unclaimed amount; several amounts are offered in box order.
- Names by shape: a line of words directly above a street line or a 'City, ST 12345' line heads a name and
  address block; the first block is the payer's, the next the recipient's.

Every value found this way is capped at REVIEW_CONF so a person confirms it (one keypress in the desk)."""
import re
from difflib import SequenceMatcher

from .textnorm import letters_ratio, not_name, parse_money, parse_tin, squash

REVIEW_CONF = 0.6
MAIN = {"1099-INT": "interest", "1099-NEC": "nonemployee_comp", "1099-DIV": "ordinary_div", "1099-B": "proceeds",
        "1098": "mortgage_interest", "1099-MISC": "rents", "K-1": "ordinary_income"}
CITY = re.compile(r"[A-Za-z][A-Za-z .'-]*,?\s*[A-Z]{2}[ ,]*\d{5}\b")
STREET = re.compile(r"^\d{2,6}\s*[A-Za-z]")
CODE_PREFIX = re.compile(r"^[A-Za-z]{1,3}[\s.]")      # 'DD 3,505.00' is a W-2 box 12 code and amount
LABEL_WORDS = ["address", "employee", "employer", "recipient", "payer", "mailing", "street", "city", "name", "borrower",
               "lender", "partner", "partnership", "identification", "number", "account", "telephone"]


def _box(t):
    return [round(t[k]) for k in ("x0", "y0", "x1", "y1")]


def _set(r, t, value, why, conf=REVIEW_CONF):
    r["value"] = value
    r["conf"] = round(min(conf, REVIEW_CONF) * min(1.0, 0.5 + t["c"] / 2), 3)
    r["box"] = _box(t)
    r["ocr"] = t["t"]
    r["why"] = [w for w in r.get("why", []) if w != "label not found on the page"] + [why]
    r["fallback"] = True


def _missing(r):
    return not r.get("value") and r.get("conf", 0) < 0.5


def out_has(out, k):
    b = _box(k)
    return any(r.get("box") == b and r.get("value") for r in out.values())


def fill(t, tokens, out, W, H, lowres=False):
    claimed = {tuple(r["box"]) for r in out.values() if r.get("value") and r.get("box")}
    free = [k for k in tokens if tuple(_box(k)) not in claimed]
    free.sort(key=lambda k: (round(k["y0"] / max(1.0, 0.01 * H)), k["x0"]))
    _tins(t, free, out)
    if t.code == "W2":
        _w2_money(free, out)
    elif t.code in MAIN and MAIN[t.code] in out and _missing(out[MAIN[t.code]]) and len(_amounts(free, out)) == 1:
        k, v = _amounts(free, out)[0]
        _set(out[MAIN[t.code]], k, v, "the only amount on the page (label unreadable)")
    else:
        _money_in_order(t, free, out)
    _names(t, free, out, H, lowres, tokens)


def _amounts(free, out):
    vals = []
    for k in free:
        s = k["t"].strip()
        if out_has(out, k) or CODE_PREFIX.match(s):
            continue
        v = parse_money(s)
        if v:
            vals.append((k, v[0]))
    return vals


def _money_in_order(t, free, out):
    """Several amounts and no readable labels: boxes are printed in box order in nearly every layout, so the
    unclaimed amounts are offered in reading order, at low confidence."""
    miss = [f.id for f in t.fields if f.kind == "money" and f.id in out and _missing(out[f.id])]
    if len(miss) < 2:
        return
    vals = _amounts(free, out)
    if not vals or len(vals) > len(miss):
        return
    for fid, (k, v) in zip(miss, vals):
        _set(out[fid], k, v, "amounts in box order (labels unreadable)", 0.45)
    if t.code == "1099-DIV":
        o, q = out.get("ordinary_div", {}), out.get("qualified_div", {})
        if o.get("fallback") and q.get("fallback") and o.get("value") and q.get("value") and float(q["value"]) > float(o["value"]):
            for k in ("value", "box", "ocr"):
                o[k], q[k] = q[k], o[k]


def _tins(t, free, out):
    ein, ssn = [], []
    for k in free:
        s = k["t"].strip()
        if out_has(out, k) or len(re.sub(r"\D", "", s)) not in (4, 9) or letters_ratio(s) > 0.4:
            continue
        v = parse_tin(s, "ein")
        if v and re.fullmatch(r"\d{2}-\d{7}", v[0]):
            ein.append((k, v[0]))
            continue
        v = parse_tin(s)
        if v and re.fullmatch(r"(\d{3}-\d{2}-\d{4}|XXX-XX-\d{4})", v[0]):
            ssn.append((k, v[0]))
    for f in t.fields:
        if f.kind != "tin" or f.id not in out or not _missing(out[f.id]):
            continue
        pool = ein if f.party == "payer" else ssn
        if pool:
            k, v = pool.pop(0)
            _set(out[f.id], k, v, "found by its format (label unreadable)", REVIEW_CONF if not pool else 0.45)
            out[f.id]["only_one"] = not pool


def _one_slip(a, b):
    a, b = re.sub(r"\D", "", a), re.sub(r"\D", "", b)
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1


def _w2_money(free, out):
    fields = ["wages", "fed_withheld", "ss_wages", "ss_tax", "medicare_wages", "medicare_tax", "state_wages", "state_tax"]
    if sum(1 for f in fields if f in out and _missing(out[f])) < 2:
        return
    vals = [(k, float(v), v) for k, v in _amounts(free, out) if float(v) > 0]
    used = set()

    def take(fid, item, why):
        if fid in out and _missing(out[fid]) and id(item[0]) not in used:
            _set(out[fid], item[0], item[2], why)
            used.add(id(item[0]))

    def pair(rate, base_f, tax_f, why):
        known_base = out.get(base_f, {}).get("value")
        best = None
        for b in vals:
            for x in vals:
                if b is x or id(b[0]) in used or id(x[0]) in used:
                    continue
                if abs(x[1] - round(b[1] * rate, 2)) <= 1.0 and b[1] > 100:
                    best = best or (b, x)
        if best:
            take(base_f, best[0], why)
            take(tax_f, best[1], why)
        elif known_base:
            for x in vals:
                if abs(x[1] - round(float(known_base) * rate, 2)) <= 1.0:
                    take(tax_f, x, why)
                    break
    pair(0.062, "ss_wages", "ss_tax", "Social Security tax is 6.2% of these wages (labels unreadable)")
    pair(0.0145, "medicare_wages", "medicare_tax", "Medicare tax is 1.45% of these wages (labels unreadable)")
    if _missing(out.get("medicare_wages", {})) and out.get("ss_wages", {}).get("value"):
        for x in vals:
            if id(x[0]) not in used and abs(x[1] - float(out["ss_wages"]["value"])) < 0.01:
                take("medicare_wages", x, "same as Social Security wages (labels unreadable)")
                break
    if _missing(out.get("ss_wages", {})) and out.get("medicare_wages", {}).get("value"):
        mw = float(out["medicare_wages"]["value"])
        for x in vals:
            if id(x[0]) not in used and abs(x[1] - mw) < 0.01 and mw <= 176100:
                take("ss_wages", x, "same as Medicare wages (labels unreadable)")
                break
    if _missing(out.get("ss_tax", {})) and out.get("ss_wages", {}).get("value"):
        want = f"{round(float(out['ss_wages']['value']) * 0.062, 2):.2f}"
        for x in vals:
            if id(x[0]) not in used and _one_slip(x[2], want):
                take("ss_tax", x, "about 6.2% of Social Security wages, one digit off (labels unreadable)")
                break
    rest = [v for v in vals if id(v[0]) not in used]
    twice = [v for v in rest if sum(1 for w in rest if abs(w[1] - v[1]) < 0.01) >= 2]
    wages = None
    if twice:
        twice.sort(key=lambda v: (v[0]["y0"], v[0]["x0"]))
        wages, state = twice[0], twice[1]
        take("wages", wages, "printed twice: wages and state wages (labels unreadable)")
        take("state_wages", state, "printed twice: wages and state wages (labels unreadable)")
    elif rest:
        wages = max(rest, key=lambda v: v[1])
        take("wages", wages, "the largest amount left (labels unreadable)")
    if not wages:
        return

    def near(anchor, cands):
        a = anchor[0]
        return min(cands, key=lambda v: abs(v[0]["y0"] - a["y0"]) * 2 + abs(v[0]["x0"] - a["x0"]), default=None)
    fed = near(wages, [v for v in vals if id(v[0]) not in used and v[1] < 0.6 * wages[1]])
    if fed:
        take("fed_withheld", fed, "the amount beside the wages (labels unreadable)")
    sw = out.get("state_wages", {})
    if sw.get("box"):
        anchor = next((v for v in vals if _box(v[0]) == sw["box"]), None)
        st = near(anchor, [v for v in vals if id(v[0]) not in used and v[1] < 0.15 * wages[1]]) if anchor else None
        if st:
            take("state_tax", st, "the amount beside the state wages (labels unreadable)")
    left = [v for v in vals if id(v[0]) not in used and v[1] < 0.15 * wages[1]]
    if len(left) == 1:
        take("state_tax", left[0], "the last small amount left (labels unreadable)")
    if _missing(out.get("state_wages", {})) and out.get("wages", {}).get("value"):
        for x in vals:
            if id(x[0]) not in used and _one_slip(x[2], out["wages"]["value"]):
                take("state_wages", x, "one digit off the wages: the state wages, read with a slip (labels unreadable)")
                break
    fw, stx = out.get("fed_withheld", {}), out.get("state_tax", {})
    if fw.get("fallback") and stx.get("fallback") and fw.get("value") and stx.get("value") \
            and float(fw["value"]) < float(stx["value"]):
        # federal withholding is nearly always the larger of the two
        for k in ("value", "box", "ocr"):
            fw[k], stx[k] = stx.get(k), fw.get(k)


def _label_words(s):
    """'Emplnyee addiess' is a label read badly, not a name."""
    if re.search(r"street\s*address|city\s*or\s*town|including\s*apt|zip\s*or\s*foreign|postal\s*code|apt\.?\s*no\b",
                 s, re.I):
        return True      # an address box's label ('Street address (including apt. no.)')
    words = re.findall(r"[A-Za-z]{4,}", s.lower())
    hits = sum(1 for w in words if any(SequenceMatcher(None, w, lw).ratio() >= 0.75 for lw in LABEL_WORDS))
    return hits >= 1 and hits >= len(s.split()) / 2


def _blocks(lines, H):
    blocks = []
    for k in lines:
        s = k["t"].strip()
        if letters_ratio(s) < 0.75 or len(s.split()) < 2 or any(c.isdigit() for c in s) or k["y0"] < 0.04 * H:
            continue
        if re.search(r"[:;!?]", s) or _label_words(s) or not_name(s):
            continue
        h = k["y1"] - k["y0"]
        below = [m for m in lines if 0 < m["y0"] - k["y1"] < 2.5 * h and abs(m["x0"] - k["x0"]) < 3 * h]
        if any(STREET.match(m["t"].strip()) for m in below) or any(CITY.search(m["t"]) for m in below):
            blocks.append(k)
    return blocks


def _street_label_under(box, tokens):
    if not box:
        return False
    h = box[3] - box[1]
    return any(0 < k["y0"] - box[3] < 2.5 * h and abs(k["x0"] - box[0]) < 3 * h and
               re.search(r"street|address", k["t"], re.I) for k in tokens)


def _over_address(box, tokens, reach=3.5):
    """A street or city line within a few lines under the box."""
    if not box:
        return False
    h = box[3] - box[1]
    return any(0 < k["y0"] - box[3] < reach * h and abs(k["x0"] - box[0]) < 3 * h and
               (STREET.match(k["t"].strip()) or CITY.search(k["t"])) for k in tokens)


def _names(t, free, out, H, lowres, tokens):
    names = [f for f in t.fields if f.kind == "name" and f.id in out]
    if lowres:
        # on a fax a name found 'by its label' is often label noise: keep it only if it heads an address block
        heads = {tuple(_box(b)) for b in _blocks(sorted(tokens, key=lambda k: (k["y0"], k["x0"])), H)}
        for f in names:
            r = out[f.id]
            if r.get("split_name") and _over_address(r.get("box"), tokens):
                continue        # first and last name boxes over the person's street line: a name, not noise
            if r.get("value") and len(r["value"].split()) >= 2 and not _label_words(r["value"]) and \
                    _street_label_under(r.get("box"), tokens) and _over_address(r.get("box"), tokens, reach=6):
                continue        # an official form: 'Street address' label, then the street, under the name
            if r.get("value") and r.get("label_t") and squash(r["value"]) and squash(r["value"]) in squash(r["label_t"]) and \
                    not _label_words(r["value"]) and len(squash(r["value"])) >= 6:
                continue        # 'Employee: Rhiannon Bellweather' - the name printed on its own label's line
            if r.get("value") and not r.get("fallback") and tuple(r.get("box") or ()) not in heads:
                r.update(value="", conf=0.15, box=None)
                r["why"] = ["the name by its label looked like label noise on a fax"]
    if not any(_missing(out[f.id]) for f in names):
        return
    blocks = _blocks([k for k in free if not out_has(out, k)], H)
    payer = next((f for f in names if f.party == "payer"), None)
    rcpt = next((f for f in names if f.party == "recipient"), None)
    if payer and out[payer.id].get("value"):
        pv = squash(out[payer.id]["value"])
        blocks = [b for b in blocks if squash(b["t"]) != pv]
    for f in (payer, rcpt):
        if f and _missing(out[f.id]) and blocks:
            b = blocks.pop(0)
            _set(out[f.id], b, " ".join(b["t"].split()), "name above an address block (label unreadable)", 0.55)
