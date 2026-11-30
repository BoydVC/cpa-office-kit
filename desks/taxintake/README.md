# Tax Intake

An offline intake desk for a small CPA or bookkeeping practice in tax season. Point it at a folder of client
documents: scans, phone photos, faxes and portal PDFs. It does the first pass a preparer does by hand:

- says what each document is: W-2, 1099-NEC, -MISC, -INT, -DIV, -B, 1098, K-1, 1095-A, 1095-C, or "other"
  (pay stubs, cover letters, tax bills);
- reads the boxes that go into the return, each with a confidence;
- files each document under the right household, by the SSN's last four and the name;
- spots second copies of the same form;
- checks every household against last year's list and names what is still missing;
- sends only the doubtful values to a review queue, one keypress each;
- writes, per household, an `_Intake.xlsx`, an organizer PDF and a missing-documents letter **draft** (text, never
  sent);
- estimates the staff hours saved, and measures review time from the action log.

Nothing leaves the computer. There is no language model: OCR (RapidOCR, Apache-2.0, on the CPU) plus layout rules
written for these ten forms. The desk binds to 127.0.0.1:4452.

Quick start: [HOWTO-2MIN.md](HOWTO-2MIN.md). Status and results: [STATUS.md](STATUS.md).

![Review queue](media/04-review.png)

Demo (27 s, keyboard only): [media/demo.mp4](media/demo.mp4), [media/demo.gif](media/demo.gif).

## How it reads a page
1. **Text.** A PDF with a text layer is read directly (`pdftotext -bbox-layout`, confidence 1.0). Anything else is
   rendered and OCR'd. Phone photos are cropped to the sheet, small images are upscaled, and a skewed page is
   straightened by the median angle of its text lines, then OCR'd again.
2. **Form type.** The printed title, the form code and the share of that form's box labels found on the page.
   A form needs a title or code plus labels. Pay stubs and letters mention "W-2" and "1099" in sentences, so
   evidence only counts from short, label-like lines. A fax where only the code is readable is taken with low
   confidence and goes to review.
3. **Fields.** Labels are matched with OCR's dropped spaces and misspellings tolerated. The value is the nearest
   value of the right kind (money, TIN, name) beside or below the label, unless another label is clearly closer to
   it. Column headers ("Amount") never claim values.
4. **Checks.** Cross-field rules a preparer applies by eye: Social Security tax is 6.2% of SS wages, Medicare 1.45%
   (plus 0.9% over $200,000), SS wages under the 2025 wage base ($176,100), qualified dividends not above ordinary
   ones. A failed check sends both fields to review with the rule in plain words.
5. **Confidence.** OCR confidence x label match x ambiguity x OCR repairs. At or above `auto_threshold` (0.80) a
   value is accepted; below it goes to review.
6. **Faxes.** A scanned page stored at 150 ppi or less, or stored 1-bit (how fax machines and fax servers save
   pages), is rendered at 300 dpi and softened before OCR. When its labels are too broken to read, layout rules
   fill in: TINs by format (an EIN is the payer's, an SSN the recipient's), W-2 money by arithmetic (6.2% and
   1.45%, wages printed twice), other amounts in box order, names from the first line of an address block. A fax
   value read by OCR always goes to review; only a name that matches the client roster or last year's payer list
   is accepted (15 of 15 such fax names right in pass 3).
7. **Copies.** The same form scanned, photographed or faxed is marked as a copy of the best-read one and left out
   of totals: two amounts match (one OCR digit apart still counts), or one amount plus the payer. Zero boxes say
   nothing; two different readable recipient SSNs or two clearly different payers rule a copy out. Forms without
   amounts (1095-C) match on payer, person and codes. In the documents view `n` says "not a copy".
8. **Unreadable forms.** A form whose fields mostly cannot be read is linked, as a guess for the reviewer, to the
   one open item on any client's list it fits (by payer, or by type when the payer is unreadable too). That item
   shows "here, unreadable" instead of "missing", and the missing-documents letter does not ask for it.

## Commands
| Command | What it does |
|---|---|
| `./ti run FOLDER --clients clients.json --batch NAME [--again]` | read a folder into `runs/NAME`; `--again` re-reads and keeps the reviews |
| `./ti learn NAME [--office O]` | learn label wording from a batch's reviewer fixes into `config/aliases.json` |
| `./ti serve` / `stop` / `status` | the desk on 127.0.0.1:4452 (own pid file only) |
| `./ti queue NAME` | the review queue in the terminal |
| `./ti accept NAME DOC FIELD`, `./ti fix NAME DOC FIELD VALUE` | review from the terminal |
| `./ti set-client NAME DOC CLIENT`, `./ti set-type NAME DOC TYPE` | refile or retype a document |
| `./ti export NAME [--client ID]` | the three files per household |
| `./ti hours NAME [--season 250]` | time saved: estimate, season, measured |
| `./ti verify-log NAME` | check the hash chain of the review log |
| `./ti screen [--text "..."]` | the scope screen (see below) |
| `./ti demo` | build and open the invented demo office |
| `./ti pack` | write `opskit-vertical.json` for Ops Kit |
| `./ti test` | the test suite |

## Client roster
`clients.json` holds one entry per household: id, name, address, the people (first, last, SSN last four) and last
year's documents (`prior_year`: type, payer, person). This is what the practice already has in last year's
organizer. Example in `demo/office/clients.json` after `./ti demo`.

## Time saved
The estimate uses per-form minutes in `config/intake.toml` (`[minutes_today]` for the manual way,
`[minutes_with_desk]` copied from Ops Kit). They are assumptions until a pilot measures them. The measured figure
comes from the review log, Pilot Tracker style: the gap between one reviewer's actions, each capped at 5 minutes.
A 30-day pilot replaces the assumptions with the measured number.

## Review log
Every accept, fix, refile and retype is appended to `runs/NAME/actions.jsonl` with the SHA-256 of the line before
it and the file's hash. `./ti verify-log NAME` names the first line that was changed. `./ti run ... --again` moves
the log and the old batch to `runs/NAME/archive/` and re-applies every review to the re-read batch, matching
documents by file hash; each re-applied line names the archive it came from.

## Learning from corrections
When a reviewer fixes a value the desk could not find, the value is usually printed on the page under that office's
own wording. `./ti learn NAME` looks for each fixed value on its page, takes the words just above it (or just left
of it), and saves them as label wording for that field in `config/aliases.json`, under the office name
(`--office`, or `$TAXINTAKE_OFFICE`, default `main`). The next run for that office uses them. Nothing is learned
silently: the command prints every phrase it added.

## Scope
The firm in `config/intake.toml` is screened by a verbatim copy of Ops Kit's scope screen (`taxintake/scope.py`;
hash in `provenance/`). Collections, debt buying and legal offices are refused. Title and settlement offices pass
with a warning: only with the firm's written permission.

## Ops Kit
`./ti pack` writes `opskit-vertical.json`, a manifest Ops Kit's step 8 (pilot run) can read: the desk command and
port, the document types and fields, the minutes and the review-log format. Tax Intake runs on its own without
Ops Kit.

## Evaluation
`synth/` is a generator of invented offices (fake names, SSNs in the 9XX range, EINs starting 00): nine layout,
wording and font variants (A to I), five kinds of damage, decoys, a stranger's form, duplicates and missing items. Variant A
is the dev set; variants B to I are held out for scored passes, preregistered in Custody
(`Custody`). Variant C (pass 3) adds a value-over-label "cards" layout, year-end-summary
wording, new fonts, and fax-server faxes (1-bit, header line, streaks, standard and fine mode, dithering).
Variant D (pass 4) adds a header-row "ledger" table and value-left-of-label rows, a dark title banner,
plain-language wording ("Your employer", "Tax we held back"), new fonts, and grey e-fax pages with cover sheets.
Variant E (pass 5) adds two-column and Line | Item | Amount layouts, terse payroll wording ("FIT w/h", "Remitter"),
new fonts, and fax-server TIFFs from a fading thermal machine, some behind a cover page.
Variant F (pass 6) adds horizontal label strips and a receipt column, bilingual English / Spanish wording, the
recipient's block printed first, standard-mode fax TIFFs (cover sheets, upside-down pages, transmission reports)
and phone scanner-app black-and-white PDFs.
Variant G (pass 7) adds amount tiles with a '#N' corner number and an Item | Dollars | Box table, English / French
wording, "From" / "To" party blocks, pages scanned sideways or upside down, sideways phone photos, and fine-mode
Group 4 fax-server TIFFs with a receive header.
Variant H (pass 8, written after the round-8 code freeze) adds No. | Item | USD numbered rows and "4)" label panels,
English wording with German glosses in parentheses, "Issued by" / "Issued to" parties, new fonts, photocopies,
faded scans, upside-down phone photos, and e-fax 1-bit PDFs with a "Received" footer.
Variant I (pass 9, written after the round-9 code freeze) adds rows with the box number after the label in brackets
("Interest earned [1]") and four-column stub bands with "Box 4" heads and a party sidebar, English wording with a
Dutch gloss after a dash, "Paying office" / "Account holder" parties, "fiscal no." TINs, new fonts, fax-server PDFs
with a white-on-black header bar and lost lines, "RECEIVED" date stamps, crumpled phone photos, and a transmittal
letter scanned in front of the form.
Variant R (pass 10) uses no layout of the author's. Each form is the official IRS fillable PDF from irs.gov (W-2,
1099-NEC/MISC/INT/DIV/B, 1098, K-1 (1065), 1095-A, 1095-C; public domain; URLs and sha256 in irs/SOURCES.md).
Invented values are filled in through the PDF form fields (synth/irs.py), and the copies are degraded as portal
PDFs, print-to-image scans, phone photos in perspective, nine fax styles with cover sheets, stamps and upside-down
pages.
Variant S (pass 11) is variant R with more phone photos, grey e-fax and a plain e-fax style (faxj: standard mode,
light grey, From/Page header), more 1095-Cs, and a name set used for no dev office.

| Pass | Held office | Bars met | Type right | Fields right | Auto-accepted right | Auto share |
|---|---|---|---|---|---|---|
| 1 ([EVAL-PASS1.md](EVAL-PASS1.md)) | variant B unseen, 57 docs | 7 of 12 | 0.98 | 0.82 | 0.969 | 0.76 |
| 2 ([EVAL-PASS2.md](EVAL-PASS2.md)) | variant B seen, fresh seed, 43 docs | 12 of 12 | 1.00 | 0.92 | 1.000 | 0.73 |
| 3 ([EVAL-PASS3.md](EVAL-PASS3.md)) | variant C unseen, 66 docs, 22 faxes | 8 of 17 | 0.35 | 0.61 | 0.850 | 0.35 |
| 4 ([EVAL-PASS4.md](EVAL-PASS4.md)) | variant D unseen, 80 docs, 16 faxes | 9 of 17 | 0.85 | 0.60 | 1.000 | 0.18 |
| 5 ([EVAL-PASS5.md](EVAL-PASS5.md)) | variant E unseen, 67 docs, 23 faxes | 9 of 17 | 0.85 | 0.80 | 0.944 | 0.47 |
| 6 ([EVAL-PASS6.md](EVAL-PASS6.md)) | variant F unseen, 56 docs, 18 faxes | 12 of 17 | 0.96 | 0.69 | 0.990 | 0.42 |
| 7 ([EVAL-PASS7.md](EVAL-PASS7.md)) | variant G unseen, 66 docs, 24 faxes | 14 of 17 | 0.98 | 0.80 | 1.000 | 0.47 |
| 8 ([EVAL-PASS8.md](EVAL-PASS8.md)) | variant H unseen, 67 docs, 21 faxes | 11 of 17 | 0.94 | 0.90 | 1.000 | 0.63 |
| 9 ([EVAL-PASS9.md](EVAL-PASS9.md)) | variant I unseen, 62 docs, 15 faxes | 12 of 17 | 0.98 | 0.83 | 1.000 | 0.59 |
| 10 ([EVAL-PASS10.md](EVAL-PASS10.md)) | variant R official IRS forms, 63 docs, 32 faxes | 17 of 17 | 1.00 | 0.92 | 0.991 | 0.67 |
| 11 ([EVAL-PASS11.md](EVAL-PASS11.md)) | variant S official IRS forms, new names, 94 docs, 42 faxes | 21 of 21 | 0.99 | 0.96 | 1.000 | 0.67 |
| 12 ([EVAL-PASS12.md](EVAL-PASS12.md)) | variant T unseen vendor layouts, 101 docs, 41 faxes | 17 of 22 | 0.84 | 0.93 | 0.998 | 0.67 |
| 13 ([EVAL-PASS13.md](EVAL-PASS13.md)) | variant U unseen vendor layouts, 103 docs, 55 faxes | 17 of 22 | 0.97 | 0.88 | 0.996 | 0.57 |
| 14 ([EVAL-PASS14.md](EVAL-PASS14.md)) | variant V never-run vendor families plus T/U layouts, 131 docs, 48 faxed client forms | 18 of 22 | 0.96 | 0.90 | 0.989 | 0.59 |

Pass 1 found four real problems (statement-style party labels, dotted leaders, unreadable values accepted as blank,
one-word "names"); they were fixed and pass 2 tested the fixes on a new office. Pass 2 is weaker evidence because
the layouts were no longer unseen. Pass 3, after the hardening round, failed mainly on classification: with
unfamiliar box wording the classifier called 43 real forms "not a form" with high confidence, even with the
form code readable (EVAL-PASS3.md, "Next fixes"). Copies, review-log replay, client filing and decoys held.
The fix round after pass 3 sends a form with a readable code but unfamiliar wording to review as that type,
sends a recipient equal to the payer to review, reads values printed above labels, and looks for copies among
unconfirmed forms. Pass 4 met 9 of 17: type right rose to 0.85 and every auto-accepted field was right, but
fields stayed at 0.60 on layouts the extractor has no rule for (values left of their labels, both TINs on one
footer line), and 8 forms whose only code sits in a white-on-dark banner were still called "not a form".
The second fix round reads codes in white-on-dark banners, values left of their labels and two TINs on one line,
and accepts values that pass a cross-check (W-2 tax = 6.2% / 1.45% of wages, the same EIN on two files, the
client's last four). Pass 5 met 9 of 17: fields rose to 0.80 and the auto share to 0.47, copies were found
(3 of 4), but auto-accept precision fell to 0.944: on E's side-by-side From/To panels the payer TIN was filled
with the client's SSN 12 times. Fax-server TIFFs are read as photos with only their first page, so 6 of 13 were
called "not a form" (EVAL-PASS5.md).
The third fix round never accepts a payer TIN that is the client's own SSN (or masked like one), reads every
page of a fax TIFF with the fax rules, keeps "payee" and "payer" wording on their own sides, and reads box numbers
in brackets. Pass 6 met 12 of 17: type right 0.96, auto-accept precision back to 0.99, missing-document precision
0.87, all copies found; fields fell to 0.69 because F's bilingual labels were mostly not matched (left blank for
review), and the auto share stayed at 0.42 (EVAL-PASS6.md).
The fourth fix round anchors labels on box numbers, matches each half of a two-language label, never takes
slash-separated label text as a name, gives the fax cap only to pages with fax evidence (header line, CCITT image,
fax resolution, 150 ppi or less) so scanner-app pages are read like scans, turns sideways and upside-down pages
before reading, and counts "printed twice" only on clean readings. Pass 7 met 14 of 17: fax fields 0.75 and fax
presence 0.94 now meet their bars, auto-accept precision 1.000, fields 0.80 and auto share 0.47 still short; G's
"From (issuer)" party labels were taken as names 26 times (all sent to review) (EVAL-PASS7.md).
The fifth fix round never takes a role label as a name (and strips "From (issuer)" / "Payer:" in front of one),
ties amounts to box numbers printed beside them ("#4" tile corners, Box columns) and accepts them when read clean,
accepts the only amount on a clean page, reads a faxed "1099-8" as 1099-B, and lets markers place K-1 and 1095-C
values. Pass 8 met 11 of 17: auto share rose to 0.63 (met) with every one of 323 auto values right, fields 0.8998
(bar 0.90), role labels taken as a name once instead of 26 times; three faxed K-1s were called "not a form", which
also missed type right, worst type, missing-document precision and fax presence, and the review-log check missed
on a correction to an empty field although all three reviews were replayed (EVAL-PASS8.md).
The sixth fix round reads form codes through OCR noise (a stray stroke between code and year, a garbled
"Schedule"), never calls a document a sure "not a form" when a page carries a TIN or amounts and reads past a cover
page, ties amounts to "No. 4" / bare row numbers and "4)" panels, recognises garbled e-fax footers, never keeps the
client's own name as the payer, and makes the review-log check compare trimmed values (a disclosed amendment; pass
8 not rescored). Pass 9 met 12 of 17: type right 0.98, worst type 0.8, missing precision 1.0, fax presence 1.0 and
the review-log check 3 of 3 now meet their bars, auto precision 1.000 over 282 values; fields 0.83, auto share
0.59 and fax fields 0.66 missed, mainly W-2s on I's stub layout ("Tips for social security" taken as the SSN's
label, stacked "Staff member - Werknemer" parties); a stranger's W-2 filed under a client hid that client's missing
W-2, and 2 of 4 copies were found (EVAL-PASS9.md).
The seventh fix round, made on practice fills of the official IRS forms and on variant I:
- never lets a money line ("Tips for social security") label an SSN;
- splits dash-joined two-language party labels and reads stacked sidebar parties;
- flags a form whose recipient name or SSN is not the client's as a stranger's form, which does not count toward
  that client's checklist;
- reads upside-down fax pages behind cover sheets and amounts on the older fax styles;
- matches near-duplicate photo/scan pairs;
- reads the official layouts: logo and OMB blocks are ignored, split first/last-name boxes are joined, and a label
  cannot take a value across columns.

Pass 10 is the first held office built from the official forms. It met 17 of 17: fields 0.92, auto share 0.67,
fax fields 0.87, 4 of 4 copies found, and all 3 of the stranger's documents were flagged. Auto precision fell to
0.991, with 3 wrong values auto-accepted (a 1098 blank box, a stamped TIN and phone-photo wages). The grey e-fax
style still reads only 0.57 of its fields (EVAL-PASS10.md).
Pass 11 (variant S) met 21 of 21: the 17 bars plus four for pass 10's gaps.
- Fields 0.96, auto share 0.67, and auto precision back to 1.000 (0 of 471 wrong).
- E-fax fields 0.90 (grey faxd 0.80, up from 0.57).
- 1095-C offer codes 12 of 12.
- Phone-photo W-2 wages 5 of 5, none auto-accepted wrong.
- Faxed forms filed under their client 35 of 35 (EVAL-PASS11.md).
Passes 12 and 13 test layouts the reader had never seen: W-2 and 1099 printouts in the style of payroll services,
brokerages and bookkeeping tools (invented, synth/vendor.py; the reader never imports it).
- Pass 12 (set T, the pass-11 reader untuned) met 17 of 22; fields on the unseen forms 0.69, because each combined
  brokerage statement came out as a single form.
- Round 12 then added statement splitting and table rules, tuned on T practice offices only.
- Pass 13 (set U, a second family set frozen before pass 12) met 17 of 22; fields on the unseen forms 0.82
  (bar 0.85), auto precision 0.996. The misses are payer names on the year-end package (and the missing-document
  flags that follow from them), auto share 0.57 and faxed forms shown as missing (EVAL-PASS12.md, EVAL-PASS13.md).
- Round 13 worked on that root cause on dev offices: payer names from the letterhead, one statement's header shared
  by its sections, masked-TIN tails confirmed by the roster, portal W-2 names, totals rows in transaction tables.
- Pass 14 (set V: families frozen before round 13 and never run, mixed with the T and U layouts) met 18 of 22.
  Payer names went from 73/113 in pass 13 to 117/128; fields on vendor-layout forms 0.84 (bar 0.85); auto precision
  0.989. Misses: field accuracy 0.898, auto share 0.589, missing-document precision 0.708 and B22 (EVAL-PASS14.md).
The corpus is invented and has not been
reviewed by the practice owner, so results are a self-check, not a claim about real client documents.

## Layout
```
ti                 the command
taxintake/         reader, classifier, extractor, checks, pipeline, review log, exports, desk server
web/               the desk (one page, no build step)
config/intake.toml firm, threshold, minutes, money
synth/             invented-corpus generator (dev only)
tests/             pytest
scripts/           dev checks, screenshots, held-pass script
```

## License
MIT. Third-party licenses: [LICENSES-THIRD-PARTY.md](LICENSES-THIRD-PARTY.md).
