# CPA Office Kit in two minutes

Not Boyd-signed. Not tax, accounting, or legal advice.

1. Install from the offline folder (`INSTALL.md`) or work from this project next to Tax Intake, 1099 Desk and Bank Rec Desk.
2. Build the invented 4-client office and open the kit:

   `./kit demo --office demo-office`

   Then open http://127.0.0.1:4456/ in a browser on this computer.
3. Keys: `g` home, `c` the shared client list, `p` the combined packet, `r` official scores (including misses), `?` help.
4. Each client folder holds `tax/inbox`, `1099/inbox` and `bank/inbox`. Drop real files there in a real office. The demo already has invented ones.
5. "Run all three desks" calls each desk's own launcher. 1099 Desk stays in rules-only mode. This kit will not start or stop the desks already bound to :4452, :4453, :4454 or :4455.
6. "Build the combined packet" gathers each desk's drafts into one month-end / tax-season folder, with a cover page that says these are drafts.
7. `./kit stop` stops only this kit (`/tmp/cpaoffice-4456.pid`).

If port 4456 is already in use on this computer, start this kit on another local port and pid file (still 127.0.0.1 only):

   `CPA_PORT=4466 CPA_PIDFILE=/tmp/cpaoffice-4466.pid ./kit demo --office $PWD/office`

Then open http://127.0.0.1:4466/. Use the same two variables with `./kit stop` so only this instance stops. The kit still will not start or stop the desks on :4452, :4453, :4454 or :4455.

On 1099 Desk, press `c` for the unread-class screen. If :4454 is already taken, start the bundled 1099 Desk from `desks/1099/` with `N9_PORT=4474 N9_PIDFILE=/tmp/1099desk-4474.pid ./n9 serve` and open http://127.0.0.1:4474/.

Invented names only in the demo. SSNs are 9XX. EINs start with 98-.
