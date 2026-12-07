# Agents

Golden paths are the gate for this kit. Read them before you change how an office user opens the kit, adds a client, sorts a pile, runs a desk, reviews a hold, builds a packet, reads scores, or stops the kit.

- Registry: `golden-paths/REGISTRY.md` (machine copy `golden-paths/registry.yaml`)
- Laws: `docs/adr/`
- Prove a change: `python3 scripts/verify-golden.py`

The verifier prints `PASS` or `FAIL` for each path and writes logs and screenshots to `proofs/golden/latest/`. If a path fails, read that path's log, fix the cause, and run the verifier again.

CI runs the suite when a change touches a golden path, and a registry check otherwise. A golden-path failure fails the check.

Invented names only. SSNs stay in the 9XX range. EINs start with 98-. Drafts only. The kit binds to 127.0.0.1.
