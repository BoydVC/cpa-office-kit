"""Shared pieces for golden-path tests. Invented clients only."""

from __future__ import annotations

import json
import os
import socket
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from cpaoffice import paths
from cpaoffice.server import H

ROOT = paths.KIT_ROOT

CLIENT = {
    "id": "c9",
    "name": "Wrenhollow Cider House LLC",
    "ein": "98-7654321",
    "address": "9 Example Rd",
    "citystatezip": "Fennimore Cross, MD 99999",
    "phone": "(410) 555-0199",
    "people": [{"first": "Ada", "last": "Quill", "ssn": "901-00-1111"}],
    "accounts": [{
        "id": "chk", "name": "Operating Checking", "kind": "bank",
        "last4": "4418", "gl": "10100", "use": "business", "opening": 100000,
    }],
}


def evidence_dir() -> Path:
    raw = os.environ.get("GOLDEN_EVIDENCE")
    path = Path(raw) if raw else ROOT / "proofs" / "golden" / "latest"
    path.mkdir(parents=True, exist_ok=True)
    return path


def shot(page, name: str) -> Path:
    dest = evidence_dir() / f"{name}.png"
    page.screenshot(path=str(dest), full_page=True)
    return dest


def write_note(name: str, text: str) -> None:
    (evidence_dir() / name).write_text(text)


@contextmanager
def serve(office: Path):
    """The same request handler the kit serves, on an ephemeral loopback port."""
    office.mkdir(parents=True, exist_ok=True)
    old = os.environ.get("CPA_OFFICE")
    os.environ["CPA_OFFICE"] = str(office)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd
    finally:
        httpd.shutdown()
        httpd.server_close()
        if old is None:
            os.environ.pop("CPA_OFFICE", None)
        else:
            os.environ["CPA_OFFICE"] = old


def base(httpd) -> str:
    port = httpd.server_address[1]
    return f"http://127.0.0.1:{port}"


def open_hash(page, httpd, fragment: str) -> None:
    page.goto(base(httpd) + "/" + fragment, wait_until="domcontentloaded")
    page.wait_for_function("() => !document.body.innerText.includes('Loading')")


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def kit_env(office: Path, port: int, pidfile: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    env["CPA_OFFICE"] = str(office)
    env["CPA_PORT"] = str(port)
    env["CPA_PIDFILE"] = str(pidfile)
    return env


def load_json(path: Path):
    return json.loads(path.read_text())
