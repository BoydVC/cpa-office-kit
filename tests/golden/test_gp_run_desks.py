"""gp-run-desks: run the desks on this computer. Nothing is filed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cpaoffice import adapters, paths, receipt_lane
from cpaoffice import demo as demo_mod
from cpaoffice import office as off

from .support import open_hash, serve, shot, write_note

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _client_with_bank_csv(office: Path) -> None:
    raw = json.loads((paths.KIT_ROOT / "demo" / "showcase-seed.json").read_text())["clients"][0]
    raw["accounts"] = [a for a in raw["accounts"] if a["kind"] == "bank"]
    raw["vendors"] = raw["vendors"][:2]
    off.upsert_client(office, raw)
    demo_mod._write_bank_statements(office, raw)


def test_behavior_1099_stays_rules_only_and_does_not_serve(monkeypatch, tmp_path):
    seen = []

    def fake_run(kind, args, env=None, cwd=None):
        seen.append((kind, list(args), dict(env or {})))

        class Proc:
            returncode = 0
            stdout = ""
            stderr = ""

        return Proc()

    monkeypatch.setattr(adapters, "_run", fake_run)
    monkeypatch.setattr(adapters.paths, "desk_root", lambda kind: tmp_path if kind == "1099" else None)
    off.upsert_client(tmp_path, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    inbox = off.client_dir(tmp_path, "c1") / "1099" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "W9.pdf").write_bytes(b"%PDF")
    (off.client_dir(tmp_path, "c1") / "1099" / "payments.csv").write_text("Date,Vendor,Amount\n2026-09-01,Test,700\n")
    (tmp_path / "runs" / "cpa-kit-1099-c1").mkdir(parents=True)
    (tmp_path / "runs" / "cpa-kit-1099-c1" / "note.txt").write_text("draft")
    result = adapters.run_1099(tmp_path, "c1")
    assert result["mode"] == "rules-only"
    assert seen and all(env.get("DESK_LABELS") == "rules" for _, _, env in seen)
    assert all("serve" not in args and "stop" not in args for _, args, _ in seen)


def test_behavior_bank_runs_in_the_office_with_no_model_and_does_not_serve(monkeypatch, tmp_path):
    seen = []

    def fake_run(kind, args, env=None, cwd=None):
        seen.append((kind, list(args), dict(env or {})))

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(adapters, "_run", fake_run)
    monkeypatch.setattr(adapters.paths, "desk_root", lambda kind: tmp_path if kind == "bank" else None)
    off.upsert_client(tmp_path, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    inbox = off.client_dir(tmp_path, "c1") / "bank" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "chk.csv").write_text("Date,Description,Amount,Balance\n")
    (tmp_path / "runs" / "bank" / "cpa-kit-bank-c1").mkdir(parents=True)
    (tmp_path / "runs" / "bank" / "cpa-kit-bank-c1" / "x.txt").write_text("ok")
    adapters.run_bank(tmp_path, "c1")
    env = seen[0][2]
    assert env["BANKREC_RUNS"].endswith("/runs/bank")
    assert env.get("BANKREC_MODEL") == "0"
    assert all("serve" not in args and "stop" not in args for _, args, _ in seen)


def test_behavior_missing_receipt_desk_is_a_reported_failure(tmp_path):
    office = tmp_path / "office"
    off.upsert_client(office, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    before = {kind: Path(path).read_text() if Path(path).is_file() else None for kind, path in paths.SIBLING_PIDS.items()}
    rows = receipt_lane.run_desks(office, "c1", ["receipt"])
    after = {kind: Path(path).read_text() if Path(path).is_file() else None for kind, path in paths.SIBLING_PIDS.items()}
    assert before == after
    assert len(rows) == 1 and rows[0]["ok"] is False
    assert "receipt" in rows[0]["desk"]


def test_e2e_user_runs_bank_rec_from_the_client_page(tmp_path, page):
    office = tmp_path / "office"
    _client_with_bank_csv(office)
    sibling = {kind: Path(path) for kind, path in paths.SIBLING_PIDS.items()}
    before = {kind: path.read_text() if path.is_file() else None for kind, path in sibling.items()}
    with serve(office) as httpd:
        open_hash(page, httpd, "#/client/c1")
        page.wait_for_selector("text=Cedarwick Lighting LLC")
        page.get_by_role("button", name="Run Bank Rec").click()
        page.wait_for_selector("text=ok bank", timeout=60000)
        log = page.locator("#log").inner_text()
        write_note("bank-run.txt", log)
        assert "FAIL" not in log
        assert "ok bank" in log
        shot(page, "gp-run-desks")
    packet = off.client_dir(office, "c1") / "packets" / "bank"
    assert packet.is_dir() and any(p.is_file() for p in packet.rglob("*"))
    after = {kind: path.read_text() if path.is_file() else None for kind, path in sibling.items()}
    assert before == after
