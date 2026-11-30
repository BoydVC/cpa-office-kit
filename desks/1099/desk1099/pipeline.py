"""Run a client batch: read the W-9 inbox, import the payment list, match, decide, save runs/<batch>/batch.json."""
import datetime as dt
import hashlib
import json
import os
import re

from . import engine, payments, proof, review, w9read
from . import rules as R

ROOT = R.ROOT
RUNS = os.path.join(ROOT, "runs")
CACHE = os.path.join(ROOT, "cache", "w9")
SAFE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def reader_version():
    """Hash of the reader's code, so a changed reader never reuses old cached readings."""
    h = hashlib.sha256()
    here = os.path.dirname(os.path.abspath(__file__))
    for m in ("w9read.py", "subw9.py", "subanchors.py", "formstruct.py", "certmean.py", "glyphs.py", "ocr.py", "w9layout.py", "spell.py", "labelmodel.py",
              "../config/lexicon.txt"):
        with open(os.path.join(here, m), "rb") as f:
            h.update(f.read())
    from . import labelmodel
    h.update(labelmodel.version().encode())          # model on/off and which model: separate caches
    return h.hexdigest()[:12]


def read_w9(path, use_cache=True):
    key = sha256(path)
    cp = os.path.join(CACHE, reader_version(), key + ".json")
    if use_cache and os.path.exists(cp):
        with open(cp) as f:
            r = json.load(f)
        r["file"] = os.path.basename(path)
        return r
    r = w9read.read(path)
    r["sha256"] = key
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp, "w") as f:
        json.dump(r, f)
    return r


def _read_all(files, use_cache, jobs):
    if jobs <= 1 or len(files) < 4:
        return [read_w9(p, use_cache) for p in files]
    import concurrent.futures as cf
    with cf.ProcessPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(read_w9, files, [use_cache] * len(files)))


def run(inbox, plist, client=None, batch="demo", use_cache=True, jobs=2, log=print):
    if not SAFE.match(batch):
        raise ValueError("batch names use letters, digits, dot, dash and underscore")
    client = dict(client or {})
    year = int(client.get("tax_year") or 2026)
    files = sorted(os.path.join(inbox, f) for f in os.listdir(inbox) if w9read.supported(f)) if inbox else []
    log(f"reading {len(files)} W-9 file(s)")
    w9s = _read_all(files, use_cache, jobs)
    for i, w in enumerate(w9s, start=1):
        w["id"] = f"W{i:03d}"
        w["path"] = os.path.abspath(files[i - 1])
    rows = payments.load(plist)
    vendors = payments.vendors(rows)
    log(f"imported {len(rows)} payment row(s) for {len(vendors)} vendor(s) from {os.path.basename(plist)}")
    sources = proof.load_from_client(client, plist)
    recs = engine.build(vendors, w9s, year, sources)
    b = {"batch": batch, "created": dt.datetime.now().strftime("%Y-%m-%d %H:%M %Z").strip(), "client": client,
         "tax_year": year, "payment_list": os.path.abspath(plist), "inbox": os.path.abspath(inbox) if inbox else "",
         "rows": len(rows), "w9s": w9s, "vendors": recs, "due": R.due_dates(year),
         "_proof_sources": {"prior": sources.get("prior") or [], "bank": sources.get("bank") or []},
         "label": "DRAFT for the preparer. Not filed, not sent, not tax or legal advice."}
    d = os.path.join(RUNS, batch)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "batch.json"), "w") as f:
        json.dump(b, f, indent=1)
    rl = os.path.join(d, "review.jsonl")
    if os.path.exists(rl):
        os.replace(rl, rl + ".old")        # a re-run starts a fresh review; the old log is kept beside it
    q = sum(1 for v in recs if v["review"])
    log(f"{len(recs)} vendors: {sum(1 for v in recs if v['decision'] == 'issue')} to draft, "
        f"{sum(1 for v in recs if v['decision'] == 'hold')} on hold, {q} in the review queue -> runs/{batch}/")
    return b


def load(batch):
    if not SAFE.match(batch or ""):
        raise KeyError("bad batch name")
    p = os.path.join(RUNS, batch, "batch.json")
    if not os.path.exists(p):
        raise KeyError(f"no batch {batch}")
    with open(p) as f:
        b = json.load(f)
    if b.get("tax_year"):
        b["due"] = R.due_dates(b["tax_year"])        # calendar facts follow the current rules, not the stored copy
    review.apply(b)
    return b


def batches():
    if not os.path.isdir(RUNS):
        return []
    return sorted(d for d in os.listdir(RUNS) if os.path.exists(os.path.join(RUNS, d, "batch.json")))


def totals(b):
    """Control totals for the batch (after review)."""
    t = {"rows": b["rows"], "vendors": len(b["vendors"]), "paid_total": 0.0, "card_total": 0.0, "by_kind": {},
         "forms": {"1099-NEC": 0, "1099-MISC": 0}, "boxes": {}, "hold": 0, "hold_amount": 0.0, "review_open": 0,
         "no_form": 0, "w9_files": len(b["w9s"]), "w9_unread": sum(1 for w in b["w9s"] if w.get("error")),
         "w9_unused": sum(1 for w in b["w9s"] if not w.get("used_by") and not w.get("error"))}
    for v in b["vendors"]:
        for k, a in v["totals"].items():
            t["by_kind"][k] = round(t["by_kind"].get(k, 0.0) + a, 2)
            t["paid_total"] += a
        t["card_total"] += v.get("card_total") or 0.0
        if v["decision"] == "issue":
            for fm in v["forms"]:
                t["forms"][fm["form"]] += 1
                for bx, a in fm["boxes"].items():
                    key = f"{fm['form']} box {bx}"
                    t["boxes"][key] = round(t["boxes"].get(key, 0.0) + a, 2)
        elif v["decision"] == "hold":
            t["hold"] += 1
            t["hold_amount"] += sum(sum(fm["boxes"].values()) for fm in v["forms"])
        else:
            t["no_form"] += 1
        if v["status"] in ("pending", "skipped"):
            t["review_open"] += 1
    t["paid_total"] = round(t["paid_total"] + t["card_total"], 2)
    t["card_total"] = round(t["card_total"], 2)
    t["hold_amount"] = round(t["hold_amount"], 2)
    return t
