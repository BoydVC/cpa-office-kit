"""Time saved, Pilot Tracker style: an estimate from the config's minute assumptions, and a measured review time from
the action log (the gap between a reviewer's consecutive actions, capped, as Pilot Tracker measures it)."""
import datetime as dt

from . import doctypes as DT
from . import pipeline, review

GAP_CAP_MIN = 5.0


def estimate(batch, cfg):
    mt, md = cfg.get("minutes_today", {}), cfg.get("minutes_with_desk", {})
    per_client = {}
    docs = [d for d in batch["docs"] if d.get("type")]
    for d in docs:
        c = d.get("client") or "_unmatched"
        e = per_client.setdefault(c, {"docs": 0, "before": 0.0, "after": 0.0, "review_fields": 0})
        e["docs"] += 1
        e["before"] += float(mt.get(d["type"], 3.0)) + float(mt.get("sort_per_doc", 0.75))
        e["after"] += float(md.get("handling_per_doc", 0.5))
        rv = [k for k, f in d.get("fields", {}).items() if f.get("status") in ("review",) or
              (f.get("status") in ("accepted", "corrected") and f.get("conf", 1) < batch.get("auto_threshold", pipeline.AUTO))]
        if rv or d.get("type_conf", 1) < pipeline.CLASS_AUTO or not d.get("client"):
            e["after"] += float(md.get("review_base", 0.5)) + float(md.get("review_per_field", 0.1)) * len(rv)
            e["review_fields"] += len(rv)
    for c in batch["clients"]:
        e = per_client.setdefault(c["id"], {"docs": 0, "before": 0.0, "after": 0.0, "review_fields": 0})
        missing = any(it["status"] == "missing" for it in c["checklist"])
        e["before"] += float(mt.get("checklist_per_client", 10)) + (float(mt.get("letter_per_client", 8)) if missing else 0)
        e["after"] += float(md.get("checklist_per_client", 2)) + (float(md.get("letter_per_client", 2)) if missing else 0)
    tot_b = sum(e["before"] for e in per_client.values())
    tot_a = sum(e["after"] for e in per_client.values())
    rate = float(cfg.get("money", {}).get("hourly_cost", 32))
    return {"per_client": {k: {**v, "before": round(v["before"], 1), "after": round(v["after"], 1),
                               "saved": round(v["before"] - v["after"], 1)} for k, v in per_client.items()},
            "before_hours": round(tot_b / 60, 2), "after_hours": round(tot_a / 60, 2),
            "saved_hours": round((tot_b - tot_a) / 60, 2), "saved_dollars": round((tot_b - tot_a) / 60 * rate),
            "hourly_cost": rate, "clients": len(batch["clients"]), "docs": len(docs),
            "per_client_avg_min": round((tot_b - tot_a) / max(1, len(batch["clients"])), 1)}


def measured(out):
    """Minutes of review measured from the action log: gaps between one reviewer's consecutive actions, each capped
    at 5 minutes so a coffee break is not counted."""
    log = review.read_log(out)
    by_who = {}
    for e in log:
        try:
            t = dt.datetime.fromisoformat(e["at"])
        except (KeyError, ValueError):
            continue
        by_who.setdefault(e.get("who", "?"), []).append(t)
    total, n = 0.0, 0
    for who, ts in by_who.items():
        ts.sort()
        for a, b in zip(ts, ts[1:]):
            total += min(GAP_CAP_MIN, (b - a).total_seconds() / 60)
            n += 1
    return {"actions": len(log), "review_minutes": round(total, 1), "per_action_sec": round(total * 60 / n, 1) if n else None}


def season(est, clients_in_season):
    """Scale the per-client saving to a season of N clients (the pilot's promise line)."""
    per = est["per_client_avg_min"]
    return {"clients": clients_in_season, "hours": round(per * clients_in_season / 60, 1),
            "dollars": round(per * clients_in_season / 60 * est["hourly_cost"])}
