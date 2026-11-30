"""Guided demo (showcase): safe resets, honest sorting, masking, local-only sockets, and one full run."""

import json
import re
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from cpaoffice import office as off
from cpaoffice import paths, security, showcase
from cpaoffice.server import H

DESKS = all(paths.desk_root(k) for k in ("tax", "1099", "bank"))
BANNED = re.compile(r"\b(boyd(?!-signed)|miranda|charlotte|victor|chris|christopher)\b", re.I)


def test_seed_is_invented_and_keeps_the_sealed_seed_untouched():
    raw = showcase.SEED_PATH.read_text()
    assert not BANNED.search(raw)
    s = json.loads(raw)
    people = [p for c in s["clients"] + [s["walkin"]] for p in c["people"]]
    assert people and all(p["ssn"].startswith("9") for p in people)
    for c in s["clients"] + [s["walkin"]]:
        assert c["ein"].startswith("98-")
        for v in c["vendors"]:
            if v.get("tin_type") == "SSN":
                assert v["tin"].startswith("9")
            else:
                assert v["tin"].startswith("98")
    # the guided demo has its own seed; the sealed pass-1 seed is byte-for-byte what custody sealed
    assert showcase.SEED_PATH.name == "showcase-seed.json"
    import hashlib
    ledger = paths.KIT_ROOT / ".custody" / "ledger.jsonl"
    if ledger.is_file():
        first = json.loads(ledger.read_text().splitlines()[0])
        sealed = first["files"].get("demo/office-seed.json")
        now = hashlib.sha256((paths.KIT_ROOT / "demo" / "office-seed.json").read_bytes()).hexdigest()
        assert sealed == now


def test_mask_ssn_keeps_last_four_and_leaves_eins_alone():
    assert showcase.mask_ssn("901-00-4418") == "•••-••-4418"
    assert showcase.mask_ssn("EIN 98-2614471") == "EIN 98-2614471"
    assert showcase.mask_ssn(None) == ""


def test_reset_refuses_folders_the_kit_did_not_make(tmp_path):
    home = Path.home() / "not-a-kit-office-test"
    assert not showcase.safe_to_wipe(home)
    other = tmp_path / "somebody-else"
    other.mkdir()
    (other / "notes.txt").write_text("keep me")
    assert not showcase.safe_to_wipe(other)
    with pytest.raises(showcase.ShowcaseError):
        showcase.reset(other)
    assert (other / "notes.txt").read_text() == "keep me"
    assert showcase.safe_to_wipe(tmp_path / "fresh")


def test_sniff_reads_the_file_not_the_name(tmp_path):
    csv = tmp_path / "export.csv"
    csv.write_text("Date,Description,Amount,Balance\n09/02/2026,X,1.00,2.00\n")
    assert showcase.sniff(csv)[0] == "bank"
    from openpyxl import Workbook
    wb = Workbook()
    wb.active.append(["Date", "Vendor", "TIN", "Type", "Amount"])
    x = tmp_path / "anything.xlsx"
    wb.save(x)
    assert showcase.sniff(x)[0] == "1099"
    wb2 = Workbook()
    wb2.active.append(["Name", "Notes"])
    y = tmp_path / "vendor-list.xlsx"
    wb2.save(y)
    assert showcase.sniff(y)[0] == "unsorted"


def test_time_model_is_labelled_an_estimate():
    tm = showcase.time_model()
    assert "estimate" in tm["label"].lower() and "not a measurement" in tm["label"].lower()
    assert all(v > 0 for v in tm["minutes"].values())


def test_security_sees_only_loopback_for_a_local_server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    try:
        port = httpd.server_address[1]
        rows = security.sockets()
        mine = [r for r in rows if r["local"].endswith(f":{port}")]
        assert mine and mine[0]["state"] == "LISTEN" and mine[0]["local"].startswith("127.0.0.1:")
        snap = security.snapshot()
        assert snap["all_loopback"] and snap["outside_connections"] == 0
        assert snap["bind"].startswith("127.0.0.1:")
    finally:
        httpd.server_close()


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setenv("CPA_OFFICE", str(tmp_path / "office"))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def _post(port, path, body, host=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"Host": host} if host else {})})
    return urllib.request.urlopen(req, timeout=5)


def test_showcase_endpoints_are_local_only_and_refuse_a_plain_office(srv):
    port = srv.server_address[1]
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(port, "/api/showcase/reset", {}, host="example.com")
    assert e.value.code == 403
    # not a showcase office: reset is refused rather than wiping it
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(port, "/api/showcase/reset", {})
    assert e.value.code == 400
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/security", timeout=5) as r:
        assert json.loads(r.read())["all_loopback"] is True


@pytest.mark.skipif(not DESKS, reason="the three desks are not on this machine")
def test_full_tour_from_a_clean_reset(tmp_path):
    office = tmp_path / "showcase"
    mark = showcase.reset(office)
    f0 = showcase.flow(office)
    assert mark["pile_count"] == len(f0["pile"]) >= 6
    assert {p["desk"] for p in f0["pile"]} == {"tax", "1099", "bank"}
    assert not f0["walkin_added"] and not f0["tax"]["ran"]
    added = showcase.add_walkin(office)
    assert "•••-••-" in added["owner"] and "945-00" not in added["owner"]
    assert not list((office / showcase.PILE).iterdir())
    assert "clients/c5/bank/client.json" in added["written"]
    rows = showcase.run_all(office)
    assert all(r.get("ok", True) for r in rows)
    f = showcase.flow(office)
    assert f["packet_ready"] and f["tax"]["docs"] == 10
    assert f["n9"]["forms"] >= 1 and f["bank"]["auto"] >= 1
    assert f["queue"], "the demo should hold some items for a person"
    assert all(q["why"] for q in f["queue"])
    blob = json.dumps(f)
    assert not re.search(r"\b9\d\d-\d\d-\d{4}\b", blob), "an unmasked SSN reached the page"
    assert not BANNED.search(blob)
    key = f["queue"][0]["key"]
    assert key in showcase.mark_checked(office, key, True)
    assert showcase.flow(office)["queue"][0]["checked"] is True
    # reset puts it back to the pile
    showcase.reset(office)
    assert showcase.flow(office)["pile"] and not showcase.flow(office)["packet_ready"]


def test_demo_with_an_explicit_plain_office_keeps_the_documented_classic_flow(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from cpaoffice import cli
    calls = []
    monkeypatch.setattr(cli, "cmd_demo_classic", lambda a: calls.append("classic"))
    monkeypatch.setattr(showcase, "reset", lambda office: (_ for _ in ()).throw(AssertionError("must not reset")))
    a = SimpleNamespace(office=str(tmp_path / "office"), classic=False, tour=False, prerun=False,
                        fg=False, foreground=False, no_open=True)
    cli.cmd_demo(a)
    assert calls == ["classic"]
