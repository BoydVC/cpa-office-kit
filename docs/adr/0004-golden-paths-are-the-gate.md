# 0004. Golden paths are the gate

## Status

Accepted.

## Law

`golden-paths/registry.yaml` is the list of office-user flows that must keep working. Each path has invariants, behavior tests on the real modules, and one end-to-end test.

`python3 scripts/verify-golden.py` runs that list, writes logs and screenshots under `proofs/golden/latest/`, and prints `PASS` or `FAIL` per path. A failing path is a failed run.

GitHub Actions runs the full suite when a pull request touches a path in the registry's `ci.full_if` list. Any other pull request runs the registry check only, so an edit that touches no golden path stays fast. A golden-path failure fails the check.

An agent that changes office behavior reads `AGENTS.md`, then the registry and the ADRs, then runs the verifier before it is done.

## Why

The tests are the law only if a change is forced to meet them. A registry that nothing runs is a wish list.
