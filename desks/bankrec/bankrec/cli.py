"""./br: Bank Rec Desk command line. Drafts only; nothing is filed or sent. Not Boyd-signed."""
import argparse
import os
import subprocess
import sys

from bankrec import desk
from bankrec.parse import fmt

HERE = desk.HERE
PIDFILE = "/tmp/bankrec-4455.pid"
PORT = 4455

HELP = """Bank Rec Desk (127.0.0.1 only; drafts only, not Boyd-signed, not tax/accounting/legal advice)

  ./br run --client CLIENT.json --inbox DIR --batch NAME   read statements, match, code, tie out
  ./br list                                                batches on this computer
  ./br show BATCH [--queue]                                totals, tie-out and the review queue
  ./br act BATCH TXN ACTION [--code C] [--note N]          confirm|recode|transfer|personal|duplicate|not_duplicate|ask|reopen
  ./br new-client --out DIR --name NAME --ein 98-xxxxxxx --period YYYY-MM --account id,kind,last4,opening
                                                          write client.json and an empty inbox/ (invented names, 98- EIN)
  ./br export BATCH                                        _Rec.xlsx, PDF summary, GL CSV, and Ask-My-Accountant.csv
  ./br serve [--port 4455]                                 web desk on http://127.0.0.1:4455 (pid /tmp/bankrec-4455.pid)
  ./br stop                                                stop this desk's server (its own pid file only)
  ./br demo                                                build the invented demo office and start the desk
  ./br memory-backup --out FILE [--client ID]              save learned payee memory (not statements or batches)
  ./br memory-restore FILE [--client ID] [--force]         restore memory from a backup; --force overwrites
  ./br undo-batch BATCH --yes                              delete that batch's run and packet only (not memory)
  ./br test                                                run the tests
"""


def cmd_run(a):
    files = desk.inbox_files(a.inbox) if a.inbox else a.files
    st = desk.build(a.batch, a.client, files, a.chart)
    summary(st)
    return 0


def summary(st):
    tx = st["txns"]
    auto = sum(t["status"] == "auto" for t in tx)
    print(f"{st['batch']}: {st['client']['name']}  {len(tx)} transactions, {auto} automatic, {len(tx) - auto} to review, "
          f"{len(st.get('pairs', []))} transfer pairs, {sum(1 for t in tx if t.get('dup_of'))} possible duplicates")
    for s in st["statements"]:
        t = s["tie"]
        res = "ties" if t["status"] == "ties" else (f"OFF by {fmt(t['diff'])}" if t["status"] == "off" else "no balances")
        print(f"  {s['file']:<40} {s['account']:<6} {s['format']:<4} {s['rows']:>4} rows  {res}")
    for p in st["problems"]:
        print(f"  NOT READ {p['file']}: {p['problem']}")


def cmd_show(a):
    st = desk.load(a.batch)
    summary(st)
    if a.queue:
        for t in st["txns"]:
            if t["status"] == "review":
                fl = ",".join(k for k in t["flags"] if k != "has_twin")
                why = (t.get("why_held") or "")[:90]
                print(f"  {t['id']} {t['date']} {t['account']:<6} {fmt(t['amount']):>11}  {t['desc'][:38]:<38} -> {t['sugg']['code']} [{fl}]")
                if why:
                    print(f"       {why}")
    return 0


def cmd_act(a):
    from bankrec import review
    st = desk.load(a.batch)
    try:
        t = review.act(st, a.txn, a.action, code=a.code, note=a.note or "")
    except review.ReviewError as e:
        print(f"not done: {e}")
        return 2
    desk.save(st)
    print(f"{t['id']} {t['status']} {t.get('final')}")
    return 0


def cmd_export(a):
    from bankrec import export
    from bankrec.proof import ExportRefused
    st = desk.load(a.batch)
    try:
        out = export.export(st)
    except ExportRefused as e:
        raise SystemExit(str(e))
    print(f"packet: {os.path.dirname(out['gl'])}")
    for k in ("xlsx", "pdf", "gl"):
        print(f"  {os.path.basename(out[k])}")
    print(f"  {out['lines']} GL lines, debits {fmt(out['debits'])} = credits {fmt(out['credits'])}; {len(out['held'])} held for review")
    if out.get("ask"):
        print(f"  {os.path.basename(out['ask'])} ({out.get('ask_n', 0)} lines to ask the client)")
    return 0


def cmd_list(a):
    for b in desk.batches():
        st = desk.load(b)
        print(f"{b:<24} {st['client']['name']:<40} {len(st['txns'])} txns")
    return 0


def running_pid():
    try:
        pid = int(open(PIDFILE).read().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def cmd_serve(a):
    if running_pid():
        print(f"already running: http://127.0.0.1:{a.port}/ (pid {running_pid()})")
        return 0
    log = open(os.path.join(HERE, "logs", "serve.log"), "a")
    p = subprocess.Popen([sys.executable, "-m", "bankrec.server", "--port", str(a.port)], cwd=HERE, stdout=log,
                         stderr=log, start_new_session=True)
    open(PIDFILE, "w").write(str(p.pid))
    print(f"Bank Rec Desk: http://127.0.0.1:{a.port}/  (pid {p.pid}, {PIDFILE})")
    return 0


def cmd_stop(a):
    pid = running_pid()
    if not pid:
        print("not running")
        return 0
    import signal
    os.kill(pid, signal.SIGTERM)
    os.remove(PIDFILE)
    print(f"stopped pid {pid}")
    return 0


def cmd_demo(a):
    from bankrec import demo
    demo.build()
    a.port = PORT
    return cmd_serve(a)


def cmd_new_client(a):
    from bankrec import wizard
    try:
        accounts = [wizard.parse_account(x) for x in (a.account or [])]
        client = wizard.build_client(a.name, a.ein, a.period, accounts, client_id=a.id)
        path = wizard.write_client(a.out, client)
    except wizard.WizardError as e:
        print(f"not done: {e}")
        return 2
    print(f"wrote {path}")
    print(f"  put statements in {os.path.join(a.out, 'inbox')}")
    print("  then: ./br run --client", path, "--inbox", os.path.join(a.out, "inbox"), "--batch", client["id"])
    return 0



def cmd_memory_backup(a):
    from bankrec import office
    try:
        n = office.memory_backup(a.out, client_id=a.client)
    except office.OfficeError as e:
        print(f"not done: {e}")
        return 2
    print(f"backed up memory for {n} client(s) to {a.out}")
    return 0


def cmd_memory_restore(a):
    from bankrec import office
    try:
        restored, skipped = office.memory_restore(a.zip, client_id=a.client, force=a.force)
    except office.OfficeError as e:
        print(f"not done: {e}")
        return 2
    if restored:
        print("restored:", ", ".join(restored))
    if skipped:
        print("skipped (already present; pass --force to overwrite):", ", ".join(skipped))
    return 0


def cmd_undo_batch(a):
    from bankrec import office
    try:
        d = office.undo_batch(a.batch, yes=a.yes)
    except office.OfficeError as e:
        print(f"not done: {e}")
        return 2
    print(f"removed batch {a.batch} ({d})")
    print("client files and payee memory were not touched")
    return 0


def main(argv=None):


    ap = argparse.ArgumentParser(prog="br", add_help=False)
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run")
    r.add_argument("--client", required=True)
    r.add_argument("--inbox")
    r.add_argument("--batch", required=True)
    r.add_argument("--chart")
    r.add_argument("files", nargs="*")
    s = sub.add_parser("show")
    s.add_argument("batch")
    s.add_argument("--queue", action="store_true")
    x = sub.add_parser("act")
    x.add_argument("batch")
    x.add_argument("txn")
    x.add_argument("action")
    x.add_argument("--code")
    x.add_argument("--note")
    e = sub.add_parser("export")
    e.add_argument("batch")
    sub.add_parser("list")
    v = sub.add_parser("serve")
    v.add_argument("--port", type=int, default=PORT)
    sub.add_parser("stop")
    sub.add_parser("demo")
    sub.add_parser("help")
    n = sub.add_parser("new-client")
    n.add_argument("--out", required=True)
    n.add_argument("--name", required=True)
    n.add_argument("--ein", required=True)
    n.add_argument("--period", required=True)
    n.add_argument("--id")
    n.add_argument("--account", action="append", default=[],
                   help="id,kind,last4,opening[,statement_end] with opening in dollars; repeat for each account")
    mb = sub.add_parser("memory-backup")
    mb.add_argument("--out", required=True)
    mb.add_argument("--client")
    mr = sub.add_parser("memory-restore")
    mr.add_argument("zip")
    mr.add_argument("--client")
    mr.add_argument("--force", action="store_true")
    ub = sub.add_parser("undo-batch")
    ub.add_argument("batch")
    ub.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    fn = {"run": cmd_run, "show": cmd_show, "act": cmd_act, "export": cmd_export, "list": cmd_list, "serve": cmd_serve,
          "stop": cmd_stop, "demo": cmd_demo, "new-client": cmd_new_client,
          "memory-backup": cmd_memory_backup, "memory-restore": cmd_memory_restore,
          "undo-batch": cmd_undo_batch}.get(a.cmd)
    if not fn:
        print(HELP)
        return 0
    return fn(a)
