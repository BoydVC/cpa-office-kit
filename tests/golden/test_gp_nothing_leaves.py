"""gp-nothing-leaves: stop only this kit, and show where it listens."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from cpaoffice import paths, security
from cpaoffice.cli import own_pid

from .support import free_port, kit_env, open_hash, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def test_behavior_stop_ignores_a_foreign_pid(tmp_path, monkeypatch):
    pidfile = tmp_path / "cpaoffice-4456.pid"
    monkeypatch.setattr(paths, "PIDFILE", str(pidfile))
    pidfile.write_text("999999")
    assert own_pid() is None
    assert pidfile.is_file()
    pidfile.write_text(str(os.getpid()))
    assert own_pid() is None
    assert pidfile.is_file()


def test_behavior_security_snapshot_is_loopback_only():
    from http.server import ThreadingHTTPServer
    from cpaoffice.server import H

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    try:
        port = httpd.server_address[1]
        rows = security.sockets()
        mine = [row for row in rows if row["local"].endswith(f":{port}")]
        assert mine and mine[0]["state"] == "LISTEN" and mine[0]["local"].startswith("127.0.0.1:")
        snap = security.snapshot()
        assert snap["all_loopback"] is True
        assert snap["outside_connections"] == 0
        assert snap["bind"].startswith("127.0.0.1:")
    finally:
        httpd.server_close()


def _wait_until(url: str) -> None:
    for _ in range(40):
        try:
            urllib.request.urlopen(url, timeout=0.3).close()
            return
        except OSError:
            time.sleep(0.15)
    raise AssertionError(f"server did not answer {url}")


def test_e2e_user_sees_the_live_sockets_and_stops_only_this_kit(tmp_path, page):
    office = tmp_path / "office"
    office.mkdir()
    (office / "office.json").write_text(json.dumps({
        "name": "Quillwick Ledger Studio (invented)",
        "tax_year": 2026,
        "period": ["2026-09-01", "2026-09-30"],
        "not_boyd_signed": True,
    }) + "\n")
    (office / "showcase.json").write_text(json.dumps({
        "kind": "showcase", "checked": [], "steps": [], "not_boyd_signed": True,
    }) + "\n")
    (office / "clients.json").write_text('{"clients": []}\n')
    port = free_port()
    pidfile = tmp_path / "kit.pid"
    env = kit_env(office, port, pidfile)
    sibling = {name: Path(path) for name, path in paths.SIBLING_PIDS.items()}
    before = {name: path.read_text() if path.is_file() else None for name, path in sibling.items()}
    proc = subprocess.Popen(
        [sys.executable, "-m", "cpaoffice", "serve", "--fg", "--office", str(office)],
        cwd=str(paths.KIT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}/"
    try:
        _wait_until(url + "api/security")

        class _Fake:
            server_address = ("127.0.0.1", port)

        open_hash(page, _Fake(), "#/tour/6")
        page.wait_for_selector("text=Where it listens")
        body = page.inner_text("body")
        assert "0 connections to anything outside" in body
        assert "127.0.0.1" in body
        shot(page, "gp-nothing-leaves")
        req = urllib.request.Request(url + "api/office", headers={"Host": "example.com"})
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=2)
        assert caught.value.code == 403
    finally:
        subprocess.call(
            [sys.executable, "-m", "cpaoffice", "stop"],
            cwd=str(paths.KIT_ROOT),
            env=env,
        )
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    assert proc.poll() is not None
    assert not pidfile.is_file()
    after = {name: path.read_text() if path.is_file() else None for name, path in sibling.items()}
    assert before == after
