"""Backup and restore of client payee memory, and safe removal of an exported batch.

Nothing here files, posts, or sends. Memory backups contain only this office's learned
payee codes. undo-batch deletes only that batch's run folder (its state and packet) under
BANKREC_RUNS. It never touches client.json, inboxes, prior GLs, or learned memory.
Not Boyd-signed.
"""
import json
import os
import shutil
import time
import zipfile

from bankrec import desk


class OfficeError(ValueError):
    pass


def _safe_client_id(client_id):
    if not client_id or client_id in (".", "..") or os.path.sep in client_id or "/" in client_id or "\\" in client_id:
        raise OfficeError("client id must be a single folder name")
    if os.path.normpath(client_id) != client_id:
        raise OfficeError("client id must be a single folder name")
    return client_id


def _safe_batch_name(name):
    if not name or name in (".", "..") or os.path.sep in name or "/" in name or "\\" in name:
        raise OfficeError("batch name must be a single folder name, not a path")
    if os.path.normpath(name) != name:
        raise OfficeError("batch name must be a single folder name, not a path")
    root = os.path.abspath(desk.RUNS)
    d = os.path.abspath(os.path.join(root, name))
    if os.path.dirname(d) != root:
        raise OfficeError("batch name must be a single folder name, not a path")
    return name, d


def learned_path(client_id):
    return os.path.join(desk.CLIENTS, _safe_client_id(client_id), "learned.json")


def list_memory(client_id=None):
    """Return [(client_id, path)] for learned.json files that exist."""
    if client_id:
        p = learned_path(client_id)
        return [(client_id, p)] if os.path.isfile(p) else []
    root = desk.CLIENTS
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root)):
        if name.startswith("."):
            continue
        try:
            _safe_client_id(name)
        except OfficeError:
            continue
        p = os.path.join(root, name, "learned.json")
        if os.path.isfile(p):
            out.append((name, p))
    return out


def memory_backup(out_path, client_id=None):
    """Write a zip of learned.json files. Returns the number of clients packed."""
    items = list_memory(client_id)
    if not items:
        raise OfficeError("no learned payee memory to back up" + (f" for {client_id}" if client_id else ""))
    manifest = {
        "kind": "bankrec-memory-backup",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "clients": [c for c, _ in items],
        "note": "Payee memory only. Not Boyd-signed. Not a backup of statements, batches, or packets.",
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        for cid, path in items:
            z.write(path, arcname=f"clients/{cid}/learned.json")
    return len(items)


def memory_restore(zip_path, client_id=None, force=False):
    """Restore learned.json from a memory backup. Refuses to overwrite unless force is true.
    Returns (restored, skipped) client ids."""
    if not os.path.isfile(zip_path):
        raise OfficeError(f"backup not found: {zip_path}")
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if "manifest.json" not in names:
            raise OfficeError("this zip is not a Bank Rec Desk memory backup (no manifest.json)")
        manifest = json.loads(z.read("manifest.json"))
        if manifest.get("kind") != "bankrec-memory-backup":
            raise OfficeError("this zip is not a Bank Rec Desk memory backup")
        restored, skipped = [], []
        for info in z.infolist():
            if info.filename in ("manifest.json",) or info.is_dir():
                continue
            parts = info.filename.replace("\\", "/").split("/")
            if len(parts) != 3 or parts[0] != "clients" or parts[2] != "learned.json":
                raise OfficeError(f"unexpected path in backup: {info.filename}")
            cid = _safe_client_id(parts[1])
            if client_id and cid != client_id:
                continue
            dest = learned_path(cid)
            if os.path.exists(dest) and not force:
                skipped.append(cid)
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            restored.append(cid)
    if client_id and not restored and client_id not in skipped:
        raise OfficeError(f"backup has no memory for {client_id}")
    return restored, skipped


def undo_batch(name, yes=False):
    """Delete only runs/<name>/ (state and any export packet). Returns the removed path."""
    name, d = _safe_batch_name(name)
    if not os.path.isdir(d) or not os.path.isfile(os.path.join(d, "state.json")):
        raise OfficeError(f"no batch named {name} on this computer")
    if not yes:
        raise OfficeError(f"refusing to delete {d} without --yes")
    shutil.rmtree(d)
    return d
