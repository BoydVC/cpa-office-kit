"""gp-results: quoted official scores, misses included, not rescored."""

from __future__ import annotations

import re

import pytest

from cpaoffice import results

from .support import open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _has_miss(text: str) -> bool:
    pairs = [(int(a), int(b)) for a, b in re.findall(r"(\d+) of (\d+)", text)]
    return any(met < out_of for met, out_of in pairs)


def test_behavior_scores_quote_misses_and_are_not_rescored():
    data = results.load()
    assert data["not_boyd_signed"] is True
    assert "not rescored" in data["disclaimer"].lower()
    by_id = {desk["id"]: desk for desk in data["desks"]}
    tax_miss = [p for p in by_id["tax"]["passes"] if _has_miss(p["bars"])]
    n9_miss = [p for p in by_id["1099"]["passes"] if _has_miss(p["bars"])]
    assert tax_miss and n9_miss
    assert by_id["1099"]["default_mode"] == "rules-only"
    assert "insurance" in data["renewal"]["note"].lower()


def test_e2e_user_opens_results_with_r(tmp_path, page):
    office = tmp_path / "office"
    office.mkdir()
    with serve(office) as httpd:
        open_hash(page, httpd, "#/home")
        page.wait_for_selector("text=Wrapped desks")
        page.keyboard.press("r")
        page.wait_for_selector("text=Quoted official scores")
        body = page.inner_text("body")
        assert "not rescored" in body.lower()
        assert "includes a miss" in body.lower()
        assert "rules-only" in body.lower()
        shot(page, "gp-results")
