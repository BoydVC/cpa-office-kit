#!/usr/bin/env python3
"""Run the golden-path suite and print PASS or FAIL for each path.

Agent loop: run this, read proofs/golden/latest/<id>.log, fix the code, run it again.

  python3 scripts/verify-golden.py                 # full suite
  python3 scripts/verify-golden.py --fast          # registry check only
  python3 scripts/verify-golden.py --print-scope   # print "full" or "fast" for the current diff
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "golden-paths" / "registry.yaml"
SPEC = ROOT / "golden-paths" / "REGISTRY.md"


def load_registry() -> dict:
    return json.loads(REGISTRY.read_text())


def path_matches(path: str, pattern: str) -> bool:
    path = path.replace("\\", "/").lstrip("./")
    pattern = pattern.replace("\\", "/")
    if pattern.endswith("/**"):
        base = pattern[:-3]
        return path == base or path.startswith(base + "/")
    return path == pattern


def scope_mode(files: list[str], patterns: list[str] | None = None) -> str:
    """full when any changed file owns a golden path. fast otherwise."""
    if patterns is None:
        patterns = load_registry()["ci"]["full_if"]
    for name in files:
        if any(path_matches(name, pattern) for pattern in patterns):
            return "full"
    return "fast"


def _git(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(ROOT), text=True, capture_output=True)


def changed_files(base: str | None) -> list[str]:
    if not base:
        probe = _git(["rev-parse", "--verify", "origin/main"])
        base = "origin/main" if probe.returncode == 0 else "HEAD~1"
    diff = _git(["diff", "--name-only", f"{base}...HEAD"])
    if diff.returncode != 0:
        diff = _git(["diff", "--name-only", base, "HEAD"])
    if diff.returncode != 0:
        raise RuntimeError(diff.stderr.strip() or "git diff failed")
    return [line.strip() for line in diff.stdout.splitlines() if line.strip()]


def _defined(file: Path, qualname: str) -> bool:
    name = qualname.split("::")[-1]
    if not file.is_file():
        return False
    return f"def {name}(" in file.read_text()


def registry_problems(reg: dict | None = None) -> list[str]:
    """Structural checks. No suite run. Safe for the fast CI job."""
    problems = []
    if not REGISTRY.is_file():
        return ["missing golden-paths/registry.yaml"]
    try:
        reg = reg or load_registry()
    except json.JSONDecodeError as exc:
        return [f"registry.yaml is not readable JSON/YAML: {exc}"]
    spec = SPEC.read_text() if SPEC.is_file() else ""
    if not SPEC.is_file():
        problems.append("missing golden-paths/REGISTRY.md")
    agents = ROOT / "AGENTS.md"
    if not agents.is_file() or "verify-golden" not in agents.read_text():
        problems.append("AGENTS.md must point at scripts/verify-golden.py")
    ids = []
    for path in reg.get("paths") or []:
        pid = path.get("id") or "?"
        ids.append(pid)
        if f"## {pid}" not in spec:
            problems.append(f"{pid} is missing from REGISTRY.md")
        for key in ("title", "entry", "invariants", "owners", "behavior", "e2e"):
            if not path.get(key):
                problems.append(f"{pid} missing {key}")
        for owner in path.get("owners") or []:
            if not (ROOT / owner).is_file():
                problems.append(f"{pid} owner missing: {owner}")
        for node in (path.get("behavior") or []) + (path.get("e2e") or []):
            file = ROOT / node.split("::", 1)[0]
            if not _defined(file, node):
                problems.append(f"{pid} test is not defined: {node}")
        if not any(node.split("::")[-1].startswith("test_e2e_") for node in path.get("e2e") or []):
            problems.append(f"{pid} needs an end-to-end test named test_e2e_*")
    if len(ids) != len(set(ids)):
        problems.append("duplicate path ids")
    for adr in reg.get("adrs") or []:
        if not (ROOT / adr).is_file():
            problems.append(f"ADR missing: {adr}")
    return problems


def _venv_path() -> str:
    venv_bin = ROOT / ".venv" / "bin"
    path = os.environ.get("PATH", "")
    if venv_bin.is_dir() and str(venv_bin) not in path.split(os.pathsep):
        return str(venv_bin) + os.pathsep + path
    return path


def run_pytest(node: str, log_path: Path) -> tuple[int, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = _venv_path()
    env["GOLDEN_EVIDENCE"] = str(log_path.parent)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", node],
        cwd=str(ROOT),
        env=env,
        text=True,
        capture_output=True,
    )
    text = (proc.stdout or "") + (proc.stderr or "")
    log_path.write_text(text)
    return proc.returncode, text


def format_report(rows: list[dict]) -> tuple[str, int]:
    lines = ["GOLDEN PATHS"]
    failed = 0
    for row in rows:
        mark = "PASS" if row["ok"] else "FAIL"
        if not row["ok"]:
            failed += 1
        extra = f"  {row['detail']}" if row.get("detail") else ""
        lines.append(f"{row['id']:<20} {mark}{extra}")
    total = len(rows)
    passed = total - failed
    if failed:
        lines.append(f"RESULT FAIL  {passed} pass  {failed} fail")
        code = 1
    else:
        lines.append(f"RESULT PASS  {passed}/{total}")
        code = 0
    return "\n".join(lines) + "\n", code


def _tail(text: str, n: int = 40) -> str:
    parts = text.strip().splitlines()
    return "\n".join(parts[-n:])


def run_full() -> int:
    reg = load_registry()
    problems = registry_problems(reg)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    evidence = ROOT / "proofs" / "golden" / stamp
    evidence.mkdir(parents=True, exist_ok=True)
    latest = ROOT / "proofs" / "golden" / "latest"
    if latest.is_symlink() or latest.exists():
        if latest.is_symlink() or latest.is_file():
            latest.unlink()
        else:
            # replace the previous directory pointer; keep the timestamped run
            if latest.is_symlink():
                latest.unlink()
            else:
                import shutil
                shutil.rmtree(latest)
    latest.symlink_to(stamp, target_is_directory=True)

    rows = []
    if problems:
        (evidence / "registry.log").write_text("\n".join(problems) + "\n")
        rows.append({"id": "registry", "ok": False, "detail": "; ".join(problems)})
    else:
        rows.append({"id": "registry", "ok": True, "detail": "spec matches the tests"})

    preamble = evidence / "verifier.log"
    code, text = run_pytest("tests/golden/test_verifier.py", preamble)
    rows.append({
        "id": "verifier",
        "ok": code == 0,
        "detail": "scope rules" if code == 0 else "see proofs/golden/latest/verifier.log",
    })
    if code != 0:
        print(_tail(text), file=sys.stderr)

    for path in reg["paths"]:
        pid = path["id"]
        log = evidence / f"{pid}.log"
        # One file owns the path. The registry lists every test that file must define.
        node = str(Path(path["behavior"][0].split("::", 1)[0]))
        code, text = run_pytest(node, log)
        detail = f"log=proofs/golden/latest/{pid}.log"
        shots = list((evidence).glob(f"{pid}*.png")) + list(evidence.glob(f"**/{pid}*.png"))
        # screenshots land in evidence/<id>/ because GOLDEN_EVIDENCE is the log's parent,
        # which is the run directory. Tests write <id>.png next to the log.
        if (evidence / f"{pid}.png").is_file():
            detail += f"  shot=proofs/golden/latest/{pid}.png"
        rows.append({"id": pid, "ok": code == 0, "detail": detail})
        if code != 0:
            print(f"\n--- {pid} ---\n{_tail(text)}", file=sys.stderr)
        _ = shots

    report, status = format_report(rows)
    (evidence / "report.txt").write_text(report)
    (evidence / "manifest.json").write_text(json.dumps({
        "at": stamp, "result": "PASS" if status == 0 else "FAIL", "rows": rows,
    }, indent=2) + "\n")
    sys.stdout.write(report)
    return status


def run_fast() -> int:
    problems = registry_problems()
    rows = []
    if problems:
        rows.append({"id": "registry", "ok": False, "detail": "; ".join(problems)})
    else:
        rows.append({"id": "registry", "ok": True, "detail": "files and specs line up"})
    reg = load_registry() if not problems else {"paths": []}
    for path in reg.get("paths") or []:
        rows.append({
            "id": path["id"],
            "ok": not problems,
            "detail": "untouched; registry only",
        })
    # Keep the scope rules honest without installing the desk stack.
    if not problems:
        evidence = ROOT / "proofs" / "golden" / "fast"
        evidence.mkdir(parents=True, exist_ok=True)
        code, text = run_pytest("tests/golden/test_verifier.py", evidence / "verifier.log")
        rows.append({
            "id": "verifier",
            "ok": code == 0,
            "detail": "scope rules" if code == 0 else "see proofs/golden/fast/verifier.log",
        })
        if code != 0:
            print(_tail(text), file=sys.stderr)
    report, status = format_report(rows)
    sys.stdout.write(report)
    return status


def print_scope() -> int:
    base = os.environ.get("GOLDEN_BASE") or None
    try:
        files = changed_files(base)
    except RuntimeError as exc:
        print(f"full\n# scope fell back to full: {exc}", file=sys.stderr)
        mode = "full"
    else:
        mode = scope_mode(files)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as handle:
            handle.write(f"mode={mode}\n")
    print(mode)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--print-scope" in args:
        return print_scope()
    if "--fast" in args:
        return run_fast()
    return run_full()


if __name__ == "__main__":
    sys.exit(main())
