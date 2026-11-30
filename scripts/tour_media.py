"""Record the guided demo: MP4 + GIF + six stills in demo-media/. Invented office only. Not Boyd-signed.

Run from the project folder after `./kit demo --no-open` (the kit must be serving the showcase office):
    python3 scripts/tour_media.py
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo-media"
RAW = Path("held-run log")
BASE = "http://127.0.0.1:4456"
VW, VH = 1440, 900

CAPTION_JS = """(t) => { let c = document.getElementById('cap');
  if(!c){ c = document.createElement('div'); c.id='cap';
    c.style.cssText='position:fixed;left:50%;bottom:22px;transform:translateX(-50%);background:rgba(16,17,19,.92);color:#f4f5f6;border:1px solid #4a4026;border-radius:8px;padding:10px 18px;font:600 17px/1.35 "IBM Plex Sans","Liberation Sans",Arial,sans-serif;z-index:99;max-width:900px;text-align:center;box-shadow:0 8px 30px rgba(0,0,0,.5)';
    document.body.appendChild(c);} c.textContent=t; c.style.display=t?'block':'none'; }"""


def main():
    OUT.mkdir(exist_ok=True)
    if RAW.exists():
        shutil.rmtree(RAW)
    t_start = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        ctx = browser.new_context(viewport={"width": VW, "height": VH}, color_scheme="dark",
                                  record_video_dir=str(RAW), record_video_size={"width": VW, "height": VH})
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        def cap(t):
            pg.evaluate(CAPTION_JS, t)

        def still(name):
            cap("")
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(OUT / name))

        pg.goto(BASE + "/#/tour/1", wait_until="networkidle")
        pg.wait_for_timeout(800)
        still("01-pile.png")
        cap("A new client drops off 8 loose files: anonymous scans, bank exports, a vendor list.")
        pg.wait_for_timeout(5500)
        cap("Everything runs on this computer: 127.0.0.1 only, network not needed.")
        pg.wait_for_timeout(3000)

        pg.keyboard.press("Space")
        cap("Enter the client once.")
        pg.wait_for_timeout(3200)
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=Written once, read by three desks")
        cap("One record becomes each desk's own client file. The pile is sorted by reading each file.")
        pg.wait_for_timeout(1200)
        still("02-client-sorted.png")
        cap("One record becomes each desk's own client file. The pile is sorted by reading each file.")
        pg.wait_for_timeout(4500)

        pg.keyboard.press("Space")
        cap("Run all three desks for all five clients.")
        pg.wait_for_timeout(2200)
        pg.keyboard.press("Space")
        cap("Tax Intake reads scanned W-2s and 1099s while 1099 Desk and Bank Rec work client by client.")
        pg.wait_for_selector("text=draft 1099-NECs", timeout=120000)
        pg.wait_for_timeout(1600)
        still("03-desks-ran.png")
        cap("About 13 seconds of desk time. The time-saved figure is an illustrative estimate.")
        pg.wait_for_timeout(4500)

        pg.keyboard.press("Space")
        cap("The review queue: only what needs a person, each item with its reason.")
        pg.wait_for_timeout(3400)
        cap("1099 Desk holds a draft when a W-9 field can't be proven, or the entity type needs judgment.")
        pg.wait_for_timeout(3600)
        pg.click("button[data-filter='tax']")
        pg.wait_for_timeout(1200)
        still("04-review-w2.png")
        cap("Green boxes were read from the scanned W-2 and checked. The missing one was not guessed.")
        pg.wait_for_timeout(4600)
        pg.click("button[data-filter='bank']")
        cap("Bank Rec codes payees it has seen before and asks about new ones.")
        pg.wait_for_timeout(1500)
        pg.keyboard.press("j")
        pg.wait_for_timeout(900)
        pg.keyboard.press("j")
        pg.wait_for_timeout(900)
        pg.keyboard.press("j")
        pg.wait_for_timeout(900)
        pg.keyboard.press("j")
        pg.wait_for_timeout(900)
        pg.keyboard.press("j")
        pg.wait_for_timeout(1200)
        cap("A grocery deposit is flagged as possibly personal. A person decides; x marks it looked at.")
        pg.keyboard.press("x")
        pg.wait_for_timeout(3200)

        pg.keyboard.press("Space")
        cap("Gather every desk's drafts into one packet.")
        pg.wait_for_timeout(1800)
        pg.keyboard.press("Space")
        pg.wait_for_selector("text=client folders")
        pg.wait_for_timeout(1400)
        still("05-packet.png")
        cap("41 loose files become 5 client folders: organizers, draft 1099-NECs, bank rec summaries.")
        pg.wait_for_timeout(5000)

        pg.keyboard.press("Space")
        pg.wait_for_timeout(1200)
        still("06-nothing-leaves.png")
        cap("Nothing leaves: live socket check, and the full run passes with networking switched off.")
        pg.wait_for_timeout(6500)
        cap("Drafts only. Invented office. Not Boyd-signed. Not tax, accounting, or legal advice.")
        pg.wait_for_timeout(3500)
        ctx.close()
        browser.close()
    if errors:
        print("page errors:", errors, file=sys.stderr)
    webm = next(RAW.glob("*.webm"))
    ff = shutil.which("ffmpeg")
    mp4 = OUT / "cpa-office-kit-demo.mp4"
    gif = OUT / "cpa-office-kit-demo.gif"
    subprocess.check_call([ff, "-y", "-loglevel", "error", "-i", str(webm), "-an", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)])
    subprocess.check_call([ff, "-y", "-loglevel", "error", "-i", str(webm), "-vf",
                           "fps=8,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                           str(gif)])
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True).stdout.strip()
    print(f"mp4 {mp4} ({float(dur):.1f} s, {mp4.stat().st_size // 1024} KB)")
    print(f"gif {gif} ({gif.stat().st_size // 1024} KB)")
    print(f"recorded in {time.time() - t_start:.1f} s; errors: {len(errors)}")


if __name__ == "__main__":
    main()
