"""Run the wrapped desks through their own launchers. This kit does not copy their code."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

from . import office as off
from . import paths

BATCH_PREFIX = "cpa-kit"


class DeskError(RuntimeError):
    pass


def _run(kind: str, args: list[str], env: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    exe = paths.launcher(kind)
    root = paths.desk_root(kind)
    if not exe or not root:
        raise DeskError(f"{kind} desk was not found (set CPA_{kind.upper()} or install the offline bundle)")
    py = paths.python_for(root)
    cmd = [py, str(exe) if exe.suffix == ".py" else str(exe), *args]
    # Launchers are bash scripts that exec python -m. Call the launcher directly when it is executable.
    if os.access(exe, os.X_OK) and not str(exe).endswith(".py"):
        cmd = [str(exe), *args]
    e = os.environ.copy()
    if env:
        e.update(env)
    # 1099 Desk default in that project is already rules-only; keep it explicit here.
    if kind == "1099":
        e["DESK_LABELS"] = "rules"
        e.pop("DESK_LABEL_MODEL", None)
    proc = subprocess.run(cmd, cwd=str(cwd or root), env=e, text=True, capture_output=True)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
        raise DeskError(f"{kind} {' '.join(args[:3])} failed:\n{msg[-4000:]}")
    return proc


def _copy_tree(src: Path, dest: Path) -> None:
    if not src.exists():
        return
    dest.mkdir(parents=True, exist_ok=True)
    if src.is_file():
        shutil.copy2(src, dest / src.name)
        return
    for item in src.iterdir():
        if item.name in ("__pycache__",):
            continue
        target = dest / item.name
        if item.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(item, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(item, target)


def found() -> dict[str, dict]:
    out = {}
    for kind, label in (("tax", "Tax Intake"), ("1099", "1099 Desk"), ("bank", "Bank Rec Desk")):
        root = paths.desk_root(kind)
        out[kind] = {
            "label": label,
            "found": bool(root),
            "root": str(root) if root else None,
            "url": paths.SIBLING_URLS[kind],
            "running": _pid_running(paths.SIBLING_PIDS[kind]),
        }
    out["renewal"] = {
        "label": "Renewal Desk",
        "note": "For insurance agencies, not part of this CPA kit. Linked as a sibling only.",
        "found": bool(paths.desk_root("renewal")),
        "root": str(paths.desk_root("renewal")) if paths.desk_root("renewal") else None,
        "url": paths.SIBLING_URLS["renewal"],
        "running": _pid_running(paths.SIBLING_PIDS["renewal"]),
    }
    return out


def _pid_running(pidfile: str) -> bool:
    try:
        pid = int(Path(pidfile).read_text().strip())
        os.kill(pid, 0)
        return True
    except (OSError, ValueError, FileNotFoundError):
        return False


def run_tax(office: Path, client_id: str | None = None) -> dict:
    root = paths.desk_root("tax")
    if not root:
        raise DeskError("Tax Intake was not found")
    off.write_tax_roster(office)
    roster = office / "tax-clients.json"
    if client_id:
        inbox = off.client_dir(office, client_id) / "tax" / "inbox"
        batch = f"{BATCH_PREFIX}-tax-{client_id}"
        ids = [client_id]
    else:
        # one office-wide batch; documents stay in each client's tax/inbox
        inbox = office / "runs" / "tax-inbox"
        if inbox.exists():
            shutil.rmtree(inbox)
        inbox.mkdir(parents=True)
        ids = [c["id"] for c in off.load_clients(office)]
        for cid in ids:
            src = off.client_dir(office, cid) / "tax" / "inbox"
            if src.is_dir():
                for f in src.iterdir():
                    if f.is_file():
                        shutil.copy2(f, inbox / f"{cid}__{f.name}")
        batch = f"{BATCH_PREFIX}-tax-office"
    if not any(inbox.iterdir()) if inbox.is_dir() else True:
        raise DeskError("no tax documents in the office inbox")
    args = ["run", str(inbox), "--clients", str(roster), "--batch", batch]
    if (root / "runs" / batch).is_dir():
        args.append("--again")
    _run("tax", args)
    dests = []
    for cid in ids:
        dest = off.client_dir(office, cid) / "packets" / "tax"
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        _run("tax", ["export", batch, "--client", cid, "--out", str(dest)])
        dests.append(str(dest))
    # copy the batch summary out of the desk's runs folder
    src_batch = root / "runs" / batch
    meta = office / "runs" / "tax" / batch
    _copy_tree(src_batch, meta)
    return {"desk": "tax", "batch": batch, "clients": ids, "packets": dests, "ok": True}


def run_1099(office: Path, client_id: str) -> dict:
    root = paths.desk_root("1099")
    if not root:
        raise DeskError("1099 Desk was not found")
    client = off.load_client(office, client_id)
    off.write_desk_views(office, client)
    base = off.client_dir(office, client_id) / "1099"
    inbox = base / "inbox"
    payments = base / "payments.xlsx"
    if not payments.is_file():
        csv = base / "payments.csv"
        if csv.is_file():
            payments = csv
    if not payments.is_file():
        raise DeskError(f"{client_id}: no 1099/payments.xlsx or payments.csv")
    if not inbox.is_dir() or not any(inbox.iterdir()):
        raise DeskError(f"{client_id}: no W-9 files in 1099/inbox")
    batch = f"{BATCH_PREFIX}-1099-{client_id}"
    args = [
        "run", "--inbox", str(inbox), "--payments", str(payments),
        "--client", str(base / "client.json"), "--batch", batch,
        "--year", str(client.get("tax_year") or 2026),
    ]
    env = {"DESK_LABELS": "rules"}
    _run("1099", args, env=env)
    _run("1099", ["export", batch], env=env)
    src = root / "runs" / batch
    dest = off.client_dir(office, client_id) / "packets" / "1099"
    _copy_tree(src, dest)
    # drop bulky intermediates if present; keep drafts the bookkeeper would take
    return {"desk": "1099", "batch": batch, "client": client_id, "packet": str(dest), "ok": True, "mode": "rules-only"}


def run_bank(office: Path, client_id: str) -> dict:
    if not paths.desk_root("bank"):
        raise DeskError("Bank Rec Desk was not found")
    client = off.load_client(office, client_id)
    off.write_desk_views(office, client)
    base = off.client_dir(office, client_id) / "bank"
    inbox = base / "inbox"
    if not inbox.is_dir() or not any(inbox.iterdir()):
        raise DeskError(f"{client_id}: no statements in bank/inbox")
    runs = office / "runs" / "bank"
    runs.mkdir(parents=True, exist_ok=True)
    # Point Bank Rec at this office only. Do not touch a Bank Rec server already running on :4455.
    env = {
        "BANKREC_RUNS": str(runs),
        "BANKREC_CLIENTS": str(office / "runs" / "bank-clients"),
        "BANKREC_MODEL": "0",
    }
    # learned memory lives under BANKREC_CLIENTS/<id>/
    (Path(env["BANKREC_CLIENTS"]) / client_id).mkdir(parents=True, exist_ok=True)
    batch = f"{BATCH_PREFIX}-bank-{client_id}"
    _run("bank", [
        "run", "--client", str(base / "client.json"), "--inbox", str(inbox), "--batch", batch,
    ], env=env)
    _run("bank", ["export", batch], env=env)
    src = runs / batch
    dest = off.client_dir(office, client_id) / "packets" / "bank"
    _copy_tree(src, dest)
    return {"desk": "bank", "batch": batch, "client": client_id, "packet": str(dest), "ok": True}


def run_client(office: Path, client_id: str, desks: list[str] | None = None) -> list[dict]:
    desks = desks or ["tax", "1099", "bank"]
    results = []
    for d in desks:
        if d == "tax":
            results.append(run_tax(office, client_id))
        elif d == "1099":
            results.append(run_1099(office, client_id))
        elif d == "bank":
            results.append(run_bank(office, client_id))
        else:
            raise DeskError(f"unknown desk {d}")
        time.sleep(0)  # yield; keep this synchronous and local
    return results


def run_office(office: Path, desks: list[str] | None = None) -> list[dict]:
    desks = desks or ["tax", "1099", "bank"]
    out: list[dict] = []
    ids = [c["id"] for c in off.load_clients(office)]
    if "tax" in desks:
        # one tax batch for the whole office is how that desk is usually used
        try:
            out.append(run_tax(office, None))
        except DeskError as e:
            out.append({"desk": "tax", "ok": False, "error": str(e)})
        rest = [d for d in desks if d != "tax"]
    else:
        rest = desks
    for cid in ids:
        for d in rest:
            try:
                out.extend(run_client(office, cid, [d]))
            except DeskError as e:
                out.append({"desk": d, "client": cid, "ok": False, "error": str(e)})
    return out
