"""Review actions on a batch. Every action is logged and can be undone; confirmed codes teach the client's memory."""
import json
import os
import time

from bankrec import desk

ACTIONS = ("confirm", "recode", "split", "transfer", "personal", "duplicate", "not_duplicate", "ask", "reopen")


class ReviewError(Exception):
    pass


def _learn(state, t, code, personal=False):
    path = os.path.join(desk.CLIENTS, state["client"]["id"], "learned.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = json.load(open(path)) if os.path.exists(path) else []
    rows.append({"desc": t["desc"], "code": code, "amount": t["amount"], "personal": personal,
                 "batch": state["batch"], "txn": t["id"], "at": time.strftime("%Y-%m-%d %H:%M:%S")})
    json.dump(rows, open(path + ".tmp", "w"), indent=0)
    os.replace(path + ".tmp", path)


def act(state, tid, action, code=None, splits=None, note="", learn=True):
    by_id = {t["id"]: t for t in state["txns"]}
    if tid not in by_id:
        raise ReviewError(f"no transaction {tid}")
    if action not in ACTIONS:
        raise ReviewError(f"unknown action {action}")
    t = by_id[tid]
    chart = {a["code"]: a for a in state["chart"]}
    before = {k: t.get(k) for k in ("status", "final", "flags", "dup_of")}
    before["flags"] = dict(t.get("flags") or {})
    role_code = lambda role: next((a["code"] for a in state["chart"] if a.get("role") == role), None)
    if action == "confirm":
        if t.get("dup_of") and "duplicate" in t["flags"]:
            raise ReviewError("this line is flagged as a possible duplicate: mark it duplicate (d) or not a duplicate (n) first")
        t["final"] = {"code": t["sugg"]["code"], "mark": "business"}
    elif action == "recode":
        if code not in chart:
            raise ReviewError(f"{code} is not in the chart")
        t["final"] = {"code": code, "mark": "business"}
    elif action == "split":
        if not splits or len(splits) < 2:
            raise ReviewError("a split needs at least two lines")
        tot = 0
        for s in splits:
            if s["code"] not in chart:
                raise ReviewError(f"{s['code']} is not in the chart")
            tot += int(s["amount"])
        if tot != abs(t["amount"]):
            raise ReviewError(f"split lines add to {tot / 100:,.2f}, the transaction is {abs(t['amount']) / 100:,.2f}")
        t["final"] = {"code": None, "mark": "business", "splits": [{"code": s["code"], "amount": int(s["amount"])} for s in splits]}
    elif action == "transfer":
        target = code
        if not target and t.get("pair"):
            target = by_id[t["pair"]]["account"]
            target = next(a["gl"] for a in state["client"]["accounts"] if a["id"] == target)
        if target not in chart:
            raise ReviewError("pick the other account (its GL code)")
        t["final"] = {"code": target, "mark": "transfer"}
    elif action == "personal":
        t["final"] = {"code": role_code("owner_draw") if t["amount"] < 0 else role_code("owner_contrib"), "mark": "personal"}
    elif action == "duplicate":
        t["final"] = {"code": None, "mark": "duplicate"}
    elif action == "not_duplicate":
        t["flags"].pop("duplicate", None)
        t["dup_cleared"] = True
        state["log"].append({"txn": tid, "action": action, "before": before, "at": time.strftime("%H:%M:%S"), "note": note})
        return t
    elif action == "ask":
        t["final"] = {"code": role_code("ask"), "mark": "ask", "note": note or "ask the client"}
    elif action == "reopen":
        t.pop("final", None)
        t["status"] = "review"
        state["log"].append({"txn": tid, "action": action, "before": before, "at": time.strftime("%H:%M:%S")})
        return t
    t["status"] = "done"
    t["final"]["note"] = note or t["final"].get("note", "")
    state["log"].append({"txn": tid, "action": action, "before": before, "at": time.strftime("%H:%M:%S"), "note": note})
    if learn and action in ("confirm", "recode", "personal") and t["final"].get("code"):
        _learn(state, t, t["final"]["code"], personal=action == "personal")
    return t


def undo(state):
    if not state["log"]:
        raise ReviewError("nothing to undo")
    e = state["log"].pop()
    t = next(x for x in state["txns"] if x["id"] == e["txn"])
    for k, v in e["before"].items():
        if v is None:
            t.pop(k, None)
        else:
            t[k] = v
    t.pop("dup_cleared", None) if e["action"] == "not_duplicate" else None
    return t


def similar_open(state, tid):
    """Other lines in the queue with the same payee key (for 'apply to all like this')."""
    t = next(x for x in state["txns"] if x["id"] == tid)
    from bankrec.payee import names_no_payee
    if not t.get("key") or names_no_payee(t["key"]):
        return []  # 'CHECK' or 'MOBILE DEPOSIT' lines share wording, not a payee: never code them all at once
    return [x["id"] for x in state["txns"] if x["id"] != tid and x.get("key") and x["key"] == t.get("key")
            and x["status"] == "review" and "duplicate" not in x.get("flags", {})]
