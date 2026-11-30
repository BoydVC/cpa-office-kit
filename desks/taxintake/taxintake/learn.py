"""Learn label aliases from reviewer corrections.

A reviewer fix says "this field's value is V". If V is printed on the page, the
words just above it (or just left of it) are that office's wording for the
label. Those phrases go to config/aliases.json under the office name, and
extraction adds them to the field's labels on the next run.
"""
import json
import os
import re

from . import doctypes as DT
from .textnorm import squash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "config", "aliases.json")
_applied = {}


def office():
    return os.environ.get("TAXINTAKE_OFFICE", "main")


def load(path=None):
    path = path or PATH
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def apply(path=None):
    """Add the current office's aliases to the field labels (once per file change)."""
    path = path or PATH
    try:
        key = (path, office(), os.path.getmtime(path))
    except OSError:
        return 0
    if _applied.get(path) == key:
        return 0
    _applied[path] = key
    n = 0
    for code, fields in load(path).get(office(), {}).items():
        t = DT.BY_CODE.get(code)
        if not t:
            continue
        for f in t.fields:
            for phrase in fields.get(f.id, []):
                if phrase not in f.labels:
                    f.labels.append(phrase)
                    n += 1
    return n


def _norm(s):
    return re.sub(r"[^a-z0-9' ]+", " ", s.lower()).strip()


def _same(tok, value):
    a, b = squash(tok), squash(value)
    if not a or not b:
        return False
    da, db = re.sub(r"\D", "", a), re.sub(r"\D", "", b)
    if db and len(db) >= 3:
        return da == db
    return a == b or (len(b) > 4 and a == b.split()[0]) or b.startswith(a) and len(a) >= 4


def label_near(tokens, v):
    """Phrase just above v (x-overlapping), else just left of it on the same line."""
    h = max(8.0, v["y1"] - v["y0"])
    above, left = [], []
    for t in tokens:
        if t is v or not re.search(r"[A-Za-z]{3}", t["t"]):
            continue
        cy = (t["y0"] + t["y1"]) / 2
        if v["y0"] - 3 * h <= cy < v["y0"] and t["x1"] > v["x0"] - 2 * h and t["x0"] < v["x1"] + 6 * h:
            above.append(t)
        elif abs(cy - (v["y0"] + v["y1"]) / 2) < h / 2 and t["x1"] <= v["x0"] + 2 and v["x0"] - t["x1"] < 12 * h:
            left.append(t)
    pick = None
    if above:
        near = max(t["y1"] for t in above)
        pick = [t for t in above if abs(t["y1"] - near) < h / 2]
    elif left:
        x = max(t["x1"] for t in left)
        pick = [t for t in left if x - t["x1"] < 6 * h]
    if not pick:
        return None
    phrase = _norm(" ".join(t["t"] for t in sorted(pick, key=lambda t: t["x0"])))
    phrase = re.sub(r"^\d+[a-z]?\s+", "", phrase)  # box numbers
    return phrase if len(re.sub(r"[^a-z]", "", phrase)) >= 4 else None


def learn(out, office_name=None, path=None):
    """Read a batch's review log; return [(code, field, phrase)] added to the alias file."""
    from . import pipeline
    from .review import _page_cache, read_log
    batch = pipeline.load(out)
    docs = {d["id"]: d for d in batch["docs"]}
    found = []
    for e in read_log(out):
        if e.get("op") != "fix" or not e.get("after"):
            continue
        d = docs.get(e["doc"])
        if not d or d.get("type") not in DT.BY_CODE:
            continue
        pages = _page_cache(out, d) or []
        f = d.get("fields", {}).get(e["field"], {})
        order = [f.get("page") or 0] + [i for i in range(len(pages)) if i != (f.get("page") or 0)]
        for pi in order:
            if pi >= len(pages):
                continue
            hits = [t for t in pages[pi]["tokens"] if _same(t["t"], str(e["after"]))]
            phr = next((p for p in (label_near(pages[pi]["tokens"], t) for t in hits) if p), None)
            if phr:
                found.append((d["type"], e["field"], phr))
                break
    path = path or PATH
    data = load(path)
    o = data.setdefault(office_name or office(), {})
    added = []
    for code, fid, phr in found:
        t = DT.BY_CODE[code]
        fd = next((x for x in t.fields if x.id == fid), None)
        if not fd or phr in fd.labels or any(_norm(l) == phr for l in fd.labels):
            continue
        lst = o.setdefault(code, {}).setdefault(fid, [])
        if phr not in lst:
            lst.append(phr)
            added.append((code, fid, phr))
    if added:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
    return added
