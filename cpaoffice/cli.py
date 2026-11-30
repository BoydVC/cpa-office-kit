"""Command line for the CPA Office Kit. This process binds only to 127.0.0.1:4456."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from pathlib import Path

from . import adapters, receipt_lane
from . import demo as demo_mod
from . import office as off
from . import packet
from . import paths
from . import results
from . import showcase


def _office(a) -> Path:
    return off.resolve_office(getattr(a, "office", None))


def cmd_help(_a=None) -> None:
    print("""CPA Office Kit (127.0.0.1:4456 only; drafts only, not Boyd-signed, not tax/accounting/legal advice)

  ./kit serve [--fg]                 home page on http://127.0.0.1:4456/  (pid /tmp/cpaoffice-4456.pid)
  ./kit stop                         stop this kit's server (its own pid file only)
  ./kit status                       this kit, and whether sibling desks are already running
  ./kit new-client --office DIR --id ID --name NAME --ein 98-xxxxxxx [more flags]
  ./kit list [--office DIR]          the shared client list
  ./kit demo [--no-open] [--prerun]  guided demo: reset the invented showcase office, start the kit,
                                     open http://127.0.0.1:4456/#/tour  (--prerun runs every step first)
  ./kit reset                        put the showcase office back to the clean "pile on the desk" state
  ./kit rehearse [--times N]         reset and run the whole tour headless, N times, with timings
  ./kit airgap-check                 run the whole tour with networking switched off (unshare -rn)
  ./kit demo --office DIR | --classic  the original flow: invent 4 clients, run all desks, open the kit
                                     (add --tour to put the guided demo in DIR instead)
  ./kit run [--office DIR] [--client ID] [--desk tax|1099|bank|receipt|all]
  ./kit packet [--office DIR] [--client ID]
  ./kit results                      print the quoted official scores (including misses)
  ./kit test                         run the tests

The kit wraps Tax Intake, 1099 Desk (rules-only default), Bank Rec Desk, and Receipt Desk. It does not copy their code.
Renewal Desk is a sibling for insurance agencies and is only linked, not wrapped.
""")


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def own_pid() -> int | None:
    path = Path(paths.PIDFILE)
    if not path.is_file():
        return None
    try:
        pid = int(path.read_text().strip())
    except ValueError:
        return None
    if not _alive(pid):
        # only remove our pid file when that process is gone; never delete a foreign file
        return None
    try:
        cwd = os.readlink(f"/proc/{pid}/cwd")
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode()
    except OSError:
        return None
    root = str(paths.KIT_ROOT)
    if not (cwd == root or cwd.startswith(root + "/") or os.path.samefile(cwd, root) if os.path.isdir(cwd) else False):
        # pid file was reused by something else — leave it alone
        return None
    if "cpaoffice" not in cmd and "kit" not in cmd:
        return None
    return pid


def cmd_serve(a) -> None:
    # --fg is the child (or a foreground start). Do not treat our own new pid file as
    # "already running": the parent writes that file before the child binds the port.
    if a.fg or a.foreground:
        from .server import serve
        serve()
        return
    pid = own_pid()
    if pid:
        print(f"already running: http://127.0.0.1:{paths.PORT}/ (pid {pid})")
        return
    leftover = Path(paths.PIDFILE)
    if leftover.is_file() and not _alive(int(leftover.read_text().strip() or "0") or -1):
        try:
            leftover.unlink()
        except OSError:
            pass
    env = os.environ.copy()
    env["CPA_OFFICE"] = str(_office(a))
    p = Path(sys.executable)
    # start a detached child that is still this project
    proc = __import__("subprocess").Popen(
        [str(p), "-m", "cpaoffice", "serve", "--fg", "--office", env["CPA_OFFICE"]],
        cwd=str(paths.KIT_ROOT),
        env=env,
        stdin=__import__("subprocess").DEVNULL,
        stdout=open(paths.KIT_ROOT / "logs" / "serve.log", "a"),
        stderr=__import__("subprocess").STDOUT,
        start_new_session=True,
    )
    Path(paths.PIDFILE).write_text(str(proc.pid))
    # wait until the port answers or the child exits
    import urllib.request
    url = f"http://127.0.0.1:{paths.PORT}/"
    for _ in range(30):
        if proc.poll() is not None:
            print("server exited; see logs/serve.log", file=sys.stderr)
            sys.exit(1)
        try:
            urllib.request.urlopen(url, timeout=0.3)
            break
        except OSError:
            time.sleep(0.15)
    print(f"CPA Office Kit: {url}  (pid {proc.pid}, {paths.PIDFILE})")


def cmd_stop(_a) -> None:
    pid = own_pid()
    if not pid:
        print("not running (nothing in our pid file)")
        return
    os.kill(pid, signal.SIGTERM)
    for _ in range(20):
        if not _alive(pid):
            break
        time.sleep(0.1)
    try:
        Path(paths.PIDFILE).unlink()
    except OSError:
        pass
    print(f"stopped pid {pid}")


def cmd_status(a) -> None:
    pid = own_pid()
    print(f"kit: {'running pid ' + str(pid) + ' on http://127.0.0.1:' + str(paths.PORT) + '/' if pid else 'stopped'}")
    for kind, info in receipt_lane.extend_found().items():
        state = "up" if info.get("running") else "not running"
        found = "found" if info.get("found") else "not installed"
        note = f" — {info['note']}" if info.get("note") else ""
        print(f"{kind}: {info['label']}: {found}, {state}, {info.get('url')}{note}")


def cmd_new_client(a) -> None:
    office = _office(a)
    raw = {
        "id": a.id,
        "name": a.name,
        "ein": a.ein,
        "address": a.address or "",
        "citystatezip": a.citystatezip or "",
        "phone": a.phone or "",
        "tax_year": a.tax_year,
        "period": a.period.split(",", 1) if a.period and "," in a.period else (a.period.split(":") if a.period and ":" in a.period else None),
        "people": [],
        "accounts": [],
    }
    if not raw["period"]:
        raw["period"] = ["2026-09-01", "2026-09-30"]
    if a.person:
        # FIRST LAST,SSN
        name, _, ssn = a.person.partition(",")
        parts = name.strip().split()
        raw["people"] = [{"first": parts[0], "last": " ".join(parts[1:]) if len(parts) > 1 else parts[0], "ssn": ssn.strip()}]
    if a.account:
        for item in a.account:
            # id,kind,last4,opening
            bits = item.split(",")
            raw["accounts"].append({
                "id": bits[0],
                "kind": bits[1] if len(bits) > 1 else "bank",
                "last4": bits[2] if len(bits) > 2 else "0000",
                "opening": int(bits[3]) if len(bits) > 3 else 0,
                "name": bits[0],
                "gl": "10100" if (bits[1] if len(bits) > 1 else "bank") == "bank" else "21100",
                "use": "business",
            })
    c = off.upsert_client(office, raw)
    print(f"client {c['id']}: {c['name']}  ({off.client_dir(office, c['id'])})")


def cmd_list(a) -> None:
    office = _office(a)
    if not office.exists():
        print(f"no office at {office}")
        return
    firm = off.load_office(office)
    print(f"{firm.get('name')}  tax year {firm.get('tax_year')}  {office}")
    for c in off.load_clients(office):
        print(f"  {c['id']:6}  {c['name']:40}  {c.get('ein') or ''}")


def cmd_run(a) -> None:
    office = _office(a)
    desks = receipt_lane.default_desks(a.desk)
    rows = receipt_lane.run_desks(office, a.client, desks)
    for r in rows:
        if r.get("ok"):
            print(f"ok  {r.get('desk')}  {r.get('client') or 'office'}  {r.get('batch') or r.get('packet') or ''}")
        else:
            print(f"FAIL  {r.get('desk')}  {r.get('client') or ''}  {r.get('error')}")
    if any(not r.get("ok") for r in rows):
        sys.exit(1)


def cmd_packet(a) -> None:
    office = _office(a)
    if a.client:
        dest = packet.build_client_packet(office, a.client)
        receipt_lane.attach_receipt_to_packet(office, a.client)
    else:
        dest = packet.build_office_packet(office)
        receipt_lane.attach_receipt_to_packet(office)
    print(f"packet: {dest}")


def cmd_results(_a) -> None:
    data = results.load()
    print(data["disclaimer"])
    print()
    for desk in data["desks"]:
        print(f"## {desk['name']} ({desk['project']})")
        if desk.get("default_mode"):
            print(f"Default mode: {desk['default_mode']}")
        for n in desk.get("notes") or []:
            print(f"- {n}")
        for p in desk["passes"]:
            safety = f"; {p['safety']}" if p.get("safety") else ""
            print(f"- Pass {p['pass']} ({p['shape']}): {p['bars']}{safety}. {p['highlights']} ({p['source']})")
        print()
    r = data["renewal"]
    print(f"## {r['name']} ({r['project']})")
    print(r["note"])


def cmd_demo_classic(a) -> None:
    office = _office(a)
    print(f"building invented office at {office}")
    demo_mod.build_office(office, with_documents=True)
    print("running Tax Intake, 1099 Desk (rules-only), Bank Rec Desk, and Receipt Desk")
    rows = receipt_lane.run_desks(office)
    for r in rows:
        if r.get("ok"):
            print(f"ok  {r.get('desk')}  {r.get('client') or 'office'}")
        else:
            print(f"FAIL  {r.get('desk')}  {r.get('client') or ''}  {r.get('error')}")
    dest = packet.build_office_packet(office)
    print(f"combined packet: {dest}")
    os.environ["CPA_OFFICE"] = str(office)
    if any(not r.get("ok") for r in rows):
        # still serve so the home page can show what failed
        print("one or more desk runs failed; the kit will still open")
    a.fg = a.fg or a.foreground
    cmd_serve(a)


def _showcase_office(a) -> Path:
    return Path(a.office).expanduser().resolve() if getattr(a, "office", None) else showcase.default_office()


def _print_steps(rows) -> float:
    total = 0.0
    for r in rows:
        total += r.get("seconds") or 0
        who = r.get("client") or ""
        print(f"  {'ok ' if r.get('ok', True) else 'FAIL'} {r['step']:7} {who:4} {r.get('seconds', 0):6.2f} s")
    return total


def cmd_demo(a) -> None:
    # `./kit demo --office DIR` keeps its documented meaning (README, HOWTO-2MIN): the
    # classic build-and-run office. The guided tour is `./kit demo` with no office, or
    # --tour, or an office that is already a showcase office.
    explicit = getattr(a, "office", None)
    if a.classic or (explicit and not a.tour and not showcase.is_showcase(Path(explicit).expanduser().resolve())):
        return cmd_demo_classic(a)
    t0 = time.time()
    office = _showcase_office(a)
    mark = showcase.reset(office)
    print(f"showcase office reset: {office}  ({mark['pile_count']} loose files on the front desk, {mark['reset_seconds']} s)")
    if a.prerun:
        _print_steps(showcase.run_all(office))
    os.environ["CPA_OFFICE"] = str(office)
    a.office = str(office)
    # restart only this kit's own server (its own pid file) so it serves the showcase office
    if own_pid():
        cmd_stop(a)
    a.fg = a.fg or a.foreground
    url = f"http://127.0.0.1:{paths.PORT}/#/tour"
    if a.fg:
        print(f"open {url}")
        return cmd_serve(a)
    cmd_serve(a)
    print(f"ready in {time.time() - t0:.1f} s. Open {url}")
    print("Keys on the tour: Space or -> next step, <- back, 1-6 jump, R reset. Not Boyd-signed.")
    if not a.no_open and os.environ.get("DISPLAY") and sys.stdout.isatty():
        import shutil as _sh
        opener = _sh.which("xdg-open")
        if opener:
            __import__("subprocess").Popen([opener, url], stdout=__import__("subprocess").DEVNULL,
                                           stderr=__import__("subprocess").DEVNULL, start_new_session=True)


def cmd_reset(a) -> None:
    office = _showcase_office(a)
    mark = showcase.reset(office)
    print(f"reset {office}: {mark['pile_count']} loose files on the front desk ({mark['reset_seconds']} s)")


def cmd_rehearse(a) -> None:
    office = Path(a.office).expanduser().resolve() if a.office else Path("/tmp/cpaoffice-rehearse")
    runs = []
    for i in range(a.times):
        t0 = time.time()
        mark = showcase.reset(office)
        rows = showcase.run_all(office)
        f = showcase.flow(office)
        wall = time.time() - t0
        print(f"run {i + 1}: reset {mark['reset_seconds']:.2f} s")
        _print_steps(rows)
        ok = all(r.get("ok", True) for r in rows) and f["packet_ready"]
        print(f"  wall {wall:.2f} s  ok={ok}  tax docs {f['tax']['docs']}  1099 drafts {f['n9']['forms']}  "
              f"bank auto {f['bank']['auto']}/{f['bank']['txns']}  review items {len(f['queue'])}")
        runs.append({"run": i + 1, "wall_seconds": round(wall, 2), "ok": ok, "steps": rows,
                     "tax_docs": f["tax"]["docs"], "forms": f["n9"]["forms"], "bank_auto": f["bank"]["auto"],
                     "bank_txns": f["bank"]["txns"], "queue": len(f["queue"])})
    out = paths.KIT_ROOT / "proofs" / "rehearse-latest.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "office": str(office), "runs": runs,
                               "not_boyd_signed": True}, indent=2) + "\n")
    print(f"wrote {out}")
    if not all(r["ok"] for r in runs):
        sys.exit(1)


def cmd_airgap_run(a) -> None:
    """Child side of airgap-check: runs inside a network namespace with no way out."""
    import socket as _s
    ifaces = [l.split(":")[0].strip() for l in Path("/proc/net/dev").read_text().splitlines()[2:]]
    try:
        _s.create_connection(("9.9.9.9", 443), timeout=2).close()
        outbound = "connected (NOT air-gapped)"
    except OSError as e:
        outbound = f"blocked: {e.strerror or e}"
    t0 = time.time()
    office = Path(a.office).resolve()
    showcase.reset(office)
    rows = showcase.run_all(office)
    f = showcase.flow(office)
    print(json.dumps({
        "interfaces": ifaces, "outbound_test": outbound, "seconds": round(time.time() - t0, 2),
        "ok": all(r.get("ok", True) for r in rows) and f["packet_ready"],
        "tax_docs": f["tax"]["docs"], "forms": f["n9"]["forms"], "bank_txns": f["bank"]["txns"],
        "packet_ready": f["packet_ready"],
    }))


def cmd_airgap_check(a) -> None:
    import shutil as _sh
    import subprocess as _sp
    unshare = _sh.which("unshare")
    out = paths.KIT_ROOT / "proofs" / "airgap-latest.json"
    out.parent.mkdir(exist_ok=True)
    if not unshare:
        print("unshare is not installed here; cannot switch networking off for a check")
        sys.exit(2)
    office = "/tmp/cpaoffice-airgap"
    cmd = [unshare, "-rn", sys.executable, "-m", "cpaoffice", "_airgap-run", "--office", office]
    proc = _sp.run(cmd, cwd=str(paths.KIT_ROOT), capture_output=True, text=True, env=os.environ.copy())
    line = (proc.stdout.strip().splitlines() or ["{}"])[-1]
    try:
        res = json.loads(line)
    except ValueError:
        res = {"ok": False, "error": (proc.stderr or proc.stdout)[-2000:]}
    res.update({"at": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "command": "unshare -rn ./kit _airgap-run",
                "exit": proc.returncode, "not_boyd_signed": True})
    out.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    if not res.get("ok"):
        sys.exit(1)


def main(argv=None) -> None:
    (paths.KIT_ROOT / "logs").mkdir(exist_ok=True)
    p = argparse.ArgumentParser(prog="kit", add_help=False)
    sub = p.add_subparsers(dest="cmd")

    def add_office(sp):
        sp.add_argument("--office", default=None)

    sp = sub.add_parser("help")
    sp = sub.add_parser("serve")
    add_office(sp)
    sp.add_argument("--fg", action="store_true")
    sp.add_argument("--foreground", action="store_true")
    sp = sub.add_parser("stop")
    sp = sub.add_parser("status")
    add_office(sp)
    sp = sub.add_parser("new-client")
    add_office(sp)
    sp.add_argument("--id", required=True)
    sp.add_argument("--name", required=True)
    sp.add_argument("--ein", required=True)
    sp.add_argument("--address")
    sp.add_argument("--citystatezip")
    sp.add_argument("--phone")
    sp.add_argument("--tax-year", type=int, default=2026)
    sp.add_argument("--period")
    sp.add_argument("--person", help="FIRST LAST,9XX-XX-XXXX")
    sp.add_argument("--account", action="append", help="id,kind,last4,opening_cents")
    sp = sub.add_parser("list")
    add_office(sp)
    sp = sub.add_parser("run")
    add_office(sp)
    sp.add_argument("--client")
    sp.add_argument("--desk", choices=["tax", "1099", "bank", "receipt", "all"], default="all")
    sp = sub.add_parser("packet")
    add_office(sp)
    sp.add_argument("--client")
    sp = sub.add_parser("results")
    sp = sub.add_parser("demo")
    add_office(sp)
    sp.add_argument("--fg", action="store_true")
    sp.add_argument("--foreground", action="store_true")
    sp.add_argument("--classic", action="store_true")
    sp.add_argument("--tour", action="store_true")
    sp.add_argument("--prerun", action="store_true")
    sp.add_argument("--no-open", dest="no_open", action="store_true")
    sp = sub.add_parser("reset")
    add_office(sp)
    sp = sub.add_parser("rehearse")
    add_office(sp)
    sp.add_argument("--times", type=int, default=1)
    sp = sub.add_parser("airgap-check")
    sp = sub.add_parser("_airgap-run")
    add_office(sp)
    sp = sub.add_parser("test")

    a, rest = p.parse_known_args(argv)
    if a.cmd in (None, "help") or (argv and argv[0] in ("-h", "--help")):
        cmd_help()
        return
    if a.cmd == "test":
        os.chdir(paths.KIT_ROOT)
        sys.exit(__import__("subprocess").call([sys.executable, "-m", "pytest", "-q", "tests", *rest]))
    fn = {
        "serve": cmd_serve, "stop": cmd_stop, "status": cmd_status, "new-client": cmd_new_client,
        "list": cmd_list, "run": cmd_run, "packet": cmd_packet, "results": cmd_results, "demo": cmd_demo,
        "reset": cmd_reset, "rehearse": cmd_rehearse, "airgap-check": cmd_airgap_check, "_airgap-run": cmd_airgap_run,
    }[a.cmd]
    fn(a)
