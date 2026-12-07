"""Put the project venv on PATH so desk launchers (`python3`) see the installed libraries.

CI installs those libraries into the workflow's own Python, which is already `python3`.
A local checkout keeps them in `.venv`. The launchers call `python3`, not the kit's interpreter.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
venv_bin = ROOT / ".venv" / "bin"
if venv_bin.is_dir():
    os.environ["PATH"] = str(venv_bin) + os.pathsep + os.environ.get("PATH", "")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    args = ["--no-sandbox", "--disable-dev-shm-usage"]
    launched = None
    errors = []
    for kwargs in ({"channel": "chrome", "args": args}, {"args": args}):
        try:
            launched = pw.chromium.launch(**kwargs)
            break
        except Exception as exc:  # try the next browser
            errors.append(str(exc))
    if launched is None:
        pw.stop()
        raise RuntimeError("no Chromium available for golden-path e2e:\n" + "\n".join(errors))
    yield launched
    launched.close()
    pw.stop()


@pytest.fixture
def page(browser):
    tab = browser.new_page(viewport={"width": 1440, "height": 900})
    tab.set_default_timeout(20000)
    yield tab
    tab.close()
