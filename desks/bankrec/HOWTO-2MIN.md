# Bank Rec Desk in 2 minutes

Everything here is invented demo data, it's a draft, it's not Boyd-signed, and it isn't tax, accounting or legal advice.

1. **Start (0:00).** Run `./br demo`, then open http://127.0.0.1:4455. The demo office has three clients for October 2026, and each client has five statement files: PDF, QFX, XLSX and CSV, including one duplicate export.
2. **Tie-out (0:15).** Press `5`. Every statement should tie: beginning balance plus activity equals ending balance. If one doesn't, fix the import before you code anything. A file the desk could not read, or read only in part, is listed as a problem. On its account, only lines that balances prove (on days every damaged file covers) can code themselves. The rest wait for a person. A file with amounts recovered from the running balance is listed too, and those lines are in review. A cut, empty or tiny download is listed as 'statement not fully read'. An overdrawn balance is shown with a trailing minus when the statement prints it that way; if it is printed without a minus, the desk repairs the sign from the running column and lists a notice. A card payment matched to an intact paying account, or a line on a day a damaged export does not cover, can still code itself.
3. **Queue (0:30).** Press `1`. The queue lists only the lines that need a person, and each one shows a plain-English reason: possible personal, mixed card, out of range, new payee, one-sided transfer, possible duplicate, or a statement that has no external proof it was fully read. The header shows how many lines the desk coded on its own and an estimate of the time saved.
4. **Work it (0:45).** Use `j`/`k` or the arrow keys to move between lines. Then:
   - `Enter` accepts the suggestion.
   - `r` picks a different account (type to filter).
   - `p` marks a personal charge as owner draw.
   - `t` marks a transfer.
   - `s` splits a line across accounts.
   - `A` confirms every line from the same payee.
   - `u` undoes the last action.
   - `a` parks a line for the client and posts it to Ask My Accountant.
5. **Duplicates (1:20).** Press `4`. The two copies sit side by side. Press `d` to hold the extra copy or `n` to keep both. Nothing is ever deleted.
6. **Transfers (1:35).** Press `3`. Each pair shows both accounts and both dates, and one-sided transfers are flagged so you can ask the client.
7. **Packet (1:45).** Press `e`, or open the Packet tab with `6`. The desk writes `_Rec.xlsx`, `_Rec-Summary.pdf`, `_GL.csv` and `_Ask-My-Accountant.csv` to `runs/<batch>/packet/`. Every file is marked DRAFT, the GL balances, and held lines stay out of the GL. The Ask My Accountant sheet is a draft list of parked and unplaced lines; nothing is sent.
8. **New client.** From the home page, open New client, or run `./br new-client`, to write a `client.json` and an empty inbox (invented names; EINs start with 98-).
9. **Stop.** Run `./br stop`.

Press `?` in the desk to see every key.
