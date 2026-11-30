# First day with CPA Office Kit

Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent.

1. Install from the offline folder (`./install.sh`). Stay on this computer. The kit binds only to 127.0.0.1.
2. `./kit demo --office demo-office` builds the invented 4-client office in this project (a box restore wipes `/tmp`), runs the three desks, and opens http://127.0.0.1:4456/. Or open the office already at `demo-office/` with `./kit serve --office demo-office`.
3. Read the Results page. It quotes each desk's official scores, including misses. Those scores were not rerun for this kit.
4. For a real office, `./kit new-client` once per client, then put that client's documents in `clients/<id>/tax/inbox`, `1099/inbox` (plus `payments.xlsx`) and `bank/inbox`.
5. `./kit run --office DIR` then `./kit packet --office DIR`. Review the drafts in each desk, or from the combined packet folder.
6. `./kit stop` stops only this kit.

Do not put production client data into a demo folder. Invented demo names are not real people.

If the default kit port 4456 is already in use, start and stop with `CPA_PORT` and `CPA_PIDFILE` (for example 4466 and `/tmp/cpaoffice-4466.pid`), still bound to 127.0.0.1 only. The kit does not start or stop desks on :4452–:4455. On 1099 Desk, press `c` for the unread-class screen. If :4454 is already taken, start the bundled desk from `desks/1099/` with `N9_PORT=4474 N9_PIDFILE=/tmp/1099desk-4474.pid ./n9 serve` and open http://127.0.0.1:4474/.
