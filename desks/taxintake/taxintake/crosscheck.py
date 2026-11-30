"""Cross-checks that let a value be accepted without a person because something independent agrees with it.

Within a page (W-2): Social Security tax is 6.2% of Social Security wages and Medicare tax 1.45% of Medicare wages,
to the cent. Two OCR'd numbers that satisfy that relation are both read right (an OCR slip breaks it), and they
are the wage/tax pair. When the labels gave a pair that fails the check and another pair on the page passes it,
the passing pair is offered instead, for review. Also: a tax value with a stray leading digit ('5958.34' for 958.34)
is repaired when the shorter number passes the check, for review.

Across the batch (pipeline.batch_checks): the same payer's EIN read the same on two different files; a recipient
TIN whose last four digits are the matched client's, when the TIN is masked."""
import re

from .textnorm import parse_money

VERIFIED = 0.9          # conf given to a value an independent check agrees with (auto threshold is 0.80)
PAIRS = (("ss_wages", "ss_tax", 0.062), ("medicare_wages", "medicare_tax", 0.0145))


CONFUSE = [set("068"), set("17"), set("38"), set("56"), set("09")]   # 9/0: a fax drops the tail of the 9


def confusable_slip(a, b):
    """Same length, exactly one digit different, and the two digits are ones a fax or OCR mixes up."""
    if len(a) != len(b) or a == b:
        return False
    diff = [(x, y) for x, y in zip(a, b) if x != y]
    return len(diff) == 1 and any({diff[0][0], diff[0][1]} <= s for s in CONFUSE)


STRUCTURAL = 0.85
MARKER_C = 0.78
TIN_FMT = {"ein": re.compile(r"^\d{2}-\d{7}$"), "ssn": re.compile(r"^(\d{3}-\d{2}-\d{4}|[X*]{3}-[X*]{2}-\d{4})$")}


def value_token(tokens, r):
    """The token a value was read from: same box, or (a value split out of a longer token) a token holding its
    digits whose box contains the value's box."""
    box = [round(v) for v in (r.get("box") or [])]
    if len(box) != 4:
        return None
    digits = re.sub(r"\D", "", r.get("value") or "")
    best = None
    for k in tokens:
        kb = [round(k[a]) for a in ("x0", "y0", "x1", "y1")]
        if kb == box:
            return k
        if digits and digits in re.sub(r"\D", "", k["t"]) and kb[0] - 2 <= box[0] and box[2] <= kb[2] + 2 and \
                kb[1] - 2 <= box[1] and box[3] <= kb[3] + 2:
            best = k
    return best


def structural(t, out, page):
    """Scanned or digital pages (never faxes): evidence other than label wording, measured on the dev offices
    (A, B, C, D; see STATUS) before it was allowed to accept a value:
    - a TIN in strict format that is the only one of its format on the page (EIN = payer, SSN = recipient);
    - a TIN in strict format next to its label, read with OCR confidence 0.85 or more;
    - the wages figure printed twice (wages and state wages), read alike both times;
    - an amount whose label line names this box number ('(box 4)', '[4]'), the label read at OCR confidence 0.8+,
      not repaired and not competing."""
    from .extract import box_ref
    read_boxes = sum(1 for f in t.fields if (out.get(f.id) or {}).get("box_no") and (out.get(f.id) or {}).get("value"))
    empty_boxes = sum(1 for f in t.fields if (out.get(f.id) or {}).get("box_no") and not (out.get(f.id) or {}).get("value"))
    if empty_boxes * 2 > read_boxes:
        read_boxes = 0           # many numbered boxes came up empty: the layout may have been misread
    marked = sum(1 for f in t.fields if (out.get(f.id) or {}).get("marker"))
    marked_blank = sum(1 for f in t.fields if (out.get(f.id) or {}).get("marker_blank"))
    for f in t.fields:
        r = out.get(f.id)
        if r and f.kind == "money" and r.get("marker_blank") and not r.get("value") and r.get("conf", 0) < STRUCTURAL \
                and marked >= 3 and marked_blank * 2 <= marked:
            r["conf"] = STRUCTURAL
            r["why"].append("blank box: its marker has no amount beside it, other marked boxes read")
            continue
        if r and f.kind == "money" and r.get("box_no") and not r.get("value") and r.get("conf", 0) < STRUCTURAL and \
                (r.get("why") or [""])[-1] == "box is blank" and read_boxes >= 3:
            # a numbered box with nothing in it, on a page where three or more numbered boxes were read (dev
            # offices A-F: 54 of 54 right)
            r["conf"] = STRUCTURAL
            r["why"].append("blank box on a numbered grid whose other boxes read")
    toks = {tuple(round(k[a]) for a in ("x0", "y0", "x1", "y1")): k for k in page["tokens"]}
    for f in t.fields:
        r = out.get(f.id)
        if not r or not r.get("value") or r.get("conf", 0) >= STRUCTURAL:
            continue
        why = " ".join(r.get("why") or [])
        if "OCR repair" in why or "compete" in why or "check failed" in why:
            continue
        ok = False
        if f.kind == "tin":
            fmt = TIN_FMT["ein" if (f.party == "payer") else "ssn"]
            if fmt.match(r["value"]):
                tok = value_token(page["tokens"], r)
                exact = page.get("source") == "text-layer"
                ok = r.get("only_one") or (not r.get("fallback") and r.get("label") and tok is not None
                                           and (exact or tok.get("c", 0) >= 0.85)) or \
                    (r.get("label") and "OCR repair" not in why and _only_tin(page, r["value"], fmt, f.party == "payer"))
        elif f.id in ("wages", "state_wages") and r.get("label") and not r.get("fallback") and \
                (out.get("state_wages" if f.id == "wages" else "wages") or {}).get("label") and \
                _twice_labelled(r, out.get("state_wages" if f.id == "wages" else "wages")):
            ok = True
            r.setdefault("why", []).append("wages and state wages read alike in their own boxes")
        elif f.kind == "money" and "printed twice: wages and state wages" in why:
            # agreement counts only between two clean readings: a '$' read as '5' the same way twice is no check
            other = out.get("state_wages" if f.id == "wages" else "wages") or {}
            ok = all(_clean(x.get("ocr")) for x in (r, other))
        elif f.kind == "money" and r.get("label") and not r.get("fallback") and f.box:
            lab = next((k for k in page["tokens"] if [round(k[a]) for a in ("x0", "y0", "x1", "y1")] == r["label"]), None)
            ref = box_ref(lab["t"]) if lab and lab.get("c", 0) >= 0.8 else None
            ok = bool(ref) and ref.lower() == f.box.lower()
            if ok and re.search(r"\(\s*\d{1,2}[a-eA-E]?\s*\)\s*\.?$", lab["t"]) and _between_labels(page, lab, r):
                ok = False       # a bare '(1)': the amount sits as close to the next numbered label as to its own
            if not ok and r.get("box_no") and r.get("label_c", 0) >= 0.5 and _clean(r.get("ocr")):
                # the label line starts with this box's number on a page whose boxes are numbered, the amount is
                # read clean at OCR confidence 0.78+, and nothing competes for the box (dev offices A-F: 323 of
                # 323 such amounts right, at every OCR confidence from 0.7)
                tok = value_token(page["tokens"], r)
                exact = page.get("source") == "text-layer"
                ok = tok is not None and (exact or tok.get("c", 0) >= 0.78)
                if ok:
                    r.setdefault("why", []).append("box number on a numbered grid, amount read clean")
        if not ok and f.kind == "money" and "the only amount on the page" in why and _clean(r.get("ocr")) and \
                sum(1 for k in page["tokens"] if _clean(k["t"]) and re.search(r"\d[.,]\d\d\)?$", k["t"].strip())) == 1:
            # the form's main amount, and the only amount printed anywhere on the page, read clean (dev offices
            # A-G, scans and digital pages: 26 of 26 right before this rule)
            tok = value_token(page["tokens"], r)
            ok = tok is not None and (page.get("source") == "text-layer" or tok.get("c", 0) >= 0.85)
            if ok:
                r.setdefault("why", []).append("the only amount on the page, read clean, in the form's main box")
        if not ok and f.kind == "money" and r.get("marker") and _clean(r.get("ocr")):
            # the box's own number is printed beside the amount ('#4' in a tile corner, 'Box 4' in a Box column) on
            # a page where three or more boxes are marked and every marked line has the same order; read clean
            tok = value_token(page["tokens"], r)
            exact = page.get("source") == "text-layer"
            ok = tok is not None and (exact or tok.get("c", 0) >= MARKER_C)
            if ok:
                r.setdefault("why", []).append("box number marker beside the amount, read clean" +
                                               (" (label wording not matched)" if r.get("marker_only") else ""))
        if ok:
            r["conf"] = STRUCTURAL
            r.setdefault("why", []).append("structural check passed (format, second reading, or box number)")


def _twice_labelled(a, b):
    """Wages and state wages, each read by its own label from its own printing, the same figure, both clean."""
    return bool(b) and not b.get("fallback") and a.get("value") and a.get("value") == b.get("value") and \
        a.get("box") != b.get("box") and _clean(a.get("ocr")) and _clean(b.get("ocr")) and \
        not any("compete" in w or "repair" in w for w in (a.get("why") or []) + (b.get("why") or []))


def _only_tin(page, value, fmt, ein):
    """The value is the only number of its format on the page (read as printed): an EIN is the payer's, an SSN
    the recipient's, wherever the label is."""
    from .extract import split_tins
    from .textnorm import parse_tin
    seen = set()
    for k in split_tins(page["tokens"]):
        v = parse_tin(k["t"].strip(), "ein" if ein else None)
        if v and fmt.match(v[0]):
            if v[1]:
                return False
            seen.add(v[0])
    return seen == {value}


def _between_labels(page, lab, r):
    """Is the value as near (or nearer) to another box-numbered label under it in the same column as to its own
    label above it? Then which box it belongs to is a layout guess, not evidence."""
    from .extract import box_ref
    box = r.get("box") or []
    if len(box) != 4 or box[1] <= lab["y1"]:
        return False
    W = page.get("w") or 1400
    gap = box[1] - lab["y1"]
    for k in page["tokens"]:
        if k is lab or not box_ref(k["t"]) or abs(k["x0"] - lab["x0"]) > 0.04 * W:
            continue
        below = k["y0"] - box[3]
        if 0 <= below <= 1.2 * gap:
            return True
    return False


def _clean(text):
    """An amount whose digits were read as printed: no letter taken for a digit, no '$' taken as '5' (a comma read
    as a period changes no digit and is fine)."""
    t = (text or "").strip()
    v = parse_money(t)
    return bool(v) and not re.search(r"[A-Za-z]", t) and re.sub(r"\D", "", t) == re.sub(r"\D", "", v[0])


def _num(r):
    try:
        return float(r.get("value") or "")
    except ValueError:
        return None


def _fits(base, tax, rate):
    return base is not None and tax is not None and base > 1000 and abs(round(base * rate, 2) - tax) <= 0.011


def _box(t):
    return [round(t[k]) for k in ("x0", "y0", "x1", "y1")]


def _rewage(out, amounts, verified):
    """Wages and state wages found as 'the amount printed twice' may have taken the Social Security or Medicare
    wages (also printed twice). Once those are fixed by arithmetic, the amount printed twice among the rest is the
    wages / state wages pair."""
    taken = {out[f]["value"] for f in verified}
    bad = [f for f in ("wages", "state_wages") if f in out and out[f].get("fallback") and out[f].get("value") in taken]
    if not bad:
        return
    rest = [a for a in amounts if a[1] not in taken and a[0] > 1000]
    twice = sorted({a[1] for a in rest if sum(1 for b in rest if b[1] == a[1]) == 2})
    if len(twice) != 1:
        return
    toks = sorted([a for a in rest if a[1] == twice[0]], key=lambda a: (a[2]["y0"], a[2]["x0"]))
    for fid, item in zip(("wages", "state_wages"), toks):
        if fid in out and (fid in bad or not out[fid].get("value")):
            out[fid].update(value=item[1], conf=0.6, box=_box(item[2]), ocr=item[2]["t"])
            out[fid].setdefault("why", []).append("printed twice, apart from the Social Security / Medicare wages")


def w2_arithmetic(out, tokens, lowres=False):
    """Mutates out. Returns the field ids verified by arithmetic. The tax figure is fixed by the check to the
    cent; the wages only to about a dollar (a cent more or less gives the same tax), so the wages count as checked
    only when the same figure is also printed in another box (Social Security and Medicare wages, wages), or the
    page is not a fax and its OCR is sure of it."""
    amounts = []
    for t in tokens:
        v = parse_money(t["t"].strip())
        if v:
            amounts.append((float(v[0]), v[0], t))
    verified, fitted = set(), set()
    pair_ids = {f for p in PAIRS for f in p[:2]}
    for bf, tf, rate in PAIRS:
        if bf not in out or tf not in out:
            continue
        b, x = _num(out[bf]), _num(out[tf])
        if _fits(b, x, rate):
            verified |= {bf, tf}
            fitted |= {bf, tf}
            continue
        if b is not None and x is not None and len(out[tf]["value"]) > 4:
            short = out[tf]["value"][1:]
            if _fits(b, float(short), rate):
                out[tf].update(value=short, conf=min(out[tf]["conf"], 0.6))
                out[tf].setdefault("why", []).append(f"{rate * 100:g}% of the wages once a stray leading digit is dropped")
                continue
        if b is not None and x is not None and b > 1000 and confusable_slip(out[tf]["value"], f"{round(b * rate, 2):.2f}"):
            # a fax turns 0 into 6 or 8 (and back): one such digit off the exact rate is that digit misread
            out[tf].update(value=f"{round(b * rate, 2):.2f}", conf=min(out[tf]["conf"], 0.6))
            out[tf].setdefault("why", []).append(f"one digit differs from {rate * 100:g}% of the wages (0/6/8 on a fax)")
            fitted |= {bf, tf}
            continue
        pairs = [(B, X) for B in amounts for X in amounts if B is not X and _fits(B[0], X[0], rate)]
        stray = False
        if not pairs and lowres:
            # a fax put a speck before the tax ('38,146.14' for 8,146.14): offered once the first digit is dropped
            cut = [(float(v), v, t) for _, s, t in amounts for v in [s[1:]] if len(s) >= 7 and v[:1] not in ("0", ".")]
            pairs = [(B, X) for B in amounts for X in cut if B[2] is not X[2] and _fits(B[0], X[0], rate)]
            stray = bool(pairs)
        if len({(B[1], X[1]) for B, X in pairs}) != 1:
            continue          # none, or more than one different pair: no evidence
        def guess(r):
            return "unreadable" in " ".join(r.get("why") or [])
        others = {tuple(r["box"]) for f, r in out.items() if f not in (bf, tf) and r.get("value") and r.get("box")
                  and not guess(r)}
        # the same figure printed twice (Social Security and Medicare wages): take the printing no other box holds
        B, X = min(pairs, key=lambda p: (tuple(_box(p[0][2])) in others) + (tuple(_box(p[1][2])) in others))
        for f, r in out.items():
            # a layout guess ('labels unreadable') holding the number the arithmetic places elsewhere gives it up
            if f not in pair_ids and r.get("value") and r.get("box") and guess(r) and \
                    tuple(r["box"]) in {tuple(_box(B[2])), tuple(_box(X[2]))}:
                r.update(value="", conf=min(r.get("conf", 0), 0.3), box=None)
                r.setdefault("why", []).append(f"that number fits {tf} = {rate * 100:g}% of {bf}: not this box")
        shared = False
        for fid, item in ((bf, B), (tf, X)):
            r = out[fid]
            if r.get("value") != item[1]:
                r.update(value=item[1], conf=0.6, box=_box(item[2]), ocr=item[2]["t"])
                r.setdefault("why", []).append(f"tax is {rate * 100:g}% of wages: this pair on the page fits")
            shared |= tuple(_box(item[2])) in others
        fitted |= {bf, tf}
        if stray:
            out[tf].setdefault("why", []).append("a stray leading digit dropped (OCR repair)")
            continue
        if not shared:          # a number that is already another box's value is offered, not accepted
            verified |= {bf, tf}
    _rewage(out, amounts, fitted)
    # an amount that is the Social Security or Medicare tax (it fits its wages to the cent) was put in another box
    # by layout guessing ('the amount beside the wages'): that box does not keep it
    taxes = {out[tf]["value"]: tf for _, tf, _ in PAIRS if tf in fitted and out.get(tf, {}).get("value")}
    pair_ids = {f for p in PAIRS for f in p[:2]}
    for fid, r in out.items():
        if fid in pair_ids or not r.get("value") or r.get("value") not in taxes:
            continue
        if "unreadable" in " ".join(r.get("why") or []):
            tf = taxes[r["value"]]
            r.update(value="", conf=min(r.get("conf", 0), 0.3), box=None)
            r.setdefault("why", []).append(f"that amount is {tf} (rate x wages, to the cent), not this box")
    # the wages label unreadable but the state wages read by theirs, and that figure printed a second time (not as
    # the Social Security / Medicare wages): the second printing is box 1
    W, S = out.get("wages"), out.get("state_wages")
    if W is not None and S is not None and not W.get("value") and S.get("value"):
        ssw = {out.get(f, {}).get("value") for f in ("ss_wages", "medicare_wages")}
        twice = [a for a in amounts if a[1] == S["value"] and _box(a[2]) != S.get("box")]
        if S["value"] not in ssw and len(twice) == 1:
            W.update(value=S["value"], conf=0.6, box=_box(twice[0][2]))
            W.setdefault("why", []).append("the state wages figure printed a second time (wages label unreadable)")
    elif W is not None and S is not None and W.get("value") and not S.get("value"):
        ssw = {out.get(f, {}).get("value") for f in ("ss_wages", "medicare_wages")}
        twice = [a for a in amounts if a[1] == W["value"] and _box(a[2]) != W.get("box")]
        if W["value"] not in ssw and len(twice) == 1:
            S.update(value=W["value"], conf=0.6, box=_box(twice[0][2]))
            S.setdefault("why", []).append("the wages figure printed a second time (state wages label unreadable)")
    for bf, _, _ in PAIRS:
        if bf in verified:
            r = out[bf]
            twice = sum(1 for a in amounts if a[1] == r.get("value") and _box(a[2]) != r.get("box") and _clean(a[2]["t"])) >= 1 \
                and _clean(r.get("ocr") or next((a[2]["t"] for a in amounts if _box(a[2]) == r.get("box")), r.get("value")))
            sure = not lowres and not any("OCR repair" in w for w in r.get("why", [])) and \
                any(_box(a[2]) == r.get("box") and a[2].get("c", 0) >= 0.9 for a in amounts)
            if not (twice or sure):
                verified.discard(bf)
    for fid in verified:
        r = out[fid]
        r["conf"] = max(r.get("conf", 0), VERIFIED)
        r.setdefault("why", []).append("checked by arithmetic (tax = rate x wages, to the cent)")
        r["verified"] = "arithmetic"
    return verified
