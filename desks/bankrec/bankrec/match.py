"""Find transfers between the client's own accounts, possible duplicates, and amounts out of range."""
import re
import statistics
from datetime import date

from bankrec import payee
from bankrec.proof import looks_like_resend_or_overlap


def _d(t):
    return date.fromisoformat(t["date"])


def is_transfer_words(t, R):
    text = payee.words_text(t["desc"], t["memo"])
    return any(payee.has_phrase(text, w) for w in R["transfers"]["words"] + R["transfers"]["card_payment_words"])


def find_transfers(txns, accounts, R):
    """Pair opposite amounts on two different client accounts within max_days. Returns list of pair dicts."""
    maxd = R["transfers"]["max_days"]
    words = {t["id"]: is_transfer_words(t, R) for t in txns}
    by_amt = {}
    for t in txns:
        by_amt.setdefault(abs(t["amount"]), []).append(t)
    cands = []
    for amt, ts in by_amt.items():
        if amt == 0 or len(ts) < 2:
            continue
        for a in ts:
            if a["amount"] >= 0:
                continue
            for b in ts:
                if b["amount"] <= 0 or b["account"] == a["account"]:
                    continue
                gap = abs((_d(a) - _d(b)).days)
                if gap > maxd:
                    continue
                w = words[a["id"]] + words[b["id"]]
                if w == 0 and not _names_other(a, b, accounts):
                    continue  # equal amounts with no transfer wording anywhere: a coincidence, not a pair
                ref = _names_other(a, b, accounts)
                late = 1 if _d(b) < _d(a) else 0  # money usually lands on or after the day it leaves
                cands.append((-w, gap, a["id"], b["id"], w, ref, late))
    # Within each amount, choose the set of pairs that pairs the most lines, then has the most transfer wording,
    # then the smallest total day gap. Two $1,500 moves three days apart must not swap partners.
    groups = {}
    by_id = {t["id"]: t for t in txns}
    for c in cands:
        groups.setdefault(abs(by_id[c[2]]["amount"]), []).append(c)
    pairs = []
    for amt in sorted(groups):
        for negw, gap, ai, bi, w, ref, late in _best(sorted(groups[amt])):
            pairs.append({"out": ai, "in": bi, "gap": gap, "words": w, "auto": w == 2})
    return pairs


def _best(cands):
    """Best set of non-overlapping pairs: most pairs, then most wording, then least gap. Exact search for the
    small groups banks produce; greedy past a size limit."""
    if len(cands) > 16:
        used, out = set(), []
        for c in cands:
            if c[2] not in used and c[3] not in used:
                used.update((c[2], c[3]))
                out.append(c)
        return out
    best = ((0, 0, 0, 0, 0), [])

    def go(i, used, chosen, w, ref, late, gap):
        nonlocal best
        # most pairs, then transfer wording, then lines that name the other account's last four digits, then money
        # landing on or after the day it left, then the smallest total gap
        score = (len(chosen), w, ref, -late, -gap)
        if score > best[0]:
            best = (score, list(chosen))
        for j in range(i, len(cands)):
            c = cands[j]
            if c[2] in used or c[3] in used:
                continue
            chosen.append(c)
            go(j + 1, used | {c[2], c[3]}, chosen, w + c[4], ref + c[5], late + c[6], gap + c[1])
            chosen.pop()
    go(0, frozenset(), [], 0, 0, 0, 0)
    return best[1]


def _names_other(a, b, accounts):
    acc = {x["id"]: x for x in accounts}
    ta = payee.words_text(a["desc"], a["memo"])
    tb = payee.words_text(b["desc"], b["memo"])
    l4b, l4a = acc[b["account"]].get("last4") or "????", acc[a["account"]].get("last4") or "????"
    return int(f" {l4b} " in ta or f"X{l4b} " in ta) + int(f" {l4a} " in tb or f"X{l4a} " in tb)


def _squash(t):
    return re.sub(r"[^A-Z0-9]", "", f"{t['desc']}{t.get('memo') or ''}".upper())


def find_duplicates(txns, R):
    """Possible duplicates on one account. Never removes anything; returns (row id, kept twin id, kind, why)."""
    days = R["duplicates"]["same_payee_days"]
    out = []
    by_acct = {}
    for t in txns:
        by_acct.setdefault(t["account"], []).append(t)
    for acct, ts in by_acct.items():
        ts = sorted(ts, key=lambda t: (t["date"], t["id"]))
        seen_fitid = {}
        for t in ts:
            if t["fitid"]:
                if t["fitid"] in seen_fitid and seen_fitid[t["fitid"]]["amount"] == t["amount"]:
                    out.append((t["id"], seen_fitid[t["fitid"]]["id"], "same_bank_id",
                                "same bank transaction ID appears twice"))
                    continue
                seen_fitid.setdefault(t["fitid"], t)
        flagged = {o[0] for o in out}
        for i, t in enumerate(ts):
            if t["id"] in flagged:
                continue
            for u in ts[:i][::-1]:
                if (_d(t) - _d(u)).days > days:
                    break
                if u["id"] in flagged or u["amount"] != t["amount"]:
                    continue
                if t["checknum"] and u["checknum"] and t["checknum"] != u["checknum"]:
                    continue
                kt, ku = payee.key(t["desc"]), payee.key(u["desc"])
                same_payee = kt and (kt == ku or kt.startswith(ku) or ku.startswith(kt))
                if not same_payee and t["source"] != u["source"]:
                    # two files can wrap or cut the same line differently ('H ANOVER', '... GAP PARKING HANO')
                    st, su = _squash(t), _squash(u)
                    n = min(len(st), len(su), 16)
                    same_payee = n >= 12 and (st[:n] == su[:n] or st in su or su in st)
                if not same_payee and not (t["checknum"] and t["checknum"] == u["checknum"]):
                    continue
                if t["source"] != u["source"]:
                    kind, why = "two_files", f"same amount and payee in {u['source']} and {t['source']}"
                elif t["date"] == u["date"]:
                    kind, why = "same_day", "same payee, amount and day"
                else:
                    kind, why = "near_day", f"same payee and amount {abs((_d(t) - _d(u)).days)} days apart"
                out.append((t["id"], u["id"], kind, why))
                flagged.add(t["id"])
                break
    # of two copies in different files, the one in the shorter file (an overlapping export) is the copy
    rows = {}
    for t in txns:
        rows[t["source"]] = rows.get(t["source"], 0) + 1
    by_id = {t["id"]: t for t in txns}
    twins = {o[1] for o in out}
    fixed = []
    for tid, twin, kind, why in out:
        a, b = by_id[tid], by_id[twin]
        can_flip = twin not in {o[0] for o in out} and list(o[1] for o in out).count(twin) == 1 and tid not in twins
        if can_flip and kind in ("two_files", "same_bank_id"):
            a_res = looks_like_resend_or_overlap(a["source"])
            b_res = looks_like_resend_or_overlap(b["source"])
            # tid is the copy, twin is the kept original (first-seen). Flip if that points the wrong way.
            if a_res and not b_res:
                pass  # copy is already the resend
            elif b_res and not a_res:
                tid, twin = twin, tid
                if kind == "two_files":
                    why = f"same amount and payee in {a['source']} and {b['source']}"
            elif kind == "two_files" and rows[a["source"]] > rows[b["source"]]:
                tid, twin, why = twin, tid, f"same amount and payee in {a['source']} and {b['source']}"
        fixed.append((tid, twin, kind, why))
    return fixed


def out_of_range(t, entry, R):
    """Compare an amount with the payee's prior-period amounts. Returns a reason string or None."""
    if not entry or not entry.get("amounts"):
        return None
    prior = [abs(a) for a in entry["amounts"] if (a < 0) == (t["amount"] < 0)]
    if not prior:
        return None
    a = abs(t["amount"])
    mx, med = max(prior), statistics.median(prior)
    rr = R["ranges"]
    if a > mx * rr["over_max"] and a > med * rr["over_median"] and a - mx >= rr["min_gap"] * 100:
        return f"${a / 100:,.2f} vs prior high ${mx / 100:,.2f} (median ${med / 100:,.2f})"
    return None
