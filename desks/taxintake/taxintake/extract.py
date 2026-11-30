"""Read the fields of a classified form from its tokens.

1. Find each field's printed label (fuzzy, spaces ignored). Small stacked label lines are joined first, so a label
   that wraps onto two lines is still one label.
2. Candidate values are tokens that parse as the field's kind (money, TIN, name, code). A value counts for a label if
   it sits right of it on the same row or under it in the same column, AND no other text on the page is clearly
   closer to it. That second test is what keeps a blank box blank instead of stealing its neighbour's number.
3. Confidence multiplies OCR confidence, how well the label matched, how clear the winner was, and how much the
   parser had to repair. Cross-field rules (validate.py) lower it further."""
import os
import re

from . import doctypes as DT
from .textnorm import (find_inline_value, label_halves, label_score, letters_ratio, not_name as _not_name, strip_role, role_label, parse_money, parse_tin,
                       slash_label, squash)

GENERIC = {"lastname", "firstname", "name", "address", "copy", "form", "omb", "department", "treasury", "internal", "revenue", "service", "void", "corrected",
           "recipient", "payer", "box", "description", "amount", "item", "instructions"}


BOX_REF = re.compile(r"\(\s*b[o0a][xr]\s*(\d{1,2}[a-eA-E]?)\s*\)|\bb[o0a][xr]\s*(\d{1,2}[a-eA-E]?)\s*$"
                     r"|\[\s*(\d{1,2}[a-eA-E]?)\s*\]\s*\.?$|\(\s*(\d{1,2}[a-eA-E]?)\s*\)\s*\.?$", re.I)   # '(box 4)', 'box 4', '[4]', '(4)'


def box_ref(s):
    """The box number a label line names, or None."""
    m = BOX_REF.search(s)
    return next((g for g in m.groups() if g), None) if m else None
TIN_IN = re.compile(r"(?<![\d])(?:[\dOo@]{2}\s?-\s?[\dOo@lI]{7}|[\dOo@]{3}\s?-\s?[\dOo@]{2}\s?-\s?[\dOo@lI]{4}"
                    r"|[X*]{3}\s?-\s?[X*]{2}\s?-\s?\d{4})(?=$|[^\d]|[1lI|](?=\s?[A-Za-z]))")


def split_tins(tokens):
    """A token holding a TIN and other text ('Issuer ID 00-3686949 | Your taxpayer no. 986-00-9954', one footer
    line read as one run) is split at each TIN by its format; pieces get x positions by character share."""
    out = []
    for t in tokens:
        s = t["t"]
        ms = list(TIN_IN.finditer(s))
        if not ms or (len(ms) == 1 and ms[0].start() == 0 and ms[0].end() == len(s.rstrip())):
            out.append(t)
            continue
        cuts, pos = [], 0
        for m in ms:
            cuts += [(pos, m.start()), (m.start(), m.end())]
            pos = m.end()
        cuts.append((pos, len(s)))
        w = (t["x1"] - t["x0"]) / max(1, len(s))
        for a, b in cuts:
            piece = s[a:b].strip(" |/;,:")
            if len(piece) < 2:
                continue
            out.append(dict(t, t=piece, x0=t["x0"] + a * w, x1=t["x0"] + b * w, split=True))
    return out


def _h(t):
    return t["y1"] - t["y0"]


def _cy(t):
    return (t["y0"] + t["y1"]) / 2


def value_of(text, kind, want=None):
    if kind == "money":
        return parse_money(text)
    if kind == "tin":
        return parse_tin(text, want)
    if kind == "code":
        s = text.strip().upper().replace(" ", "")
        import re
        if re.fullmatch(r"[0-9][A-Z]{1,2}|[A-Z][0-9]?", s):
            return s, 0
        return None
    if kind == "text":
        s = text.strip()
        import re
        if re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{5,}", s.upper().replace(" ", "")) and any(c.isdigit() for c in s):
            return s.replace(" ", ""), 0
        return None
    return None


def is_value_token(t):
    s = t["t"].strip()
    return parse_money(s) is not None or parse_tin(s) is not None


def merge_labels(tokens, W):
    """Tokens as anchors (pairs for wrapped labels are tried in find_labels)."""
    out = []
    toks = sorted(tokens, key=lambda t: (t["y0"], t["x0"]))
    joined = set()
    for t in toks:
        if id(t) in joined:
            continue
        nxt = _box_number_head(t, toks) if BOXNUM.match(t["t"].strip()) else None
        if nxt is not None:
            # a box number printed as its own cell ('01', 'Box 4') with its label just right of it: one label line
            joined.add(id(nxt))
            a = dict(nxt)
            a["t"] = BOXNUM.match(t["t"].strip()).group(1).lstrip("0") + " " + nxt["t"]
            a["x0"], a["y0"], a["y1"] = t["x0"], min(t["y0"], nxt["y0"]), max(t["y1"], nxt["y1"])
            a["c"] = min(t["c"], nxt["c"])
            a["parts"] = [t, nxt]
            out.append(a)
            continue
        a = dict(t)
        a["parts"] = [t]
        out.append(a)
    return out


BOXNUM = re.compile(r"^(?:box\s*)?(0?[1-9]\d?[a-eA-E]?)\.?$", re.I)


def _box_number_head(t, toks):
    """The label line right after a lone box number on the same row, or None."""
    h = _h(t)
    best = None
    for b in toks:
        if b is t or abs(_cy(b) - _cy(t)) > 0.5 * max(h, _h(b)) or b["x0"] < t["x1"] - 0.2 * h:
            continue
        if b["x0"] - t["x1"] > 2.0 * max(h, _h(b)):
            continue
        if letters_ratio(b["t"]) < 0.5 or len(squash(b["t"])) < 3 or b["t"].strip()[:1].isdigit() or box_ref(b["t"]):
            continue      # a line that names its own box ('... (box 14)') has a value, not a box number, on its left
        if best is None or b["x0"] < best["x0"]:
            best = b
    return best


def stacked_pairs(anchors, W):
    """(i, j, merged) for a text line directly under another, same left edge: a label wrapped onto two lines."""
    out = []
    for i, a in enumerate(anchors):
        if is_value_token(a):
            continue
        ha = _h(a)
        for j in range(i + 1, len(anchors)):
            b = anchors[j]
            if b["y0"] > a["y1"] + 0.8 * ha:
                break
            if b["y0"] - a["y1"] > 0.35 * ha:
                continue
            if j == i or is_value_token(b) or b["y0"] < a["y0"] + 0.5 * ha:
                continue
            if abs(b["x0"] - a["x0"]) < 0.012 * W and abs(_h(b) - ha) < 0.25 * ha:
                m = dict(a)
                m["t"] = a["t"] + " " + b["t"]
                m["x1"] = max(a["x1"], b["x1"])
                m["y1"] = b["y1"]
                m["c"] = min(a["c"], b["c"])
                m["parts"] = [a, b]
                out.append((i, j, m))
                break
    return out


def rel_kind(L, V, W):
    hL, hV = _h(L), _h(V)
    if abs(_cy(V) - _cy(L)) < 0.6 * max(hL, hV) and V["x0"] >= L["x1"] - 0.3 * hL and V["x0"] - L["x1"] < 0.8 * W:
        return "right"
    return "below"


def rel_cost(L, V, W):
    """Geometric cost of V being L's value: right on the same row, or under in the same column. None if neither."""
    hL, hV = _h(L), _h(V)
    if abs(_cy(V) - _cy(L)) < 0.6 * max(hL, hV) and V["x0"] >= L["x1"] - 0.5 * hL:
        dx = max(0.0, V["x0"] - L["x1"])
        if dx < 0.8 * W:
            return 0.02 + 0.5 * dx / W
    if V["y0"] >= L["y0"] + 0.5 * hL and V["x0"] >= L["x0"] - 0.02 * W:
        dy = V["y0"] - L["y1"]
        if dy < 0.075 * W and V["x0"] <= L["x1"] + 0.22 * W:
            return 0.03 + 1.6 * max(0.0, dy) / W + 1.0 * abs(V["x0"] - L["x0"]) / W
    return None


def above_cost(L, V, W):
    """Cost of V being L's value when this page prints each value above its label (summary 'cards'), or right of it
    on the same row. None otherwise."""
    hL = _h(L)
    if abs(_cy(V) - _cy(L)) < 0.6 * max(hL, _h(V)) and V["x0"] >= L["x1"] - 0.3 * hL and V["x0"] - L["x1"] < 0.8 * W:
        return 0.02 + 0.5 * (V["x0"] - L["x1"]) / W
    gap = L["y0"] - V["y1"]
    if -0.3 * hL <= gap <= 2.5 * hL and abs(V["x0"] - L["x0"]) < 0.04 * W:
        return 0.03 + 1.6 * max(0.0, gap) / W + 1.0 * abs(V["x0"] - L["x0"]) / W
    return None


def left_cost(L, V, W):
    """Cost of V being L's value when this page prints each value left of its label on the same row
    ('957.29   Interest you earned (box 1)'). None otherwise."""
    hL = _h(L)
    if abs(_cy(V) - _cy(L)) < 0.6 * max(hL, _h(V)) and V["x1"] <= L["x0"] + 0.3 * hL:
        dx = L["x0"] - V["x1"]
        if dx < 0.3 * W:
            return 0.02 + 0.5 * max(0.0, dx) / W
    return None


DASH = re.compile(r"^[-\u2013\u2014.]{1,3}$")


def values_left_of_labels(anchors, W):
    """Does this page print amounts left of their labels? Count label-like lines whose row has an amount (or a dash
    for a blank box) just left of them and none right of them, against lines with an amount right of them or under
    them. Only amounts are read leftwards: a TIN keeps its label on its left. Left when at least three rows say left and left rows outnumber the others three to one."""
    texts = [A for A in anchors if not is_value_token(A) and not DASH.match(A["t"].strip())
             and letters_ratio(A["t"]) >= 0.5 and len(squash(A["t"])) >= 4 and not _furniture(A)]
    vals = [A for A in anchors if parse_money(A["t"].strip()) is not None or DASH.match(A["t"].strip())]
    left = other = 0
    for A in texts:
        h = _h(A)
        row = [V for V in vals if abs(_cy(V) - _cy(A)) < 0.6 * max(h, _h(V))]
        lv = [V for V in row if V["x1"] <= A["x0"] + 0.3 * h and A["x0"] - V["x1"] < 0.15 * W]
        rv = [V for V in row if V["x0"] >= A["x1"] - 0.3 * h and V["x0"] - A["x1"] < 0.5 * W]
        under = [V for V in vals if 0 <= V["y0"] - A["y1"] < 1.5 * h and abs(V["x0"] - A["x0"]) < 0.03 * W]
        if lv and not rv:
            left += 1
        elif rv or under:
            other += 1
    return left >= 3 and left >= 3 * other


def values_above_labels(labels, anchors, W, t=None):
    """Does this page print values above their labels? Locally a grid (label, value under it, next label) and a
    card layout (value, label under it, next value) look alike, so look at the ends of each column of found amount
    labels: the aligned text from just above its top label to just below its bottom label. Starts with an amount and
    ends with a label: values above labels. Starts with a label and ends with an amount: values below. Above only
    when no column says below and at least one says above. Only amount labels make columns and only amounts count
    as values (a party's name or TIN block printed in the same column says nothing about the layout)."""
    labs = [L for fid, (L, _) in labels.items() if t is None or DT_kind(t, fid) == "money"]
    if len(labs) < 2:
        return False
    cols = []
    for L in sorted(labs, key=lambda L: L["x0"]):
        for c in cols:
            if abs(c[0]["x0"] - L["x0"]) < 0.04 * W:
                c.append(L)
                break
        else:
            cols.append([L])
    ids = {id(L) for L in labs}
    up = down = 0
    for c in cols:
        x0 = min(L["x0"] for L in c)
        top, bot = min(c, key=lambda L: L["y0"]), max(c, key=lambda L: L["y1"])
        lo, hi = top["y0"] - 2.5 * _h(top), bot["y1"] + 2.5 * _h(bot)
        seq = []
        for A in anchors:
            if abs(A["x0"] - x0) >= 0.04 * W or A["y1"] < lo or A["y0"] > hi:
                continue
            if is_value_token(A):
                if parse_money(A["t"].strip()) is not None:
                    seq.append((A["y0"], "v"))
            elif id(A) in ids or (letters_ratio(A["t"]) >= 0.5 and len(squash(A["t"])) >= 3):
                seq.append((A["y0"], "l"))
        seq.sort()
        if len(seq) < 2:
            continue
        if seq[0][1] == "v" and seq[-1][1] == "l":
            up += 1
        elif seq[0][1] == "l" and seq[-1][1] == "v":
            down += 1
    return up >= 1 and down == 0


def column_headers(anchors, W):
    """Text that heads a column of two or more aligned values with nothing but values between (a table header,
    e.g. 'Amount'). Such text never owns a value by being above it."""
    def valueish(a):
        t = a["t"].strip()
        return is_value_token(a) or (any(c.isdigit() for c in t) and len(t) <= 14 and " " not in t)
    vals = [a for a in anchors if valueish(a)]
    texts = [a for a in anchors if not valueish(a)]
    out = set()
    for A in texts:
        below = [V for V in vals if V["y0"] > A["y1"] - 2 and (abs(V["x1"] - A["x1"]) < 0.015 * W or abs(V["x0"] - A["x0"]) < 0.015 * W)]
        if len(below) < 2:
            continue
        below.sort(key=lambda V: V["y0"])
        lo, hi = min(A["x0"], below[0]["x0"]), max(A["x1"], below[0]["x1"])
        blocked = any(T is not A and T["y0"] > A["y1"] - 2 and T["y1"] <= below[1]["y1"] and T["x1"] > lo and T["x0"] < hi
                      for T in texts)
        if not blocked:
            out.add(id(A))
    return out


def DT_kind(t, fid):
    for f in t.fields:
        if f.id == fid:
            return f.kind
    return None


def _box_prefix(s, box):
    """Token starts with this box number ('1interest...', 'box1a...'), not a longer one ('12a', '1a' for box 1)."""
    if not box:
        return False
    bx = squash(box)
    s = re.sub(r"^(box)?0(?=[1-9])", r"\1", s)      # '01 Interest': two-digit box numbers
    for pre in (bx, "box" + bx):
        if s.startswith(pre):
            nxt = s[len(pre):len(pre) + 1]
            if not nxt or nxt.isdigit():
                return False
            if box.isdigit() and nxt in "abcde" and len(s) > len(pre) + 1 and not s[len(pre) + 1].isalpha():
                return False
            if box.isdigit() and nxt in "abcde" and s[len(pre):len(pre) + 2] in ("1a", "1b", "1c", "1d", "1e", "2a", "2b"):
                return False
            return True
    return False


def _first_letter(s, f):
    import re
    head = re.sub(r"^(box)?\d{1,2}[a-e]?", "", s)
    return bool(head) and any(squash(p)[:1] == head[:1] for p in f.labels)


WITHHOLD = re.compile(r"withh|takenout|heldback|deducted|taxpaid|kept|retain|retenid")
BASE = re.compile(r"subjectto|wages|earnings|compensation|pay(?!er|ee)")


def _is_tax_field(f):
    return f.id.endswith("_tax") or "withheld" in f.id


# Party words that differ by their ending: the payer pays the payee, the employer employs the employee. A fuzzy
# match must not cross from one side to the other ('Payee TIN' is one letter from 'Payer TIN').
PARTY_STEMS = ("pay", "employ", "transfer", "grant", "assign", "lesso", "mortgag")
_GIVER = re.compile(r"(" + "|".join(PARTY_STEMS) + r")(?:er|or|r)(?!ee)")
_TAKER = re.compile(r"(" + "|".join(PARTY_STEMS) + r")ee")


def _says_payee(s):
    """'payee', or OCR of it: the fifth letter a shape OCR makes of 'e' ('payep tin'), not of 'r' ('payes 1in',
    'payeins', 'payers')."""
    i = s.find("paye")
    return i >= 0 and s[i + 4:i + 5] in ("e", "c", "o", "p", "f")


def _party_side(s):
    """'giver', 'taker', or None for a squashed label."""
    g, t = bool(_GIVER.search(s)), bool(_TAKER.search(s))
    return "giver" if g and not t else "taker" if t and not g else None


def _meaning_fits(f, s):
    """Wording that says 'withheld' (taken out, held back, deducted) labels a tax box; wording that says 'wages'
    or 'pay subject to' without it labels the amount the tax is on. Party wording ('payee', 'employee') labels the
    recipient's fields only, and 'payer' / 'employer' the payer's. Keeps fuzzy matches on the right side."""
    if f.kind in ("name", "tin") and f.party in ("payer", "recipient"):
        side = _party_side(s)
        if side == "taker" and f.party == "payer" and not any(_party_side(squash(p)) == "taker" for p in f.labels):
            return False
        if side == "giver" and f.party == "recipient" and not any(_party_side(squash(p)) == "giver" for p in f.labels):
            return False
    if f.kind != "money":
        return True
    w = bool(WITHHOLD.search(s))
    if w and not _is_tax_field(f):
        return False
    if _is_tax_field(f) and not w and BASE.search(s):
        return False
    return True


ID_WORD = re.compile(r"\b(tin|ein|ssn|itin|id|no|num|nr|number)\b|ident|federal|social\s*sec|taxpayer|#|\bfein|\btax\s*id", re.I)
ID_SQ = re.compile(r"tin|ein|ssn|ident|federal|socialsec|taxpayer|number|taxid|idno|taxref|steuernr")
GIVER_WORDS = re.compile(r"\b(payer|employer|lender|partnership|issuer|filer|trustee|insurer|paid\s*by|issued\s*by)\b", re.I)
TAKER_WORDS = re.compile(r"\b(recipient|employee|worker|borrower|partner|payee|member|beneficiary|student|"
                         r"paid\s*to|issued\s*to|prepared\s*for|statement\s*for|to\s*\(\s*you|\(\s*you\s*\))", re.I)
COPY_LINE = re.compile(r"c[o0]py|record|reprint|duplicate|keep|furnished|instruction|"
                       r"^for(?:the)?(?:recipient|payer|payee|borrower|employee|partner|student|lender|insured)")  # squashed
# printed furniture of the official forms: the OMB/year block, revision line, e-file logo, the side notice. Never a
# box's label, so it cannot claim a value from the label that owns it
FURNITURE = re.compile(r"forcalendaryear|calendaryear|ombno|^\(?rev|^form\d|copyb|forrecipient|safeaccurate|irsgov|"
                       r"efile|departmentofthetreasury|importanttax|^fast|visittheirs|caution|informationandis|"
                       r"beingfurnished|negligence|sanctionmay|taxableandtheirs|notbeenreported|^taxyear|imposedonyou|"
                       r"irsdetermines|underpayment|requiredtofile|informationinboxes|furnishedto|tofileareturn|"
                       r"^for(?:payer|recipient|borrower|employee)|penaltyorother|hasnotbeen|thisincomeis|ifyouare|"
                       r"^thirsifyou|^theirs|mayhavetopay|^through\d")


def _furniture(A):
    return bool(FURNITURE.search(squash(A["t"])))
MONEY_WORDS = re.compile(r"income|interest|wage|tax(?!\s*(?:id|no\b|num|nr\b|\#))|dividend|proceeds|royalt|rent|withh|earn|sold|cost|"
                         r"premium|payment|compens|distribut|gain|charge|fee", re.I)


def _party_line(s):
    """A numbered line that names a party's name or number ('1 Name of employee', '8 Employer identification
    number', '5 Recipient's SSN'), on squashed text."""
    return bool(re.search(r"nameof|name\(|sname|identificationnumber|\(ein\)|ein$|ssn|securitynumber|tin$", s))


def _money_line(text):
    """'Tips for social security', 'Social security tax withheld', 'Medicare wages': a money box's label that names
    social security, not an identifying number (it never says 'number', 'no.', 'SSN' or 'ID')."""
    s = squash(text)
    return bool(re.search(r"tips?|wage|medicare|withh|compens|benefit", s)) and \
        not re.search(r"number|ssn|ident|taxid|tin$|no$|nr$|#", s + ("#" if "#" in text else ""))


def _id_words(text):
    """Does a label line say it is an identifying number ('TIN', 'EIN', 'SSN', 'federal no.', 'tax ID')?"""
    return bool(ID_WORD.search(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)) or ID_SQ.search(squash(text)))


def party_words(text):
    """'payer' / 'recipient' / None: which party a short label line names, by its words. 'Paid by', 'Employer',
    'Lender' name the one who pays or files; 'Paid to', 'Worker', 'Your' the person the form is about. Each half of
    a two-wording label is read; the first half decides."""
    parts = label_halves(text) or [text]
    for p in parts:
        p = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", p)
        if role_label(p):      # 'From (company)' / 'To (staff member)': the preposition gives the side
            m = re.match(r"\s*(from|de|by|to|a|para|pour)\b", p, re.I)
            if m:
                return "payer" if m.group(1).lower() in ("from", "de", "by") else "recipient"
        g, k = bool(GIVER_WORDS.search(p)), bool(TAKER_WORDS.search(p))
        if g != k:
            return "payer" if g else "recipient"
    return None


def _party_label(f, text):
    """A short line that names a party (and, for a TIN, says it is an identifier) labels that party's name or
    TIN when the form's own wording is not on the page: a weak label (0.76), never accepted on wording alone."""
    if f.kind not in ("name", "tin") or f.party not in ("payer", "recipient"):
        return False
    body = text.split(":", 1)[0]
    halves = label_halves(body) or [body]
    if any(len(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", h).split()) > 4 for h in halves) or \
            re.search(r"c[o0]py|address|direcci|street|city", body, re.I):
        return False
    if (f.kind == "tin") != _id_words(body) or MONEY_WORDS.search(body):
        return False
    side = party_words(body)
    if side is None and f.kind == "tin" and re.search(r"\byour?", body, re.I):
        side = "recipient"       # 'Your tax ID': the form is addressed to the recipient
    if side is None and f.kind == "tin":
        low = body.lower()
        side = "recipient" if re.search(r"ssn|social\s*sec", low) else "payer" if re.search(r"\bein\b|fein|federal", low) else None
    return side == f.party


BOX_GRID = [False]      # set by find_labels for the page it last read


def find_labels(t, anchors, W, H):
    """{field id: (anchor, score)} with each anchor used by at most one field (1095-A totals excepted)."""
    fields = t.fields
    title_ids = set()
    for ai, a in enumerate(anchors):
        if a["y1"] < 0.075 * H:
            s = squash(a["t"])
            if s[:1].isdigit():
                continue
            if any(label_score(squash(p), s) >= 0.85 for p in t.titles + t.codes):
                title_ids.add(ai)
    # box-number grid: when the lines of three or more of this form's boxes start with their box numbers, a line
    # starting with a box number is that box's label whatever its wording (a weak label, always reviewed)
    boxes = {squash(f.box) for f in fields if f.box and f.kind == "money"}
    grid = {b for b in boxes for a in anchors if not is_value_token(a) and _box_prefix(squash(a["t"]), b)
            and letters_ratio(a["t"]) >= 0.5}
    grid = len(grid) >= 3
    BOX_GRID[0] = grid
    other_boxes = {f.id: [g.box for g in fields if g.box and squash(g.box) != squash(f.box or "")] for f in fields}
    field_boxes = {squash(g.box) for g in fields if g.box}
    pairs = stacked_pairs(anchors, W)
    pool = [(ai, a, None) for ai, a in enumerate(anchors)] + [(len(anchors) + k, m, (i, j)) for k, (i, j, m) in enumerate(pairs)]
    cands = []
    for f in fields:
        for ai, a, pair in pool:
            if ai in title_ids or (pair and (pair[0] in title_ids or pair[1] in title_ids)) or is_value_token(a):
                continue
            inline = find_inline_value(a["t"])
            text = inline[0] if inline else a["t"]
            s = squash(text)
            if not s or any(squash(n) in s for n in f.nots):
                continue
            if re.match(r"^c[o0]py[abc12]", s):
                continue      # 'Copy B For Recipient' names the copy of the form, not a box
            if COPY_LINE.search(re.sub(r"\(?seeinstructions.*$", "", s)) and (f.kind == "name" or (f.kind == "tin" and not _id_words(text))):
                continue      # 'Recipient record', "Employee's copy": which copy this is, not a party's label
            best = 0.0
            halves = [squash(h) for h in label_halves(text)]
            for p in f.labels:
                if "payee" in squash(p) and not _says_payee(s):
                    continue      # 'payee' is one letter from 'payer': it counts only when the page says it
                best = max(best, label_score(squash(p), s))
                for hs in halves:      # a two-wording line: each wording is read on its own, a little less sure
                    best = max(best, 0.95 * label_score(squash(p), hs))
            if f.kind == "tin" and best >= 0.74 and not _id_words(text):
                best = 0.0        # a TIN's label says it is a number ('Employer / Empleador' is the name's label)
            if f.kind == "tin" and _money_line(text):
                continue          # 'Tips for social security', 'Social security wages': a money box, not the SSN
            if best < 0.74 and _party_label(f, text):
                best = 0.76
            mb = re.match(r"^(?:box)?(\d{1,2}[a-e]?)[a-z]", s) if f.kind in ("name", "tin") else None
            if mb and (mb.group(1) in field_boxes or mb.group(1)[:-1] in field_boxes or not _party_line(s)):
                continue          # a line that starts with a box number labels that box, not a party's name or TIN
            if f.kind == "name" and _id_words(text) and ((inline and parse_tin(inline[1])) or any(
                    o is not a and parse_tin(o["t"]) and 0 <= o["x0"] - a["x1"] <= 0.1 * W
                    and min(o["y1"], a["y1"]) - max(o["y0"], a["y0"]) >= 0.5 * (a["y1"] - a["y0"]) for o in anchors)):
                continue          # 'Partnership tax ref. 00-9237081' carries a TIN: it labels the TIN, not the name
            if f.kind in ("name", "tin") and box_ref(text):
                continue          # 'Tips (Social Security) (box 7)' names a box: not a party's name or TIN
            boxed = _box_prefix(s, f.box)
            if f.box and not boxed and any(_box_prefix(s, b) for b in other_boxes[f.id]):
                continue          # '17 State tax withheld' starts with another of this form's box numbers
            if boxed and best >= 0.6:
                best = min(1.0, best + 0.08)
            if boxed and f.kind == "money" and best < 0.74 and (best >= 0.38 or _first_letter(s, f) or grid):
                best = 0.62          # box number read, words garbled or new: a weak label, always reviewed
            if not _meaning_fits(f, s):
                continue
            ref = box_ref(a["t"])
            ref = squash(ref) if ref else None
            if f.box and ref and ref != squash(f.box):
                continue          # the line names another box
            if f.box and ref and ref == squash(f.box) and not boxed:
                # 'Pay subject to income tax (box 1)': the page names the box; the wording only has to be close
                best = max(best, 0.86 if best >= 0.5 else 0.76)
            if best >= 0.74 or (boxed and best == 0.62):
                # a pair must beat its first line alone, or it is just two labels stacked
                # equal scores: a line that says 'name' (or 'TIN', 'number') beats a bare role word ('Borrower')
                hint = 0.004 if (f.kind == "name" and "name" in s) or \
                    (f.kind == "tin" and re.search(r"tin|ssn|number|ein|ident", s)) else 0.0
                cands.append((best + hint + (0.05 if boxed else 0) - (0.001 if pair else 0), len(squash(f.labels[0])), f.id, ai, best, a, pair))
    cands.sort(key=lambda c: (-c[0], -c[1]))
    got, used = {}, set()
    for _, _, fid, ai, score, a, pair in cands:
        if fid in got:
            continue
        keys = {ai} | (set(pair) if pair else set())
        shared = fid.startswith("annual_")
        if keys & used and not shared:
            continue
        got[fid] = (a, score)
        used |= keys
    return got


def _ocr_factor(c, digital):
    if digital:
        return 1.0
    return max(0.05, min(1.0, (c - 0.45) / 0.45))


def extract(code, pages):
    """{field id: {"value", "conf", "page", "box": [x0,y0,x1,y1], "why": [...]}}"""
    from . import learn
    learn.apply()
    t = DT.BY_CODE[code]
    best_page, best_n, best_res = 0, -1, None
    cand = [pi for pi, p in enumerate(pages[:4]) if not cover_like(p)] or [0]
    for pi in cand[:3]:
        p = pages[pi]
        res = _extract_page(t, p)
        # labels found, then values read: a fax cover sheet or transmission report reads few of either
        n = sum(1 for r in res.values() if r.get("label")) + 0.5 * sum(1 for r in res.values() if r.get("value"))
        if n > best_n:
            best_page, best_n, best_res = pi, n, res
    for r in best_res.values():
        r["page"] = best_page
    if not is_lowres(pages[best_page]):
        from .crosscheck import structural
        structural(t, best_res, pages[best_page])
    if is_lowres(pages[best_page]):
        # a fax: 0/6, 0/8 and 1/7 swap too easily to accept any digit unseen
        for r in best_res.values():
            if r["conf"] >= 0.8:
                r["conf"] = 0.79
                r["why"].append("fax or low-resolution page: checked by a person")
    if os.environ.get("TAXINTAKE_OFFICIAL", "1") != "0":
        from . import official            # the official IRS layout, when the page is the official form
        official.apply(t, best_res, pages[best_page], is_lowres(pages[best_page]))
    if code == "W2":
        from .crosscheck import w2_arithmetic   # an arithmetic match is evidence even on a fax
        w2_arithmetic(best_res, split_tins(pages[best_page]["tokens"]), lowres=is_lowres(pages[best_page]))
    return best_res


COVER_RX = re.compile(r"includingcover|faxcover|coversheet|coverpage|transmissionreport|transmissionresult|"
                      r"numberofpages|pagesincluding|confidentialitynotice")


def cover_like(page):
    """A fax cover sheet or transmission report (no form on it): 'FAX', 'To:', 'From:', 'Pages: 2 including
    cover'. Such a page is never the form's page when the file has another."""
    s = squash(" ".join(t["t"] for t in page.get("tokens", [])))
    return bool(COVER_RX.search(s)) or (s.count("fax") >= 1 and "from" in s and len(s) < 400 and
                                         not re.search(r"wages|interest|dividend|proceeds|mortgage|compensation", s))


def _extract_page(t, page):
    W, H = page["w"], page["h"]
    digital = page.get("source") == "text-layer"
    tokens = split_tins(page["tokens"])
    if digital:
        tokens = [x for t in tokens for x in _lead_amount(t)]
    anchors = merge_labels(tokens, W)
    labels = find_labels(t, anchors, W, H)
    grid = BOX_GRID[0]
    # a label that won on its first line still owns its wrapped second line
    chosen = {id(a) for a, _ in labels.values()}
    for i, j, m in stacked_pairs(anchors, W):
        for fid, (a, sc) in list(labels.items()):
            if a is anchors[i] and id(anchors[j]) not in chosen and DT_kind(t, fid) != "name":
                labels[fid] = (m, sc)
    merged = [a for a, _ in labels.values() if len(a.get("parts", [])) > 1]
    if merged:
        drop = {id(p) for m in merged for p in m["parts"]}
        anchors = [a for a in anchors if id(a["parts"][0]) not in drop or len(a["parts"]) > 1] + merged
        anchors = [a for a in anchors if not (len(a["parts"]) == 1 and id(a["parts"][0]) in drop)]
    heads = column_headers(anchors, W)
    text_anchors = [a for a in anchors if not is_value_token(a) and id(a) not in heads]
    label_ids = {id(a) for a, _ in labels.values()}
    above = values_above_labels(labels, anchors, W, t)
    if above and _explained(t, labels, anchors, W, rel_cost) > _explained(t, labels, anchors, W, above_cost):
        above = False        # a grid that prints each value at the bottom of its box, just over the next label
    cost = above_cost if above else left_cost if values_left_of_labels(anchors, W) else rel_cost
    out = {}
    if t.code == "1095-A":
        return _f1095a(t, anchors, labels, W, digital)
    left = cost is left_cost
    for f in t.fields:
        cost = left_cost if left and f.kind == "money" else rel_cost if left else cost
        r = {"value": "", "conf": 0.0, "box": None, "why": [], "label": None}
        lab = labels.get(f.id)
        if lab:
            r["label"] = [round(lab[0][k]) for k in ("x0", "y0", "x1", "y1")]
            r["label_t"], r["label_c"] = lab[0]["t"], round(lab[0].get("c", 0), 3)
            if f.box and grid and _box_prefix(squash(lab[0]["t"]), f.box):
                r["box_no"] = True       # the label line starts with this box's number, on a numbered grid
        if f.kind == "name":
            _name(f, lab, anchors, label_ids, t, W, H, digital, r)
        elif lab is None:
            r["why"].append("label not found on the page")
            r["conf"] = 0.2
        else:
            _value(f, lab, anchors, text_anchors, W, digital, r, cost, cols=[a for a in anchors if id(a) in heads])
            if cost is above_cost and r["value"]:
                r["why"].append("this page prints values above their labels")
            if cost is left_cost and r["value"]:
                r["why"].append("this page prints values left of their labels")
        out[f.id] = r
    _shared_amounts(t, out, labels, anchors, text_anchors, W, digital, cost)
    _totals_row(t, out, labels, anchors, W, digital)
    from .fallback import fill      # digital pages too: unfamiliar wording leaves labels unfound there as well
    fill(t, tokens, out, W, H, lowres=is_lowres(page))
    from . import markers      # '#4' in a tile corner, 'Box 4' in a column of its own
    markers.apply(t, tokens, out, W, digital)
    if t.code == "1095-C" and "offer_code" in out:
        offer_code(tokens, out["offer_code"], W, digital)
    return out


def _explained(t, labels, anchors, W, cost):
    """How many amount labels get an amount of their own (no other label's nearest) under this reading direction."""
    best = {}
    for fid, (L, _) in labels.items():
        if DT_kind(t, fid) != "money":
            continue
        cs = [(c, id(V)) for V in anchors if V is not L and parse_money(V["t"].strip()) is not None
              for c in [cost(L, V, W)] if c is not None and rel_kind(L, V, W) != "right"]
        if cs:
            best[fid] = min(cs)[1]
    vals = list(best.values())
    return sum(1 for v in vals if vals.count(v) == 1)


TAIL_AMOUNT = re.compile(r"^(.*[A-Za-z)].*?)(?:\s+(-?\$?[0-9][0-9,]*\.[0-9]{2})|(?<=[A-Za-z)])(\d{1,3}(?:,\d{3})+\.\d{2}))$")


def _tail_amount(A):
    """A row label run together with the amount after it ('Short-term, basis reported 40,503.01'): the amount as a
    token of its own, placed by its share of the characters. Other tokens as they are."""
    if value_of(A["t"], "money"):
        return A
    m = TAIL_AMOUNT.match(A["t"].strip())
    if not m:
        return A
    amt = m.group(2) or m.group(3)
    n, k = len(A["t"].strip()), len(amt)
    w = A["x1"] - A["x0"]
    return {**A, "t": amt, "x0": A["x1"] - w * k / n, "parts": [A]}


def _totals_row(t, out, labels, anchors, W, digital):
    """A table with a total row (a broker's summary of proceeds and cost basis by term): an amount label heading a
    column takes the amount on the total row of its column, not the first row under it. The total row is the last
    row of the column when its row says 'Total' or when it is the sum of the rows above it, to the cent."""
    tots = [A for A in anchors if squash(A["t"]).startswith("total") and value_of(A["t"], "money") is None]
    for f in t.fields:
        if f.kind != "money" or f.id not in labels or f.id not in out:
            continue
        L = labels[f.id][0]
        inl = find_inline_value(L["t"])
        if inl and value_of(inl[1], "money"):
            continue           # 'Federal income tax withheld (4) ... 0.00': the label carries its own amount
        col = sorted((V for V in map(_tail_amount, anchors) if V is not None and V is not L
                      and V["y0"] > L["y1"] - 0.2 * _h(L)
                      and V["x1"] > L["x0"] - 0.02 * W and V["x0"] < L["x1"] + 0.02 * W
                      and value_of(V["t"], "money")), key=lambda V: V["y0"])
        rows = []
        for V in col:
            gap = V["y0"] - (rows[-1]["y1"] if rows else L["y1"])
            if gap > (2.5 if not rows else 1.6) * _h(V):
                break
            rows.append(V)
        if len(rows) < 2:
            continue
        nums = [float(value_of(V["t"], "money")[0] or 0) for V in rows]
        said = [i for i, V in enumerate(rows) if i >= 1 and any(
            T["x1"] <= L["x0"] and min(T["y1"], V["y1"]) - max(T["y0"], V["y0"]) > 0.3 * min(_h(T), _h(V)) for T in tots)]
        summed = [i for i in range(2, len(rows)) if nums[i] != 0 and abs(sum(nums[:i]) - nums[i]) < 0.005]
        if not (said or summed):
            continue
        last = rows[(summed or said)[0]]
        top = 0.86 if summed else 0.75      # a 'Total' row the sum does not confirm: checked by a person
        val, fixes = value_of(last["t"], "money")
        r = out[f.id]
        if val != r.get("value"):
            r["why"].append(f"the total row of this column holds {val} (the first row read {r.get('value')!r})")
            r.update(value=val, box=[round(last[k]) for k in ("x0", "y0", "x1", "y1")], ocr=last["t"],
                     conf=round(min(top, _ocr_factor(last["c"], digital) ** 0.6 * 0.9 * 0.8 ** fixes), 3))


def _under(L, V):
    """V sits inside L's box on a form that prints values under their labels: below L, overlapping its columns."""
    return V["y0"] >= L["y1"] - 0.3 * _h(L) and V["x0"] < L["x1"] and V["x1"] > L["x0"]


def _shared_amounts(t, out, labels, anchors, text_anchors, W, digital, cost):
    """One printed amount taken by two boxes (a tilted photo puts box 2's amount on box 1's label row). The box whose
    label the amount sits under keeps it; the other box is read again without it, and goes to review."""
    groups = {}
    for f in t.fields:
        r = out.get(f.id) or {}
        if f.kind == "money" and r.get("value") and r.get("box") and labels.get(f.id):
            groups.setdefault(tuple(r["box"]), []).append(f)
    for box, fs in groups.items():
        if len(fs) < 2:
            continue
        V = next((a for a in anchors if [round(a[k]) for k in ("x0", "y0", "x1", "y1")] == list(box)), None)
        if V is None:
            continue
        owners = [f for f in fs if _under(labels[f.id][0], V)]
        for f in fs:
            r = out[f.id]
            if len(owners) == 1 and f is not owners[0]:
                r2 = {"value": "", "conf": 0.0, "box": None, "why": [], "label": r.get("label")}
                _value(f, labels[f.id], [a for a in anchors if a is not V], text_anchors, W, digital, r2, cost)
                keep = {k: r[k] for k in ("label", "label_t", "label_c", "box_no") if k in r}
                r.clear()
                r.update(r2, **keep)
                r["why"].append(f"the amount first read here sits under box {owners[0].box}'s label; read again without it")
                r["conf"] = min(r["conf"], 0.79)
                r["reread"] = True
            elif len(owners) != 1:
                r["conf"] = min(r["conf"], 0.6)
                r["why"].append("the same printed amount was read for two boxes")


OFFER_CODES = set("1" + c for c in "ABCDEFGHJKLMNOPQRSTU")      # 1095-C line 14 (no 1I)


def code_14(text):
    """'1A', '1 A', 'IA', 'lA.', '|E' -> a valid line-14 code, or None. A leading 1 that OCR read as I, l, |, ! or ]
    is put back; nothing else is guessed."""
    s = re.sub(r"[\s.,:;'\"`]", "", text or "").upper()
    if len(s) == 2 and s[0] in "1IL|!]J":
        s = "1" + s[1]
    return s if s in OFFER_CODES else None


def offer_code(tokens, r, W, digital):
    """1095-C line 14: the code sits in the 'All 12 months' column on the label's row (or one per month). The label
    finder often loses it to the column header above it, so the row is read on its own: the code under the
    'All 12 months' header, else the one code every month column shows."""
    heads = [a for a in tokens if re.search(r"al+12mon|al+twelvemon", squash(a["t"]))]
    labs = [a for a in tokens if re.match(r"^14\W?(off|ofl|oft|ofer|ofter|0ff)", squash(a["t"]).replace(".", ""))
            or re.match(r"^14\W*of+[et]?er", a["t"].lower().replace(" ", ""))]
    found = []
    for H in heads:
        h = max(4.0, _h(H))
        wd = H["x1"] - H["x0"]
        for V in tokens:
            v = code_14(V["t"])
            if v and V["y0"] >= H["y1"] - 0.3 * h and V["y0"] <= H["y1"] + 3.5 * h and \
                    V["x1"] > H["x0"] - 0.3 * wd and V["x0"] < H["x1"] + 0.3 * wd:
                found.append((V["y0"] - H["y1"], V, v, "the code under 'All 12 months' on line 14"))
    if not found and labs:
        L = min(labs, key=lambda a: a["x0"])
        h = max(4.0, _h(L))
        row = [(V["x0"], V, code_14(V["t"])) for V in tokens
               if code_14(V["t"]) and V["x0"] > L["x1"] and L["y0"] - 0.5 * h <= _cy(V) <= L["y1"] + 2.5 * h]
        row.sort(key=lambda x: x[0])
        if row and (len({v for _, _, v in row}) == 1 or row[0][0] < L["x1"] + 0.12 * W):
            found.append((0, row[0][1], row[0][2], "the code on line 14 beside its label"))
    if not found:
        return
    found.sort(key=lambda x: x[0])
    _, V, v, why = found[0]
    if r.get("value") == v:
        return
    c = _ocr_factor(V["c"], digital) ** 0.6
    conf = 0.86 if c >= 0.85 else round(min(0.79, c), 3)
    if r.get("value") and r["value"] != v:
        conf = min(conf, 0.6)
        r["why"].append(f"line 14 read two ways: {r['value']!r} and {v!r}")
    r.update(value=v, conf=conf, box=[round(V[k]) for k in ("x0", "y0", "x1", "y1")], ocr=V["t"])
    r["why"] = [w for w in r["why"] if not w.startswith("unreadable value") and "never left blank" not in w
                and w != "box is blank"] + [why]


LOWRES_PPI = 150


FAX_MARKS = [re.compile(p, re.I) for p in (
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\D{0,3}\d{1,2}:\d{2}",           # transmit date and time
    r"\b\d{1,2}[-.]\d{1,2}[-.]\d{2,4}\D{0,3}\d{1,2}:\d{2}",
    r"\bfrom\s*[:.]", r"\bfax\b", r"\b[rt]x\s*\d", r"\bp\.?\s*\d{1,3}\s*/\s*\d{1,3}\b", r"\bp\.\s*\d{3}\b",
    r"\bpage\s*\d{1,3}\s*(?:/|of)\s*\d{1,3}\b", r"\bjob\s*#?\s*\d")]


def fax_header(page):
    """The line a fax machine or fax server stamps across the top or bottom edge of every page it sends (date and
    time, 'FROM:', page 'P.001/002', 'RX 10:15', 'Fax'), or None."""
    H = page.get("h") or 1
    band = [t for t in page.get("tokens", []) if t["y1"] < 0.045 * H or t["y0"] > 0.955 * H]
    for t in band:
        for rx in FAX_MARKS:
            if rx.search(t["t"]):
                return t["t"]
    # a garbled stamp ('Received08/15/2@261o:03fromRiverbend | Page | of 1'): read each edge line as one squashed
    # string; a transmission word plus a date, a time or a page count is a fax stamp
    for edge in (True, False):
        line = sorted((t for t in band if (t["y1"] < 0.045 * H) == edge), key=lambda t: t["x0"])
        if not line:
            continue
        raw = " ".join(t["t"] for t in line)
        s = re.sub(r"[^a-z0-9/:]", "", raw.lower().replace("@", "0"))
        word = re.search(r"rec[e3]?[il1]?v|rcvd|recv|sent|from|fax|transmi|\b[rt]x", s)
        stamp = re.search(r"\d{1,2}/\d{1,2}/\w{2,4}|\d[o0\d]?:\d{2}|page\d{0,3}of\d{1,3}", s.replace("o:", "0:"))
        if word and stamp:
            return raw
    return None


def fax_kind(page):
    """Why a page counts as a fax, or None. A fax: 150 ppi or less; a fax image (a 1-bit or CCITT TIFF page); a
    1-bit page whose resolution is not square (fax standard mode, 204 x 98); a 1-bit page with a fax header line.
    A 1-bit PDF page at a square 200+ ppi with no fax header is a phone scanner app or office scanner in black and
    white mode: read like a scan, not capped like a fax."""
    info = page.get("info") or {}
    ppi = info.get("native_ppi")
    if ppi and min(ppi) <= LOWRES_PPI:
        return "low resolution"
    if info.get("fax_image"):
        return "fax image"
    if info.get("bilevel"):
        if ppi and max(ppi) / max(1.0, min(ppi)) > 1.3:
            return "fax resolution"
        if fax_header(page):
            return "fax header"
    return None


def is_lowres(page):
    return fax_kind(page) is not None


LEAD_AMOUNT = re.compile(r"^(\$?\d[\d,]*\.\d{2})\s+([a-z].*)$")


def _lead_amount(t):
    """A text layer that runs a box's amount into the fine print beside it ('375.36 to file a return, a ...'):
    the amount and the text as tokens of their own, placed by their share of the characters."""
    m = LEAD_AMOUNT.match(t["t"].strip())
    if not m:
        return [t]
    n, k = len(t["t"].strip()), len(m.group(1))
    xm = t["x0"] + (t["x1"] - t["x0"]) * k / n
    return [{**t, "t": m.group(1), "x1": xm}, {**t, "t": m.group(2), "x0": xm + (t["x1"] - t["x0"]) / n}]


def _xover(A, B):
    return max(0.0, min(A["x1"], B["x1"]) - max(A["x0"], B["x0"]))


def _value(f, lab, anchors, text_anchors, W, digital, r, cost=rel_cost, cols=()):
    L, lscore = lab
    want = "ein" if f.id.endswith("ein") or (f.party == "payer" and f.kind == "tin") else None
    inline = find_inline_value(L["t"])
    cands = []
    if inline:
        v = value_of(inline[1], f.kind, want)
        if v:
            cands.append((0.0, L, v))
    for V in anchors:
        if V is L:
            continue
        v = value_of(V["t"], f.kind, want)
        if not v:
            continue
        c = cost(L, V, W)
        if c is None:
            continue
        if rel_kind(L, V, W) == "below" and _blocked(L, V, text_anchors, W):
            continue
        if rel_kind(L, V, W) == "below" and any(H is not L and H["y1"] <= V["y0"] and _xover(V, H) > _xover(V, L)
                                                 and abs(_cy(H) - _cy(L)) < 0.6 * max(_h(H), _h(L)) for H in cols):
            continue          # a table cell under another header on L's own header row
        # is some other text clearly closer to this value? then it belongs to that label. A value on the label's
        # own row can only be taken by text on that row.
        stolen = False
        same_row = rel_kind(L, V, W) == "right"
        for A in text_anchors:
            if A is L or A is V:
                continue
            if same_row and rel_kind(A, V, W) != "right":
                continue
            if _furniture(A) or (not same_row and A["y1"] <= L["y0"] + 0.3 * _h(L) and A["x0"] < L["x1"]
                                 and A["x1"] > L["x0"] and V["y0"] >= L["y1"] - 0.3 * _h(L)) or \
                    (not same_row and A["x1"] <= L["x0"] + 0.01 * W and L["x0"] <= V["x0"] and rel_kind(A, V, W) == "right"):
                continue      # form furniture, or a label above L in L's column: L stands between it and V
            ca = cost(A, V, W)
            if ca is not None and ca < c * 0.72 and len(squash(A["t"])) >= 3 and not value_of(A["t"], f.kind, want):
                if _looks_like_label(A):
                    stolen = True
                    break
        if not stolen:
            cands.append((c, V, v))
    if not cands and f.kind == "code":
        # a code printed just left of its label on the same row ('1A   What was offered (code) (box 14)')
        for V in anchors:
            v = value_of(V["t"], f.kind, want) if V is not L else None
            c = left_cost(L, V, W) if v else None
            if c is not None and c < 0.1:
                cands.append((c, V, v))
    if not cands:
        # anything with digits where the value should be, that did not read as a value?
        junk = []
        for V in anchors:
            if V is L or not any(ch.isdigit() for ch in V["t"]) or _looks_like_label(V):
                continue
            c = cost(L, V, W)
            if c is not None and (c < 0.2 or rel_kind(L, V, W) == "right"):
                junk.append((c, V))
        r["value"] = ""
        r["box"] = r["label"]
        if junk:
            junk.sort(key=lambda x: x[0])
            V = junk[0][1]
            r["conf"] = 0.25
            r["why"].append(f"unreadable value: {V['t']!r}")
            r["box"] = [round(V[k]) for k in ("x0", "y0", "x1", "y1")]
            r["ocr"] = V["t"]
        else:
            r["conf"] = round(0.82 * lscore, 3)
            r["why"].append("box is blank")
            if f.kind == "code":
                r["conf"] = min(r["conf"], 0.4)
                r["why"].append("this code box is never left blank: the code was not read")
            if f.kind == "money" and _amount_in_box(L, anchors, text_anchors, W):
                r["conf"] = min(r["conf"], 0.5)
                r["why"].append("an amount sits inside this box's area: checked by a person")
        return
    cands.sort(key=lambda c: c[0])
    c0, V, (val, fixes) = cands[0]
    conf = _ocr_factor(V["c"], digital) ** 0.6 * (lscore ** 1.5)
    if len(cands) > 1 and cands[1][0] < max(0.02, c0) * 1.35 and cands[1][2][0] != val:
        conf *= 0.6
        r["why"].append("two values compete for this box")
    if fixes:
        conf *= 0.8 ** fixes
        r["why"].append(f"OCR repair x{fixes}")
    r["value"] = val
    r["conf"] = round(conf, 3)
    r["box"] = [round(V[k]) for k in ("x0", "y0", "x1", "y1")]
    r["ocr"] = V["t"]


def _amount_in_box(L, anchors, text_anchors, W):
    """Is an amount printed under L, inside L's box (left of the next label on L's row, above the next label under
    L), that L did not take? Then 'blank' is not a safe verdict."""
    hL = _h(L)
    right = [A["x0"] for A in text_anchors if A is not L and abs(_cy(A) - _cy(L)) < 0.6 * max(hL, _h(A))
             and A["x0"] > L["x1"] and _looks_like_label(A) and not _furniture(A)]
    x_end = min(right) if right else L["x1"] + 0.3 * W
    below = [A["y0"] for A in text_anchors if A is not L and A["y0"] > L["y1"] + 0.3 * hL and A["x0"] < x_end
             and A["x1"] > L["x0"] and _looks_like_label(A) and not _furniture(A)
             and not (abs(A["x0"] - L["x0"]) < 0.02 * W and A["y0"] - L["y1"] < 0.8 * hL)]
    y_end = min(below) if below else L["y1"] + 4 * hL
    for V in anchors:
        if parse_money(V["t"].strip()) is None or V["y0"] < L["y1"] - 0.3 * hL:
            continue
        if V["x0"] >= L["x0"] - 0.01 * W and V["x1"] <= x_end + 0.01 * W and V["y1"] <= y_end + 0.3 * hL:
            return True
    return False


def _blocked(L, V, text_anchors, W):
    """Is there another label between L and a value under it (above V, below L, over V's columns)? Then V is that
    label's value ('a Employee's SSN' / 'b Employer ID number (EIN)' / '00-1718397'). L's own wrapped second line
    does not count."""
    hL = _h(L)
    for B in text_anchors:
        if B is L or B is V or not _looks_like_label(B) or _furniture(B):
            continue
        if B["y0"] < L["y1"] - 0.2 * hL or B["y1"] > V["y0"] + 0.3 * _h(V):
            continue
        if B["x0"] >= V["x1"] or B["x1"] <= V["x0"]:
            continue
        if abs(B["x0"] - L["x0"]) < 0.02 * W and B["y0"] - L["y1"] < 0.8 * hL:
            continue
        return True
    return False


def _looks_like_label(A):
    s = A["t"].strip()
    return letters_ratio(s) >= 0.5 and len(squash(s)) >= 3


def _is_labelish(a, t):
    s = squash(a["t"])
    if not s or s in GENERIC:
        return True
    for f in t.fields:
        for p in f.labels:
            if label_score(squash(p), s) >= 0.8:
                return True
    for ph in t.titles + t.codes:
        if label_score(squash(ph), s) >= 0.8:
            return True
    import re
    if re.match(r"^(box)?\d{1,2}[a-e]?[a-z]", s) and letters_ratio(a["t"]) > 0.5:
        return True
    low = a["t"].lower()
    if any(squash(w) in s for w in ("description of property", "date sold", "telephone no", "zip code", "street address",
                                    "city or town", "or foreign postal")):
        return True
    if s in ("various", "seeattached", "none", "na", "corrected", "void", "total", "totals"):
        return True
    return any(w in low for w in ("telephone", "copy b", "omb no", "department of the", "tax year", "statement", "for recipient",
                                  "information", "keep for your", "www."))


def _name(f, lab, anchors, label_ids, t, W, H, digital, r):
    cands = []
    if lab:
        L, lscore = lab
        inline = L["t"].split(":", 1)
        if len(inline) == 2 and letters_ratio(inline[1]) > 0.6 and len(inline[1].strip()) >= 4:
            cands.append((0.0, L, inline[1].strip()))
        else:
            rest = strip_role(L["t"])      # 'To (you) Jane Doe' on one line: the name after the role label
            if rest != L["t"] and letters_ratio(rest) > 0.6 and len(squash(rest)) >= 4 and not _not_name(rest):
                cands.append((0.0, L, rest))
        for V in anchors:
            if V is L or id(V) in label_ids or is_value_token(V):
                continue
            s = strip_role(V["t"].strip())
            if letters_ratio(s) < 0.6 or len(squash(s)) < 4 or s[:1].isdigit() or _is_labelish(V, t) or _not_name(s):
                continue
            if f.party == "recipient" and len(s.split()) < 2 and not re.search(r"[a-z][A-Z]", s):
                continue          # a person's name has two words (OCR may drop the space: 'JaneDoe')
            if (f.party == "recipient" and any(ch.isdigit() for ch in s)) or re.search(r"[A-Za-z]{2}[ ,]*\d{5}\b", s):
                continue
            c = rel_cost(L, V, W)
            if c is None and V["y0"] > L["y1"] - 0.2 * _h(L):
                # official forms indent the label past a line letter ('B  Partnership's name ...') and type the
                # name from the box edge: a name starting a little left of its label is still under it
                c = rel_cost(dict(L, x0=L["x0"] - 0.025 * W), V, W)
                c = None if c is None else c + 0.01
            if c is not None and rel_kind(L, V, W) == "right" and V["x0"] - L["x1"] > 0.3 * W:
                c = None          # far along the label's row: another column's text ('... attached if checked')
            if c is not None and not (rel_kind(L, V, W) == "below" and _blocked(L, V, [a for a in anchors if not is_value_token(a)], W)):
                cands.append((c, V, s))
        if f.party == "recipient" and not cands:
            split = _split_name(L, anchors, label_ids, t, W)
            if split:
                cands.append(split)
    else:
        lscore = 0.75
        if f.party == "payer":
            # statements print the payer as the big header at the top
            top = [V for V in anchors if V["y1"] < 0.16 * H and letters_ratio(V["t"]) > 0.6 and len(squash(V["t"])) >= 4
                   and not V["t"].strip()[:1].isdigit() and not _is_labelish(V, t) and not _not_name(V["t"])
                   and not any(squash(c) in squash(V["t"]) for c in t.codes) and not re.search(r"(19|20)\d\d", V["t"])]
            top.sort(key=lambda V: -_h(V))
            if top:
                cands.append((0.1, top[0], top[0]["t"].strip()))
                r["why"].append("payer taken from the page header")
    if not cands:
        r["conf"] = 0.15
        r["why"].append("name not found" if lab else "label not found on the page")
        return
    cands.sort(key=lambda c: c[0])
    c0, V, s = cands[0]
    conf = _ocr_factor(V["c"], digital) ** 0.6 * (lscore ** 1.5)
    if len(cands) > 1 and cands[1][0] < max(0.02, c0) * 1.2:
        conf *= 0.75
        r["why"].append("two names compete")
    r["value"] = " ".join(s.split())
    r["conf"] = round(conf, 3)
    r["box"] = [round(V[k]) for k in ("x0", "y0", "x1", "y1")]
    r["ocr"] = V["t"]
    if s != V["t"].strip() and len(cands) == 1 and c0 > 0 and lab and f.party == "recipient" and " " in s:
        r["split_name"] = True      # joined from a first-name box and a last-name box


def _split_name(L, anchors, label_ids, t, W):
    """'e Employee's first name and initial | Last name' over 'Priyanka | Huxtable': a person's name typed into
    separate first-name and last-name boxes. The single words on the nearest row under L (within reach of L) are
    joined left to right. (cost, anchor, name) or None."""
    words = []
    for V in anchors:
        if V is L or id(V) in label_ids or is_value_token(V):
            continue
        s = V["t"].strip()
        if len(s.split()) != 1 or letters_ratio(s) < 0.8 or len(s) < 2 or _is_labelish(V, t) or any(ch.isdigit() for ch in s):
            continue
        c = rel_cost(L, V, W)
        if c is None or rel_kind(L, V, W) != "below" or _blocked(L, V, [a for a in anchors if not is_value_token(a)], W):
            continue
        words.append((c, V))
    if not words:
        return None
    words.sort(key=lambda x: x[0])
    first = words[0][1]
    row = [V for _, V in words if abs(_cy(V) - _cy(first)) < 0.6 * max(_h(V), _h(first))]
    if len(row) < 2:
        return None
    row.sort(key=lambda V: V["x0"])
    return (words[0][0] + 0.02, first, " ".join(V["t"].strip() for V in row[:3]))


def _f1095a(t, anchors, labels, W, digital):
    out = {}
    for f in t.fields:
        if f.kind == "money":
            continue
        r = {"value": "", "conf": 0.0, "box": None, "why": [], "label": None}
        lab = labels.get(f.id)
        if lab:
            r["label"] = [round(lab[0][k]) for k in ("x0", "y0", "x1", "y1")]
        if f.kind == "name":
            _name(f, lab, anchors, {id(a) for a, _ in labels.values()}, t, W, 0, digital, r)
        elif lab:
            _value(f, lab, anchors, [a for a in anchors if not is_value_token(a)], W, digital, r)
        else:
            r["conf"] = 0.2
            r["why"].append("label not found on the page")
        out[f.id] = r
    lab = labels.get("annual_premium") or labels.get("annual_slcsp") or labels.get("annual_aptc")
    row = []
    if lab:
        L, lscore = lab
        for V in anchors:
            if V is L:
                continue
            v = parse_money(V["t"])
            if v and abs(_cy(V) - _cy(L)) < 0.7 * max(_h(L), _h(V)) and V["x0"] > L["x1"]:
                row.append((V["x0"], V, v))
        row.sort(key=lambda x: x[0])
    for i, fid in enumerate(["annual_premium", "annual_slcsp", "annual_aptc"]):
        r = {"value": "", "conf": 0.2, "box": None, "why": [], "label": None}
        if lab:
            r["label"] = [round(lab[0][k]) for k in ("x0", "y0", "x1", "y1")]
        if lab and len(row) == 3:
            _, V, (val, fixes) = row[i]
            r["value"] = val
            r["conf"] = round(_ocr_factor(V["c"], digital) ** 0.6 * lab[1] ** 1.5 * (0.8 ** fixes), 3)
            r["box"] = [round(V[k]) for k in ("x0", "y0", "x1", "y1")]
            r["ocr"] = V["t"]
        elif lab:
            r["why"].append(f"annual totals row has {len(row)} amounts, expected 3")
            if i < len(row):
                _, V, (val, fixes) = row[i]
                r["value"] = val
                r["conf"] = 0.3
                r["box"] = [round(V[k]) for k in ("x0", "y0", "x1", "y1")]
        else:
            r["why"].append("annual totals row not found")
        out[fid] = r
    return out
