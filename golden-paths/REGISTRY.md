# Golden paths

These are the flows an office user of CPA Office Kit must be able to finish. Each one has a spec (below and in `registry.yaml`), behavior tests that call the real modules, and one end-to-end test that drives the kit the way that user would.

Machine copy: [`registry.yaml`](registry.yaml). Laws: [`docs/adr/`](../docs/adr/). Run them: `python3 scripts/verify-golden.py`.

Invented names only. SSNs are 9XX. EINs start with 98-. Drafts only. Not Boyd-signed.

## Audit gaps (before this registry)

The kit already had 27 behavior tests under `tests/`. They were not tied to a spec, and nothing drove the pages.

| Path | Entry today | State it changes | Owners | Tests that already existed | Gap |
| --- | --- | --- | --- | --- | --- |
| Open the office | `./kit serve`, key `g` | Loopback socket, this kit's pid file | `cpaoffice/server.py`, `paths.py`, `cli.py`, `web/app.js` | Host 403 and the pid file, in `tests/test_server_bind.py` and `tests/test_paths_and_pid.py` | No test opened the page or pressed `g` |
| Enter a client once | `./kit new-client`, `POST /api/clients` | `clients.json`, three desk client files, tax roster, inboxes | `cpaoffice/office.py` | `tests/test_office.py` | The CLI and the clients page were untested |
| Sort the Monday pile | Tour Space, `POST /api/showcase/client` | `front-desk/` moved into the three inboxes | `cpaoffice/showcase.py`, `web/tour.js` | `sniff` and reset safety in `tests/test_showcase.py` | The tour save was not driven in a browser |
| Run the desks | Client page buttons, `POST /api/run` | `packets/tax`, `packets/1099`, `packets/bank` | `cpaoffice/adapters.py`, `receipt_lane.py` | Monkeypatched launcher env in `tests/test_adapters_safety.py` | No button press, and no real Bank Rec launch |
| Mark looked-at | Review key `x` | `showcase.json` checked list only | `cpaoffice/showcase.py`, `web/tour.js` | The full tour flips the checked flag when desks are present | Nothing asserted the desk draft bytes stayed put |
| Build the packet | Packet page button, `./kit packet` | `packets/combined` | `cpaoffice/packet.py` | Library test in `tests/test_packet_and_results.py` | The button and `POST /api/packet` were untested |
| Read the scores | Key `r`, `./kit results` | None (quote only) | `cpaoffice/results.py`, `config/results.json` | `results.load()` unit test | The results page was untested |
| Stop only this kit | `./kit stop`, tour step 6 | This kit's pid file | `cpaoffice/cli.py`, `security.py` | `own_pid` ignores a foreign pid; socket snapshot | Serve-then-stop was untested, and the live panel was untested |

There was no CI.

## gp-local-home

Open the office on this computer.

- **Entry.** `./kit serve`, then http://127.0.0.1:4456/ and the `g` key.
- **State.** A listening socket on 127.0.0.1. This kit's pid file (`/tmp/cpaoffice-4456.pid` unless `CPA_PIDFILE` is set).
- **Owners.** `cpaoffice/server.py`, `cpaoffice/paths.py`, `cpaoffice/cli.py`, `web/index.html`, `web/app.js`.
- **Invariants.** Default bind is 127.0.0.1:4456. Any other Host gets 403. The page says drafts only and not Boyd-signed. `g` opens the office view.
- **Behavior.** `tests/golden/test_gp_local_home.py`
- **End to end.** The same file opens the page, presses `g`, and screenshots it.

## gp-one-client

Enter a client once. Tax Intake, 1099 Desk, and Bank Rec Desk each get their own view of that record.

- **Entry.** `./kit new-client`, or `POST /api/clients`.
- **State.** `clients.json`, `clients/<id>/client.json`, `bank/client.json`, `1099/client.json`, `tax-clients.json`, and the three inboxes.
- **Owners.** `cpaoffice/office.py`, `cpaoffice/cli.py`, `cpaoffice/server.py`, `web/app.js`.
- **Invariants.** One save writes all three views. SSN is 9XX. EIN starts with 98-. Banned names are refused. The tax roster keeps the last four digits only.
- **Behavior.** `tests/golden/test_gp_one_client.py`
- **End to end.** `./kit new-client` for an invented client, then the clients page shows that name and EIN and does not show the full SSN.

## gp-sort-pile

Monday's loose files are sorted by reading them.

- **Entry.** `./kit demo`, then Space until the walk-in client is saved. The page posts `/api/showcase/client`.
- **State.** `front-desk/` is emptied into that client's `tax/inbox`, `1099/inbox`, and `bank/inbox`.
- **Owners.** `cpaoffice/showcase.py`, `web/tour.js`.
- **Invariants.** A bank export named like a W-9 is still a bank file. Reset will not wipe a folder the kit did not make. The owner line after save masks the SSN.
- **Behavior.** `tests/golden/test_gp_sort_pile.py`
- **End to end.** The tour types the invented walk-in and the user saves it. The pile folder is empty afterward.

## gp-run-desks

Run the desks on this computer. Nothing is uploaded and nothing is filed.

- **Entry.** On a client's page, **Run Bank Rec**. The same server path is `POST /api/run`. Tax and 1099 use that path with their own launcher rules.
- **State.** `clients/<id>/packets/bank` after Bank Rec. 1099 calls carry `DESK_LABELS=rules`. Bank calls carry `BANKREC_MODEL=0` and `BANKREC_RUNS` inside the office.
- **Owners.** `cpaoffice/adapters.py`, `cpaoffice/receipt_lane.py`, `cpaoffice/server.py`, `web/app.js`.
- **Invariants.** 1099 stays rules-only and is not served or stopped. Bank Rec runs with no model, in the office folder, and is not served or stopped. A missing Receipt Desk is one failed row, not an abort, and its pid file is not written. The Bank Rec button runs the real `br` launcher.
- **Behavior.** `tests/golden/test_gp_run_desks.py`
- **End to end.** The user opens the invented client and presses **Run Bank Rec**. A packet file appears. Tax and 1099 are locked by the behavior tests because a full read of scanned pages needs poppler, which this repo does not ship (GPL). Bank Rec on a CSV does not.

## gp-review

A person marks a held item looked-at. The desk's draft stays.

- **Entry.** Review queue, key `x`, or `POST /api/showcase/check`.
- **State.** The checked list in `showcase.json`. The desk's `state.json` and draft bytes do not change.
- **Owners.** `cpaoffice/showcase.py`, `web/tour.js`.
- **Invariants.** Looked-at is a note in this kit only.
- **Behavior.** `tests/golden/test_gp_review.py`
- **End to end.** The user opens the review step and presses `x`. The row shows looked-at. The draft hash matches.

## gp-packet

Build the combined month-end and tax-season packet.

- **Entry.** The packet page button, `./kit packet`, or `POST /api/packet`.
- **State.** `packets/combined/` with `COVER.pdf`, `PACKET.xlsx`, `INDEX.md`, and `packet.json` for each client.
- **Owners.** `cpaoffice/packet.py`, `cpaoffice/server.py`, `web/app.js`.
- **Invariants.** The index says not Boyd-signed and that nothing is filed or sent. Desk drafts are copied beside the cover.
- **Behavior.** `tests/golden/test_gp_packet.py`
- **End to end.** The user presses **Build or refresh the office packet** and the page shows the packet ready.

## gp-results

Read the quoted official scores, misses included.

- **Entry.** Key `r`, `./kit results`, or `GET /api/results`.
- **State.** None. `config/results.json` is read and not rewritten.
- **Owners.** `cpaoffice/results.py`, `config/results.json`, `web/app.js`.
- **Invariants.** Misses stay in the quote (tax passes under 22 of 22, 1099 passes under 23 of 23). The text says the passes were not rescored. 1099's default mode is rules-only.
- **Behavior.** `tests/golden/test_gp_results.py`
- **End to end.** The user presses `r` and sees a miss and the words "not rescored".

## gp-nothing-leaves

Stop only this kit. The live panel shows where it listens.

- **Entry.** `./kit stop`. The tour's last step reads `GET /api/security`.
- **State.** This kit's pid file is removed. Sibling pid files (`taxintake`, `1099desk`, `bankrec`, and the others) are not written or removed.
- **Owners.** `cpaoffice/cli.py`, `cpaoffice/security.py`, `cpaoffice/server.py`, `web/tour.js`.
- **Invariants.** Stop ignores a pid that is not this kit. The socket table is loopback only. A foreign Host on that server still gets 403.
- **Behavior.** `tests/golden/test_gp_nothing_leaves.py`
- **End to end.** The user opens **Nothing leaves**, sees no outside connection, then `./kit stop` stops that process and leaves sibling pid files alone.
