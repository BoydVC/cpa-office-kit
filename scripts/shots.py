"""Headless screenshots of the kit on 127.0.0.1:4456. Review is not performed here."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "media")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:4456"

PAGES = [
    ("/", "01-home.png"),
    ("/#/clients", "02-clients.png"),
    ("/#/client/c1", "03-client.png"),
    ("/#/packet", "04-packet.png"),
    ("/#/results", "05-results.png"),
    ("/#/help", "06-help.png"),
]

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 800}, color_scheme="dark")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for path, name in PAGES:
        page.goto(BASE + path, wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / name), full_page=True)
        print("wrote", OUT / name)
    # a narrower phone-like home shot
    phone = browser.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark")
    phone.goto(BASE + "/", wait_until="networkidle")
    phone.wait_for_timeout(400)
    phone.screenshot(path=str(OUT / "phone-home.png"), full_page=True)
    print("wrote", OUT / "phone-home.png")
    browser.close()
    print("console errors:", "none" if not errors else errors)
