"""Drive the guided demo in headless Chrome with no pauses and time it. Exit 1 on any failure.
Run after `./kit demo --no-open`. Not Boyd-signed."""
import json
import sys
import time

from playwright.sync_api import sync_playwright

import os
BASE = f"http://127.0.0.1:{os.environ.get('CPA_PORT', '4456')}"


def main():
    t = {}
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        t0 = time.time()
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.wait_for_selector("text=8 loose files")
        assert "#/tour" in pg.url or pg.locator(".stepper").count() == 1
        t["1 pile"] = time.time() - t0
        pg.keyboard.press("Space")
        pg.wait_for_function("document.querySelector('#cform input[name=phone]') && document.querySelector('#cform input[name=phone]').value.length > 10")
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=Written once, read by three desks")
        t["2 client"] = time.time() - t0
        pg.keyboard.press("Space")
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=draft 1099-NECs", timeout=120000)
        t["3 desks"] = time.time() - t0
        pg.keyboard.press("Space")
        pg.wait_for_selector(".qlist li")
        n = pg.locator(".qlist li").count()
        pg.keyboard.press("x")
        pg.wait_for_selector(".qlist li.checked")
        t["4 review"] = time.time() - t0
        pg.keyboard.press("Space")
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=client folders")
        links = pg.locator(".folder a").all()
        href = links[0].get_attribute("href")
        r = pg.request.get(BASE + href)
        assert r.ok, href
        t["5 packet"] = time.time() - t0
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=Where it listens (live)")
        assert pg.locator("text=0 connections to anything outside").count() == 1
        t["6 secure"] = time.time() - t0
        b.close()
    print(json.dumps({"seconds": {k: round(v, 2) for k, v in t.items()}, "queue_items": n, "errors": errors}))
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
