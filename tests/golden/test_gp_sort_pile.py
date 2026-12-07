"""gp-sort-pile: sort the front-desk pile by reading each file."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook

from cpaoffice import showcase

from .support import open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def test_behavior_sniff_reads_contents_not_the_file_name(tmp_path):
    misleading = tmp_path / "w9-vendor.csv"
    misleading.write_text("Date,Description,Amount,Balance\n09/02/2026,Deposit,1.00,2.00\n")
    desk, why = showcase.sniff(misleading)
    assert desk == "bank"
    assert "statement" in why

    wb = Workbook()
    wb.active.append(["Date", "Vendor", "TIN", "Type", "Amount"])
    sheet = tmp_path / "scan-1047.xlsx"
    wb.save(sheet)
    assert showcase.sniff(sheet)[0] == "1099"

    notes = Workbook()
    notes.active.append(["Name", "Notes"])
    plain = tmp_path / "vendor-list.xlsx"
    notes.save(plain)
    assert showcase.sniff(plain)[0] == "unsorted"


def test_behavior_reset_refuses_a_folder_the_kit_did_not_make(tmp_path):
    home = Path.home() / "not-a-kit-office-golden"
    assert not showcase.safe_to_wipe(home)
    other = tmp_path / "somebody-else"
    other.mkdir()
    (other / "notes.txt").write_text("keep me")
    assert not showcase.safe_to_wipe(other)
    with pytest.raises(showcase.ShowcaseError):
        showcase.reset(other)
    assert (other / "notes.txt").read_text() == "keep me"


def test_behavior_walkin_owner_ssn_is_masked(tmp_path):
    office = tmp_path / "showcase"
    showcase.reset(office)
    added = showcase.add_walkin(office)
    assert "•••-••-" in added["owner"]
    assert "945-00-2207" not in added["owner"]
    assert not any((office / showcase.PILE).iterdir())
    assert (office / "clients" / "c5" / "bank" / "client.json").is_file()
    assert (office / "clients" / "c5" / "1099" / "client.json").is_file()


def test_e2e_user_saves_the_walkin_and_the_pile_is_sorted(tmp_path, page):
    office = tmp_path / "showcase"
    mark = showcase.reset(office)
    assert mark["pile_count"] >= 6
    with serve(office) as httpd:
        open_hash(page, httpd, "#/tour")
        page.wait_for_selector("text=loose files")
        page.locator("h2").first.click()
        page.keyboard.press("Space")
        page.wait_for_selector("#cform")
        page.wait_for_function(
            "() => { const i = document.querySelector('#cform input[name=phone]'); return i && i.value.length > 10; }",
            timeout=20000,
        )
        page.evaluate("document.activeElement && document.activeElement.blur()")
        page.keyboard.press("Space")
        page.wait_for_selector("text=Written once, read by three desks")
        body = page.inner_text("body")
        assert "945-00-2207" not in body
        assert "Wrenhollow Cider House LLC" in body
        shot(page, "gp-sort-pile")
    assert not any((office / "front-desk").iterdir())
    assert any((office / "clients" / "c5" / "bank" / "inbox").iterdir())
    assert (office / "clients" / "c5" / "1099" / "client.json").is_file()
