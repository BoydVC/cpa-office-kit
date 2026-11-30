"""A short silent walk through the kit. Not Boyd-signed."""
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("media")
OUT.mkdir(exist_ok=True)
BASE = "http://127.0.0.1:4456"

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        color_scheme="dark",
        record_video_dir="held-run log",
        record_video_size={"width": 1280, "height": 800},
    )
    page = context.new_page()
    for path, wait in [("/", 1200), ("/#/clients", 1000), ("/#/client/c1", 1200),
                       ("/#/packet", 1200), ("/#/results", 2000), ("/#/help", 1000)]:
        page.goto(BASE + path, wait_until="networkidle")
        page.wait_for_timeout(wait)
    context.close()
    browser.close()

# grab the recorded webm and transcode if ffmpeg is present
webms = list(Path("held-run log").glob("*.webm"))
if not webms:
    raise SystemExit("no webm recorded")
src = webms[0]
dest = OUT / "demo.webm"
dest.write_bytes(src.read_bytes())
print("wrote", dest)
# mp4 + gif via ffmpeg if present
import shutil, subprocess
ffmpeg = shutil.which("ffmpeg") or str(Path.home() / ".cache/ms-playwright/ffmpeg-1013/ffmpeg-linux")
if Path(ffmpeg).exists():
    subprocess.check_call([ffmpeg, "-y", "-i", str(dest), "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                           str(OUT / "demo.mp4")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.check_call([ffmpeg, "-y", "-i", str(dest), "-an", "-vf", "fps=10,scale=960:-1",
                           str(OUT / "demo.gif")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("wrote", OUT / "demo.mp4", OUT / "demo.gif")
else:
    print("no ffmpeg; left demo.webm only")
