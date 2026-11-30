"""One plain-English sentence for why a line is in the review queue. Not Boyd-signed."""

ORDER = (
    "out_of_period", "duplicate", "recovered", "possible_personal", "mixed_account", "large",
    "out_of_range", "unmatched_transfer", "memory_conflict", "unproven_complete", "statement_unread", "no_payee",
    "near_cut", "last_unproven", "cut_shaped_amount", "overlap_memory", "unproven_auto", "cut_name", "typo_name", "unmatched", "sign", "zero",
)


def sentence(t):
    """A short reason a bookkeeper can read. Empty when the line already posted itself."""
    if t.get("status") == "auto":
        return ""
    flags = t.get("flags") or {}
    sugg = t.get("sugg") or {}
    parts = []
    if "out_of_period" in flags:
        parts.append("This date is outside the month you are reconciling, so it may already be on last month's books.")
    if t.get("dup_of") or "duplicate" in flags:
        parts.append("This looks like a second copy of another line (often an overlapping export). Keep one and mark the other a duplicate.")
    if "recovered" in flags or t.get("recovered"):
        parts.append("The amount did not read cleanly from the file; check it against the statement before posting.")
    if "possible_personal" in flags:
        parts.append("A word in the description often means a personal purchase. Confirm it is business, or mark it as owner draw.")
    if "mixed_account" in flags:
        parts.append("This is a mixed-use account (business and personal). Confirm this charge is for the business.")
    if "large" in flags:
        parts.append("The amount is at or above the review threshold, so a person should look at it.")
    if "out_of_range" in flags:
        parts.append("This amount is well above what this payee usually charges. Check it is the right vendor and the right total.")
    if "unmatched_transfer" in flags:
        parts.append("The line looks like a transfer or card payment, but there is no matching line on the client's other accounts in this batch.")
    if "memory_conflict" in flags:
        parts.append("Payee memory and the words on this line point to different accounts. Pick the right one.")
    if "unproven_complete" in flags:
        parts.append("This statement has no external proof it was fully read (it does not tie to a known ending, and no overlapping intact file or usual date pattern covers the period), so the line is held.")
    elif "statement_unread" in flags:
        parts.append("Another file for this account was missing, cut short, or damaged, so this line is held in case that file has a better copy.")
    if "no_payee" in flags:
        parts.append("The line is only bank wording (a deposit, check, or ATM) and does not name a payee, so it cannot code itself.")
    if "near_cut" in flags:
        parts.append("This line is at or next to a place the file was cut, so the amount or date may be wrong.")
    if "last_unproven" in flags:
        parts.append("This is the last line of a file that has no proven ending. A cut can leave a complete-looking last row, so it is held.")
    if "cut_shaped_amount" in flags:
        parts.append("Payee memory knows a larger amount for this vendor that this figure may have been cut short from. Check the statement.")
    if "overlap_memory" in flags:
        parts.append("This looks like a copy or an overlap export on an account that is damaged or unproven, so payee memory cannot post it on its own.")
    if "unproven_auto" in flags:
        parts.append("This line is on a damaged or unproven account and has no re-checkable proof it is a unique, complete-file line, so it cannot post itself.")
    if "cut_name" in flags:
        parts.append("The bank cut the merchant name short, so it might be a different business than the one in memory.")
    if "typo_name" in flags:
        parts.append("The name is one letter off a remembered payee. Confirm it is the same vendor.")
    if "unmatched" in flags:
        parts.append("This is a new payee the desk cannot place. Park it for Ask My Accountant, or pick an account.")
    if "sign" in flags:
        parts.append("The direction of this amount does not match what the wording or prior history would suggest.")
    if "zero" in flags:
        parts.append("This line is for $0.00. It may be a hold, an authorization, or a misread amount.")
    if not parts:
        src = sugg.get("source") or "none"
        if src in ("words", "model", "sign"):
            parts.append("The suggested account is only a guess from the wording. Confirm it before it posts.")
        elif src == "none":
            parts.append("The desk has no suggestion for this payee. Park it for Ask My Accountant, or pick an account.")
        elif src == "memory":
            parts.append("Payee memory has a suggestion, but it is not strong enough to post on its own (too few prior uses, or a close but not exact name).")
        else:
            parts.append("This line is waiting for a person to confirm.")
    return " ".join(parts)
