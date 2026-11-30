"""Ops Kit vertical pack: a manifest that lets Ops Kit (project50) list Tax Intake as the CPA/bookkeeping vertical
for step 8 (pilot run and review desk) without changing either project. Tax Intake still runs on its own."""
import json
import os

from . import __version__
from . import doctypes as DT
from .cli import ROOT


def manifest():
    return {
        "kind": "opskit-vertical-pack", "schema": 1, "name": "taxintake", "title": "CPA Tax Intake",
        "version": __version__, "vertical": "cpa-bookkeeping", "opskit_step": 8,
        "desk": {"command": ["./ti", "serve"], "port": 4452, "pidfile": "/tmp/taxintake-4452.pid", "bind": "127.0.0.1"},
        "commands": {"run": "./ti run FOLDER --clients clients.json --batch NAME", "test": "./ti test",
                     "export": "./ti export NAME", "hours": "./ti hours NAME", "screen": "./ti screen"},
        "scope_screen": "taxintake/scope.py (verbatim copy of opskit kit/scope.py)",
        "config": "config/intake.toml (minutes_with_desk and money copied from opskit config/kit.toml)",
        "document_types": [{"code": t.code, "name": t.name, "minutes_today": t.minutes,
                            "fields": [{"id": f.id, "title": f.title, "kind": f.kind, "box": f.box} for f in t.fields]}
                           for t in DT.TYPES],
        "outputs": ["<Last>_<First>_<year>_Intake.xlsx", "<Last>_<First>_<year>_Organizer.pdf",
                    "<Last>_<First>_<year>_Missing_Docs_Letter_DRAFT.txt (never sent)"],
        "install_into_opskit": "copy this folder to opskit/tools/taxintake; Ops Kit's own files are not edited",
        "model": "none (RapidOCR ONNX models, Apache-2.0, plus rules); no network, no paid or cloud calls",
    }


def write_pack(out=None):
    out = out or os.path.join(ROOT, "opskit-vertical.json")
    with open(out, "w") as f:
        json.dump(manifest(), f, indent=1)
    return out
