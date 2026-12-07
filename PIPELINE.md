# Golden-path pipeline

Use this on another repo in one sitting. The pieces to copy are `scripts/verify-golden.py`, `.github/workflows/golden-paths.yml`, and the shape of `golden-paths/registry.yaml`.

## 1. Name the flows

List the things a real user must still be able to finish after any change. One flow is one entry point, the state it changes, and the files that own it. Skip internal helpers that no user touches.

Write them in `golden-paths/registry.yaml` (JSON is valid YAML, so the verifier can load it with the standard library). Mirror each id as a `##` heading in `golden-paths/REGISTRY.md`.

## 2. State the laws

Add a few short ADRs in `docs/adr/`. Each one is a rule you will not let a later change break: who it is for, what must stay true, and why. Point the registry's `adrs` list at those files.

## 3. Tie each path to tests

For each path, add one test file:

- Behavior tests import the real modules and assert the invariants. No copied fake of the feature.
- One end-to-end test drives the app the way the user would (the page, or the command they type). Where there is a UI, screenshot into `GOLDEN_EVIDENCE`.

Name them `test_behavior_*` and `test_e2e_*`, and list the node ids in the registry. The verifier refuses a path that has no `test_e2e_*`.

## 4. Point agents at it

Write a short `AGENTS.md` that names the registry, the ADRs, and `python3 scripts/verify-golden.py`. That is the whole instruction: run it, read `proofs/golden/latest/<id>.log` on a failure, fix, run again.

## 5. Make CI enforce it

Copy the workflow. It diffs the pull request against `ci.full_if` in the registry.

- A change under those globs runs the suite and fails the check when a path fails.
- Any other change runs `scripts/verify-golden.py --fast`, which checks that the registry, the tests, and the ADRs still line up. It does not boot the app.

Put the app and its tests in `full_if`. Leave READMEs, images, and notes out, so a docs-only pull request stays fast.

## 6. Prove both sides

On a branch, break one invariant on purpose (for example, accept a Host the law forbids). Push it. The full job must fail and name that path.

Revert that commit. Then change a file that is not in `full_if`. The fast job must pass without running the suite.

Leave the break reverted. Describe both runs in the pull request.

## Licenses

Keep the suite on permissive licenses. Do not add a GPL tool to make a test pass. If a path needs a program you will not ship, lock the invariant one level up, at the launcher or the page, and say so in the registry.
