"""1099 Desk command line. ./n9 help"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

from . import __version__
from . import rules as R

ROOT = R.ROOT
PORT = int(os.environ.get("N9_PORT", "4454"))
PIDFILE = os.environ.get("N9_PIDFILE", f"/tmp/1099desk-{PORT}.pid")

HELP = """1099 Desk {v}: get a client's vendor 1099s ready. Offline. Drafts only; nothing is filed or sent.

  ./n9 run --inbox DIR --payments FILE [--client client.json] [--batch NAME] [--year 2026]
                           read the W-9s, import the payment list, match, flag -> runs/NAME/
  ./n9 read FILE...        read W-9 files and print what was found
  ./n9 import FILE         import a payment list (CSV or XLSX) and print vendor totals
  ./n9 queue BATCH         list the review queue
  ./n9 review BATCH VENDOR approve|skip|reopen|fix [key=value ...]
                           fix keys: decision=issue|no_form|hold name= business= tin= tin_type= address= citystatezip=
  ./n9 export BATCH        draft 1099-NEC/MISC PDFs, the _1099.xlsx workbook and W-9 request letters
  ./n9 totals BATCH        control totals and the due-date calendar
  ./n9 demo                build the invented demo office (official and substitute W-9s) as batch demo-c1 / demo-c2
  ./n9 serve [--fg]        the desk on http://127.0.0.1:{p}/ (pid file {pid})
  ./n9 stop                stop the desk started from this pid file (nothing else)
  ./n9 test                run the tests
"""


def _client(path, year):
    c = {}
    if path:
        with open(path) as f:
            c = json.load(f)
        c["_dir"] = os.path.dirname(os.path.abspath(path))
    if year:
        c["tax_year"] = int(year)
    c.setdefault("tax_year", 2026)
    return c


def cmd_run(a):
    from . import pipeline
    pipeline.run(a.inbox, a.payments, _client(a.client, a.year), a.batch, use_cache=not a.again, jobs=a.jobs)


def cmd_read(a):
    from . import w9read
    for f in a.files:
        print(json.dumps(w9read.read(f), indent=1))


def cmd_import(a):
    from . import payments
    rows = payments.load(a.file)
    vs = payments.vendors(rows)
    print(f"{len(rows)} rows, {len(vs)} vendors")
    for v in vs:
        tot = ", ".join(f"{k} {x:,.2f}" for k, x in sorted(v["totals"].items()))
        card = f"  card {v['card_total']:,.2f}" if v["card_total"] else ""
        print(f"{v['id']}  {v['name'][:38]:38}  {tot}{card}")


def cmd_queue(a):
    from . import pipeline
    b = pipeline.load(a.batch)
    q = [v for v in b["vendors"] if v["status"] in ("pending", "skipped")]
    print(f"{len(q)} open review item(s) in {a.batch}")
    for v in q:
        codes = ", ".join(f["code"] for f in v["flags"] if f["level"] != "info")
        print(f"{v['id']}  {v['status']:8} {v['decision']:8} {v['name'][:34]:34}  {codes}")


def cmd_review(a):
    from . import pipeline, review
    b = pipeline.load(a.batch)
    if a.vendor not in {v["id"] for v in b["vendors"]}:
        sys.exit(f"no vendor {a.vendor} in {a.batch}")
    fix = {}
    for kv in a.kv:
        k, _, val = kv.partition("=")
        fix[k] = val
    e = review.log(a.batch, a.vendor, a.action, fix)
    print(json.dumps(e))


def cmd_export(a):
    from . import export
    m = export.export(a.batch)
    print(f"{len(m['forms'])} draft form(s), {len(m['letters'])} letter(s), workbook {os.path.relpath(m['workbook'], ROOT)}")


def cmd_totals(a):
    from . import pipeline
    b = pipeline.load(a.batch)
    print(json.dumps({"totals": pipeline.totals(b), "due": b["due"], "label": b["label"]}, indent=1))


def cmd_demo(a):
    from . import pipeline
    out = os.path.join(ROOT, "demo", "office")
    subprocess.run([sys.executable, "-m", "synth.gen", "--variant", "p5", "--seed", "54", "--clients", "2",
                    "--vendors", "26", "--names", "1", "--towns", "invented", "--out", out], check=True, cwd=ROOT)
    for cid in ("c1", "c2"):
        d = os.path.join(out, cid)
        pl = [f for f in os.listdir(d) if f.startswith("payments.")][0]
        pipeline.run(os.path.join(d, "inbox"), os.path.join(d, pl), _client(os.path.join(d, "client.json"), None),
                     f"demo-{cid}", jobs=a.jobs)


def _our_pid():
    try:
        with open(PIDFILE) as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        return None
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            cmd = f.read()
    except OSError:
        return None
    return pid if b"desk1099" in cmd and b"serve" in cmd else None


def cmd_serve(a):
    if a.fg:
        from . import server
        with open(PIDFILE, "w") as f:
            f.write(str(os.getpid()))
        server.serve(PORT)
        return
    pid = _our_pid()
    if pid:
        print(f"already running: http://127.0.0.1:{PORT}/ (pid {pid})")
        return
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    log = open(os.path.join(ROOT, "logs", "serve.log"), "a")
    p = subprocess.Popen([sys.executable, "-m", "desk1099", "serve", "--fg"], cwd=ROOT, stdout=log, stderr=log,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(50):
        time.sleep(0.1)
        if _our_pid() == p.pid:
            break
    print(f"1099 Desk on http://127.0.0.1:{PORT}/ (pid {p.pid}, pid file {PIDFILE})")


def cmd_stop(a):
    pid = _our_pid()
    if not pid:
        print("not running (no live 1099 Desk process in the pid file)")
        return
    os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        if not os.path.exists(f"/proc/{pid}"):
            break
        time.sleep(0.1)
    try:
        os.remove(PIDFILE)
    except FileNotFoundError:
        pass
    print(f"stopped pid {pid}")


def cmd_test(a):
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", "tests"] + a.rest, cwd=ROOT))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="n9", add_help=False)
    sp = ap.add_subparsers(dest="cmd")
    p = sp.add_parser("run")
    p.add_argument("--inbox", default="")
    p.add_argument("--payments", required=True)
    p.add_argument("--client")
    p.add_argument("--batch", default="batch")
    p.add_argument("--year")
    p.add_argument("--again", action="store_true", help="re-read W-9s, ignoring the cache")
    p.add_argument("--jobs", type=int, default=2)
    p = sp.add_parser("read")
    p.add_argument("files", nargs="+")
    p = sp.add_parser("import")
    p.add_argument("file")
    p = sp.add_parser("queue")
    p.add_argument("batch")
    p = sp.add_parser("review")
    p.add_argument("batch")
    p.add_argument("vendor")
    p.add_argument("action", choices=["approve", "skip", "reopen", "fix"])
    p.add_argument("kv", nargs="*")
    p = sp.add_parser("export")
    p.add_argument("batch")
    p = sp.add_parser("totals")
    p.add_argument("batch")
    p = sp.add_parser("demo")
    p.add_argument("--jobs", type=int, default=2)
    p = sp.add_parser("serve")
    p.add_argument("--fg", action="store_true")
    sp.add_parser("stop")
    p = sp.add_parser("test")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    sp.add_parser("help")
    a = ap.parse_args(argv)
    if a.cmd in (None, "help"):
        print(HELP.format(v=__version__, p=PORT, pid=PIDFILE))
        return 0
    {"run": cmd_run, "read": cmd_read, "import": cmd_import, "queue": cmd_queue, "review": cmd_review,
     "export": cmd_export, "totals": cmd_totals, "demo": cmd_demo, "serve": cmd_serve, "stop": cmd_stop,
     "test": cmd_test}[a.cmd](a)
    return 0
