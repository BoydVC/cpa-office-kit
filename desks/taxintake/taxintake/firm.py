"""The firm running the desk, screened once through the copied Ops Kit scope screen (scope.py, verbatim from
project50 kit/scope.py). Collections, debt-buying and legal offices are refused; title/settlement offices pass with
the pending-confirmation warning."""
import os
import sys
import tomllib

from . import scope

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def config_path():
    return os.environ.get("TAXINTAKE_CONFIG") or os.path.join(ROOT, "config", "intake.toml")


def load():
    with open(config_path(), "rb") as f:
        return tomllib.load(f)


def screen(cfg=None):
    cfg = cfg or load()
    f = cfg.get("firm", {})
    raw = {"office": {"name": f.get("name", ""), "description": f.get("description", "")},
           "screen": {"collects_owed": f.get("collects_owed", "no"), "legal_work": f.get("legal_work", "no")},
           "notes": f.get("notes", "")}
    return scope.verdict(raw)


def require_in_scope():
    v = screen()
    if v.get("refused"):
        sys.exit(f"refused: {scope.SCOPE_MESSAGE} ({v.get('field')}: {v.get('why')})")
    if v.get("warning"):
        print(f"warning: {v['warning']}", file=sys.stderr)
    return v
