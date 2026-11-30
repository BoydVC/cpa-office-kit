"""Receipt Desk is a fourth kit lane. This file is new; sealed kit modules are not edited."""

from pathlib import Path

from cpaoffice import paths, receipt_lane
from cpaoffice.demo import _write_receipts
from cpaoffice import office as off


def test_receipt_desk_is_the_sibling_project57():
    root = paths.desk_root("receipt")
    assert root is not None
    assert (root / "rc").exists()
    assert paths.SIBLING_PIDS["receipt"].endswith("receiptdesk-4457.pid")
    info = receipt_lane.extend_found()
    assert info["receipt"]["found"] is True
    assert info["receipt"]["label"] == "Receipt Desk"
    assert "tax" in info and "1099" in info and "bank" in info


def test_run_receipt_uses_the_launcher_and_office_runs(monkeypatch, tmp_path):
    seen = []

    def fake_run(kind, args, env=None, cwd=None):
        seen.append((kind, args, dict(env or {})))
        class P:
            returncode = 0
            stdout = ""
            stderr = ""
        return P()

    monkeypatch.setattr("cpaoffice.adapters._run", fake_run)
    off.upsert_client(tmp_path, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    _write_receipts(tmp_path, {"id": "c1", "vendors": [{"name": "Nettlequay Signworks LLC"}]})
    (tmp_path / "runs" / "receipt" / "cpa-kit-receipt-c1").mkdir(parents=True)
    (tmp_path / "runs" / "receipt" / "cpa-kit-receipt-c1" / "note.txt").write_text("draft")
    out = receipt_lane.run_receipt(tmp_path, "c1")
    assert out["ok"] and out["desk"] == "receipt"
    assert seen and all(k == "receipt" for k, _, _ in seen)
    assert all("serve" not in args and "stop" not in args for _, args, _ in seen)
    assert all((e.get("RC_RUNS") or "").endswith("runs/receipt") for _, _, e in seen)
