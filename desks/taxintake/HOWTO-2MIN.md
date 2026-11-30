# Tax Intake in 2 minutes

Everything runs on this computer. The desk listens on 127.0.0.1 only. No cloud calls, no model server.

1. Check the computer has what it needs (Python 3.11+, poppler-utils, the packages in requirements.txt):

       pip install -r requirements.txt     # once; no network needed after that

2. Build the invented demo office (8 households, 40 scans, photos and PDFs), read it and open the desk. This takes
   about 1 minute the first time:

       ./ti demo                 # then open http://127.0.0.1:4452/#/demo

3. Work the desk from the keyboard:
   - `1` Clients: each household against last year's list. `j`/`k` move, `Enter` opens one, `x` writes its
     files, `l` shows the missing-documents letter draft.
   - `2` Review: one doubtful value at a time, with the crop of the page. `Enter` accepts, `e` edits,
     `Alt+1`...`Alt+9` takes another value from the page, `b` blank, `s` skip.
   - `3` Documents: every file with its fields drawn on the page. A second copy of a form says so; `n` marks it
     "not a copy".
   - `4` Time saved: the estimate and the measured review time.
   - `?` lists every key.

4. Your own folder:

       ./ti run /path/to/scans --clients clients.json --batch smith-2025
       ./ti export smith-2025          # runs/smith-2025/exports/<Last>_<First>_2025_Intake.xlsx, _Organizer.pdf, letter drafts

   `clients.json` is your roster with last year's documents (see README, "Client roster").
   New scans in the folder? `./ti run ... --batch smith-2025 --again` re-reads it and keeps every review.
   A faxed form that cannot be read shows on its client as "here, unreadable", not "missing".
   On a fax only values a cross-check confirms are accepted without you (a W-2 tax equal to 6.2% or 1.45% of
   the wages to the cent); every other fax value comes to Review.
   A multi-page fax TIFF is read page by page; a cover sheet in front of the form is fine.
   A page scanned sideways or upside down is turned before it is read.
   A phone scanner app's black-and-white PDF is read like a scan, not capped like a fax.
   Labels that only name a role ("From (issuer)", "To (staff member)", "Payer:") are never taken as a name.
   A box number printed beside an amount ("#4" in a tile corner, a Box column) ties the amount to its box;
   Review shows "box number marker beside the amount" as the reason when that let a value through.
   A numbered table ("No. 4 | label | amount", or a column of row numbers) and "4) label" panels tie each amount
   to its box the same way.
   A cover sheet or letter in front of a form is fine: the pages after it are read on their own, and a page that
   carries a TIN or amounts is never filed as a sure "not a form" (it comes to Review as a type question).
   A form in the folder whose recipient name or SSN is not the client's is flagged as a stranger's form. It comes
   to Review and never counts toward that client's checklist.
   The official IRS layouts are read as printed: split first- and last-name boxes are joined, and the e-file logo
   and OMB block are ignored.
   On the official IRS forms each value is also read in its own printed box (both copies on a W-2 page). When the
   box and the label reading disagree, or the two copies differ, the value comes to Review with both readings.
   The 1095-C line-14 offer code (1A-1U) is read under "All 12 months".
   A combined brokerage statement (1099-DIV, 1099-INT and 1099-B sections in one file) becomes one document per
   form, each checked off on the client's list; a summary table's Total row gives the 1099-B proceeds and cost basis.
   The payer name is read from the statement's letterhead and shared by all its sections. A section whose payer
   could not be read takes the other sections' payer (to Review if unsure). A payer that is only half read fills
   the one open item of that form type on the client's list, marked "payer name not readable".
   To have a payer found by its TIN, add `"payer_tin"` to that client's `prior_year` items in clients.json.
   On a phone photo, one amount claimed by two boxes, or W-2 wages that do not fit Medicare wages, comes to Review.
   A fax whose name or SSN is smudged is filed under the one client it fits as a guess (Review shows "guess").
   A form whose code is readable but whose wording is unfamiliar comes to Review as a type question: `Enter`
   confirms the type read, `Alt+1`...`Alt+9` picks another.

5. Stop the desk with `./ti stop`. It stops only the server it started (pid file /tmp/taxintake-4452.pid).

Firm name, the auto-accept threshold and the minutes behind the time-saved number are in `config/intake.toml`.
Run the tests with `./ti test`.
