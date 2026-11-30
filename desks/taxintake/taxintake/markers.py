"""Box-number markers printed next to an amount rather than in front of its label: a '#4' in the corner of a tile,
a 'Box 4' / 'Line 4' cell in a column of its own beside the Dollars column. The marker says which box the amount
on its line belongs to whatever the label's wording, so it is a second way to find an amount; where it agrees
with the label it is evidence, where the label was not matched it fills the box (for review unless read clean)."""
import re

from .textnorm import parse_money, squash

MARK = re.compile(r"^(?:#|n[o0]\.?|b[o0]x|line|ligne|l[il]nea|casilla|case|item)\s*0?([0-9lIO|S]{1,2}[a-hA-H]?)\s*[.:]?$", re.I)
CENTS = re.compile(r"\d[.,]\d{2}\)?$|^\(?\$?\d{1,3}(,\d{3})+$")


def _box(t):
    m = MARK.match(t["t"].strip())
    if not m:
        return None
    s = m.group(1)
    s = re.sub(r"^S", "5", s)
    num = re.sub(r"[lI|]", "1", re.sub(r"O", "0", s[:2] if s[:2].isalnum() and not s[1:2].isalpha() else s[:1]))
    tail = s[len(num):] if len(s) > len(num) else ""
    if not num.isdigit():
        return None
    return str(int(num)) + tail.lower()


def _money(t):
    s = t["t"].strip()
    return parse_money(s) is not None and bool(CENTS.search(s)) and _box(t) is None


CODE = re.compile(r"^(?:[0-9][A-Z]{1,2}|[A-Z]{1,2}[0-9]?)$")      # a coded box: '1A', '2C', 'DD', 'W'


def _code(t):
    return bool(CODE.match(t["t"].strip())) and _box(t) is None


def _same_line(a, b):
    ov = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    return ov >= 0.35 * min(a["y1"] - a["y0"], b["y1"] - b["y0"])


def _rows(items):
    """Group tokens into printed lines."""
    rows = []
    for k in sorted(items, key=lambda k: (k["y0"] + k["y1"]) / 2):
        for row in rows:
            if any(_same_line(o, k) for o in row):
                row.append(k)
                break
        else:
            rows.append([k])
    return [sorted(r, key=lambda k: k["x0"]) for r in rows]


BARE = re.compile(r"^0?([0-9]{1,2}[a-hA-H]?)[.):]?$")
WORD = re.compile(r"^(?:#|n[o0]\.?|b[o0]x|line|item)\s*[.:]?$", re.I)


def _leads(t, tokens):
    """Nothing printed left of this token on its line: it starts the line."""
    return not any(o is not t and o["x1"] <= t["x0"] + 1 and _same_line(o, t) and squash(o["t"]) for o in tokens)


def _row_marks(tokens, W):
    """{id: box} for numbered rows: 'No.' and '4' read as two tokens ('No.' starting the line, the number right
    after it), and a column of bare row numbers ('1', '2', '4a') each starting its line, three or more, top to
    bottom in order. Used only when every marked line has one marker at its start (a No. | Item | Amount table)."""
    out = {}
    for a in tokens:
        if WORD.match(a["t"].strip()) and _leads(a, tokens):
            h = a["y1"] - a["y0"]
            nxt = [b for b in tokens if b is not a and _same_line(a, b) and 0 <= b["x0"] - a["x1"] <= 1.5 * h
                   and BARE.match(b["t"].strip())]
            if nxt:
                b = min(nxt, key=lambda b: b["x0"])
                out[id(a)] = (BARE.match(b["t"].strip()).group(1).lower(), b)
    bare = [t for t in tokens if BARE.match(t["t"].strip()) and _leads(t, tokens)]
    cols = []
    for t in sorted(bare, key=lambda t: t["x0"]):
        for col in cols:
            if abs(col[0]["x0"] - t["x0"]) <= 0.02 * W:
                col.append(t)
                break
        else:
            cols.append([t])
    for col in cols:
        col.sort(key=lambda t: t["y0"])
        nums = [int(re.match(r"\d+", BARE.match(t["t"].strip()).group(1)).group(0)) for t in col]
        if len(col) >= 3 and all(a <= b for a, b in zip(nums, nums[1:])) and nums[-1] <= 30:
            for t in col:
                out[id(t)] = (BARE.match(t["t"].strip()).group(1).lower(), None)
    return out


def _numbered_rows(tokens, W, boxes):
    """A No. | Item | Amount table: each line starts with its box number, the label follows, and the amount ends
    the line however wide the Item column is. {box: (amount token or None, marker token)}, or {}."""
    rm = _row_marks(tokens, W)
    used = {id(b) for _, b in rm.values() if b is not None}
    marks = {}
    for t in tokens:
        if id(t) in rm:
            marks[id(t)] = rm[id(t)][0]
        elif id(t) not in used and _box(t) and _leads(t, tokens):
            marks[id(t)] = _box(t)
    mine = [b for b in marks.values() if b in boxes]
    if len(set(marks.values())) < 3 or not mine or len(mine) != len(set(mine)):
        return {}
    mtoks = [t for t in tokens if id(t) in marks]
    lines = _rows(mtoks)
    if any(len(r) > 1 for r in lines):
        return {}
    # every other marker-shaped token must start its line too, or this is not a numbered table
    if any(_box(t) and id(t) not in marks and id(t) not in used for t in tokens):
        return {}
    lines = {}
    for m in mtoks:
        lines[id(m)] = sorted((t for t in tokens if t is not m and id(t) not in used and _same_line(m, t) and t["x0"] > m["x1"]),
                              key=lambda t: t["x0"])
    ends = sorted(l[-1]["x1"] for l in lines.values() if l and _money(l[-1]))
    if len(ends) < 2:
        return {}
    col = ends[len(ends) // 2]          # the amount column's right edge
    # a photo taken at an angle drifts the amount column against the labels; then lines cannot be trusted
    h = sorted(t["y1"] - t["y0"] for t in mtoks)[len(mtoks) // 2]
    left = [t for t in tokens if t["x1"] < col - 0.3 * W and squash(t["t"])]
    offs = []
    for t in tokens:
        if _money(t) and t["x1"] >= col - 0.15 * W and left:
            c = (t["y0"] + t["y1"]) / 2
            offs.append(min((((o["y0"] + o["y1"]) / 2 - c) for o in left), key=abs))
    if offs and max(offs) - min(offs) > 0.6 * h:
        return {}
    def ov(a, t):
        return (min(a["y1"], t["y1"]) - max(a["y0"], t["y0"])) / max(1.0, min(a["y1"] - a["y0"], t["y1"] - t["y0"]))
    # an amount on two numbered lines (a tilted photo) belongs to the line it overlaps most; the other line has no say
    owner = {}
    for m in mtoks:
        for t in lines[id(m)]:
            if _money(t) and (id(t) not in owner or ov(m, t) > ov(owner[id(t)], t)):
                owner[id(t)] = m
    out = {}
    for m in mtoks:
        b = marks[id(m)]
        if b not in boxes:
            continue
        line = lines[id(m)]
        money = [t for t in line if _money(t)]
        codes = [t for t in line if _code(t)]
        if money and owner.get(id(money[-1])) is not m:
            continue
        if money:
            out[b] = (money[-1], m)
        elif codes:
            out[b] = (codes[-1], m)
        elif line and not any(t["x1"] >= col - 0.15 * W for t in line):
            out[b] = (None, m)          # nothing in the amount column: the box is blank
        # else something unreadable sits where the amount goes: no say on this box
    return out


PANEL = re.compile(r"^\(?([0-9]{1,2}[a-hA-H]?)\)\s*[A-Za-z]")


def _panels(tokens, W, boxes):
    """'4) Label' panels: the box number opens the label and the amount is printed under it, inside the panel (from
    the label's left edge to the next panel's label on that line). {box: (amount token or None, label token)}."""
    labs = [t for t in tokens if PANEL.match(t["t"].strip())]
    nums = [PANEL.match(t["t"].strip()).group(1).lower() for t in labs]
    mine = [b for b in nums if b in boxes]
    if len(set(nums)) < 3 or not mine or len(mine) != len(set(mine)):
        return {}
    out, owner = {}, {}
    spans = {}
    for L in labs:
        h = L["y1"] - L["y0"]
        right = [o["x0"] for o in labs if o is not L and _same_line(o, L) and o["x0"] > L["x1"]]
        spans[id(L)] = (L["x0"] - 0.02 * W, min(right) if right else W, L["y1"], L["y1"] + 2.5 * h)
    for t in tokens:
        if not _money(t):
            continue
        cands = [L for L in labs if spans[id(L)][0] <= t["x0"] < spans[id(L)][1] and spans[id(L)][2] - 0.3 * (L["y1"] - L["y0"]) <= t["y0"] <= spans[id(L)][3]]
        if cands:
            owner[id(t)] = (min(cands, key=lambda L: t["y0"] - L["y1"]), t)
    got = {}
    for L, t in owner.values():
        got.setdefault(id(L), []).append(t)
    for L, b in zip(labs, nums):
        if b not in boxes:
            continue
        ts = got.get(id(L), [])
        if len(ts) > 1:
            continue                    # two amounts under one label: no say
        if not ts:
            x0, x1, y0, y1 = spans[id(L)]
            if any(o is not L and x0 <= o["x0"] < x1 and y0 - 2 <= o["y0"] <= y1 and squash(o["t"]) for o in tokens):
                continue                # something unreadable sits under the label: no say
        out[b] = (ts[0] if ts else None, L)
    return out


def find(tokens, W, boxes):
    """{box: (amount token or None, marker token)} for this form's money boxes, when three or more of them are
    printed as markers and every line agrees on which side of its marker an amount sits (a marker then the amount,
    as in a tile corner, or the amount then the marker, as in a Box column). None for a blank box."""
    rows_found = _numbered_rows(tokens, W, boxes)
    if rows_found:
        return rows_found
    marks = {id(t): b for t in tokens for b in [_box(t)] if b}
    mine = [b for b in marks.values() if b in boxes]
    # three or more boxes printed as markers (any of the form's boxes, named fields or not), each once
    if len(set(marks.values())) < 3 or not mine or len(mine) != len(set(mine)):
        return _panels(tokens, W, boxes)
    # a short token with a '#' that did not read as a number ('6#') still sits where a marker is
    garbled = {id(t) for t in tokens if id(t) not in marks and "#" in t["t"] and len(t["t"].strip()) <= 5}
    items = [t for t in tokens if id(t) in marks or id(t) in garbled or _money(t) or _code(t)]
    rows = [r for r in _rows(items) if any(id(k) in marks for k in r)]
    n = r_ok = l_ok = 0
    for row in rows:
        kinds = ["m" if id(k) in marks or id(k) in garbled else "$" for k in row]
        for i, c in enumerate(kinds):
            if c == "$":
                n += 1
                r_ok += i > 0 and kinds[i - 1] == "m"
                l_ok += i + 1 < len(kinds) and kinds[i + 1] == "m"
    # the page's order: nearly every amount on a marked line has a marker on that side (in a row of tiles the
    # next tile's marker also follows an amount, except at the row's end, so the other side counts fewer)
    right = n >= 2 and r_ok >= 0.8 * n and r_ok > l_ok
    left = n >= 2 and l_ok >= 0.8 * n and l_ok > r_ok
    if right == left:
        return _panels(tokens, W, boxes)
    out = {}
    for row in rows:
        for i, k in enumerate(row):
            b = marks.get(id(k))
            if b not in boxes:
                continue
            j = i + 1 if right else i - 1
            nxt = row[j] if 0 <= j < len(row) else None
            pick = nxt if nxt is not None and id(nxt) not in marks and id(nxt) not in garbled else None
            if pick is not None and abs(((pick["x0"] if right else k["x0"]) - (k["x1"] if right else pick["x1"]))) > 0.45 * W:
                pick = None
            out[b] = (pick, k)
    return out


def apply(t, tokens, out, W, digital):
    """Use the markers on a page: agreement is marked as evidence (r['marker']); an unmatched box is filled from its
    marker (r['marker_only']); a disagreement lowers the value's confidence."""
    boxes = {squash(f.box): f for f in t.fields if f.box and f.kind in ("money", "code")}
    found = find(tokens, W, set(boxes))
    if not found:
        return
    for b, (tok, m) in found.items():
        f = boxes[b]
        r = out.get(f.id)
        if r is None:
            continue
        if f.kind == "code":
            _code_box(f, r, tok, digital)
            continue
        if tok is not None and not _money(tok):
            continue             # a code beside a money box: the layout was misread here
        v = parse_money(tok["t"])[0] if tok is not None else ""
        r["marker_box"] = [round(m[k]) for k in ("x0", "y0", "x1", "y1")]
        if r.get("fallback") and r.get("value") and (tok is None or parse_money(tok["t"])[0] != r["value"]):
            r.update(value="", conf=0.2, box=None, fallback=False)      # a box-order guess gives way to the marker
            r["why"].append(f"box-order guess dropped: box {f.box}'s marker says otherwise")
        if tok is None:
            if not r.get("value"):
                r["marker_blank"] = True
                if r.get("conf", 0) < 0.6:
                    r["conf"] = 0.6
                    r["why"].append(f"box {f.box} marker with no amount beside it: box is blank")
            else:
                r["conf"] = min(r.get("conf", 0), 0.55)
                r["why"].append(f"box {f.box} marker has no amount beside it")
            continue
        if r.get("value") == v:
            r["marker"] = True
            r["why"].append(f"box number {f.box} printed by the amount")
            if r.get("fallback"):
                c = 1.0 if digital else max(0.05, min(1.0, (tok.get("c", 0) - 0.45) / 0.45))
                r.update(conf=max(r.get("conf", 0), round(0.7 * c, 3)), fallback=False, marker_only=True)
        elif not r.get("value") or r.get("conf", 0) < 0.5:
            c = 1.0 if digital else max(0.05, min(1.0, (tok.get("c", 0) - 0.45) / 0.45))
            r.update(value=v, conf=round(0.7 * c, 3), box=[round(tok[k]) for k in ("x0", "y0", "x1", "y1")], ocr=tok["t"],
                     marker=True, marker_only=True)
            r["why"].append(f"amount taken from box number {f.box} beside it (label wording not matched)")
        else:
            r["conf"] = min(r.get("conf", 0), 0.55)
            r["why"].append(f"box number {f.box} is printed by another amount")


def _code_box(f, r, tok, digital):
    """A coded box ('1095-C line 14: 1A'): the code beside the box's marker, for review."""
    if tok is None or not _code(tok):
        return
    v = tok["t"].strip()
    if r.get("value") == v:
        r["why"].append(f"box number {f.box} printed by the code")
        return
    if not r.get("value") or r.get("conf", 0) < 0.5:
        c = 1.0 if digital else max(0.05, min(1.0, (tok.get("c", 0) - 0.45) / 0.45))
        r.update(value=v, conf=round(0.7 * c, 3), box=[round(tok[k]) for k in ("x0", "y0", "x1", "y1")], ocr=tok["t"])
        r["why"].append(f"code taken from box number {f.box} beside it (label wording not matched)")
