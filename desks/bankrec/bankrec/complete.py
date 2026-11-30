"""Format-independent completeness proof.

A statement is fully read only if something outside the file's own syntax proves it.
The file looking well-formed is never enough. Not Boyd-signed.
"""
from datetime import date, timedelta
from collections import defaultdict


def claims_full_period(meta, acc, rows=None):
    """True when this file should be measured against the whole statement period.

    A mid-month export, or a file whose printed period is narrower than the client's
    period, is not expected to match a full-period keyed ending total. A file with
    no printed period that only covers last month through the first day of this one
    is an overlap export, not the month's statement.
    """
    per = meta.get("period")
    start, end = acc.get("period_start"), acc.get("period_end")
    if not start or not end:
        return not per
    if per:
        return per[0] <= start and per[1] >= end
    ds = []
    if rows:
        ds = sorted({t["date"] for t in rows if t.get("date")})
    if ds:
        last, first = ds[-1], ds[0]
        if last <= start and first < start:
            return False
        # a short early sliver of the month, with no header period, is not the full statement
        if (date.fromisoformat(end) - date.fromisoformat(last)).days > 7 and first <= start:
            return False
    return True


def apply_keyed_ending(meta, acc, begin, end, how, rows=None):
    """If the ending figure is still missing, use a statement total keyed in client.json.

    Only for a file that claims the full period. A mid-month export must not be
    compared to the month's ending balance. A following statement's opening
    (`next_opening`) is the same kind of external figure.
    """
    if end is not None:
        return begin, end, how
    if not claims_full_period(meta, acc, rows=rows):
        return begin, end, how
    if acc.get("statement_end") is not None:
        how = list(how) + ["ending balance from the client file (statement total keyed by the bookkeeper)"]
        return begin, acc["statement_end"], how
    if acc.get("next_opening") is not None:
        how = list(how) + ["ending balance from the next statement's opening (keyed in the client file)"]
        return begin, acc["next_opening"], how
    return begin, end, how


def external_end_figure(acc):
    """A bookkeeper-keyed ending or next-statement opening, if present."""
    if acc.get("statement_end") is not None:
        return acc["statement_end"], "statement total keyed by the bookkeeper"
    if acc.get("next_opening") is not None:
        return acc["next_opening"], "next statement opening keyed in the client file"
    return None, None


def _trustworthy_opening(later_sm):
    """True when the later file's beginning balance did not come only from its own last line."""
    if later_sm.get("damage") and later_sm.get("begin") is None:
        return False
    if later_sm.get("begin") is not None:  # printed header opening
        return True
    how = " ".join((later_sm.get("tie") or {}).get("how") or []).lower()
    if "running-balance column" in how and "client file" not in how and "keyed" not in how:
        return False
    return (later_sm.get("tie") or {}).get("begin") is not None


def next_opening_status(sm, rows, acc, later):
    """Use a later statement's opening (or a keyed next_opening) as proof of this file's ending.

    If beginning plus activity equals that opening, the file was fully read. If a later
    opening exists and the numbers disagree, that is evidence of a gap.
    """
    tie = sm.get("tie") or {}
    begin, act = tie.get("begin"), tie.get("activity")
    if begin is None or act is None:
        return None, None
    expect = begin + act if acc.get("kind") != "card" else begin - act
    this_end = (sm.get("period") or [None, None])[1]
    if not this_end:
        ds = _dates(rows)
        this_end = ds[-1] if ds else None
    # a keyed full-period ending (or next opening) that agrees is external proof; a disagreement is a gap
    if claims_full_period(sm, acc, rows):
        keyed, kwhy = external_end_figure(acc)
        if keyed is not None:
            if keyed == expect:
                return "proven", f"{kwhy} matches this file's ending"
            return "incomplete", f"{kwhy} does not match this file's ending"

    if not this_end or not claims_full_period(sm, acc, rows):
        return None, None
    mismatch = None
    for lm, lrows in later:
        lo = (lm.get("period") or [None, None])[0]
        if not lo:
            ds = _dates(lrows)
            lo = ds[0] if ds else None
        if not lo or lo < this_end:
            continue
        if not _trustworthy_opening(lm):
            continue
        lbegin = (lm.get("tie") or {}).get("begin")
        if lbegin is None:
            continue
        if lbegin == expect:
            return "proven", f"the next statement's opening balance ({lm['file']}) matches this file's ending"
        mismatch = (lm["file"], lbegin)
    if mismatch:
        return "incomplete", (f"the next statement ({mismatch[0]}) opens at a different figure "
                              "than this file's beginning plus activity")
    return None, None


def _dates(rows):
    return sorted({t["date"] for t in rows if t.get("date")})


def _span(rows, meta, fallback=None):
    ds = _dates(rows)
    lo = ds[0] if ds else None
    hi = ds[-1] if ds else None
    per = meta.get("period")
    if per:
        lo = min(lo or per[0], per[0])
        hi = max(hi or per[1], per[1])
    if fallback and (lo is None or hi is None):
        lo = lo or fallback[0]
        hi = hi or fallback[1]
    return lo, hi


def cadence_from_history(history_dates):
    """Usual spacing of this account, in days, from prior books. None if too thin to trust."""
    days = sorted({date.fromisoformat(d) for d in history_dates if d})
    if len(days) < 9:
        return None
    gaps = [(days[i] - days[i - 1]).days for i in range(1, len(days)) if (days[i] - days[i - 1]).days > 0]
    if len(gaps) < 8:
        return None
    gaps.sort()
    median = gaps[len(gaps) // 2]
    if median > 4:
        # a sparse account (weekly or rarer) cannot prove a month is complete from dates alone
        return None
    return {"median": median, "max": max(gaps), "n": len(gaps)}


def cadence_proof(rows, meta, acc, history_dates):
    """Return a proof string if date coverage reaches the statement end with no unusual gap.

    Requires a known period end (client file or a printed period) and a tight historical
    cadence. A failure against a known cadence and period end is evidence, not silence.
    Returns (status, how) where status is 'proven', 'incomplete', or None (unproven).
    """
    cad = cadence_from_history(history_dates)
    start, end = acc.get("period_start"), acc.get("period_end")
    per = meta.get("period")
    if per:
        start = start or per[0]
        end = end or per[1]
    if not start or not end or cad is None:
        return None, None
    if not claims_full_period(meta, acc, rows) and not (per and per[0] <= start and per[1] >= end):
        return None, None
    ds = [date.fromisoformat(d) for d in _dates(rows)]
    # a thin file (a handful of lines) cannot prove a month complete from dates, and cannot be
    # condemned either: a quiet account and a cut file look the same without a keyed or printed ending
    if len(ds) < 8:
        return None, None
    first, last = min(ds), max(ds)
    cap = max(2 * cad["median"], cad["max"])
    if (first - date.fromisoformat(start)).days > cap:
        return "incomplete", (f"the first line is {first.isoformat()}, more than this account's usual "
                              f"spacing after the period start {start}")
    if (date.fromisoformat(end) - last).days > cap:
        return "incomplete", (f"the last line is {last.isoformat()}, more than this account's usual "
                              f"spacing before the statement end {end}")
    ordered = sorted(ds)
    for a, b in zip(ordered, ordered[1:]):
        gap = (b - a).days
        if gap > cap:
            return "incomplete", (f"a {gap}-day gap between {a.isoformat()} and {b.isoformat()} is "
                                  f"longer than this account's usual spacing")
    return "proven", (f"date coverage reaches the statement end with no gap beyond this account's "
                      f"usual {cad['median']}-day spacing")


def overlap_status(meta, rows, acc, siblings):
    """Compare this file to an overlapping intact (already proven complete) file on the same account.

    siblings: list of (meta, rows) for proven-complete, undamaged files on the same account,
    not including this file.

    Returns (status, how) or (None, None) when no sibling covers the period.
    """
    lo, hi = _span(rows, meta)
    if lo is None or hi is None:
        return None, None
    mine = {(t["date"], t["amount"]) for t in rows if t.get("date") and t.get("amount") is not None}
    for sm, srows in siblings:
        slo, shi = _span(srows, sm)
        if slo is None or shi is None:
            continue
        # the sibling covers this file's span (or the whole client period)
        if not (slo <= lo and shi >= hi):
            continue
        other = {(t["date"], t["amount"]) for t in srows
                 if t.get("date") and t.get("amount") is not None and lo <= t["date"] <= hi}
        missing = other - mine
        if missing:
            return "incomplete", (f"an intact overlapping file ({sm['file']}) has {len(missing)} line"
                                  f"{'s' if len(missing) != 1 else ''} in this span that this file does not")
        if other:
            return "proven", f"the period is covered by an overlapping intact file ({sm['file']})"
    return None, None


def classify(statements, txns, accounts, client, problems):
    """Second pass: mark proven / unproven / incomplete-with-evidence. Mutates statements and problems.

    A file that already ties complete, is damaged, or is off-tie is left as it is (off-tie and
    damage are already evidence, and already listed). Files proven by overlap or cadence get
    tie['complete']=True. Files with evidence of a gap get a problem. The rest are unproven
    complete: posting is held later, and they are not listed as damage.
    """
    by_file_rows = defaultdict(list)
    for t in txns:
        by_file_rows[t["source"]].append(t)
    period = client.get("period") or [None, None]
    history = _history_dates(client)

    # first, files already proven by a tie stay proven
    for sm in statements:
        acc = accounts.get(sm["account"], {})
        sm.setdefault("completeness", {})
        if sm.get("damage"):
            sm["completeness"] = {"status": "damaged", "how": "the file itself reported a read problem"}
            continue
        if sm["tie"].get("complete"):
            sm["completeness"] = {"status": "proven", "how": "; ".join(sm["tie"].get("how") or []) or "the file ties"}
            continue
        if sm["tie"]["status"] == "off":
            sm["completeness"] = {"status": "incomplete",
                                  "how": f"the file does not tie out (off by {sm['tie'].get('diff')})"}
            continue
        sm["completeness"] = {"status": "pending"}

    proven = [sm for sm in statements if sm.get("completeness", {}).get("status") == "proven" and not sm.get("damage")]

    for sm in statements:
        if sm["completeness"].get("status") != "pending":
            continue
        acc = accounts.get(sm["account"], {})
        rows = by_file_rows.get(sm["file"], [])
        sibs = [(s, by_file_rows.get(s["file"], [])) for s in proven
                if s["account"] == sm["account"] and s["file"] != sm["file"]]
        st, how = overlap_status(sm, rows, acc, sibs)
        if st is None:
            later = [(s, by_file_rows.get(s["file"], [])) for s in statements
                     if s["account"] == sm["account"] and s["file"] != sm["file"]]
            st, how = next_opening_status(sm, rows, acc, later)
        if st is None:
            hist = history.get(sm["account"], [])
            st, how = cadence_proof(rows, sm, acc, hist)
        if st == "proven":
            sm["tie"]["complete"] = True
            if how and how not in (sm["tie"].get("how") or []):
                sm["tie"].setdefault("how", []).append(how)
            sm["completeness"] = {"status": "proven", "how": how}
            proven.append(sm)
        elif st == "incomplete":
            sm["completeness"] = {"status": "incomplete", "how": how}
            fname = sm["file"]
            problems.append({"file": fname, "problem": f"{fname} {how}",
                             "accounts": [sm["account"]], "partial": True})
        else:
            sm["completeness"] = {"status": "unproven",
                                  "how": "nothing outside the file proves it was fully read"}
            sm["unproven_complete"] = True


def _history_dates(client):
    """Dates per account id from the prior general ledger, if present."""
    import csv
    import os
    out = defaultdict(list)
    path = client.get("prior_gl")
    if not path or not os.path.exists(path):
        return out
    names = {a["id"]: a["id"] for a in client.get("accounts") or []}
    # also accept the account name in the Bank Account column
    for a in client.get("accounts") or []:
        names[a.get("name", "")] = a["id"]
        names[a.get("id", "")] = a["id"]
    try:
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                d = (row.get("Date") or row.get("date") or "").strip()
                acc = (row.get("Bank Account") or row.get("account") or row.get("Account") or "").strip()
                aid = names.get(acc)
                if d and aid:
                    out[aid].append(d)
    except (OSError, csv.Error):
        return out
    return out
