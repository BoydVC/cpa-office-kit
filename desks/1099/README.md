# 1099 Desk

An offline desk for a small CPA or bookkeeping office getting a client's vendor 1099s ready in November to January.
It reads the W-9s the client has collected, imports the client's vendor payment list, matches the two, applies the
published IRS rules, and sends only the doubtful or incomplete vendors to a one-key review queue. It then drafts the
filled official 1099-NEC and 1099-MISC pages, a `_1099.xlsx` control workbook and W-9 request letters for the
preparer.

**Drafts only.** 1099 Desk never files, e-files, mails or emails anything. It is not tax or legal advice and does
not replace the official IRS instructions or the office's tax software. Every artifact it writes says so.

## What it does

- **Reads W-9s** on the official form (Rev. March 2024): the fillable PDF's own fields, a flattened "printed to PDF"
  copy through its text layer, or a scan, fax or photo through OCR (RapidOCR) lined up with the blank form by its
  printed labels. A tilted or keystoned phone photo is squared up onto the blank form (a homography on the same
  labels) and its lighting evened out before reading. A **substitute W-9** (a requester's or vendor's own layout,
  allowed by the Instructions for the Requester of Form W-9 when it carries the same content and certifications)
  is read by its labels instead: name, business name, address, TIN, classification (written, or a check-one list
  with typed or drawn marks). It is listed as a substitute, and one without the certification wording (penalties of
  perjury, backup withholding, U.S. person) is held with a W-9 request letter, never relied on. Check boxes are read from pixels. Small boxes (LLC code, exempt payee code, SSN/EIN digits) are
  read from their own crops and cross-checked against drawn glyphs. Every value has a confidence; low ones go to
  review.
- **Imports the payment list** from CSV or XLSX (vendor, optional TIN, address, amount, account or type, how paid,
  W-9-on-file flag). Header names vary ('Remit-To Name', 'Tax ID #', 'Amt. Paid ($)', 'Paid Via', 'Vendor #' is
  a number, not the vendor); the importer reads them by their words, under a few title rows, on the first sheet that
  has a vendor and an amount column. Split city/state/ZIP columns, an 'address line 2' holding the city line, and
  separate debit and credit columns (a voided check nets to zero) are handled.
- **Matches** payments to W-9s by TIN first, then by normalized name (line 1, line 2 or a d/b/a; "Last, First",
  trailing account numbers, common abbreviations and run-together OCR words are evened out), then by a similar
  name (always reviewed). **Same-name payees are split before anything is added up:** rows under one name are
  grouped by TIN, then by street address (a suite number on one row and not the other counts as the same place).
  Groups that agree merge; groups that disagree stay separate vendors, each matched to its own W-9 by TIN or address
  and decided on its own. If the W-9s on file do not confirm the split (one W-9 for two groups), both go to review
  with the combined total shown, so one payee who moved is never under-reported; rows that cannot be placed at all
  are held.
- **Applies published rules** (`config/rules.toml`, each with its source page): the reporting threshold for the
  payment year, payment kinds and boxes, the corporate exception and the payments it does not cover (attorneys,
  medical), card and payment-app payments (1099-K, not 1099-NEC/MISC), merchandise and freight, TIN structure.
- **Flags** missing W-9s, missing or malformed TINs, LLC classifications, exempt payee codes, attorney fees, medical
  payments to corporations, name and address mismatches, similar-name matches, spelling slips on image-read W-9s, unknown payment types and hard-to-read fields. Doubtful vendors go to the queue; the rest are decided and listed with the rule that decided them.
- **Corrects fax and photo spelling slips** conservatively (`desk1099/spell.py`, `config/lexicon.txt`): common OCR
  confusions (l/i, rn/m, cl/d, 1/l, 0/O and a few more) and run-together words ("MainSt", "SuiteB",
  "GlassRepairCorporation"). A word changes only when it is not in the lexicon (words printed on the IRS forms, trade
  and street words, Maryland places, plus the client's own ledger words for that vendor) and exactly one correction is
  in it. Every change is listed on the vendor. A corrected payee name or business name is never accepted on its own:
  unless the W-9 was matched by TIN, the vendor goes to review.
- **Drafts** filled official 1099-NEC / 1099-MISC pages (Copy B, its instructions, Copy 1, Copy 2) stamped DRAFT,
  the `_1099.xlsx` workbook (summary with control totals and the calendar, vendors, W-9s, flags), and W-9 request
  letters for vendors on hold.
- **Shows** control totals and the January 31 recipient-copy date as a calendar fact, rolled past weekends and
  District of Columbia legal holidays (IRC 7503: federal holidays with their observed days, Inauguration Day, DC
  Emancipation Day). Each moved date says why.

## Reporting threshold

For payments made in 2026 the published 1099-NEC / 1099-MISC threshold is **$2,000** (One Big Beautiful Bill Act;
Instructions for Forms 1099-MISC and 1099-NEC, Rev. December 2026; Pub. 1099 (2026)). For 2025 payments it was $600.
Royalties stay at $10 and gross proceeds paid to an attorney (1099-MISC box 10) at $600. The desk uses the figure for
the client's tax year and refuses to guess for a year it has no published figure for (2027 is inflation-adjusted).

## Run it

```bash
./n9 demo                 # build the invented demo office (Marlowe Creek Tax Books clients) and run it
./n9 serve                # http://127.0.0.1:4454/ , pid file /tmp/1099desk-4454.pid
./n9 stop                 # stops only the process in that pid file
```

Your own client:

```bash
./n9 run --inbox path/to/w9s --payments payments.xlsx --client client.json --batch harbor-2026
./n9 queue harbor-2026
./n9 review harbor-2026 V007 approve
./n9 export harbor-2026   # runs/harbor-2026/export/
./n9 totals harbor-2026
```

`client.json` holds the payer: `{"name", "tin", "address", "citystatezip", "phone", "tax_year"}`.

The desk fits a phone screen (tested at 390 px wide): tabs scroll, the queue stacks above the vendor detail, and
the vendor and W-9 tables turn into one card per row.

## Keys (desk)

`j`/`k` move · `a` approve · `f` fix (decision, name, TIN, address; `Enter` saves, `Esc` cancels) · `s` skip ·
`u` reopen · `1`-`5` Queue, Vendors, W-9s, Totals, Drafts · `e` write drafts · `b` next batch · `?` help.

## Layout

```
desk1099/   reader (w9read, glyphs, ocr, w9layout), payments, names, engine, pipeline, review, export, server, cli
config/     rules.toml: published thresholds, kinds, boxes, dates, TIN checks, each with its source
irs/        official blank forms and instructions (public domain), SOURCES.md, hashes
web/        the desk (plain HTML/CSS/JS)
synth/      generator of invented offices (W-9s on the official form, payment lists, truth)
eval/       scorer; PREREG-PASS*.md / EVAL-PASS*.md / targets*.json are the sealed passes
tests/      behavioral tests (./n9 test)
```

## Evidence

See `STATUS.md` and `EVAL-PASS*.md`. Scored passes are preregistered and sealed in Custody before their held office
is generated, scored once, and misses stand. The offices are invented by the same author who wrote the reader and
rules, so the scores are a self-check, not field evidence. Not Boyd-signed.

## Privacy

All names, addresses and numbers in the corpora and demo are invented. SSNs are in the 9XX range, EINs start with
98. The desk binds to 127.0.0.1 only and makes no network calls.

MIT License. Third-party licenses: LICENSES-THIRD-PARTY.md.
