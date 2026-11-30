"""Review actions: accept a field, correct it, set a document's type or client, mark a duplicate as not one.
Every action is appended to actions.jsonl with the hash of the line before it (a tamper-evident log, the same idea as
pilot-loop's action log in Ops Kit), and applied to batch.json."""
import datetime as dt
import hashlib
import json
import os
import threading

from . import doctypes as DT
from . import pipeline

LOCK = threading.Lock()
GENESIS = "0" * 64


def _log_path(out):
    return os.path.join(out, "actions.jsonl")


def read_log(out):
    p = _log_path(out)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def verify_log(out):
    prev = GENESIS
    for i, e in enumerate(read_log(out)):
        body = {k: v for k, v in e.items() if k != "hash"}
        h = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if e.get("prev") != prev or e.get("hash") != h:
            return False, i + 1
        prev = h
    return True, None


def _append(out, entry):
    log = read_log(out)
    entry["prev"] = log[-1]["hash"] if log else GENESIS
    entry["at"] = entry.get("at") or dt.datetime.now().isoformat(timespec="seconds")
    body = {k: v for k, v in entry.items() if k != "hash"}
    entry["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    with open(_log_path(out), "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def _doc(batch, did):
    for d in batch["docs"]:
        if d["id"] == did:
            return d
    raise KeyError(f"no document {did}")


def apply(out, action, who="reviewer", at=None):
    """action: {"op": accept|fix|type|client|not_duplicate, "doc", "field"?, "value"?}. Returns the updated doc."""
    with LOCK:
        batch = pipeline.load(out)
        d = _doc(batch, action["doc"])
        op = action["op"]
        if op in ("accept", "fix"):
            f = d["fields"].get(action["field"])
            if f is None:
                raise KeyError(f"{action['doc']} has no field {action['field']}")
            before = f.get("value", "")
            if op == "fix":
                f["value"] = str(action.get("value", "")).strip()
                f["status"] = "corrected" if f["value"] != before else "accepted"
            else:
                f["status"] = "accepted"
            f["reviewed_by"] = who
            entry = {"op": op, "doc": d["id"], "field": action["field"], "before": before, "after": f["value"], "who": who}
        elif op == "type":
            code = action["value"]
            if code not in DT.ALL_CODES:
                raise ValueError(f"unknown form type {code}")
            before = d["type"]
            d["type"] = code
            d["type_reviewed"] = True
            if code != before:
                d["fields"] = {}
                if code != DT.OTHER:
                    from .extract import extract
                    from .validate import check
                    cache = _page_cache(out, d)
                    if cache:
                        d["fields"] = extract(code, cache)
                        check(code, d["fields"])
                        for f in d["fields"].values():
                            f["status"] = "auto" if f["conf"] >= batch.get("auto_threshold", pipeline.AUTO) else "review"
            entry = {"op": op, "doc": d["id"], "before": before, "after": code, "who": who}
        elif op == "client":
            before = d.get("client")
            d["client"] = action.get("value") or None
            d["client_reviewed"] = True
            d["client_conf"] = 1.0 if d["client"] else 0.0
            d["client_why"] = "set by reviewer"
            entry = {"op": op, "doc": d["id"], "before": before, "after": d["client"], "who": who}
        elif op == "not_duplicate":
            before = d.get("duplicate_of")
            d.pop("duplicate_of", None)
            entry = {"op": op, "doc": d["id"], "before": before, "after": None, "who": who}
        else:
            raise ValueError(f"unknown action {op}")
        if at:
            entry["at"] = at
        entry["sha"] = pipeline.doc_key(d)
        if action.get("replayed_from"):
            entry["replayed_from"] = action["replayed_from"]
        _append(out, entry)
        refresh(batch)
        pipeline.save(out, batch)
        return d


def _page_cache(out, d):
    p = os.path.join(out, ".read", d.get("sha256", "")[:24] + ".json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)["pages"]
    return None


def refresh(batch):
    """Recompute client lists and checklists after a change."""
    from .pipeline import checklist, load_roster
    try:
        roster = {c["id"]: c for c in load_roster(batch["roster"])["clients"]}
    except OSError:
        roster = {c["id"]: {"prior_year": [it for it in c["checklist"] if it["status"] != "new"], **c} for c in batch["clients"]}
    for c in batch["clients"]:
        mine = [d for d in batch["docs"] if d.get("client") == c["id"]]
        c["docs"] = [d["id"] for d in mine]
        c["checklist"] = checklist(roster.get(c["id"], c), mine)
    batch["unmatched"] = [d["id"] for d in batch["docs"] if not d.get("client")]


def archive(out):
    """Before a batch is read again: move its review log (and the batch it applied to) to out/archive/. Returns
    (archived log path, {doc id: sha}) or (None, {})."""
    log = _log_path(out)
    if not os.path.exists(log) or os.path.getsize(log) == 0:
        return None, {}
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    adir = os.path.join(out, "archive")
    os.makedirs(adir, exist_ok=True)
    ids = {}
    bp = os.path.join(out, "batch.json")
    if os.path.exists(bp):
        with open(bp) as f:
            old = json.load(f)
        ids = {d["id"]: pipeline.doc_key(d) for d in old.get("docs", [])}
        os.replace(bp, os.path.join(adir, f"batch-{stamp}.json"))
    dst = os.path.join(adir, f"actions-{stamp}.jsonl")
    os.replace(log, dst)
    return dst, ids


def replay(out, archived, old_ids):
    """Apply an archived log's actions to the re-read batch, matching documents by file hash. Each replayed action is
    a new line in the new log, naming the archive it came from. Returns (applied, skipped)."""
    with open(archived) as f:
        entries = [json.loads(l) for l in f if l.strip()]
    batch = pipeline.load(out)
    by_sha = {pipeline.doc_key(d): d["id"] for d in batch["docs"]}
    applied = skipped = 0
    name = os.path.basename(archived)
    for e in entries:
        did = by_sha.get(e.get("sha") or old_ids.get(e.get("doc"), ""))
        if not did:
            skipped += 1
            continue
        a = {"op": e["op"], "doc": did, "replayed_from": name}
        if e.get("field"):
            a["field"] = e["field"]
        if e["op"] in ("fix", "type", "client"):
            a["value"] = e.get("after") if e.get("after") is not None else ""
        try:
            apply(out, a, who=e.get("who", "reviewer"), at=e.get("at"))
            applied += 1
        except (KeyError, ValueError):
            skipped += 1
    return applied, skipped
