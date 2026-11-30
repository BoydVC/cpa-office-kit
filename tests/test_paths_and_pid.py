"""The kit has its own port and pid file and does not touch sibling desks."""

import os
from pathlib import Path

from cpaoffice import adapters, paths
from cpaoffice.cli import own_pid


def test_port_and_pidfile_are_this_kit_only():
    assert paths.PORT == 4456
    assert paths.PIDFILE.endswith("cpaoffice-4456.pid")
    assert paths.HOST == "127.0.0.1"
    # sibling pid paths are recorded for read-only status, not used as this kit's file
    assert paths.SIBLING_PIDS["tax"].endswith("taxintake-4452.pid")
    assert paths.SIBLING_PIDS["1099"].endswith("1099desk-4454.pid")
    assert paths.SIBLING_PIDS["bank"].endswith("bankrec-4455.pid")
    assert paths.SIBLING_PIDS["renewal"].endswith("renewaldesk-4453.pid")
    assert paths.PIDFILE not in paths.SIBLING_PIDS.values()


def test_own_pid_ignores_a_foreign_process(tmp_path, monkeypatch):
    pidfile = tmp_path / "cpaoffice-4456.pid"
    monkeypatch.setattr(paths, "PIDFILE", str(pidfile))
    # a pid that is not running
    pidfile.write_text("999999")
    assert own_pid() is None
    assert pidfile.is_file()
    # this test process is alive but is not the kit server
    pidfile.write_text(str(os.getpid()))
    assert own_pid() is None
    assert pidfile.is_file()


def test_found_desks_are_read_only_status():
    info = adapters.found()
    assert "renewal" in info
    assert "insurance" in info["renewal"]["note"].lower()
    # the function must not have written sibling pid files
    # (absence is fine; presence must be unchanged by the call)
    for kind, path in paths.SIBLING_PIDS.items():
        before = Path(path).read_text() if Path(path).is_file() else None
        adapters.found()
        after = Path(path).read_text() if Path(path).is_file() else None
        assert before == after


def test_serve_fg_is_not_blocked_by_own_pidfile(monkeypatch):
    """The parent writes the pid file before the --fg child binds. The child must still serve."""
    from types import SimpleNamespace
    from cpaoffice import cli

    called = {}
    monkeypatch.setattr(cli, "own_pid", lambda: 12345)

    def fake_serve():
        called["ok"] = True

    monkeypatch.setattr("cpaoffice.server.serve", fake_serve)
    cli.cmd_serve(SimpleNamespace(fg=True, foreground=False, office=None))
    assert called.get("ok") is True


def test_bundled_desks_win_over_inherited_env(tmp_path, monkeypatch):
    """An offline folder must not inherit CPA_1099 from the shell and write into a sibling desk."""
    kit = tmp_path / "offline-kit"
    bundled = kit / "desks" / "1099"
    bundled.mkdir(parents=True)
    (bundled / "n9").write_text("#!/bin/sh\n")
    (bundled / "n9").chmod(0o755)
    sibling = tmp_path / "project54"
    sibling.mkdir()
    (sibling / "n9").write_text("#!/bin/sh\n")
    monkeypatch.setattr(paths, "KIT_ROOT", kit)
    monkeypatch.setenv("CPA_1099", str(sibling))
    assert paths.desk_root("1099") == bundled.resolve()


def test_a_missing_desk_path_in_the_environment_falls_back(tmp_path, monkeypatch):
    """Round-1 bug: ./kit exported CPA_1099=<kit>/desks/1099 in a source checkout, which
    does not exist, so every desk looked 'not found' and ./kit demo crashed."""
    monkeypatch.setenv("CPA_1099", str(tmp_path / "no-such-desk"))
    sibling = paths.KIT_ROOT.parent / "project54"
    found = paths.desk_root("1099")
    if (sibling / "n9").exists() and not (paths.KIT_ROOT / "desks" / "1099" / "n9").exists():
        assert found == sibling.resolve()
    assert found != (tmp_path / "no-such-desk").resolve()
