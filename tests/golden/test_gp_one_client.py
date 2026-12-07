"""gp-one-client: enter a client once."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from cpaoffice import office as off
from cpaoffice import paths

from .support import CLIENT, load_json, open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _save(office):
    return off.upsert_client(office, CLIENT)


def test_behavior_one_record_writes_three_desk_views(tmp_path):
    office = tmp_path / "office"
    client = _save(office)
    root = off.client_dir(office, client["id"])
    assert client["ein"] == "98-7654321"
    assert (root / "client.json").is_file()
    assert (root / "bank" / "client.json").is_file()
    assert (root / "1099" / "client.json").is_file()
    for rel in ("tax/inbox", "1099/inbox", "bank/inbox"):
        assert (root / rel).is_dir()
    bank = load_json(root / "bank" / "client.json")
    n9 = load_json(root / "1099" / "client.json")
    assert bank["name"] == n9["name"] == client["name"]
    assert n9["tin"] == "987654321"
    listed = load_json(office / "clients.json")["clients"]
    assert [row["id"] for row in listed] == ["c9"]


def test_behavior_real_ssn_ein_and_banned_names_are_refused(tmp_path):
    office = tmp_path / "office"
    with pytest.raises(ValueError):
        off.upsert_client(office, {"id": "x", "name": "Ok Firm LLC", "ein": "12-3456789"})
    with pytest.raises(ValueError):
        off.check_ssn("123-45-6789")
    with pytest.raises(ValueError):
        off.upsert_client(office, {"id": "x", "name": "Boyd Accounting LLC", "ein": "98-1111111"})
    assert off.check_ssn("901001111") == "901-00-1111"
    assert off.check_ein("987654321") == "98-7654321"


def test_behavior_roster_keeps_only_the_last_four(tmp_path):
    office = tmp_path / "office"
    _save(office)
    roster = load_json(office / "tax-clients.json")
    person = roster["clients"][0]["people"][0]
    assert person["ssn_last4"] == "1111"
    blob = json.dumps(roster)
    assert "901-00-1111" not in blob
    assert "901001111" not in blob


def test_e2e_user_adds_a_client_and_sees_it_on_the_list(tmp_path, page):
    office = tmp_path / "office"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(paths.KIT_ROOT)
    subprocess.check_call(
        [
            sys.executable, "-m", "cpaoffice", "new-client",
            "--office", str(office),
            "--id", "c9",
            "--name", "Wrenhollow Cider House LLC",
            "--ein", "98-7654321",
            "--person", "Ada Quill,901-00-1111",
            "--address", "9 Example Rd",
            "--citystatezip", "Fennimore Cross, MD 99999",
        ],
        cwd=str(paths.KIT_ROOT),
        env=env,
    )
    with serve(office) as httpd:
        open_hash(page, httpd, "#/clients")
        page.keyboard.press("c")
        page.wait_for_selector("text=Wrenhollow Cider House LLC")
        body = page.inner_text("body")
        assert "98-7654321" in body
        assert "901-00-1111" not in body
        assert "Not Boyd-signed" in body
        shot(page, "gp-one-client")
