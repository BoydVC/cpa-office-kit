"""Load the quoted official scores. This kit does not rescore the desks."""

from __future__ import annotations

import json
from pathlib import Path

from . import paths


def load() -> dict:
    path = paths.KIT_ROOT / "config" / "results.json"
    data = json.loads(path.read_text())
    data.setdefault("not_boyd_signed", True)
    return data
