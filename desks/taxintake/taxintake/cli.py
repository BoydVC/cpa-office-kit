"""./ti: the intake desk's command line."""
import argparse
import json
import os
import sys

from . import __version__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.path.join(ROOT, "runs")


def _batch_dir(name):
    p = name if os.path.isdir(name) and os.path.exists(os.path.join(name, "batch.json")) else os.path.join(RUNS, name)
    if not os.path.exists(os.path.join(p, "batch.json")):
        sys.exit(f"no batch named {name!r} (looked in {RUNS})")
    return p


def cmd_run(a):
    from . import firm, pipeline
    firm.require_in_scope()
    out = os.path.join(RUNS, a.batch)
    if os.path.exists(os.path.join(out, "batch.json")) and not a.again:
        sys.exit(f"batch {a.batch!r} already exists; pass --again to re-read it (its reviews are archived and re-applied)")
    from . import review
    archived, old_ids = review.archive(out) if a.again else (None, {})
    print(f"reading {a.folder} -> runs/{a.batch}")
    b = pipeline.run(a.folder, a.clients, out, a.batch, workers=a.workers)
    if archived:
        n, skip = review.replay(out, archived, old_ids)
        b = pipeline.load(out)
        print(f"review log kept: {os.path.relpath(archived, out)} archived; {n} reviews re-applied"
              + (f", {skip} not applied (file gone or field no longer read)" if skip else ""))
    q = pipeline.queue(b)
    n = len(b["docs"])
    types = {}
    for d in b["docs"]:
        types[d["type"] or "ERROR"] = types.get(d["type"] or "ERROR", 0) + 1
    print(f"{n} documents in {b['read_seconds']}s: " + ", ".join(f"{k} {v}" for k, v in sorted(types.items())))
    print(f"{len(b['clients'])} clients, {len(b['unmatched'])} documents with no client, {len(q)} review items")
    missing = sum(1 for c in b["clients"] for it in c["checklist"] if it["status"] == "missing")
    print(f"{missing} documents expected from last year are missing")
    print(f"open the desk: ./ti serve  ->  http://127.0.0.1:4452/#/{a.batch}")


def cmd_list(a):
    if not os.path.isdir(RUNS):
        print("no batches yet")
        return
    for n in sorted(os.listdir(RUNS)):
        p = os.path.join(RUNS, n, "batch.json")
        if os.path.exists(p):
            b = json.load(open(p))
            print(f"{n:24s} {len(b['docs']):4d} docs  {len(b['clients']):3d} clients  created {b['created']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ti", description=f"Tax Intake {__version__}: offline tax-document intake desk")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run", help="read a folder of tax documents into a batch")
    p.add_argument("folder")
    p.add_argument("--clients", required=True, help="client roster with last year's checklist (JSON)")
    p.add_argument("--batch", required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--again", action="store_true")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("list", help="list batches")
    p.set_defaults(fn=cmd_list)
    from . import cli_more
    cli_more.register(sub)
    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        ap.print_help()
        return
    a.fn(a)
