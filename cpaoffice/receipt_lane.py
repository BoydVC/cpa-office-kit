"""Fourth kit lane: Receipt Desk, called through its own launcher. New file; sealed adapters are not edited.

The kit never starts or stops the Receipt Desk server on :4457. Runs are pointed at the office via RC_RUNS.
Invented data only. Not Boyd-signed. Not tax, accounting, or legal advice.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import adapters
from . import office as off
from . import packet
from . import paths

BATCH_PREFIX = adapters.BATCH_PREFIX
DeskError = adapters.DeskError


def _pid_running(pidfile: str) -> bool:
    try:
        pid = int(Path(pidfile).read_text().strip())
        os.kill(pid, 0)
        return True
    except (OSError, ValueError, FileNotFoundError):
        return False


def extend_found(info: dict | None = None) -> dict:
    """adapters.found() plus Receipt Desk, without editing the sealed adapters module."""
    out = dict(info or adapters.found())
    root = paths.desk_root("receipt")
    out["receipt"] = {
        "label": "Receipt Desk",
        "found": bool(root),
        "root": str(root) if root else None,
        "url": paths.SIBLING_URLS["receipt"],
        "running": _pid_running(paths.SIBLING_PIDS["receipt"]),
    }
    return out


def run_receipt(office: Path, client_id: str) -> dict:
    root = paths.desk_root("receipt")
    if not root:
        raise DeskError("Receipt Desk was not found")
    client = off.load_client(office, client_id)
    base = off.client_dir(office, client_id) / "receipt"
    inbox = base / "inbox"
    handoff = base / "handoff.json"
    payees = base / "payees.json"
    if not inbox.is_dir() or not any(inbox.iterdir()):
        raise DeskError(f"{client_id}: no receipts in receipt/inbox")
    if not handoff.is_file():
        raise DeskError(f"{client_id}: no receipt/handoff.json")
    runs = office / "runs" / "receipt"
    runs.mkdir(parents=True, exist_ok=True)
    env = {
        "RC_RUNS": str(runs),
        "RC_PORT": "4457",
        "RC_PIDFILE": paths.SIBLING_PIDS["receipt"],
    }
    batch = f"{BATCH_PREFIX}-receipt-{client_id}"
    args = ["run", "--inbox", str(inbox), "--handoff", str(handoff), "--batch", batch]
    if payees.is_file():
        args.extend(["--payees", str(payees)])
    adapters._run("receipt", args, env=env)
    adapters._run("receipt", ["export", "--batch", batch], env=env)
    src = runs / batch
    dest = off.client_dir(office, client_id) / "packets" / "receipt"
    adapters._copy_tree(src, dest)
    return {"desk": "receipt", "batch": batch, "client": client_id, "packet": str(dest), "ok": True,
            "owner": client.get("name")}


def run_desks(office: Path, client_id: str | None = None, desks: list[str] | None = None) -> list[dict]:
    """Run the sealed tax/1099/bank adapters, then Receipt Desk when it is requested."""
    desks = desks or ["tax", "1099", "bank", "receipt"]
    core = [d for d in desks if d != "receipt"]
    out: list[dict] = []
    if core:
        if client_id:
            out.extend(adapters.run_client(office, client_id, core))
        else:
            out.extend(adapters.run_office(office, core))
    if "receipt" in desks:
        ids = [client_id] if client_id else [c["id"] for c in off.load_clients(office)]
        for cid in ids:
            try:
                out.append(run_receipt(office, cid))
            except DeskError as e:
                out.append({"desk": "receipt", "client": cid, "ok": False, "error": str(e)})
    return out


def attach_receipt_to_packet(office: Path, client_id: str | None = None) -> None:
    """After the sealed packet builder runs, copy Receipt Desk drafts into the combined packet."""
    ids = [client_id] if client_id else [c["id"] for c in off.load_clients(office)]
    for cid in ids:
        src = off.client_dir(office, cid) / "packets" / "receipt"
        dest = off.client_dir(office, cid) / "packets" / "combined" / "receipt"
        if not src.is_dir():
            continue
        adapters._copy_tree(src, dest)
        idx = dest.parent / "packet.json"
        if idx.is_file():
            import json
            data = json.loads(idx.read_text())
            files = [p.name for p in dest.rglob("*") if p.is_file()]
            data.setdefault("desks", {})["receipt"] = {"files": files, "present": bool(files)}
            idx.write_text(json.dumps(data, indent=2) + "\n")
        note = dest.parent / "INDEX.md"
        if note.is_file() and "Receipt Desk" not in note.read_text():
            note.write_text(note.read_text() + "\n### Receipt Desk\n"
                            + ("- `receipt/` drafts copied from Receipt Desk.\n" if dest.is_dir()
                               else "Not run yet, or no export was copied out.\n"))
        # office-wide combined copy
        office_dest = office / "packets" / "combined" / cid / "receipt"
        if dest.is_dir() and (office / "packets" / "combined" / cid).is_dir():
            adapters._copy_tree(dest, office_dest)


def default_desks(choice: str | None) -> list[str]:
    if choice in (None, "all"):
        return ["tax", "1099", "bank", "receipt"]
    return [choice]
