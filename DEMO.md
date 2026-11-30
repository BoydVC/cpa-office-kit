# CPA Office Kit: guided demo

Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent.
Invented office ("Quillwick Ledger Studio"): made-up names, 9XX SSNs, 98- EINs. No firm or client data, no credentials.

## Start, reset, stop

```
./kit demo            # resets the invented office to "pile on the front desk", starts the kit, prints the URL
                      # open http://127.0.0.1:4456/#/tour   (about 1.5 s to ready)
./kit reset           # back to the clean pile (or press Shift+R on the tour page)
./kit stop            # stops only this kit (pid file /tmp/cpaoffice-4456.pid)
```

Useful before the meeting:

```
./kit rehearse --times 3   # reset + whole tour headless, three times, with timings -> proofs/rehearse-latest.json
./kit airgap-check         # whole tour with networking switched off (unshare -rn) -> proofs/airgap-latest.json
./kit test                 # 25 tests
python3 scripts/tour_smoke.py   # drives the tour in headless Chrome after ./kit demo --no-open
```

Port 4456 busy? `CPA_PORT=4466 CPA_PIDFILE=/tmp/cpaoffice-4466.pid ./kit demo` and open http://127.0.0.1:4466/#/tour.
The offline bundle in `offline-kit/` carries the same tour (`cd offline-kit && ./kit demo`).

Keys on the tour: `Space` or `→` next step (it also runs the step: saves the client, runs the desks, builds the packet), `←` back, `1`–`6` jump, `Shift+R` reset. In the review queue: `j`/`k` move, `x` mark looked at. `r` opens the official scores page, `t` returns to the tour.

No live box handy? Play `demo-media/cpa-office-kit-demo.mp4` (88 s, captioned) or the GIF.

## The 2–3 minute script (5 beats)

Press Space once per beat unless noted. Each beat is one screen.

1. **The pile (20 s).** "Monday morning. A new client dropped off eight files: anonymous scans, two bank exports, a vendor list. Four other clients already have 33 more waiting. Today someone opens each one, figures out what it is, and keys it into three tools." Point at the right rail: *127.0.0.1 only, 0 outside connections, air-gap run passed.*
2. **Enter the client once (20 s).** The form types itself; press Space to save. "One record. The kit wrote Tax Intake's, 1099 Desk's and Bank Rec's own client files from it, then sorted the pile by reading each file: the W-9s went to 1099 Desk, the W-2 and 1099-INT to Tax Intake, the statements to Bank Rec."
3. **Run the desks (30 s).** Space, then Space again to run. About 13–15 seconds while the three lanes fill. "Ten tax forms read, 90 of 95 fields filled from the page. Sixteen vendors checked against their W-9s, seven draft 1099-NECs. Seventy bank and card lines, 37 coded from the payees it saw the last two months, ten statements tied." The rail shows the time-saved estimate (about 4 h 51 min with the default assumptions; say "estimate").
4. **Review queue (45 s).** "It didn't guess. 53 items are held, each with the reason." Click **Tax Intake**: the scanned W-2 with green boxes read and checked; Box 17 wasn't on the page, so it's left blank, not filled in. Click **1099 Desk**: a W-9 field it couldn't prove, or an LLC whose tax type needs judgment. Click **Bank Rec Desk**, press `j` a few times: the "HOLLOWAY GROCERS" deposit is flagged as possibly personal. Press `x`: "a person makes the call; the desk's draft isn't changed."
5. **Packet, then "nothing leaves" (45 s).** Space to build. "41 loose files became five client folders: organizer, intake workbook, draft 1099-NECs, bank rec summary, an ask-the-client list, each with a DRAFT cover." Open one PDF. Space to the last screen: live socket table (only 127.0.0.1), the air-gap run (interfaces: `lo`; outbound: network unreachable; full tour still passed), desk modes (1099 rules-only, Bank Rec no model), invented data, and the time-saved assumptions.

### For the CTO

- One Python process on 127.0.0.1:4456. Requests with any other Host header get 403. The live socket table comes from `/proc` for the running process.
- `./kit airgap-check` reruns the whole tour inside `unshare -rn` (a network namespace with only a down loopback). Latest (Nov 28, 4:16 PM ET): passed in 14.3 s; outbound test "Network is unreachable".
- Install is offline from bundled wheels (`offline-kit/`, `INSTALL.md`, `INSTALL-PROOF.md`; earlier clean-room install 8.85 s). The offline bundle also passed the full tour with networking off (16.0 s).
- The kit wraps the three desks through their own command-line launchers. It does not fork or change their code.

### If someone asks "how good is it?"

Press `r`. Those are each desk's sealed official scores on invented test sets, quoted as they are, misses included, not rescored for this demo. Short version: Tax Intake pass 14 met 18 of 22 bars (field accuracy 0.898; automatic share 0.589; B22 missed). 1099 Desk (rules-only) passes 26 and 27 met 14 of 23 with every safety bar held (automatic share 0.29–0.30). Bank Rec Desk official 27 met 23 of 23 and official 26 missed the 0.40 automatic-share bar at 0.367. The worst-case official 28 met 20 of 23 with automatic share 0.078. The demo office is a friendly, tidy month. It shows the flow and isn't evidence of field accuracy.

## What the demo office is

`demo/showcase-seed.json`, derived from the sealed `demo/office-seed.json` (which is unchanged). Changes for the demo: individual and partnership vendors are paid above the 2026 $2,000 1099-NEC line, so real drafts appear. One vendor was added for client c1. Individual vendors use 9XX numbers whose middle digits fall in the ITIN ranges. There's a two-month coded prior GL, so Bank Rec has payee memory. One walk-in client (c5, Wrenhollow Cider House LLC) starts as a loose pile in `showcase-office/front-desk/`. The demo lives in `showcase-office/`. The classic office in `demo-office/` is untouched (`./kit demo --office demo-office` still does the original build-and-run).

The time-saved number is an illustrative estimate from `config/time-model.json` (minutes per item by hand, minus one minute per held item). It isn't a measurement. Edit it to match the office.

## Media

`demo-media/`: `cpa-office-kit-demo.mp4` (88 s, 1440×900, captioned), `cpa-office-kit-demo.gif` (960 px, 8 fps), and stills `01-pile.png`, `02-client-sorted.png`, `03-desks-ran.png`, `04-review-w2.png`, `05-packet.png`, `06-nothing-leaves.png`. Re-record with `./kit demo --no-open && python3 scripts/tour_media.py`.

## What changed for the demo (Nov 28)

- **Round 1 (cold run, rough edges).** `./kit demo` crashed from the project folder ("1099 desk not found"): the launcher pointed the desks at a `desks/` folder that only exists in the offline bundle. Fixed in `kit` and `paths.py`, with a test. Other problems found: the old home page was a status table with no story. Only 1 of 12 vendors got a 1099 draft, because every individual vendor was under the 2026 $2,000 line and their 9XX-00 numbers failed the TIN check. Bank Rec held 44 of 48 lines (no payee memory, and transfer amounts didn't match). Full SSNs reached the page. The results text is dense and has a "typcial" typo. Added the one entry point: `./kit demo` resets the showcase office and opens the tour, plus `./kit reset`.
- **Round 2 (flow and visuals).** Six-step guided tour (`web/tour.js`): the pile, client entered once with the pile sorted by reading each file, three live desk lanes, a unified review queue with the scanned W-2 and checked boxes, a before/after packet with openable drafts, and a "nothing leaves" panel. Right rail: time-saved estimate, desk time, done vs held, and live security state. Also: SSN masking, keyboard control, dark greys, and Tax Intake running alongside 1099 Desk and Bank Rec (desk time about 21 s down to about 13 s; a lock keeps their client files from overlapping). New `./kit airgap-check`.
- **Round 3 (verify and record).** Three cold UI runs and three headless rehearsals, identical outputs each time. Interleaved the review queue so the first items show all three desks. `./kit demo --office DIR` keeps its documented classic meaning. The offline bundle was synced and passed the tour with networking off. Recorded the MP4, GIF and stills, and wrote this file.
