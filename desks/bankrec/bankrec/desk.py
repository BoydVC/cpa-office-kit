"""A batch: one client's statements for one period, read, matched, coded and tied out. State lives in runs/<batch>/."""
import json
import os
import re
import time
from datetime import date, timedelta

from bankrec import chart as chartmod, coder, complete as completeness, importers, match, memory, payee, proof, reasons, rules

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.environ.get("BANKREC_RUNS", os.path.join(HERE, "runs"))
CLIENTS = os.environ.get("BANKREC_CLIENTS", os.path.join(HERE, "clients"))


def batch_dir(batch):
    return os.path.join(RUNS, batch)


def load_client(path):
    c = json.load(open(path))
    base = os.path.dirname(os.path.abspath(path))
    for k in ("chart", "prior_gl"):
        if c.get(k) and not os.path.isabs(c[k]):
            c[k] = os.path.join(base, c[k])
    return c


def client_memory(c, chart):
    mem = memory.Memory()
    if c.get("prior_gl") and os.path.exists(c["prior_gl"]):
        memory.learn_prior_gl(mem, c["prior_gl"], chart, bank_codes={a["gl"] for a in c["accounts"]})
    learned = os.path.join(CLIENTS, c["id"], "learned.json")
    if os.path.exists(learned):
        for row in json.load(open(learned)):
            mem.add(row["desc"], row["code"], row["amount"], personal=row.get("personal", False))
    return mem


def resolve_account(meta, accounts):
    for key in ("last4", "acct_hint"):
        v = meta.get(key)
        if v:
            hits = [a for a in accounts if a.get("last4") == v]
            if len(hits) == 1:
                return hits[0]
    low = meta["file"].lower()
    hits = [a for a in accounts if a["id"].lower() in low]
    return hits[0] if len(hits) == 1 else None


def unread_accounts(path, accounts):
    """Which accounts an unreadable file probably belongs to: a last four in its name, else in its text. When no
    account can be named, every account is held, because a missing statement could belong to any of them."""
    name = os.path.basename(path)
    hits = [a["id"] for a in accounts if a.get("last4") and re.search(rf"(?<!\d){a['last4']}(?!\d)", name)]
    if not hits:
        try:
            text = importers.pdf_text(path) if path.lower().endswith(".pdf") else open(path, "rb").read(65536).decode("latin-1")
        except Exception:
            text = ""
        hits = [a["id"] for a in accounts if a.get("last4") and re.search(
            rf"(?:[x*#]{{2,}}\s*|ending\s+(?:in\s+)?|number[:\s]+){a['last4']}(?!\d)", text, re.I)]
    return hits or [a["id"] for a in accounts]


def rows_bal(rows):
    return any(t["balance"] is not None for t in rows)


def tie_out(meta, rows, acc):
    """Statement tie-out: beginning + activity = ending (bank), or owed + charges - payments = owed (card)."""
    act = sum(t["amount"] for t in rows)
    begin, end, how = meta.get("begin"), meta.get("end"), []
    printed = begin is not None, end is not None  # figures the file prints, before anything is derived from its lines
    if begin is None or end is None:
        bals = [t for t in rows if t["balance"] is not None]
        if bals and len(bals) == len(rows):
            ordered = sorted(rows, key=lambda t: t["line"])
            def _steps_agree(seq):
                return all(seq[i]["balance"] - seq[i - 1]["balance"] == seq[i]["amount"]
                           for i in range(1, len(seq)))
            fwd, rev = _steps_agree(ordered), _steps_agree(ordered[::-1])
            if rev and not fwd:
                # a newest-first running column: only flip when the reverse actually agrees
                ordered = ordered[::-1]
            elif not fwd and not rev:
                # mid-file break (an unsigned overdraft, a missing line): use date order so
                # begin and end come from the first and last days, not a blind reverse
                if ordered and ordered[0]["date"] > ordered[-1]["date"]:
                    ordered = ordered[::-1]
            sign = -1 if acc["kind"] == "card" else 1
            if begin is None:
                begin = ordered[0]["balance"] - sign * ordered[0]["amount"]
                how.append("beginning balance from the running-balance column")
            if end is None:
                end = ordered[-1]["balance"]
                how.append("ending balance from the running-balance column")
    if begin is None and acc.get("opening") is not None and (
            not meta.get("period") or meta["period"][0] <= acc.get("period_start", "9999")):
        # a printed period is not required: a balance-less card export with no header period still takes
        # last period's ending balance from the client file, then a keyed statement_end below
        begin = acc["opening"]
        how.append("beginning balance from last period's ending balance (client file)")
    if end is None and begin is None and not rows_bal(rows) and acc.get("statement_end") is not None \
            and acc.get("opening") is not None:
        # kept for the case opening was not applied above (no opening yet); apply_keyed_ending also covers it
        begin, end = acc["opening"], acc["statement_end"]
        how.append("beginning and ending balance from the client file (statement total keyed by the bookkeeper)")
    begin, end, how = completeness.apply_keyed_ending(meta, acc, begin, end, how, rows=rows)
    # a beginning or ending that agrees with a figure on the client file (opening, keyed
    # statement total, or next statement opening) is external proof, even if the same
    # number was also read from the running-balance column
    opening_ok = acc.get("opening") is not None and begin == acc.get("opening")
    anchored_begin = printed[0] or "client file" in " ".join(how) or opening_ok
    keyed_end = acc.get("statement_end") if acc.get("statement_end") is not None else acc.get("next_opening")
    anchored_end = printed[1] or (keyed_end is not None and end == keyed_end)
    if begin is None or end is None:
        return {"file": meta["file"], "account": acc["id"], "begin": begin, "end": end, "activity": act,
                "status": "no_balances", "diff": None, "how": how or ["the file gives no beginning or ending balance"]}
    expect = begin + act if acc["kind"] != "card" else begin - act
    diff = end - expect
    if diff and end > 0 and expect == -end and acc["kind"] != "card":
        last = max((t for t in rows if t["balance"] is not None), key=lambda t: (t["date"], t["line"]), default=None)
        if last is not None and last["balance"] == -end:  # an overdrawn ending balance printed without its minus
            end, diff = -end, 0
            how.append("ending balance read as overdrawn: the running balance column agrees")
    status = "ties" if diff == 0 else "off"
    # complete: the file ties between this period's opening (last period's end) and an ending figure that did not
    # come from the file's own last line, so it holds every line of the period, exactly
    is_complete = status == "ties" and bool(anchored_begin) and bool(anchored_end)
    return {"file": meta["file"], "account": acc["id"], "begin": begin, "end": end, "activity": act,
            "status": status, "diff": diff, "how": how, "complete": is_complete}


def vouched_dates(meta, rows, tie, kind="bank"):
    """The dates on which this file's own lines are proven complete and correct, as a set of ISO dates, or None for
    every line. A statement that ties and read cleanly vouches for all its lines. A damaged or untied file with a
    running balance vouches for the days inside each unbroken stretch where every balance step equals the line's
    amount: no line can be missing or misread there. The days at a break (where a line was lost, cut or misread)
    are not vouched, and neither is anything outside the stretches."""
    if tie["status"] == "ties" and not meta.get("damage"):
        return None
    seq = sorted(rows, key=lambda t: t["line"])
    if len(seq) < 3 or any(t["balance"] is None for t in seq):
        return set()
    if seq[0]["date"] > seq[-1]["date"]:
        seq = seq[::-1]
    steps = [seq[k]["balance"] - seq[k - 1]["balance"] for k in range(1, len(seq))]
    # the direction is fixed by the account, never fitted to the file: a bank balance rises with money in, a card's
    # owed balance falls with it (a file whose signs were all read backwards must not agree with itself)
    s = 1 if kind != "card" else -1
    ok = [st == s * seq[k + 1]["amount"] for k, st in enumerate(steps)]  # ok[k]: seq[k] -> seq[k+1] agrees
    begin, end = meta.get("begin"), meta.get("end")
    out, k = set(), 0
    while k < len(seq):
        j = k
        while j < len(ok) and ok[j]:
            j += 1
        run = seq[k:j + 1]  # seq[k..j] linked by agreeing steps
        if len(run) >= 2:
            lo, hi = run[0]["date"], run[-1]["date"]
            first_ok = k == 0 and begin is not None and seq[0]["balance"] - begin == s * seq[0]["amount"]
            last_ok = j == len(seq) - 1 and end is not None and seq[-1]["balance"] == end and not meta.get("damage")
            mine = {t["date"] for t in run
                    if lo < t["date"] < hi or (t["date"] == lo and first_ok) or (t["date"] == hi and last_ok)}
            # a date shared with a line outside the run may hide a lost line on that day
            # a line whose sign came only from the balance step proves nothing (a balance printed without its
            # minus would agree with a backwards line), so its day is not vouched
            out |= mine - {t["date"] for t in seq[:k] + seq[j + 1:]} - {t["date"] for t in run if t.get("sign_by_balance")}
        k = j + 1
    return out


def build(batch, client_path, files, chart_path=None):
    c = load_client(client_path)
    chart = chartmod.load(chart_path or c.get("chart"))
    R = rules.load()
    accounts = {a["id"]: dict(a, period_start=c["period"][0], period_end=c["period"][1]) for a in c["accounts"]}
    txns, statements, problems = [], [], []
    for f in sorted(files):
        if os.path.basename(f).startswith(".") or os.path.basename(f).lower() in OS_JUNK:
            problems.append({"file": os.path.basename(f), "accounts": [], "notice": True,
                             "problem": f"{os.path.basename(f)}: skipped (a system file, not a statement)"})
            continue
        try:
            meta, rows = importers.read_any(f)
            acc = resolve_account(meta, list(accounts.values()))
            if acc is None:
                problems.append({"file": os.path.basename(f), "problem": "could not tell which account this file is"
                                 f" (last four {meta.get('last4') or meta.get('acct_hint') or 'not found'})"})
                problems[-1]["accounts"] = [a["id"] for a in accounts.values()]
                continue
            if meta["format"] in ("csv", "xlsx", "pdf"):  # read again knowing the account kind (card signs)
                meta, rows = importers.read_any(f, kind=acc["kind"])
        except importers.ImportProblem as e:
            problems.append({"file": os.path.basename(f), "problem": str(e)})
            problems[-1]["accounts"] = unread_accounts(f, list(accounts.values()))
            continue
        except Exception as e:  # a damaged file must not stop the batch
            problems.append({"file": os.path.basename(f), "problem": f"could not read: {type(e).__name__}: {e}"})
            problems[-1]["accounts"] = unread_accounts(f, list(accounts.values()))
            continue
        if any(s["file"] == meta["file"] for s in statements):  # same name in two folders: keep the copies apart
            meta["file"] = f"{os.path.basename(os.path.dirname(f))}/{meta['file']}"
            for t in rows:
                t["source"] = meta["file"]
        for t in rows:
            t["account"] = acc["id"]
            t["id"] = f"T{len(txns) + 1:04d}"
            txns.append(t)
        m = dict(meta)
        m.pop("path", None)
        m["account"] = acc["id"]
        m["rows"] = len(rows)
        m["tie"] = tie_out(meta, rows, acc)
        hold = None  # a file that read only in part holds its account, like a file that did not read at all
        if meta.get("damage"):
            hold = f"read only in part ({len(meta['damage'])} problem{'s' * (len(meta['damage']) > 1)}: {meta['damage'][0]})"
        elif m["tie"]["status"] == "off":
            hold = f"does not tie out (off by ${abs(m['tie']['diff']) / 100:,.2f}): a line may be missing or misread"
        elif not rows and not (meta.get("begin") is not None and meta.get("begin") == meta.get("end")):
            hold = "read, but no lines were found in it"
        v = vouched_dates(meta, rows, m["tie"], acc["kind"])
        m["vouch"] = None if v is None else sorted(v)
        if hold:
            problems.append({"file": os.path.basename(f), "problem": f"{os.path.basename(f)} {hold}",
                             "accounts": [acc["id"]], "partial": True})
        notices = list(meta.get("notices", [])) + [
            {"kind": "repaired", "where": "ending balance", "what": h} for h in m["tie"]["how"] if "overdrawn" in h]
        if notices and not hold:
            # round 11: anything a reader recovered, repaired or guessed is named, even when the file ties and the
            # account is not held (pass 8 B22: a file with recovered amounts went unnamed)
            problems.append({"file": os.path.basename(f), "accounts": [], "notice": True, "events": notices,
                             "problem": f"{os.path.basename(f)}: {len(notices)} thing{'s' * (len(notices) > 1)} to check - "
                                        + "; ".join(f"{e['kind']} {e['where']}: {e['what']}" for e in notices[:4])
                                        + (" ..." if len(notices) > 4 else "")})
        elif notices:
            problems[-1]["events"] = notices
        # a statement that ties proves its signs; otherwise a guessed sign stays unverified and cannot auto-post
        verified = m["tie"]["status"] == "ties" or meta.get("sign_basis") != "inferred"
        # a field-length cap: the longest description length, shared by several lines; lines at it were cut
        lens = [len(t["desc"]) for t in rows]
        cap = max(lens, default=0)
        is_cap = cap >= 24 and lens.count(cap) >= 3
        for t in rows:
            t["sign_verified"] = verified
            t["cut"] = is_cap and len(t["desc"]) == cap
        statements.append(m)
    # format-independent completeness: syntax-clean is not enough; overlap and cadence can still prove
    # (or give evidence of a silent cut). Runs after every file is read so siblings are visible.
    completeness.classify(statements, txns, accounts, c, problems)
    mem = client_memory(c, chart)
    mem.build([t["desc"] for t in txns])
    state = {"batch": batch, "client": c, "chart": chart.as_list(), "chart_name": chart.name, "statements": statements,
             "problems": problems, "txns": txns, "log": [], "created": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
             "draft_label": __import__("bankrec").DRAFT_LABEL}
    analyse(state, chart, mem, R)
    save(state)
    return state



CUT_DAMAGE = ("not fully read", "last line", "cut short", "mid-row", "mid-tag", "quoted cell",
              "line break", "stopped early", "part-way", "ends mid")


def _cut_line_numbers(damage):
    """Row/line numbers named in *cut-like* damage notes (a mid-line cut, a last line
    that was not fully read). A bad cell in the middle of an otherwise complete file
    is not a cut and does not hold the rows on either side."""
    out = set()
    for d in damage or []:
        dl = str(d).lower()
        if not any(w in dl for w in CUT_DAMAGE):
            continue
        m = re.search(r"\b(?:row|line)\s+(\d+)", dl)
        if m:
            out.add(int(m.group(1)))
    return out


def _is_cut_damage(damage):
    blob = " ".join(damage or []).lower()
    return any(w in blob for w in CUT_DAMAGE)


def _file_rows(txns, source):
    rows = [t for t in txns if t.get("source") == source]
    rows.sort(key=lambda t: (t.get("line") is None, t.get("line") or 0, t.get("date") or "", t.get("id") or ""))
    return rows


def has_proven_ending(sm):
    """True when the file has an ending figure proved from outside its own last line,
    or it ties and is not damaged. A later statement's opening, a keyed ending, an
    overlap, or a cadence proof all count. A damaged file does not.
    """
    if not sm or sm.get("damage"):
        return False
    if (sm.get("tie") or {}).get("complete"):
        return True
    if (sm.get("completeness") or {}).get("status") == "proven":
        return True
    # a running-balance or printed tie still counts as a proven ending even when the
    # file is otherwise unproven complete; that last row is not held as a silent cut
    return (sm.get("tie") or {}).get("status") == "ties"



def near_or_last_unproven(t, sm, file_rows):
    """True when this line must not auto-post: it sits in or next to a detected cut, or
    it is the last line of a file that has no proven ending."""
    if not sm or not file_rows:
        return False, None
    last = file_rows[-1]
    is_last = t["id"] == last["id"]
    named = _cut_line_numbers(sm.get("damage"))
    ln = t.get("line")
    if named and ln is not None and any(abs(ln - n) <= 1 for n in named):
        return True, "near_cut"
    if _is_cut_damage(sm.get("damage")) and is_last:
        return True, "near_cut"
    # the imported row immediately before a named last-line cut is adjacent to that cut
    if named and len(file_rows) >= 2 and t["id"] == file_rows[-2]["id"]:
        last_ln = last.get("line")
        if last_ln is not None and any(abs(last_ln - n) <= 1 for n in named):
            return True, "near_cut"
    if is_last and not has_proven_ending(sm):
        return True, "last_unproven"
    return False, None


def is_overlap_or_copy(t, sm, acc, hold_files, statements=None):
    """A second copy (dup_of), or a row from an overlap/export file when a sibling
    statement on the account is damaged or unread. The original on a tying undamaged
    statement is not a copy. The original on a damaged statement (has_twin) is not a
    copy, except when this file itself is damaged or is an export/overlap and a
    sibling tying undamaged statement exists: then this row is the copy, even if
    find_duplicates labelled it the original (has_twin). Same-day legit repeats can
    make the shorter-file swap refuse to flip, which used to let the export auto."""
    if t.get("dup_of") or (t.get("flags") or {}).get("duplicate"):
        return True
    if sm and (sm.get("tie") or {}).get("status") == "ties" and not sm.get("damage"):
        return False
    name = (t.get("source") or "").lower()
    intact_sib = False
    for s in statements or []:
        if s.get("account") != t.get("account") or s.get("file") == t.get("source"):
            continue
        if (s.get("tie") or {}).get("status") == "ties" and not s.get("damage"):
            intact_sib = True
            break
    if intact_sib:
        if sm and (sm.get("damage") or sm.get("unproven_complete")):
            return True
        if "export" in name or "overlap" in name:
            return True
    siblings = {f for f in (hold_files.get(t.get("account")) or set()) if f != t.get("source")}
    if not siblings:
        return False
    # a sibling is damaged or unread: this file is an overlap unless it is itself a full-period statement
    if sm and sm.get("period") and completeness.claims_full_period(sm, acc):
        return False
    return True


def analyse(state, chart, mem, R):
    txns = state["txns"]
    accounts = {a["id"]: dict(a) for a in state["client"]["accounts"]}
    by_id = {t["id"]: t for t in txns}
    for t in txns:
        t["flags"] = {}
        t.pop("dup_of", None)
        t.pop("dup_kind", None)
    dups = match.find_duplicates(txns, R)
    copies = {tid for tid, _, kind, _ in dups if kind in ("two_files", "same_bank_id")}
    p0, p1 = state["client"]["period"]
    outside = {t["id"] for t in txns if not (p0 <= t["date"] <= p1)}
    by_file = {sm["file"]: sm for sm in state.get("statements") or []}
    # a row at a cut, the last row of a file with no proven ending, or a recovered amount must not
    # take a transfer partner: the amount or date may be a remnant of a cut line
    cut_hold = set()
    for t in txns:
        if t.get("recovered"):
            cut_hold.add(t["id"])
            continue
        sm = by_file.get(t.get("source"))
        hold, _ = near_or_last_unproven(t, sm, _file_rows(txns, t["source"]))
        if hold:
            cut_hold.add(t["id"])
    # a second copy of a line (an overlapping export) must not take the original's transfer partner, and a line
    # dated outside the period (last month's books already hold it) must not take this month's
    pairs = match.find_transfers(
        [t for t in txns if t["id"] not in copies | outside | cut_hold], list(accounts.values()), R)
    pair_of = {}
    for p in pairs:
        pair_of[p["out"]] = p
        pair_of[p["in"]] = p
    for tid, twin, kind, why in dups:
        t = by_id[tid]
        t["dup_of"], t["dup_kind"] = twin, kind
        t["flags"]["duplicate"] = f"possible duplicate of {twin}: {why}"
        by_id[twin].setdefault("flags", {})["has_twin"] = f"{tid} may be a second copy of this line"
    held = {}
    for p in state.get("problems", []):
        for a in p.get("accounts", []):
            held.setdefault(a, (p["file"], "was read only in part" if p.get("partial") else "could not be read"))
    # an unproven-complete file holds posting on its account, but was not listed as damage
    for sm in state.get("statements", []):
        if sm.get("unproven_complete"):
            held.setdefault(sm["account"], (sm["file"],
                                            "has no external proof it was fully read (it is not listed as damaged)"))
    complete = {sm["file"] for sm in state.get("statements", []) if sm["tie"].get("complete") and not sm.get("damage")}
    vouch = {}
    for sm in state.get("statements", []):
        if "vouch" in sm:  # a batch built before round 10 has no vouch record: nothing is vouched
            vouch[sm["file"]] = None if sm["vouch"] is None else set(sm["vouch"])

    state_acc = {sm["file"]: sm["account"] for sm in state.get("statements", [])}
    by_file = {sm["file"]: sm for sm in state.get("statements", [])}
    hold_files = {}
    for p in state.get("problems", []):
        for a in p.get("accounts") or []:
            hold_files.setdefault(a, set()).add(p["file"])

    def proves(f, day):
        v = vouch.get(f, set())  # a file the desk could not read proves nothing
        return v is None or day in v

    TRAILING = ("not fully read", "last line", "cut short", "mid-row", "mid-tag", "quoted cell", "line break",
                "stopped early")

    def dates_held_by(f):
        """Dates this damaged or unread file still forbids unproven lines on. None means every date (an unread
        file, or one that does not tie, may hide a line on any day). A file we did read only holds dates inside
        its own period (or the span of its lines): a mid-month export that was cut cannot hide a line in the rest
        of the month, when an intact statement covers those later days."""
        sm = by_file.get(f)
        if sm is None:
            return None
        if sm["tie"]["status"] == "off" and not sm.get("damage"):
            return None
        v = vouch.get(f, set())
        if v is None:
            return set()
        rows = [t for t in txns if t["source"] == f]
        lo = min((t["date"] for t in rows), default=None)
        hi = max((t["date"] for t in rows), default=None)
        per = sm.get("period")
        if per:
            lo = min(lo or per[0], per[0])
            hi = max(hi or per[1], per[1])
        dmg = " ".join(sm.get("damage") or []).lower()
        if any(w in dmg for w in TRAILING) and per:
            hi = max(hi or per[1], per[1])
        if lo is None or hi is None:
            return None
        out, d = set(), date.fromisoformat(lo)
        last = date.fromisoformat(hi)
        while d <= last:
            iso = d.isoformat()
            if v and iso not in v:
                out.add(iso)
            elif not v:
                out.add(iso)
            d += timedelta(days=1)
        return out

    def independently_proven(t):
        """The line's own file proves it under the existing complete-file and vouch rules, without using a partner
        and without the narrowed sibling range: a proof source must stand on its own. A line whose sign was read
        from the running-balance column is still proof when that file is complete and ties: the tie confirms the
        signs. A recovered amount is never proof."""
        if t.get("recovered"):
            return False
        if t["source"] in complete and t["account"] == state_acc.get(t["source"]):
            return True
        if t.get("sign_by_balance"):
            return False
        if not proves(t["source"], t["date"]):
            return False
        return all(proves(f, t["date"]) for f in hold_files.get(t["account"], ()))

    def own_row_intact(t):
        """True when this line was fully read from a file that is damaged in some *other* place (a later cut,
        or bad rows that are not this one). The date and amount came off the page; the row is not recovered
        or cut. This does not prove a line on any other file."""
        if t.get("recovered"):
            return False
        if not t.get("date") or t.get("amount") is None:
            return False
        sm = by_file.get(t["source"])
        if sm is None or not sm.get("damage"):
            return False
        ln = t.get("line")
        for d in sm["damage"]:
            dl = d.lower()
            m = re.search(r"\b(?:row|line)\s+(\d+)", dl)
            if m and ln is not None and int(m.group(1)) == ln:
                return False
        return True

    def pair_proven(t):
        """A line on a held account is proven by an intact overlapping source when it is a confident transfer
        pair (both sides carry transfer wording) and the other side is independently proven by its own file.
        A one-sided or weak pair is not enough. The other side is never proven by this rule (no mutual bootstrap)."""
        pr = pair_of.get(t["id"])
        if not pr or not pr.get("auto"):
            return False
        if t.get("recovered"):
            return False
        oid = pr["in"] if pr["out"] == t["id"] else pr["out"]
        other = by_id.get(oid)
        if other is None or other.get("recovered"):
            return False
        return independently_proven(other)

    def bank_proves_card_payment(t):
        """An independently proven bank line for the opposite amount, with card-payment wording or the
        card's name or last four digits, proves this card payment line. Copies, recovered amounts,
        and cut-shaped rows are not proved this way."""
        if t.get("recovered") or t.get("dup_of") or "duplicate" in (t.get("flags") or {}):
            return False
        acc = accounts.get(t["account"]) or {}
        if acc.get("kind") != "card":
            return False
        if not match.is_transfer_words(t, R):
            return False
        maxd = R["transfers"]["max_days"]
        last4 = str(acc.get("last4") or "")
        name = (acc.get("name") or "").upper()
        for o in txns:
            if o["id"] == t["id"] or o.get("recovered") or o.get("dup_of"):
                continue
            oacc = accounts.get(o["account"]) or {}
            if oacc.get("kind") != "bank" or o["amount"] != -t["amount"]:
                continue
            try:
                gap = abs((date.fromisoformat(o["date"]) - date.fromisoformat(t["date"])).days)
            except ValueError:
                continue
            if gap > maxd or not independently_proven(o):
                continue
            text = f"{o.get('desc') or ''} {o.get('memo') or ''}"
            if match.is_transfer_words(o, R) or (last4 and last4 in text) or (
                    name and name.split()[0] and name.split()[0] in text.upper()):
                return True
        return False

    def sibling_allows(t):
        for f in hold_files.get(t["account"], ()):
            if f == t["source"]:
                continue
            blocked = dates_held_by(f)
            if blocked is None or t["date"] in blocked:
                if not proves(f, t["date"]):
                    return False
        return True

    def vouched(t):
        """A line on a held account still posts when its own statement proves it (the statement read cleanly and
        ties, or the line sits inside an unbroken run of agreeing running-balance steps) AND every damaged or unread
        file on the account was read in full on that day, or does not cover that day (a mid-month export's damage
        cannot hide a later line on an intact statement). Otherwise the line could be a copy of a line the damaged
        file lost, and the duplicate check could not see it (found by the pass 8 dev smoke: an export overlapping a
        statement the desk could not read). A confident transfer pair on an independently proven other account is
        also proof: the other account's intact file is an overlapping source for the same movement of money.
        A row fully read from a damaged file (the damage is a later cut or other rows) may also post: it is
        not a hidden copy of a line the file lost."""
        if t["source"] in complete and t["account"] == state_acc.get(t["source"]):
            # round 11: a file proven complete for the period holds every line of it: another damaged or unread
            # file on the account can only hold copies (never posted, being unread) or lines the duplicate check sees
            return True
        if proves(t["source"], t["date"]) and sibling_allows(t):
            return True
        if pair_proven(t):
            return True
        if bank_proves_card_payment(t):
            return True
        # a row the desk fully read from a damaged file is not a hidden copy of a lost line: it is the line.
        # A sibling export still cannot use this path (the pass 8 hole). Recovered or cut rows cannot.
        return own_row_intact(t)

    # a card payment on an intact bank account is a transfer pair even if find_transfers missed it
    # (one-sided wording that still names the card). Copies and already-paired lines are left alone.
    for t in txns:
        if t["id"] in pair_of or t["id"] in copies or t["id"] in outside or t["id"] in cut_hold:
            continue
        if not bank_proves_card_payment(t):
            continue
        acc = accounts.get(t["account"]) or {}
        last4 = str(acc.get("last4") or "")
        name = (acc.get("name") or "").upper()
        maxd = R["transfers"]["max_days"]
        for o in txns:
            if o["id"] in pair_of or o["id"] in copies or o["id"] in cut_hold or o.get("recovered") or o.get("dup_of"):
                continue
            oacc = accounts.get(o["account"]) or {}
            if oacc.get("kind") != "bank" or o["amount"] != -t["amount"]:
                continue
            try:
                gap = abs((date.fromisoformat(o["date"]) - date.fromisoformat(t["date"])).days)
            except ValueError:
                continue
            if gap > maxd or not independently_proven(o):
                continue
            text = f"{o.get('desc') or ''} {o.get('memo') or ''}"
            if not (match.is_transfer_words(o, R) or (last4 and last4 in text) or (
                    name and name.split()[0] and name.split()[0] in text.upper())):
                continue
            out, inn = (o["id"], t["id"]) if o["amount"] < 0 else (t["id"], o["id"])
            pr = {"out": out, "in": inn, "gap": gap, "words": 2, "auto": True}
            pairs.append(pr)
            pair_of[t["id"]] = pr
            pair_of[o["id"]] = pr
            break

    ctx = {"chart": chart, "mem": mem, "R": R, "accounts": accounts, "pair_of": pair_of, "by_id": by_id}
    for t in txns:
        t["key"] = mem.key(t["desc"])
        coder.code_one(t, ctx)
        if t.get("recovered"):
            t["flags"]["recovered"] = f"the file's amount did not read: {t['recovered']}"
            t["status"] = "review"
        if t["id"] in outside:
            t["flags"]["out_of_period"] = (f"dated {t['date']}, outside {p0} to {p1}: another period's books may "
                                           "already hold this line")
            t["status"] = "review"
        sm = by_file.get(t["source"])
        acc = accounts.get(t["account"]) or {}
        if "period_start" not in acc and state["client"].get("period"):
            acc = dict(acc, period_start=state["client"]["period"][0], period_end=state["client"]["period"][1])
        hold_cut, cut_why = near_or_last_unproven(t, sm, _file_rows(txns, t["source"]))
        if hold_cut and t.get("status") == "auto":
            t["status"] = "review"
            if cut_why == "near_cut":
                t["flags"]["near_cut"] = ("this line is at or next to a place the file was cut, "
                                          "so the amount or date may be wrong")
            else:
                t["flags"]["last_unproven"] = ("this is the last line of a file that has no proven ending; "
                                               "a silent cut can look like a complete row")
        # on a damaged or unproven-complete account, overlap/export copies never post from memory alone
        if t["account"] in held and t.get("status") == "auto" and (t.get("sugg") or {}).get("source") == "memory":
            if is_overlap_or_copy(t, sm, acc, hold_files, state.get("statements")):
                t["status"] = "review"
                t["flags"]["overlap_memory"] = ("this looks like a copy or an overlap export on an account that is "
                                                "damaged or unproven; payee memory alone cannot post it")
        if t["account"] in held and not vouched(t):  # a statement was not (fully) read
            if t["status"] == "auto":
                t["status"] = "review"
            f, why = held[t["account"]]
            t["flags"]["statement_unread"] = (f"{f} {why}; it may hold this same line or a corrected one, "
                                              "so nothing on this account posts itself")
            if "no external proof" in why:
                t["flags"]["unproven_complete"] = t["flags"]["statement_unread"]
        if t["id"] in pair_of:
            t["pair"] = pair_of[t["id"]]["in"] if pair_of[t["id"]]["out"] == t["id"] else pair_of[t["id"]]["out"]
        t["why_held"] = reasons.sentence(t)
    state["pairs"] = pairs
    # last gate: every auto on a damaged or unproven account needs a re-checkable proof
    proof.apply_held_auto_proofs(state)
    for t in txns:
        t["why_held"] = reasons.sentence(t)


def save(state):
    d = batch_dir(state["batch"])
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "state.json.tmp")
    json.dump(state, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, os.path.join(d, "state.json"))


def load(batch):
    return json.load(open(os.path.join(batch_dir(batch), "state.json")))


def batches():
    if not os.path.isdir(RUNS):
        return []
    return sorted(b for b in os.listdir(RUNS) if os.path.exists(os.path.join(RUNS, b, "state.json")))


OS_JUNK = {"thumbs.db", "desktop.ini"}


def inbox_files(inbox):
    """Every file in the inbox. A file of a type the desk cannot read is still listed, so it becomes a problem that
    holds its account instead of being skipped without a word (a statement sent as .xls or .zip is still a statement)."""
    out = []
    for dp, _, fns in os.walk(inbox):
        for fn in fns:
            out.append(os.path.join(dp, fn))  # system files too: build() names them as skipped
    return sorted(out)


def period_dates(state):
    p = state["client"]["period"]
    return date.fromisoformat(p[0]), date.fromisoformat(p[1])
