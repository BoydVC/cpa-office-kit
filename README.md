# CPA Office Kit

One local home page for a CPA or bookkeeping office. It wraps three desks and starts them from the copies in `desks/`:

- **Tax Intake** on 127.0.0.1:4452
- **1099 Desk** on 127.0.0.1:4454, started here in **rules-only** mode (that desk's own default)
- **Bank Rec Desk** on 127.0.0.1:4455

The kit itself binds to **127.0.0.1:4456**. It never files or sends anything. Drafts only.

**All data invented. Not Boyd-signed. Not tax, accounting, or legal advice.** Demo SSNs are 9XX; EINs start with 98-.

Renewal Desk is a sibling product for insurance agencies. It is not part of this CPA workflow.

[Watch the 88-second tour](demo-media/cpa-office-kit-demo.mp4) (also in `media/demo.gif`).

![The invented front-desk pile](demo-media/01-pile.png)

## Quick start (about two minutes)

Python 3.11+ recommended. `poppler-utils` is optional and **not** shipped (it is GPL). Tax Intake and 1099 Desk can read pages without it; Bank Rec Desk can use it when the OS provides it.

```bash
pip install -r requirements.txt
./kit demo            # resets the invented office to "pile on the front desk" and starts the kit
```

Then open http://127.0.0.1:4456/#/tour. Keys: `Space` or `→` next (each step also runs: save the client, run the desks, build the packet), `←` back, `1`–`6` jump, `Shift+R` reset. In the review queue: `j`/`k` move, `x` mark looked at. The walkthrough is in [DEMO.md](DEMO.md). More keys: [HOWTO-2MIN.md](HOWTO-2MIN.md).

```bash
./kit reset
./kit stop
./kit test
```

The showcase office is invented **Quillwick Ledger Studio**. If port 4456 is busy: `CPA_PORT=4466 CPA_PIDFILE=/tmp/cpaoffice-4466.pid ./kit demo` and open that port instead.

This repository ships the three desk runtimes under `desks/` so the tour can run from one clone. It does not ship pip wheels or language models. No network calls at run time.

## Official scores (quoted, not rescored)

The Results page quotes each desk's own sealed official scores, including misses. This kit does not rescore those desks. Invented corpora only; a self-check, not field evidence.

- **Tax Intake.** Pass 11 met 21 of 21. Pass 14 met 18 of 22 (field accuracy 0.898, automatic share 0.589, missing-document precision 0.708, and B22 missed). Passes 12–13 met 17 of 22.
- **1099 Desk (rules-only).** Later official passes were typically 13 or 14 of 23, with every safety bar held on most of those runs. Pass 15 was 12 of 23 and missed a safety bar. Pass 21 was 10 of 23 and missed two safety bars.
- **Bank Rec Desk.** Official passes 23–28 met 22, 20, 19, 22, 23 and 20 of 23.

See the Results page, `./kit results`, or `config/results.json`.

## What it adds

- One launcher: `./kit`
- One home page, keyboard-first
- One shared client list, written into each desk's expected client file
- One folder layout per client (`tax/inbox`, `1099/inbox`, `bank/inbox`, and `packets/`)
- A combined month-end and tax-season packet of each desk's own drafts

License: MIT ([LICENSE](LICENSE)). Third-party notices: [LICENSES-THIRD-PARTY.md](LICENSES-THIRD-PARTY.md).
