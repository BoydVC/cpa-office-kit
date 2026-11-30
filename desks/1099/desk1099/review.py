"""The review log: one JSON line per keypress decision (approve, fix, skip), replayed over the computed batch."""
import datetime as dt
import json
import os

from .rules import ROOT

RUNS = os.path.join(ROOT, "runs")
DECISIONS = ("issue", "no_form", "hold")
FIXABLE = ("name", "business", "tin", "tin_type", "address", "citystatezip", "classification", "llc_code")


def _path(batch):
    return os.path.join(RUNS, batch, "review.jsonl")


def log(batch, vid, action, fix=None, note=""):
    if action not in ("approve", "fix", "skip", "reopen"):
        raise ValueError("action must be approve, fix, skip or reopen")
    e = {"at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "vendor": vid, "action": action, "fix": fix or {},
         "note": note}
    with open(_path(batch), "a") as f:
        f.write(json.dumps(e) + "\n")
    return e


def entries(batch):
    p = _path(batch)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def apply(b):
    """Replay the review log onto a loaded batch (in place)."""
    by = {v["id"]: v for v in b["vendors"]}
    for e in entries(b["batch"]):
        v = by.get(e["vendor"])
        if not v:
            continue
        if e["action"] == "approve":
            v["status"] = "approved"
        elif e["action"] == "skip":
            v["status"] = "skipped"
        elif e["action"] == "reopen":
            v["status"] = "pending" if v["review"] else "auto"
        elif e["action"] == "fix":
            fx = e.get("fix") or {}
            for k in FIXABLE:
                if k in fx:
                    v["recipient"][k] = fx[k]
            if fx.get("decision") in DECISIONS:
                v["decision"] = fx["decision"]
            if isinstance(fx.get("forms"), list):
                v["forms"] = fx["forms"]
            v["status"] = "fixed"
            v.setdefault("fixes", []).append(fx)
    return b
