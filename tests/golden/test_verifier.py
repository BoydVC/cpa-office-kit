"""The verifier's own rules: scope, and a failed path printing FAIL.

These tests do not start the kit. The fast CI job runs them.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("verify_golden", ROOT / "scripts" / "verify-golden.py")
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


def test_behavior_scope_is_full_when_a_golden_file_changes():
    assert verify.scope_mode(["cpaoffice/office.py"]) == "full"
    assert verify.scope_mode(["web/app.js"]) == "full"
    assert verify.scope_mode(["tests/golden/test_gp_packet.py"]) == "full"
    assert verify.scope_mode(["golden-paths/REGISTRY.md"]) == "full"
    assert verify.scope_mode(["scripts/verify-golden.py"]) == "full"
    assert verify.scope_mode(["README.md", "cpaoffice/server.py"]) == "full"


def test_behavior_scope_is_fast_when_only_a_readme_changes():
    assert verify.scope_mode(["README.md"]) == "fast"
    assert verify.scope_mode(["DEMO.md", "media/demo.gif"]) == "fast"
    assert verify.scope_mode(["PIPELINE.md", "docs/adr/0001-localhost-drafts-only.md"]) == "fast"
    assert verify.scope_mode([]) == "fast"


def test_behavior_a_failed_path_prints_fail(tmp_path):
    report, code = verify.format_report([
        {"id": "gp-local-home", "ok": False, "detail": "foreign Host was allowed"},
        {"id": "gp-one-client", "ok": True, "detail": "untouched"},
    ])
    assert code == 1
    assert "gp-local-home" in report and "FAIL" in report
    assert "RESULT FAIL" in report
    ok, passed = verify.format_report([
        {"id": "gp-local-home", "ok": True, "detail": ""},
    ])
    assert passed == 0
    assert "RESULT PASS" in ok


def test_behavior_registry_names_every_path_and_its_tests():
    problems = verify.registry_problems()
    assert problems == [], problems
