"""Locate this kit and the desks it wraps. Never start or stop another desk."""

from __future__ import annotations

import os
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("CPA_PORT", "4456"))
HOST = "127.0.0.1"
PIDFILE = os.environ.get("CPA_PIDFILE", f"/tmp/cpaoffice-{PORT}.pid")

# Other desks' pid files — read-only status only. Never written or unlinked by this kit.
SIBLING_PIDS = {
    "tax": "/tmp/taxintake-4452.pid",
    "1099": "/tmp/1099desk-4454.pid",
    "bank": "/tmp/bankrec-4455.pid",
    "renewal": "/tmp/renewaldesk-4453.pid",
    "receipt": "/tmp/receiptdesk-4457.pid",
}
SIBLING_URLS = {
    "tax": "http://127.0.0.1:4452/",
    "1099": "http://127.0.0.1:4454/",
    "bank": "http://127.0.0.1:4455/",
    "renewal": "http://127.0.0.1:4453/",
    "receipt": "http://127.0.0.1:4457/",
}

DESK_ENV = {
    "tax": "CPA_TAXINTAKE",
    "1099": "CPA_1099",
    "bank": "CPA_BANKREC",
    "renewal": "CPA_RENEWAL",
    "receipt": "CPA_RECEIPTDESK",
}

_SIBLING_DIR = {
    "tax": "project52",
    "1099": "project54",
    "bank": "project55",
    "renewal": "project53",
    "receipt": "project57",
}

_BUNDLE_DIR = {
    "tax": "desks/taxintake",
    "1099": "desks/1099",
    "bank": "desks/bankrec",
    "renewal": "desks/renewal",
    "receipt": "desks/receiptdesk",
}

_LAUNCHER = {"tax": "ti", "1099": "n9", "bank": "br", "renewal": "rd", "receipt": "rc"}


def _read_toml_paths() -> dict[str, str]:
    cfg = KIT_ROOT / "config" / "kit.toml"
    if not cfg.is_file():
        return {}
    out: dict[str, str] = {}
    for line in cfg.read_text().splitlines():
        s = line.split("#", 1)[0].strip()
        if "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def desk_root(kind: str) -> Path | None:
    """Directory that holds the desk's launcher (ti, n9, br, or rd)."""
    # An offline kit ships desks/. Use those first so a leftover CPA_1099 (or
    # kit.toml) cannot send runs into a sibling project on the same machine.
    bundled = (KIT_ROOT / _BUNDLE_DIR[kind]).resolve()
    if bundled.is_dir() and (bundled / _LAUNCHER[kind]).exists():
        return bundled
    env = os.environ.get(DESK_ENV[kind])
    if env:
        p = Path(env).expanduser().resolve()
        # A missing path (for example the launcher's default desks/ folder in a
        # source checkout) falls through to kit.toml and the sibling projects.
        if p.is_dir() and (p / _LAUNCHER[kind]).exists():
            return p
    cfg = _read_toml_paths()
    key = {"tax": "taxintake", "1099": "desk1099", "bank": "bankrec", "renewal": "renewal", "receipt": "receiptdesk"}[kind]
    if cfg.get(key):
        p = Path(cfg[key]).expanduser()
        if not p.is_absolute():
            p = (KIT_ROOT / p).resolve()
        else:
            p = p.resolve()
        return p if p.is_dir() else None
    sibling = (KIT_ROOT.parent / _SIBLING_DIR[kind]).resolve()
    if sibling.is_dir() and (sibling / _LAUNCHER[kind]).exists():
        return sibling
    return None


def launcher(kind: str) -> Path | None:
    root = desk_root(kind)
    if not root:
        return None
    exe = root / _LAUNCHER[kind]
    return exe if exe.exists() else None


def default_office() -> Path:
    env = os.environ.get("CPA_OFFICE")
    if env:
        return Path(env).expanduser().resolve()
    cfg = _read_toml_paths().get("office")
    if cfg:
        p = Path(cfg).expanduser()
        return p.resolve() if p.is_absolute() else (KIT_ROOT / p).resolve()
    # Durable demo office lives in the project (restores wipe /tmp).
    durable = KIT_ROOT / "demo-office"
    if durable.is_dir():
        return durable
    demo = KIT_ROOT / "demo" / "office"
    if demo.is_dir():
        return demo
    return KIT_ROOT / "office"


def python_for(root: Path) -> str:
    venv = root / ".venv" / "bin" / "python3"
    if venv.is_file():
        return str(venv)
    kit_venv = KIT_ROOT / ".venv" / "bin" / "python3"
    if kit_venv.is_file():
        return str(kit_venv)
    return "python3"
