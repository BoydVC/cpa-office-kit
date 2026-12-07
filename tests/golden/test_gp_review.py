"""gp-review: looked-at is a note. The desk draft stays."""

from __future__ import annotations

import hashlib
import json

import pytest

from cpaoffice import office as off
from cpaoffice import showcase

from .support import open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

DRAFT = b"DRAFT bank summary for Cedarwick Lighting LLC\nNot a filed return.\n"


def _held_office(office):
    off.upsert_client(office, {
        "id": "c1",
        "name": "Cedarwick Lighting LLC",
        "ein": "98-2614471",
        "accounts": [{"id": "chk", "kind": "bank", "last4": "4418", "opening": 100}],
    })
    root = off.client_dir(office, "c1")
    state = {
        "statements": [{"file": "chk.csv"}],
        "exported": {"ask_n": 1},
        "client": {"accounts": [{"id": "chk", "name": "Operating Checking"}]},
        "chart": [{"code": "39999", "name": "Ask My Accountant"}],
        "txns": [{
            "id": "T0001",
            "status": "review",
            "date": "2026-09-12",
            "desc": "HOLLOWAY GROCERS",
            "amount": 6400,
            "account": "chk",
            "sugg": {},
            "why_held": "possibly personal; a person makes the call",
        }],
    }
    desk = root / "packets" / "bank"
    desk.mkdir(parents=True, exist_ok=True)
    (desk / "state.json").write_text(json.dumps(state, indent=2) + "\n")
    (desk / "DRAFT.txt").write_bytes(DRAFT)
    (office / "showcase.json").write_text(json.dumps({
        "kind": "showcase",
        "checked": [],
        "steps": [],
        "not_boyd_signed": True,
    }) + "\n")
    return desk


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_behavior_looked_at_does_not_change_the_desk_draft(tmp_path):
    office = tmp_path / "office"
    desk = _held_office(office)
    before = {p.name: _digest(p) for p in desk.iterdir() if p.is_file()}
    checked = showcase.mark_checked(office, "bank:c1:T0001", True)
    assert checked == ["bank:c1:T0001"]
    after = {p.name: _digest(p) for p in desk.iterdir() if p.is_file()}
    assert before == after
    mark = json.loads((office / "showcase.json").read_text())
    assert "bank:c1:T0001" in mark["checked"]
    assert "checked" not in (desk / "state.json").read_text()


def test_e2e_user_presses_x_on_the_review_queue(tmp_path, page):
    office = tmp_path / "office"
    desk = _held_office(office)
    before = _digest(desk / "DRAFT.txt")
    state_before = _digest(desk / "state.json")
    with serve(office) as httpd:
        open_hash(page, httpd, "#/tour/4")
        page.wait_for_selector(".qlist li")
        assert "HOLLOWAY GROCERS" in page.inner_text("body")
        assert "possibly personal" in page.inner_text("body")
        page.locator("h2").first.click()
        page.keyboard.press("x")
        page.wait_for_selector(".qlist li.checked")
        shot(page, "gp-review")
    assert _digest(desk / "DRAFT.txt") == before
    assert _digest(desk / "state.json") == state_before
    mark = json.loads((office / "showcase.json").read_text())
    assert "bank:c1:T0001" in mark["checked"]
