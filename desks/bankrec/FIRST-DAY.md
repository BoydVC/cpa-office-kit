# First day with Bank Rec Desk

Not Boyd-signed. Not tax, accounting, or legal advice. The desk runs only on this computer and does not need a model or an internet connection after it is installed.

## Before you start

- [ ] You have completed `INSTALL.md` (Python 3.11+ and the local virtual environment).
- [ ] If you will read text-layer PDFs, `pdftotext` is on your PATH (your OS package, for example `poppler-utils`). The desk does not ship it. CSV, OFX, QIF, BAI2 and XLSX still work without it. Scanned PDFs with no text layer are not read in this version.
- [ ] You have a folder for this office's work, with one subfolder per client.

## Set up one client

- [ ] `./br new-client --out clients/harbor-oak --name "Harbor Oak Tile LLC" --ein 98-7654321 --period 2026-09 --account chk,bank,1111,10000.00 --account bcard,card,3333,200.00`  
      Use invented or real names as your office requires. EINs in examples are fake (`98-`). Amounts are dollars in this command; the desk stores cents.
- [ ] Put last period's coded general ledger at `clients/harbor-oak/prior_gl.csv` (Date, Bank Account, Description, Amount, Account). That file is how payee memory starts.
- [ ] Put this period's statements in `clients/harbor-oak/inbox/`.
- [ ] If you know the statement ending, add `"statement_end"` (cents) or `"next_opening"` on the account in `client.json`.

## Run the month

- [ ] `./br run --client clients/harbor-oak/client.json --inbox clients/harbor-oak/inbox --batch harbor-oak-2026-09`
- [ ] `./br serve` and open http://127.0.0.1:4455 (this desk only; it will not bind elsewhere).
- [ ] Work the review queue from the keyboard: confirm, recode, personal, duplicate, split as needed. Automatic lines are a suggestion until you export; the packet is still a draft.
- [ ] `./br export harbor-oak-2026-09` writes `_Rec.xlsx`, a PDF summary, a GL CSV, and Ask-My-Accountant.csv under that batch's packet folder. Everything is labelled a draft and is not Boyd-signed.

## After the month

- [ ] `./br memory-backup --out backups/memory-2026-09.zip` (optionally `--client harbor-oak`). This saves learned payee memory only, not statements or packets.
- [ ] Keep the packet with the client's workpapers. If you exported the wrong batch, `./br undo-batch harbor-oak-2026-09 --yes` removes only that batch's run and packet. It does not touch `client.json`, the inbox, the prior GL, or payee memory.

## If something looks wrong

- A file that does not tie is listed as a problem: a line may be missing or misread. Do not force it.
- Lines at a cut, the last line of a file with no proven ending, personal charges, large items, and overlap copies stay in review on purpose.
- `./br stop` stops this desk only (its own pid file).
