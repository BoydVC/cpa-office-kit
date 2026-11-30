# 1099 Desk in 2 minutes

Python 3.11+, with what the box already has (RapidOCR, pypdf, ReportLab, openpyxl, poppler-utils). Offline.

```bash
cd desks/1099

./n9 demo          # ~5-8 min on the box: invents two client businesses of Marlowe Creek Tax Books, reads their W-9s, imports
                   # their payment lists -> batches demo-c1, demo-c2
./n9 serve         # open http://127.0.0.1:4454/
```

In the desk:

1. **Queue** shows only doubtful or incomplete vendors. Read the flags on the right (each cites its rule), look at the
   W-9 image, then press `a` to approve, `f` to fix, `s` to skip. `j`/`k` move.
2. **Vendors** (`2`) lists every vendor with the desk's call: draft form, no form, or hold.
3. **Totals** (`4`) has the control totals and the calendar facts (recipient copies due Feb 1, 2027 for tax year
   2026, because Jan 31 is a Sunday).
4. Press `e` to write the drafts, then **Drafts** (`5`) to download: DRAFT-stamped 1099-NEC/MISC pages, the
   `_1099.xlsx` workbook, and W-9 request letters.

Your own office: `./n9 run --inbox W9_FOLDER --payments payments.xlsx --client client.json --batch acme`.
W-9s can be fillable PDFs, printed PDFs, scans, faxes (PDF/TIFF) or phone photos (JPEG/HEIC). The payment list is CSV
or XLSX with a vendor and amount column at least.

Nothing is filed or sent. Check every draft against the IRS instructions and your tax software.

Command line only:

```bash
./n9 queue demo-c1
./n9 review demo-c1 V004 approve
./n9 export demo-c1
./n9 test
```
