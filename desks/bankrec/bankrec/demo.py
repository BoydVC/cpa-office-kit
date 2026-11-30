"""Build the invented demo office (three clients, October 2026) and read it into batches demo-c1..c3."""
import os

from bankrec import desk

DEMO = os.path.join(desk.HERE, "demo", "office")


def build(seed=2026):
    have = os.path.isdir(DEMO) and any(n.startswith("c") for n in os.listdir(DEMO))
    if not have:
        from synth import gen
        gen.main(["--seed", str(seed), "--clients", "3", "--out", DEMO])
    for c in sorted(os.listdir(DEMO)):
        d = os.path.join(DEMO, c)
        cl = os.path.join(desk.CLIENTS, f"office-{c}", "learned.json")
        if os.path.exists(cl):
            os.remove(cl)  # a fresh demo starts with only last month's books in memory
        st = desk.build(f"demo-{c}", os.path.join(d, "client.json"), desk.inbox_files(os.path.join(d, "inbox")))
        tx = st["txns"]
        print(f"demo-{c}: {st['client']['name']}: {len(tx)} lines, {sum(t['status'] == 'auto' for t in tx)} automatic, "
              f"{sum(t['status'] == 'review' for t in tx)} to review")
