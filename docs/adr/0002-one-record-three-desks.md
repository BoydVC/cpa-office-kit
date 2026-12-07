# 0002. One client record, three desk views

## Status

Accepted.

## Law

A client is entered once. That save writes the shared list, Tax Intake's roster, 1099 Desk's client file, and Bank Rec Desk's client file, plus `tax/inbox`, `1099/inbox`, and `bank/inbox`.

An SSN must be in the 9XX range. An EIN must start with `98-`. Names on the do-not-use list are refused. The tax roster stores an SSN's last four digits, not the full number.

A loose file is sorted by what is inside it. A bank export with a misleading name is still a bank file. Reset will not wipe a directory this kit did not create.

When the kit runs the desks, 1099 Desk is called with `DESK_LABELS=rules` and Bank Rec Desk is called with `BANKREC_MODEL=0` and its runs pointed at the office. Those calls do not serve or stop the desks.

## Why

The office keeps one client list. The desks keep their own files. Mixing those, or letting a demo name look like a real taxpayer, is the failure this kit is built to prevent.
