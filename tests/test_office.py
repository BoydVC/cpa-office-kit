"""Shared client list, folder layout, and invented-identity gates."""

from pathlib import Path

import pytest

from cpaoffice import office as off


def test_new_client_is_written_once_and_viewed_by_each_desk(tmp_path):
    office = tmp_path / "office"
    c = off.upsert_client(office, {
        "id": "c1",
        "name": "Cedarwick Lighting LLC",
        "ein": "98-2614471",
        "address": "9 Example Rd",
        "citystatezip": "Fennimore Cross, MD 99999",
        "people": [{"first": "Soren", "last": "Paget", "ssn": "901-00-4418"}],
        "accounts": [{"id": "chk", "kind": "bank", "last4": "4418", "opening": 100}],
    })
    assert c["ein"] == "98-2614471"
    assert c["people"][0]["ssn"] == "901-00-4418"
    root = off.client_dir(office, "c1")
    assert (root / "client.json").is_file()
    assert (root / "bank" / "client.json").is_file()
    assert (root / "1099" / "client.json").is_file()
    bank = __import__("json").loads((root / "bank" / "client.json").read_text())
    n9 = __import__("json").loads((root / "1099" / "client.json").read_text())
    assert bank["name"] == n9["name"] == c["name"]
    assert bank["ein"] == "98-2614471"
    assert n9["tin"] == "982614471"
    roster = off.tax_roster(office)
    assert roster["clients"][0]["people"][0]["ssn_last4"] == "4418"
    assert (office / "tax-clients.json").is_file()
    on_disk = __import__("json").loads((office / "tax-clients.json").read_text())
    assert on_disk["clients"][0]["people"][0]["ssn_last4"] == "4418"
    assert {d.name for d in (root / "tax" / "inbox", root / "1099" / "inbox", root / "bank" / "inbox")}


def test_banned_names_are_rejected(tmp_path):
    with pytest.raises(ValueError):
        off.upsert_client(tmp_path / "o", {"id": "x", "name": "Boyd Accounting LLC", "ein": "98-1111111"})
    with pytest.raises(ValueError):
        off.upsert_client(tmp_path / "o", {
            "id": "x", "name": "Ok Firm LLC", "ein": "98-1111111",
            "people": [{"first": "Christopher", "last": "Stone", "ssn": "901-00-1111"}],
        })


def test_ssn_must_be_9xx_and_ein_must_be_98(tmp_path):
    with pytest.raises(ValueError):
        off.upsert_client(tmp_path / "o", {"id": "x", "name": "Ok Firm LLC", "ein": "12-3456789"})
    with pytest.raises(ValueError):
        off.check_ssn("123-00-1111")
    assert off.check_ssn("901001111") == "901-00-1111"
    assert off.check_ein("981234567") == "98-1234567"
