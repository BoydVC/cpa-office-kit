"""gp-local-home: open the office on this computer."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

from cpaoffice import paths

from .support import base, open_hash, serve, shot

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def test_behavior_default_bind_is_loopback_4456():
    assert paths.HOST == "127.0.0.1"
    assert paths.PORT == 4456
    assert paths.PIDFILE.endswith("cpaoffice-4456.pid")
    assert paths.PIDFILE not in paths.SIBLING_PIDS.values()


def test_behavior_foreign_host_is_refused(tmp_path):
    with serve(tmp_path / "office") as httpd:
        url = base(httpd) + "/api/office"
        with urllib.request.urlopen(url, timeout=2) as resp:
            body = json.loads(resp.read())
        assert body["not_boyd_signed"] is True
        assert body["disclaimer"].startswith("Not Boyd-signed")
        req = urllib.request.Request(url, headers={"Host": "example.com"})
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=2)
        assert caught.value.code == 403
        page = urllib.request.Request(base(httpd) + "/", headers={"Host": "example.com"})
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(page, timeout=2)
        assert caught.value.code == 403


def test_behavior_home_page_says_drafts_only(tmp_path):
    with serve(tmp_path / "office") as httpd:
        with urllib.request.urlopen(base(httpd) + "/", timeout=2) as resp:
            html = resp.read().decode()
    assert "CPA Office Kit" in html
    assert "127.0.0.1 only" in html
    assert 'src="/app.js"' in html


def test_e2e_user_opens_the_office_and_presses_g(tmp_path, page):
    with serve(tmp_path / "office") as httpd:
        open_hash(page, httpd, "#/home")
        page.wait_for_selector("text=Wrapped desks")
        assert "Not Boyd-signed" in page.inner_text("body")
        assert "Drafts only" in page.inner_text("body")
        page.keyboard.press("g")
        page.wait_for_function("() => location.hash === '#/home'")
        assert page.locator("text=Wrapped desks").count() == 1
        shot(page, "gp-local-home")
