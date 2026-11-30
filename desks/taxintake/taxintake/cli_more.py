"""The rest of ./ti: review from the shell, exports, hours, the scope screen, the desk server, demo and tests."""
import json
import os
import signal
import subprocess
import sys
import time

from .cli import RUNS, ROOT, _batch_dir

PORT = 4452
PIDFILE = f"/tmp/taxintake-{PORT}.pid"


def cmd_queue(a):
    from . import pipeline
    b = pipeline.load(_batch_dir(a.batch))
    q = pipeline.queue(b)
    docs = {d["id"]: d for d in b["docs"]}
    for it in q:
        d = docs[it["doc"]]
        v = (d.get("fields", {}).get(it["field"]) or {}).get("value", "") if it["kind"] == "field" else ""
        print(f"{it['doc']}  {d.get('type') or '?':9s} {it['field']:22s} {v!r:16s} {it['why']}")
    print(f"{len(q)} items")


def _act(a, op, value=None):
    from . import review
    out = _batch_dir(a.batch)
    act = {"op": op, "doc": a.doc}
    if getattr(a, "field", None):
        act["field"] = a.field
    if value is not None:
        act["value"] = value
    d = review.apply(out, act, who=a.who)
    print(f"{op} {a.doc} {getattr(a, 'field', '') or ''} -> ok")


def cmd_export(a):
    from . import firm, hours, pipeline
    from .export import export_client
    out = _batch_dir(a.batch)
    b = pipeline.load(out)
    cfg = firm.load()
    est = hours.estimate(b, cfg)
    dest = a.out or os.path.join(out, "exports")
    for c in b["clients"]:
        if a.client and c["id"] != a.client:
            continue
        p = export_client(b, c, dest, cfg, est)
        print(f"{c['id']} {c['name']}: " + ", ".join(os.path.relpath(v, ROOT) for v in p.values()))


def cmd_hours(a):
    from . import firm, hours, pipeline
    out = _batch_dir(a.batch)
    b = pipeline.load(out)
    cfg = firm.load()
    e = hours.estimate(b, cfg)
    m = hours.measured(out)
    s = hours.season(e, a.season)
    print(f"{e['docs']} documents, {e['clients']} clients")
    print(f"estimated today: {e['before_hours']} h   with the desk: {e['after_hours']} h   saved: {e['saved_hours']} h "
          f"(${e['saved_dollars']:,} at ${e['hourly_cost']:.0f}/h)  [assumptions: config/intake.toml]")
    print(f"per client: {e['per_client_avg_min']} min saved; a season of {s['clients']} clients: {s['hours']} h, ${s['dollars']:,}")
    print(f"measured review: {m['actions']} actions, {m['review_minutes']} min" +
          (f" ({m['per_action_sec']} s per action)" if m["per_action_sec"] else ""))


def cmd_screen(a):
    from . import firm, scope
    if a.text:
        m = scope.match(a.text)
        w = scope.warning(a.text)
        print(f"REFUSED: '{m}'" if m else ("ALLOWED with warning: " + w if w else "allowed"))
        sys.exit(3 if m else 0)
    cfg = firm.load()
    v = firm.screen(cfg)
    name = cfg.get("firm", {}).get("name", "the firm")
    if v.get("refused"):
        print(f"{name}: REFUSED. {scope.SCOPE_MESSAGE} ({v.get('field')}: {v.get('why')})")
    elif v.get("warning"):
        print(f"{name}: allowed, with a warning: {v['warning']}")
    else:
        print(f"{name}: in scope (config: {firm.config_path()})")
    sys.exit(3 if v.get("refused") else 0)


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _own_pid():
    """The pid in our own pid file, only if that process is our server (cwd inside this project)."""
    try:
        pid = int(open(PIDFILE).read().strip())
    except (OSError, ValueError):
        return None
    if not _alive(pid):
        return None
    try:
        cwd = os.readlink(f"/proc/{pid}/cwd")
        cmd = open(f"/proc/{pid}/cmdline").read()
    except OSError:
        return None
    if not cwd.startswith(ROOT) or "taxintake" not in cmd:
        return None
    return pid


def cmd_serve(a):
    from . import firm
    firm.require_in_scope()
    if a.foreground:
        from .server import serve
        serve(PORT)
        return
    if _own_pid():
        print(f"already running: http://127.0.0.1:{PORT}/ (pid {_own_pid()})")
        return
    log = open(os.path.join(ROOT, "logs", "serve.log"), "a")
    p = subprocess.Popen([sys.executable, "-m", "taxintake", "serve", "--foreground"], cwd=ROOT, stdout=log, stderr=log,
                         start_new_session=True)
    with open(PIDFILE, "w") as f:
        f.write(str(p.pid))
    for _ in range(50):
        time.sleep(0.1)
        try:
            import urllib.request
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/health", timeout=1)
            break
        except Exception:
            pass
    print(f"desk: http://127.0.0.1:{PORT}/  (pid {p.pid}, pid file {PIDFILE})")


def cmd_stop(a):
    pid = _own_pid()
    if not pid:
        print("not running (nothing in our pid file)")
        return
    os.kill(pid, signal.SIGTERM)
    os.remove(PIDFILE)
    print(f"stopped pid {pid}")


def cmd_status(a):
    pid = _own_pid()
    print(f"desk: {'running pid ' + str(pid) + ' on http://127.0.0.1:' + str(PORT) + '/' if pid else 'stopped'}")


def cmd_test(a):
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", "tests"] + (a.args or []), cwd=ROOT))


def cmd_demo(a):
    """Make the invented demo office (dev generator, seed 52), read it, and open the desk."""
    corpus = os.path.join(ROOT, "demo", "office")
    if not os.path.exists(os.path.join(corpus, "clients.json")):
        subprocess.check_call([sys.executable, "-m", "synth.gen", "--variant", "A", "--seed", "52", "--households", "8",
                               "--out", corpus], cwd=ROOT)
    from .cli import main
    if not os.path.exists(os.path.join(RUNS, "demo", "batch.json")):
        main(["run", os.path.join(corpus, "inbox"), "--clients", os.path.join(corpus, "clients.json"), "--batch", "demo"])
    cmd_serve(a)


def cmd_verify_log(a):
    from . import review
    ok, line = review.verify_log(_batch_dir(a.batch))
    print("action log OK" if ok else f"action log BROKEN at line {line}")
    sys.exit(0 if ok else 1)


def cmd_pack(a):
    from .pack import write_pack
    p = write_pack(a.out)
    print(f"Ops Kit vertical pack manifest: {p}")


def cmd_learn(a):
    from . import learn
    added = learn.learn(_batch_dir(a.batch), a.office)
    for code, fid, phr in added:
        print(f"  {code} {fid}: \"{phr}\"")
    print(f"{len(added)} label alias(es) learned for office '{a.office or learn.office()}' -> config/aliases.json"
          + ("; run --again to use them" if added else ""))


def register(sub):
    p = sub.add_parser("learn", help="learn label wording from this batch's reviewer fixes")
    p.add_argument("batch")
    p.add_argument("--office", default=None, help="office name (default $TAXINTAKE_OFFICE or 'main')")
    p.set_defaults(fn=cmd_learn)
    p = sub.add_parser("queue", help="list the review queue")
    p.add_argument("batch")
    p.set_defaults(fn=cmd_queue)
    for op in ("accept", "fix"):
        p = sub.add_parser(op, help=f"{op} a field")
        p.add_argument("batch")
        p.add_argument("doc")
        p.add_argument("field")
        if op == "fix":
            p.add_argument("value")
        p.add_argument("--who", default="reviewer")
        p.set_defaults(fn=(lambda a, op=op: _act(a, op, getattr(a, "value", None))))
    p = sub.add_parser("set-client", help="assign a document to a client (or '' for none)")
    p.add_argument("batch")
    p.add_argument("doc")
    p.add_argument("value")
    p.add_argument("--who", default="reviewer")
    p.set_defaults(fn=lambda a: _act(a, "client", a.value))
    p = sub.add_parser("set-type", help="set a document's form type")
    p.add_argument("batch")
    p.add_argument("doc")
    p.add_argument("value")
    p.add_argument("--who", default="reviewer")
    p.set_defaults(fn=lambda a: _act(a, "type", a.value))
    p = sub.add_parser("export", help="write per-client XLSX, organizer PDF and letter drafts")
    p.add_argument("batch")
    p.add_argument("--client")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_export)
    p = sub.add_parser("hours", help="time saved: estimate and measured")
    p.add_argument("batch")
    p.add_argument("--season", type=int, default=250, help="clients in a season, for the projection")
    p.set_defaults(fn=cmd_hours)
    p = sub.add_parser("screen", help="check the firm (or --text) against the scope screen")
    p.add_argument("--text")
    p.set_defaults(fn=cmd_screen)
    p = sub.add_parser("serve", help="start the desk on 127.0.0.1:4452")
    p.add_argument("--foreground", action="store_true")
    p.set_defaults(fn=cmd_serve)
    p = sub.add_parser("stop", help="stop the desk (our own pid file only)")
    p.set_defaults(fn=cmd_stop)
    p = sub.add_parser("status")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("test", help="run the test suite")
    p.add_argument("args", nargs="*")
    p.set_defaults(fn=cmd_test)
    p = sub.add_parser("demo", help="build the invented demo office, read it, open the desk")
    p.add_argument("--foreground", action="store_true")
    p.set_defaults(fn=cmd_demo)
    p = sub.add_parser("verify-log", help="check a batch's review action log")
    p.add_argument("batch")
    p.set_defaults(fn=cmd_verify_log)
    p = sub.add_parser("pack", help="write the Ops Kit vertical-pack manifest")
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_pack)
