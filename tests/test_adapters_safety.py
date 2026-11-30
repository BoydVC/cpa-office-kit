"""Adapters call launchers and keep 1099 Desk rules-only. They do not vendor desk code."""

from pathlib import Path

from cpaoffice import adapters, paths


def test_this_tree_does_not_copy_desk_source():
    root = paths.KIT_ROOT
    for name in ("taxintake", "desk1099", "bankrec", "renewaldesk"):
        assert not (root / name).exists(), name
        assert not (root / "cpaoffice" / name).exists(), name


def test_1099_adapter_forces_rules_only(monkeypatch, tmp_path):
    seen = {}

    def fake_run(kind, args, env=None, cwd=None):
        seen.setdefault("calls", []).append((kind, args, dict(env or {})))
        class P:
            returncode = 0
            stdout = ""
            stderr = ""
        return P()

    monkeypatch.setattr(adapters, "_run", fake_run)
    monkeypatch.setattr(adapters.paths, "desk_root", lambda kind: tmp_path if kind == "1099" else None)
    # invent a tiny client office
    from cpaoffice import office as off
    off.upsert_client(tmp_path, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    inbox = off.client_dir(tmp_path, "c1") / "1099" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "W9.pdf").write_bytes(b"%PDF")
    (off.client_dir(tmp_path, "c1") / "1099" / "payments.csv").write_text("Date,Vendor,Amount\n2026-09-01,Test,700\n")
    # export copy will look at tmp_path/runs/...
    (tmp_path / "runs" / "cpa-kit-1099-c1").mkdir(parents=True)
    (tmp_path / "runs" / "cpa-kit-1099-c1" / "note.txt").write_text("draft")
    adapters.run_1099(tmp_path, "c1")
    envs = [e for _, _, e in seen["calls"]]
    assert envs and all(e.get("DESK_LABELS") == "rules" for e in envs)
    assert all("serve" not in args and "stop" not in args for _, args, _ in seen["calls"])


def test_bank_adapter_points_runs_at_the_office_and_does_not_serve(monkeypatch, tmp_path):
    seen = {}

    def fake_run(kind, args, env=None, cwd=None):
        seen.setdefault("calls", []).append((kind, args, dict(env or {})))
        class P:
            returncode = 0
        return P()

    monkeypatch.setattr(adapters, "_run", fake_run)
    monkeypatch.setattr(adapters.paths, "desk_root", lambda kind: tmp_path if kind == "bank" else None)
    from cpaoffice import office as off
    off.upsert_client(tmp_path, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    inbox = off.client_dir(tmp_path, "c1") / "bank" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "chk.csv").write_text("Date,Description,Amount,Balance\n")
    (tmp_path / "runs" / "bank" / "cpa-kit-bank-c1").mkdir(parents=True)
    (tmp_path / "runs" / "bank" / "cpa-kit-bank-c1" / "x.txt").write_text("ok")
    adapters.run_bank(tmp_path, "c1")
    env = seen["calls"][0][2]
    assert env["BANKREC_RUNS"].endswith("/runs/bank")
    assert env.get("BANKREC_MODEL") == "0"
    assert all("serve" not in args and "stop" not in args for _, args, _ in seen["calls"])
