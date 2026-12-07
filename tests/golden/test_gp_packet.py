"""gp-packet: the combined packet is a draft with a cover."""

from __future__ import annotations

import json

import pytest

from cpaoffice import office as off
from cpaoffice import packet

from .support import open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _office_with_drafts(office):
    off.upsert_client(office, {"id": "c1", "name": "Cedarwick Lighting LLC", "ein": "98-2614471"})
    root = off.client_dir(office, "c1")
    (root / "packets" / "tax").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "tax" / "organizer.pdf").write_bytes(b"%PDF-1.4 draft")
    (root / "packets" / "1099").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "1099" / "nec.pdf").write_bytes(b"%PDF-1.4 draft")
    (root / "packets" / "bank").mkdir(parents=True, exist_ok=True)
    (root / "packets" / "bank" / "summary.pdf").write_bytes(b"%PDF-1.4 draft")


def test_behavior_packet_is_a_draft_with_a_cover(tmp_path):
    office = tmp_path / "office"
    _office_with_drafts(office)
    dest = packet.build_client_packet(office, "c1")
    assert (dest / "COVER.pdf").read_bytes().startswith(b"%PDF")
    index = (dest / "INDEX.md").read_text()
    assert "Not Boyd-signed" in index
    assert "Nothing is filed or sent" in index
    assert "tax/" in index and "1099/" in index and "bank/" in index
    meta = json.loads((dest / "packet.json").read_text())
    assert meta["not_boyd_signed"] is True
    assert meta["desks"]["tax"]["present"] is True
    office_dest = packet.build_office_packet(office)
    readme = (office_dest / "README.md").read_text()
    assert "Not Boyd-signed" in readme
    assert (office_dest / "c1" / "COVER.pdf").is_file()


def test_e2e_user_builds_the_packet_from_the_packet_page(tmp_path, page):
    office = tmp_path / "office"
    _office_with_drafts(office)
    with serve(office) as httpd:
        open_hash(page, httpd, "#/packet")
        page.keyboard.press("p")
        page.wait_for_selector("text=Combined month-end")
        page.get_by_role("button", name="Build or refresh the office packet").click()
        page.wait_for_selector("text=ready")
        body = page.inner_text("body")
        assert "Not Boyd-signed" in body
        assert "Cedarwick Lighting LLC" in body
        shot(page, "gp-packet")
    assert (office / "packets" / "combined" / "README.md").is_file()
    assert (off.client_dir(office, "c1") / "packets" / "combined" / "COVER.pdf").is_file()
