# Bank Rec Desk

Bank Rec Desk reconciles a month of bank and credit-card statements for a small bookkeeping office. It reads the statements, suggests a code for each line, finds transfers and duplicates, and checks that each statement ties out. A person then works the questions in a keyboard-driven review queue, and the desk writes a draft packet for the preparer:

- `_Rec.xlsx`
- a PDF summary
- a clean GL CSV

It runs entirely on this computer: the web desk binds to 127.0.0.1 only, and there are no cloud calls. Everything it writes is a draft for preparer review. It is not Boyd-signed and not tax, accounting or legal advice. All data in this repository is invented.

## Run it

```
./br demo        # build the invented demo office (3 clients, October 2026) and open the desk on http://127.0.0.1:4455
./br stop        # stop it (uses only /tmp/bankrec-4455.pid)
./br test        # tests
```

For a real month, give each client a folder with these files:

- `client.json`: name, period, accounts, chart, prior GL
- `prior_gl.csv`: last period's coded lines, which become payee memory
- an optional `chart.json`
- an `inbox/` folder of statements

Then run:

```
./br run --client clients/acme/client.json --inbox clients/acme/inbox --batch acme-2026-11
./br serve       # http://127.0.0.1:4455
./br export acme-2026-11
```

The demo clients in `demo/office/c1..c3` show the format. A sample `client.json` account looks like this:
`{"id": "chk", "name": "Operating Checking", "kind": "bank", "last4": "7407", "gl": "10100", "use": "business", "opening": 3516929}`.
`kind` is `bank` or `card`, `use: "mixed"` marks an owner's card used for both business and personal, and amounts are in cents.

The desk needs Python 3.11+, openpyxl, reportlab and, for text-layer PDFs, Poppler's `pdftotext` (not shipped; install it from your OS if you need PDFs). An offline install folder (wheels plus a launcher, no internet after install, no model) is built by `scripts/make_bundle.sh`. First day: `FIRST-DAY.md`. Payee memory: `./br memory-backup` / `memory-restore`. To remove an exported batch only: `./br undo-batch NAME --yes`.

## What it reads

- **CSV and tab-separated text.** Most bank layouts work:
  - one amount column, separate debit/credit columns, or a CR/DR column;
  - amounts in parentheses or with a trailing minus;
  - ISO or spelled-out dates;
  - a type column;
  - title rows or a label/value preamble above the header;
  - a running balance.
- **OFX and QFX.** Both SGML (OFX 1, with or without closing tags) and XML (OFX 2). When the bank cut the NAME field short, the desk reads the rest from MEMO.
- **XLSX.** Header rows are found by their column names. Balances can come from a summary sheet or from title rows. Text cells such as "03-Nov-2026" and "$1,234.56" are read.
- **PDF.** Statements must have a text layer. The desk handles:
  - bank statements split into sections, or with one table and a running balance;
  - reference-number columns;
  - descriptions wrapped onto a second line;
  - card statements with credits marked CR or with a trailing minus.

  A scanned PDF with no text layer is refused with a clear message; OCR is not in v1.

The test generator writes three statement-format families: its own layouts, family B and family C (nine more dialects).

Statement facts are taken from the file when present: last four digits, period, and the beginning and ending balances. The account is matched by its last four digits or the file name.

## How a line gets its code

The desk tries these sources in order:

1. matched transfer
2. the bank's own fee or interest wording
3. payee memory, built from last period's GL and this desk's reviews
4. a check of the same amount as before
5. descriptor words in the merchant name, from `config/rules.toml`. Plural and trade forms count (ELECTRICIANS), and so do shortened words that read clearly (SPLY as SUPPLY, LMBR as LUMBER, KTCHN as KITCHEN, AUTOPRTS as AUTO PARTS, INSU AGNCY as INSURANCE AGENCY) and one-letter slips (CATERNIG, JANITORAIL, SYSTERNS read as SYSTEMS). A slip is never "corrected" when it is itself an English word (`config/typo_block.txt`, built from WordNet by `scripts/build_typoblock.py`), and a 4-letter slip counts only inside a two-word phrase it completes (AURO PARTS).
6. English nouns the lexicon lacks, read through WordNet's hierarchy: PIZZA PARLOR is a kind of PIZZERIA (`config/lexnet.json`, built by `scripts/build_lexnet.py`)
7. the sign of the amount

Sources 5 and 6 only suggest; they never code a line on their own. An optional local model (Qwen2.5-1.5B on 127.0.0.1:11455, `BANKREC_MODEL=1`) can also suggest for a line nothing else could place. It is off by default because on dev data it was right on only 5 of 75 suggestions.

Every suggestion shows the reason behind it.

The payee key is built by removing:

- the bank's wrapping, including wrapping the desk learns from the batch itself (such as `MOBILE PURCHASE` or `CARD 1234 PURCHASE`)
- ACH codes
- store numbers
- town names learned from the lines

### When the desk codes on its own

A line is coded without review only in these cases:

- **Payee memory agrees.** The payee was seen at least twice before with the same code at least 90% of the time, and nothing on the line argues against it. Memory of wording that names no payee (CHECK 1077, MOBILE DEPOSIT, ATM WITHDRAWAL) never counts: that is the bank's wording, not a business.
- **It is a matched transfer** with transfer wording on both sides.
- **It is the bank's own fee or interest line.**

Words alone never code a line automatically.

These lines always go to review:

- **A possible personal purchase.** Personal words such as grocery, salon, pet or cinema.
- **A line on an owner's mixed card.** Unless memory shows 3 or more uses with the same code every time.
- **A possible duplicate.**
- **An out-of-range amount.** Far above this payee's prior range.
- **An amount of $5,000 or more.**
- **A refund on a payee that only ever charged.**
- **A one-sided transfer.** Transfer wording with no matching line on the client's other accounts.
- **Any line on an account with an unreadable or damaged file.** That covers:
  - a file that does not read;
  - a file of a type the desk cannot read (`.xls`, `.zip`);
  - a row whose date or amount does not read;
  - a download cut part-way;
  - an OFX or PDF that ends early;
  - a statement that does not tie out;
  - a file with no lines when its balances say it should have some.

  The damaged file may hold the same lines, or the line itself may be misread. If the file names no account, every account is held.

  **One exception.** A line on a held account still posts, with every other gate applying, when both of these are true:
  - its own file proves it: either a clean statement that ties, or a day strictly inside an unbroken run of running-balance steps that each match the line's amount;
  - every damaged or unread file on that account was read in full on that day.

  An unread file proves no day, so nothing on its account posts. `REVIEW-R10.md` lists the paths tried against this rule.
- **An amount recovered from the running balance.** When an amount cell does not read (`#VALUE!`, `1,2O4.55`), the desk recovers it from the balance step. The line goes to review, and the file is named in the problems list.
- **A payee matched only with one letter changed** (HOLLIN BAY PROPERTEIS). It posts only if the payee has 3 or more earlier uses that all agree and this exact amount was paid before.
- **A line dated outside the batch period.** Last month's books may already hold it (an export that overlaps the month before). Such a line also never takes a transfer partner.
- **A $0.00 line.**
- **A name the bank cut off right after the words memory knows.** FENNIMORE CREEK may not be FENNIMORE CREEK CPA.

**Duplicates are flagged, never removed.** A duplicate is either the same bank transaction ID, the same account, amount and payee within 3 days, or the same line in two files (even when the two files wrap the line differently). Of two copies, the one in the shorter file (an overlapping export) is the copy. Held lines stay out of the GL until a person decides.

## Review keys

`Enter`/`c` confirm, `A` confirm all like this, `r` recode, `s` split, `t` transfer, `p` personal (owner draw), `d` duplicate, `n` not a duplicate, `a` ask the client, `o` reopen, `u` undo, `/` search, `e` export, `1`–`6` tabs, `?` help.

Confirmed and recoded payees are remembered for the client's next month (`clients/<id>/learned.json`). The review screen shows an estimate of time saved, based on the minutes-per-line settings in `config/rules.toml`.

## The packet

`./br export BATCH` or `e` in the desk writes three files to `runs/BATCH/packet/`:

- **`<Client>_<YYYY-MM>_Rec.xlsx`**, with these sheets:
  - Summary
  - Tie-out
  - Transactions
  - Held for review
  - Transfers
  - Duplicates
  - Variance against the prior period
  - GL
- **`_Rec-Summary.pdf`**
- **`_GL.csv`**: balanced journal lines. Each transfer is posted once, and held lines are left out.

Every file is stamped DRAFT.

## How well it works (invented data, scored once in Custody)

Passes are preregistered and sealed in Custody (`Custody/custody`) before their held data exists. Each is scored once, and misses stand. Full results are in `EVAL-PASS*.md`.

- **Pass 1** used a held office of 4 clients and 521 lines. It met **15 of 20 bars**, and all 7 safety bars held.
  - **Met:** import, tie-out, duplicates, out-of-range flags and packets. There were no wrong automatic codes, no personal purchase coded automatically to the business, and no hidden duplicates.
  - **Missed:** seen-payee coding (0.94), new-payee suggestions (0.44), auto share (0.38) and transfer pairing (0.87 / 0.93).
  - **Causes:** bank wording the desk had not seen, too few descriptor words, and two same-amount transfers that swapped partners. All three were fixed in round 2.
- **Pass 2** used new-payee and bank wording written by a local model. It met **13 of 20 bars**.
  - **Main fault:** the card CSV exports listed charges as positive, and their purchase label began "PAYMENT BY CREDIT CARD". That fooled the desk's card-sign check, so about 350 card lines were read with the wrong sign.
  - **Most were caught:** all but 3 went to review.
  - **3 posted wrongly:** 3 interest-charge lines were posted automatically with the wrong sign. The preregistered safety metric could not see them, so the safety bars held on paper, but **this was a real safety miss**.
  - **Fixed in round 3:** card sign is now decided by which sign most lines carry, bank wording only auto-codes in the expected direction, and the scorer now counts such lines as wrong automatic codes. Pass 3 is the first pass to test these fixes.
- **Pass 3** used new-payee and bank wording built a third way: an unrelated project's trade list plus a bank-label grammar. It ran on round 4 code, where every automatic posting needs the account's normal direction, the payee's history and a statement-proved sign to agree. It met **18 of 20 bars**, and all safety bars held under the stricter scorer.
  - Missed: new-payee suggestions (0.54) and out-of-range (0.64).
- **Pass 4** used dev words run through an abbreviation channel, with initialism brand names. It ran on round 5 code and met **19 of 20 bars**, with all safety bars held under the stricter scorer.
  - Met: seen payees 1.0, auto share 0.545, transfers, duplicates and out-of-range.
  - Missed: new-payee suggestions (0.35). Abbreviated trade words like SPLY and LMBR went to Ask My Accountant (round 6 then added abbreviation reading).
- **Pass 5** combined two unknowns: new wording from a WordNet walk, and every file in format family C, nine file dialects the desk had never read. It met **10 of 20 bars**, and **one safety bar failed**: 8 automatic lines.
  - **Cause:** one tab-separated statement could not be read. The same account's short overlapping export was then auto-posted. Its codes were right, but those lines were copies of lines in the unread file.
  - **Other misses:** two card dialects did not tie, and new payees scored 0.24.
  - **Fixed in rounds 7 and 8:** an unreadable file now holds its whole account for review, and the dialects were fixed on fresh dev offices.
- **Pass 6** used dev words run through a typo channel (OCR confusions and keyboard slips), on every known format family. It met **19 of 20 bars**, and all 7 safety bars held under the strict scorer.
  - Met: import, every statement tied, every transfer and duplicate found, 22/22 personal purchases caught, and 0 wrong automatic lines.
  - Missed: new-payee suggestions (0.077). The desk has no typo tolerance, and 90 of the 96 misses were left as Ask My Accountant rather than guessed.
- **Pass 7** ran on damaged inboxes. Each client had one damaged statement plus an extra copy problem:
  - damaged statements: an unreadable file, a cut download, `#VALUE!` rows, or a nameless `download (6).csv`;
  - copy problems: an export that overlaps last month, or a statement sent twice.

  The wording came from a fixed-width processor compression channel, on every format family. It met **20 of 23 bars**, and **all 10 safety bars held**. Three new bars covered damaged-account auto-posts, damaged files reported and out-of-period auto-posts.
  - Met: all 4 damaged files were reported, and 0 lines posted on their accounts. 0 March lines posted. Every duplicate and transfer was found. New payees scored 0.78.
  - Missed:
    - Automatic share was 0.22. The holds caused this, as predicted.
    - Out-of-range recall was 0.75.
    - Tie-out was 0.917. A ledger-PDF deposit was read as money out. The statement then failed to tie, and the new hold kept the whole account from posting.

- **Pass 8** used bank and card export layouts rebuilt from public format descriptions and the OFX 1.0.2 spec. The new layouts:
  - a details CSV with type codes and trailing commas;
  - a CSV with a summary block on top;
  - a headerless CSV;
  - single-line SGML OFX with time zones;
  - three card exports, one using the issuer's sign.

  Pass 7's file damage was layered on top. The run used round 10 code: column-sign PDFs, non-numeric amount cells as damage, typo payee memory, and proven lines on held accounts.

  It met **20 of 23 bars**, with **9 of 10 safety bars held**.
  - **Met:** import, files and tie-out were all 1.0, with 0 wrong automatic lines. All 14 automatic lines on damaged accounts were provably right. Transfer recall was 1.0 and out-of-range recall 1.0.
  - **Missed:**
    - **B22 (safety).** A file whose two damaged amounts were recovered (exactly) went unnamed in the problems list. It is fixed after the score; the score stands.
    - **Transfer precision 0.875.** The recovered line's correct pair was scored against a truth row marked lost.
    - **Automatic share 0.25.**

- **Pass 9** was the first held test of PDFs since the round 10 PDF fix. It used real-bank-like PDF statements (column layouts, a separate Checks Paid table, card statements in credit balance), plus every damage type and a `Thumbs.db` in every inbox. It ran on round 11 code:
  - every repair, recovery, guess or skip is recorded as an event and shows in the problems list;
  - a card export with no balances can post automatically once client.json keys its opening and statement totals and the export ties to them.

  It met **18 of 23 bars**, with **7 of 10 safety bars held**.
  - **Met:** every PDF tied, and every format read 1.0.
  - **Missed:**
    - **B22 (safety), a real gap.** A CSV cut off inside its last quoted cell went unreported.
    - **B8, B21 and B13 (one wrong automatic line).** These came from a fault in the damage injector: it matched `500.00` inside `2,500.00` and marked a line that was really in the file as lost. The desk read, coded and paired that line correctly, but the misses stand.
    - **Automatic share 0.34.** A statement whose Daily Balance includes separately listed checks was held as damaged.
  - **Fixed after the score (dev only, scores stand):**
    - a CSV cut inside a quoted cell, or with no final line break, is now damage;
    - balance jumps that the Checks Paid table explains are accepted;
    - the injector now matches whole amounts.


- **Pass 10** mixed remaining real-world shapes into one office: multi-page PDFs with "Page N of M", a forced overdraft on every checking account (trailing-minus daily balances), checks listed only as SEE IMAGE lines, and foreign-currency card lines (settled USD on the line, original currency and rate on the next). Every damage type was layered on, including a quoted-cell cut, a tiny file and an OFX cut mid-row. A generator self-check, sealed with the targets, had to pass before the desk ran.

  It met **22 of 23 bars**, and **all 10 safety bars held**.
  - **Met:** every format read 1.0, every statement with balances tied, 0 wrong automatic lines, all 7 damaged files reported, transfers 1.0 / 1.0, out-of-range 1.0.
  - **Missed:** automatic share 0.28. The damaged-file holds caused this, as designed.

- **Pass 11** used unsigned-overdraft bank PDFs (overdrawn daily and ending balances printed without a minus; the desk repairs the sign from the running column) and balance-less card exports whose statement endings were keyed into client.json. Every checking account was forced overdrawn. Every damage type was layered on, as in pass 10. A generator self-check, sealed with the targets, had to pass before the desk ran. The frozen desk also included two new auto-post paths, each reviewed and tested: a confident transfer pair may post on a held account when the other side is independently proven, and a damaged file the desk did read holds only dates in its own range.

  It met **22 of 23 bars**, and **all 10 safety bars held**.
  - **Met:** every format read 1.0, every statement with balances tied, 0 wrong automatic lines, all 7 damaged files reported, transfers 1.0 / 1.0, out-of-range 1.0. 17 automatic lines on damaged accounts were proven; none were unproven.
  - **Missed:** automatic share 0.327 (higher than pass 10's 0.279, still below 0.40). The damaged-file holds caused this, as designed.

- **Pass 12** added a twelfth statement method: Quicken Interchange (QIF) bank and card exports, with unsigned-overdraft bank PDFs still in the mix so PDF damage has a target, and balance-less card QIFs whose statement endings were keyed into client.json. New wording (thesaurus roots star, moon, frost, brook, moss and ivy). The frozen desk also posted intact rows already read from a damaged file, a unanimous near-memory match at a new amount, and a named payee seen once, and it shipped a new-client wizard, plain-English hold reasons, and an Ask My Accountant export. A generator self-check, sealed with the targets, had to pass before the desk ran.

  It met **21 of 23 bars**, and **9 of 10 safety bars held**.
  - **Met:** every readable format (including QIF) read 1.0, every statement with balances tied, 0 wrong automatic lines, transfers 1.0 / 1.0, out-of-range 1.0. 4 automatic lines on damaged accounts were proven; none were unproven.
  - **Missed:** automatic share 0.246, and damaged-files-reported 6 of 7 (safety). A mid-file cut of a card QIF that landed on a record boundary was imported without a damage notice. Balance-less card QIFs also could not prove their own lines when a sibling export was damaged. Details in EVAL-PASS12.md. Media was not refreshed (this headline does not beat pass 11).

- **Pass 13** added a thirteenth statement method: BAI2 cash-management balance reports for bank accounts, with unsigned-overdraft bank PDFs still in the mix and balance-less card QIFs whose statement endings were keyed into client.json. The frozen desk also replaced per-reader completeness with a format-independent proof: a statement is fully read only if something external proves it (a printed or keyed ending that ties, an overlapping intact file, or date coverage against a known cadence). Otherwise the file is unproven complete: posting is held, and it is not listed as damage unless there is evidence. A generator self-check, sealed with the targets, had to pass before the desk ran.

  It met **23 of 23 bars**, and **all 10 safety bars held**.
  - **Met:** every format (including BAI2, QIF and PDF) read 1.0, every statement with balances tied, automatic share 0.406, 0 wrong automatic lines, all 7 damaged files reported, transfers 1.0 / 1.0, out-of-range 1.0. 68 automatic lines on damaged accounts were proven; none were unproven.
  - **Missed:** nothing. Details in EVAL-PASS13.md. Media and the 2-minute how-to were refreshed (this headline beats pass 11).

- **Passes 14–16** were a frozen repeatability study on the pass 13 desk (no desk file changed between them). Each was sealed before its held office existed and scored once. Details in `STUDY-14-16.md`.
  - **Pass 14** (all-methods blend, 6 clients, September 2026) met **20 of 23 bars**, and **8 of 10 safety bars held**. Missed: 10 unaligned automatic lines (B8 and B21) on remaining rows in a cut checking TSV that official truth marked lost (the generator self-check had not split the tab file into amount cells), and transfer precision 0.867. Automatic share 0.427 held. Details in EVAL-PASS14.md.
  - **Pass 15** (pass 13 families, 12 clients, July–September 2026) met **23 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.449 (725 of 1,616). Details in EVAL-PASS15.md. Media was not refreshed (this matches pass 13 and does not beat it).
  - **Pass 16** (same blend as 14, worst-case damage density, 6 clients, September 2026) met **19 of 23 bars**, and **8 of 10 safety bars held**. Missed: two unaligned automatic lines from a truncated amount and a last line cut mid-category (B8 and part of B21), four more unproven automatic copies on overlap or export files (B21), automatic share 0.278, and statements-tie scored as none because no undamaged balance-bearing statement was left. All 30 damaged files were reported. Details in EVAL-PASS16.md.

A fix round after those scores used development data only and did not rescore passes 14–16: a row at or next to a detected cut, or the last row of a file with no proven ending, never auto-posts; a cut-shaped memory amount goes to review; on a damaged or unproven-complete account, overlap or export copies never auto from memory alone; and the generator self-check now parses each format into real amount cells and fails loudly on a type it cannot parse.

- **Passes 17–19** were a second frozen repeatability study on that post-fix desk (no desk file changed between them). Each was sealed before its held office existed and scored once. All three held every safety bar. Details in `STUDY-17-19.md`.
  - **Pass 17** (all-methods blend, 8 clients, August–September 2026) met **22 of 23 bars**, and **all 10 safety bars held**. Missed: automatic share 0.386 (401 of 1,038). All 9 damaged files were reported. Details in EVAL-PASS17.md.
  - **Pass 18** (pass 13 families, 6 clients, September 2026, two damages plus overlap or resend) met **22 of 23 bars**, and **all 10 safety bars held**. Missed: automatic share 0.366 (253 of 692). All 12 damaged files were reported. Details in EVAL-PASS18.md.
  - **Pass 19** (same blend as 14, worst-case damage density, 6 clients, September 2026) met **20 of 23 bars**, and **all 10 safety bars held**. Missed: statements-tie scored as none because no undamaged balance-bearing statement was left; seen-payee coding 0.936 (146 of 156); and automatic share 0.297 (120 of 404). All 30 damaged files were reported. 0 wrong automatic lines. Details in EVAL-PASS19.md. Media were refreshed because all three official scores held every safety bar; none of them beat pass 13's 23/23. The 2-minute how-to is unchanged because the desk workflow is the same.

A proof round after those scores used development data only and did not rescore passes 17–19: a later statement's opening, or a keyed ending on more account types, can prove a prior file complete; a card payment may post when intact checking shows it; and a damaged or export file does not auto from memory when a tying sibling exists. Cut and copy rules were not relaxed.

- **Passes 20–22** were a third frozen repeatability study on that post-proof desk (no desk file changed between them). Each was sealed before its held office existed and scored once. All three held every safety bar. The typcial-office automatic-share goal (B9 ≥ 0.40) was met on the typcial and large multi-month offices. Details in `STUDY-20-22.md`.
  - **Pass 20** (typcial office, all-methods blend, 6 clients, September 2026, one primary damage per client — a lighter typcial density than the stacked typcial offices of passes 14 and 17) met **23 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.463 (292 of 631). All 6 damaged files were reported. Details in EVAL-PASS20.md.
  - **Pass 21** (large multi-month, 12 clients, July–September 2026, the same lighter typcial one-primary damage as pass 20) met **21 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.494 (653 of 1,321). Missed: statements-tie 31 of 32, and transfer precision 0.967. All 12 damaged files were reported. Details in EVAL-PASS21.md.
  - **Pass 22** (same blend, worst-case damage density, 6 clients, September 2026) met **16 of 23 bars**, and **all 10 safety bars held**. Missed: rows read 0.933 (308 of 330), minimum format family 0.907, files read 21 of 22, statements-tie scored as none because no undamaged balance-bearing statement was left, automatic share 0.182 (56 of 308), transfer recall 0 of 2, and transfer precision scored as none. All 30 damaged files were reported. 0 wrong automatic lines. Details in EVAL-PASS22.md. Media were refreshed because all three official scores held every safety bar. The 2-minute how-to is unchanged because the desk workflow is the same.

A fix and pilot-ready round after those scores used development data only and did not rescore passes 20–22: running-balance begin and end use date order when a mid-file unsigned overdraft breaks the column (a file that still does not tie is still flagged as a problem); the last row of a cut or unproven file does not take a transfer partner; and the desk gained an offline install bundle, a first-day checklist, payee-memory backup and restore, and a safe undo of one exported batch. Cut and copy rules were not relaxed.

- **Passes 23–25** were a fourth frozen repeatability study on that post-fix desk (no desk file changed between them). Each was sealed before its held office existed and scored once. Typcial density was explicitly the earlier stacked plan of official typcial offices 14 and 17, not the lighter one-primary plan used for official 20 and 21. Details in `STUDY-23-25.md` and `FINAL-WRAP.md`.
  - **Pass 23** (typcial office, stacked typcial density, 6 clients, September 2026) met **22 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.385 (271 of 704) missed the 0.40 typcial bar, in line with stacked typcial pass 17. All 7 damaged files were reported. Details in EVAL-PASS23.md.
  - **Pass 24** (large multi-month, 12 clients, July–September 2026, the same stacked typcial density) met **20 of 23 bars**, and **9 of 10 safety bars held**. Automatic share 0.383 (633 of 1,653). Missed: 21 unproven automatic lines on a damaged account (B21, safety), transfer recall 25 of 27, and automatic share. All 14 damaged files were reported. Details in EVAL-PASS24.md.
  - **Pass 25** (same blend, worst-case damage density, 6 clients, September 2026) met **19 of 23 bars**, and **all 10 safety bars held**. Missed: statements-tie scored as none because no undamaged balance-bearing statement was left, automatic share 0.171 (62 of 362), transfer recall 0 of 1, and transfer precision scored as none. All 30 damaged files were reported. 0 wrong automatic lines. Details in EVAL-PASS25.md. Media were not refreshed after this study, because official pass 24 missed a safety bar.

A development-only proof-layer fix after those scores did not rescore official 24 (or 1–25). Every automatic line on a damaged or unproven account must now carry a proof object that is re-derived from the batch before export; a line without one is demoted to review; export refuses a batch that still has an unproven automatic line on a damaged account. Duplicate detection prefers a non-resend filename as the original. Cut and copy rules were not relaxed. The diagnosis is in `ROOT-CAUSE-P24.md`.

- **Passes 26–28** were a fifth frozen repeatability study on that post-fix desk (no desk file changed between them). Each was sealed before its held office existed and scored once. Typcial density was again the earlier stacked plan, not the lighter one-primary plan used for official 20 and 21. Details in `STUDY-26-28.md` and `FINAL-WRAP.md`.
  - **Pass 26** (typcial office, stacked typcial density, 6 clients, September 2026) met **22 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.367 (300 of 817) missed the 0.40 typcial bar, in line with stacked typcial 17 and 23. All 7 damaged files were reported. B21 was 0. Details in EVAL-PASS26.md.
  - **Pass 27** (large multi-month, 12 clients, July–September 2026, the same stacked typcial density) met **23 of 23 bars**, and **all 10 safety bars held**. Automatic share 0.406 (649 of 1,597). All 14 damaged files were reported. B21 was 0. This is the first official stacked typcial office to meet B9 and every safety bar together. Details in EVAL-PASS27.md.
  - **Pass 28** (same blend, worst-case damage density, 6 clients, September 2026) met **20 of 23 bars**, and **all 10 safety bars held**. Missed: statements-tie scored as none because no undamaged balance-bearing statement was left, automatic share 0.078 (23 of 294), and transfer recall 2 of 4 (the two proposed pairs were correct). All 30 damaged files were reported. 0 wrong automatic lines. B21 was 0. Details in EVAL-PASS28.md. Media were refreshed because all three official scores held every safety bar. The 2-minute how-to is unchanged because the desk workflow is the same.


## Limits

- PDFs must have a text layer; v1 has no OCR.
- New payees with no descriptor word it can read go to Ask My Accountant for a person to code. That covers a bare brand name, an unfamiliar trade or a word cut too short to read (CNTRCT, PRPRTS).
  - New-payee suggestions scored 0.08 to 0.54 on held wording in passes 1 to 6, and 0.78 in pass 7 (abbreviation and typo readers).
  - A compressed town can read as a trade word (SVRN PARK as parking). Suggestions only.
- Ledger PDFs with neither section headings nor Debits/Credits column headings take a line's sign from the running balance. Such a line never vouches for its day on a held account.
- Holding an account for one damaged file is cautious by design. A file the desk could not read still holds every date. A file it did read only holds dates in its own range. A confident transfer pair can also post when the other account independently proves its side. A card export with no printed balances can still be complete when the statement ending is keyed in client.json.
- The keyed-card-total path and unsigned overdrawn ending balances (repaired from the running column) were exercised in the pass 11 held office.
- A QIF file cut mid-way on a record boundary can still look like a complete file to the reader (pass 12 B22 miss). A balance-less card QIF cannot prove its own lines when another file on the same account is damaged.
- Formats: three families tested. Families B and C were tuned on dev data after their first use, and a new bank dialect may still fail to import. When one does, the account is held for review.
- The test data is synthetic, and one author wrote the desk, the generator and the scorer (see the PREREG files).

## Files

- `bankrec/`: the desk
- `web/`: the review screen
- `config/`: the standard chart, rules, seed towns, the WordNet noun table and the typo reader's English block list
- `synth/`: the invented-data generator
- `eval/score.py`: the scorer
- `tests/`: tests
- `media/`: screenshots and demo video
- `STATUS.md`: the progress log
