"""The official IRS layouts as a template. Substitute forms must follow the official layout closely (IRS Pub. 1141
for the W-2, Pub. 1179 for the 1099s), and many forms arrive as the official form itself. When a page lines up with
the official Copy B page (its printed text lines found where the blank form has them, after one scale and shift on
each axis), each fill-in box is read where the form puts it: official.json holds the box rectangles and the printed
lines, taken from the blank public-domain PDFs by scripts/build_official.py.

What this adds to the label reading in extract.py:
- a value in its official box is checked against what the label reading took; when they differ, the box's value is
  offered and the field goes to review;
- a label the OCR garbled (a fax) no longer leaves the box unread: the box's value is offered, for review;
- an amount the label reading took for a box that is empty on the page goes to review;
- the W-2 Copy B page prints every value twice. Two prints read alike are two separate readings that agree; two
  prints read differently send the field to review, whatever its confidence."""
import json
import os
import random
import re

from .textnorm import parse_money, parse_tin, similar, squash

HERE = os.path.dirname(os.path.abspath(__file__))
_T = None
MIN_INLIERS = 6


def templates():
    global _T
    if _T is None:
        with open(os.path.join(HERE, "official.json")) as f:
            _T = json.load(f)
        for t in _T.values():
            t["sq"] = [squash(ln[0]) for ln in t["lines"]]
    return _T


def _c(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def register(code, page):
    """(sx, tx, sy, ty, inliers) mapping form points to page pixels, or None if the page is not this official form."""
    T = templates().get(code)
    if not T:
        return None
    W = page["w"]
    toks = [t for t in page["tokens"] if len(squash(t["t"])) >= 5]
    pairs, printed = [], set()
    for t in toks:
        st = squash(t["t"])
        for ln, sl in zip(T["lines"], T["sq"]):
            if abs(len(st) - len(sl)) > max(4, 0.4 * len(sl)):
                continue
            if st == sl or similar(st, sl) >= 0.78:
                pairs.append((_c(ln[1:5]), _c([t["x0"], t["y0"], t["x1"], t["y1"]])))
                printed.add(id(t))
    if len(pairs) < MIN_INLIERS:
        return None
    k0 = W / T["page"][0]
    tol = 0.012 * W
    rng = random.Random(7)
    best = None
    tries = min(1500, len(pairs) * (len(pairs) - 1))
    for _ in range(tries):
        (a, A), (b, B) = rng.sample(pairs, 2)
        if abs(a[0] - b[0]) < 40 or abs(a[1] - b[1]) < 40:
            continue
        sx = (A[0] - B[0]) / (a[0] - b[0])
        sy = (A[1] - B[1]) / (a[1] - b[1])
        if not (0.5 * k0 < sx < 1.6 * k0 and 0.5 * k0 < sy < 1.6 * k0 and abs(sx / sy - 1) < 0.12):
            continue
        tx, ty = A[0] - sx * a[0], A[1] - sy * a[1]
        inl = [(p, P) for p, P in pairs if abs(sx * p[0] + tx - P[0]) < tol and abs(sy * p[1] + ty - P[1]) < tol]
        if best is None or len(inl) > len(best):
            best = inl
    if not best or len(best) < MIN_INLIERS:
        return None
    # least squares on the inliers, each axis on its own
    def fit(us, vs):
        n = len(us)
        mu, mv = sum(us) / n, sum(vs) / n
        den = sum((u - mu) ** 2 for u in us) or 1.0
        s = sum((u - mu) * (v - mv) for u, v in zip(us, vs)) / den
        return s, mv - s * mu
    sx, tx = fit([p[0] for p, _ in best], [P[0] for _, P in best])
    sy, ty = fit([p[1] for p, _ in best], [P[1] for _, P in best])
    xs, ys = [p[0] for p, _ in best], [p[1] for p, _ in best]
    if max(xs) - min(xs) < 0.35 * T["page"][0] or max(ys) - min(ys) < 0.2 * T["page"][1]:
        return None          # anchors bunched in one corner: not enough to place every box
    return sx, tx, sy, ty, len({id(P) for _, P in best}), printed


def _box(m, r):
    sx, tx, sy, ty = m[:4]
    return [sx * r[0] + tx, sy * r[1] + ty, sx * r[2] + tx, sy * r[3] + ty]


def _inside(t, b, W, line):
    """Token centre inside the box, give or take a little (line = the page height of one 12-point form line). The
    box's printed label sits just above the fill-in area, so the box reaches up only a little."""
    cx, cy = _c([t["x0"], t["y0"], t["x1"], t["y1"]])
    return b[0] - 0.01 * W <= cx <= b[2] + 0.01 * W and b[1] - 0.15 * line <= cy <= b[3] + 0.45 * line


CODE14 = re.compile(r"^[1Il|!\]JT]\s?([A-HJ-U])[.,:;']?$")


def _parse(kind, text, want=None):
    if kind == "money":
        v = parse_money(text)
        return v[0] if v else None
    if kind == "tin":
        v = parse_tin(text, want)
        return v[0] if v else None
    if kind == "code":
        m = CODE14.match(text.strip())
        return "1" + m.group(1) if m else None
    if kind == "text":
        s = text.strip().replace(" ", "")
        return s if re.fullmatch(r"[A-Za-z0-9\-]{6,}", s) and any(c.isdigit() for c in s) else None
    return text.strip() or None


def read_box(page, m, parts, kind, want=None, block=False):
    """(value, ocr confidence, page box, text) read inside one official box (its parts joined), or None; ('', ...)
    when the box holds no text at all."""
    W = page["w"]
    got, conf, boxes = [], [], []
    for r in parts:
        b = _box(m, r)
        inside = [t for t in page["tokens"] if _inside(t, b, W, 12 * m[2]) and id(t) not in m[5]
                  and (kind not in ("money", "tin") or any(ch.isdigit() for ch in t["t"]))]
        if block and inside:      # a name and address block: its first line is the name
            top = min(inside, key=lambda t: t["y0"])
            h = top["y1"] - top["y0"]
            inside = [t for t in inside if abs(t["y0"] - top["y0"]) < 0.6 * h]
        inside.sort(key=lambda t: t["x0"])
        if inside:
            got.append(" ".join(t["t"] for t in inside))
            conf.append(min(t["c"] for t in inside))
            boxes.append([min(t["x0"] for t in inside), min(t["y0"] for t in inside),
                          max(t["x1"] for t in inside), max(t["y1"] for t in inside)])
    if not got:
        return ("", 1.0, None, "")
    text = " ".join(got)
    if kind in ("money", "tin", "code"):
        cands = [text] + [g for g in got]
        v = next((x for x in (_parse(kind, c, want) for c in cands) if x), None)
        if v is None:
            return None
    else:
        v = _parse(kind, text)
        if kind == "name" and v and (parse_tin(v) or parse_money(v) or len(squash(v)) < 4):
            return None
    box = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    return (v, min(conf), [round(x) for x in box], text)


def apply(t, res, page, lowres):
    """Check (and fill) the label reading in res against the official boxes. Changes res in place; returns the
    registration or None."""
    T = templates().get(t.code)
    if not T or page.get("source") == "text-layer":
        return None
    m = register(t.code, page)
    if not m:
        return None
    for f in t.fields:
        rects = T["fields"].get(f.id)
        r = res.get(f.id)
        if not rects or r is None:
            continue
        want = "ein" if f.id.endswith("ein") or (f.party == "payer" and f.kind == "tin") else None
        block = f.kind == "name" and len(rects[0]) == 1
        reads = [read_box(page, m, parts, f.kind, want, block) for parts in rects]
        vals = [x for x in reads if x is not None]
        nonempty = [x for x in vals if x[0]]
        lv = r.get("value") or ""
        if lv and f.kind in ("name", "text") and any(similar(squash(lv), sl) >= 0.85 for sl in T["sq"] if len(sl) >= 5):
            r["why"].append(f"{lv!r} is printed form text, not a filled-in value")
            r.update(value="", conf=0.3, official="printed text")
            lv = ""
        if f.kind == "name":
            if nonempty and lv and r.get("conf", 0) > 0.6 and similar(squash(lv), squash(nonempty[0][0])) < 0.5:
                r["conf"] = 0.6
                r["why"].append(f"the official box holds {nonempty[0][0]!r}, not this")
                r["official"] = "name differs"
            elif not lv and nonempty and len(squash(nonempty[0][0])) >= 4:
                v = nonempty[0]
                r.update(value=v[0], conf=0.6, box=v[2], ocr=v[3], official=True)
                r["why"] = [w for w in r.get("why", []) if "not found" not in w] + ["read in its box on the official form"]
            continue
        if len(nonempty) >= 2 and len({x[0] for x in nonempty}) > 1:
            pick = next((x for x in nonempty if x[0] == lv), nonempty[0])
            if pick[0] != lv:
                r.update(value=pick[0], box=pick[2], ocr=pick[3])
            r["conf"] = min(r.get("conf", 0), 0.6)
            r["why"].append("the two printed copies on the page read differently: " +
                            " / ".join(repr(x[0]) for x in nonempty))
            r["official"] = "copies differ"
            continue
        if nonempty:
            tv = nonempty[0]
            if lv == tv[0]:
                r["official"] = "agrees"
                if len(nonempty) >= 2 and not lowres and f.kind in ("money", "tin") and tv[1] >= 0.8 and \
                        r.get("conf", 0) >= 0.6 and not any("check failed" in w for w in r.get("why", [])):
                    r["conf"] = max(r["conf"], 0.86)
                    r["why"].append("read alike on both printed copies, each in its official box")
            elif not lv:
                r.update(value=tv[0], conf=min(0.7, max(0.3, tv[1] - 0.2)), box=tv[2], ocr=tv[3], official="filled")
                r["why"] = [w for w in r.get("why", []) if w not in ("box is blank",) and "not found" not in w] + \
                    ["read in its box on the official form (its label was not read)"]
            else:
                r["why"].append(f"the label reading took {lv!r}; the official box holds {tv[0]!r}")
                r.update(value=tv[0], conf=min(r.get("conf", 0), 0.6), box=tv[2], ocr=tv[3], official="box wins")
        elif f.kind in ("money", "tin") and len(vals) < len(reads):
            r["conf"] = min(r.get("conf", 0), 0.6)
            r["why"].append("the official box holds text that does not read as this kind of value")
            r["official"] = "box unreadable"
        elif lv and vals and all(x[0] == "" for x in vals) and f.kind == "money":
            r["conf"] = min(r.get("conf", 0), 0.6)
            r["why"].append("the official box for this amount looks empty on the page")
            r["official"] = "box empty"
    return m
