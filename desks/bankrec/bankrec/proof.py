"""Independent proof that an automatic line on a damaged or unproven account is allowed.

The desk may attach an auto_proof object when it posts. Export re-derives the same
facts from the batch and refuses if any automatic line on a damaged or unproven
account has no proof that still holds. The object is never trusted on its word alone.

Not Boyd-signed.
"""
from __future__ import annotations

import re

from bankrec import payee

RESEND_NAME = re.compile(r" \(\d+\)\.[A-Za-z0-9]+$")
OVERLAP_NAME = re.compile(r"(export|overlap|copy|resend)", re.I)

PROOF_KINDS = (
    "complete_file",
    "vouch_day",
    "transfer_pair",
    "bank_proves_card",
    "own_row_intact",
)


class ExportRefused(RuntimeError):
    """The batch still has an unproven automatic line on a damaged or unproven account."""


def held_accounts(state):
    """Accounts held because a file was damaged, only partly read, or unproven complete."""
    held = {}
    for p in state.get("problems") or []:
        if p.get("notice") and not p.get("partial") and "damage" not in (p.get("problem") or "").lower():
            # a skipped system file (Thumbs.db) does not hold an account
            if not p.get("accounts"):
                continue
        for a in p.get("accounts") or []:
            held[a] = p.get("file")
    for sm in state.get("statements") or []:
        if sm.get("damage"):
            held.setdefault(sm["account"], sm["file"])
        if sm.get("unproven_complete"):
            held.setdefault(sm["account"], sm["file"])
    return held


def _by_file(state):
    return {sm["file"]: sm for sm in state.get("statements") or []}


def _rows_by_source(state):
    n = {}
    for t in state.get("txns") or []:
        n[t.get("source")] = n.get(t.get("source"), 0) + 1
    return n


def _same_payee(a, b):
    ka, kb = payee.key(a.get("desc") or ""), payee.key(b.get("desc") or "")
    if ka and kb and (ka == kb or ka.startswith(kb) or kb.startswith(ka)):
        return True
    sa = re.sub(r"[^A-Z0-9]", "", (a.get("desc") or "").upper())
    sb = re.sub(r"[^A-Z0-9]", "", (b.get("desc") or "").upper())
    n = min(len(sa), len(sb), 16)
    return n >= 12 and (sa[:n] == sb[:n] or sa in sb or sb in sa)


def data_twins(t, state):
    """Other-file lines on the same account that look like this line, from the data, not from flags."""
    twins = []
    for o in state.get("txns") or []:
        if o.get("id") == t.get("id") or o.get("account") != t.get("account"):
            continue
        if o.get("source") == t.get("source"):
            continue
        if t.get("amount") != o.get("amount"):
            continue
        if t.get("fitid") and o.get("fitid") and t["fitid"] == o["fitid"]:
            twins.append(o)
            continue
        if t.get("date") == o.get("date") and _same_payee(t, o):
            twins.append(o)
    return twins


def looks_like_resend_or_overlap(name):
    return _file_is_resend_or_overlap(name)


def _file_is_resend_or_overlap(name):
    name = name or ""
    return bool(RESEND_NAME.search(name) or OVERLAP_NAME.search(name))


def _file_complete_tying(sm):
    """A file that ties and is not itself damaged can prove its own non-copy lines,
    even when completeness is still 'unproven' (no printed or keyed ending; the
    ending was taken from the running-balance column)."""
    if not sm:
        return False
    if sm.get("damage"):
        return False
    tie = sm.get("tie") or {}
    return tie.get("status") == "ties"


def is_copy_for_proof(t, state):
    """True when this line cannot be treated as the unique original on its account.

    A twin on a shorter, damaged, or clearly overlapping/resend sibling does not
    make this line a copy. Two equally strong files of the same lines (two
    complete statements, or two same-length files neither of which is a resend)
    are both copies for automatic posting: neither is unique.
    """
    twins = data_twins(t, state)
    if not twins:
        return bool(t.get("dup_of") or "duplicate" in (t.get("flags") or {}))
    by_file = _by_file(state)
    rows = _rows_by_source(state)
    this_n = rows.get(t.get("source"), 0)
    this_res = _file_is_resend_or_overlap(t.get("source"))
    this_sm = by_file.get(t.get("source"))
    this_dmg = bool(this_sm and this_sm.get("damage"))

    def weaker(o):
        osm = by_file.get(o.get("source"))
        on = rows.get(o.get("source"), 0)
        return bool(
            (osm and (osm.get("damage") or osm.get("unproven_complete")))
            or _file_is_resend_or_overlap(o.get("source"))
            or (this_n and on and this_n > on)
        )

    all_weaker = all(weaker(o) for o in twins)
    any_peer = any(not weaker(o) for o in twins)
    if this_res or (this_dmg and not _own_row_intact(t, state)):
        # a resend, or a damaged row that is not itself intact, is a copy when a sibling exists
        return True
    if all_weaker:
        return False
    if any_peer:
        return True
    return bool(t.get("dup_of") or "duplicate" in (t.get("flags") or {}) or (t.get("flags") or {}).get("has_twin"))



def _own_row_intact(t, state):
    if t.get("recovered") or not t.get("date") or t.get("amount") is None:
        return False
    sm = _by_file(state).get(t.get("source"))
    if sm is None or not sm.get("damage"):
        return False
    ln = t.get("line")
    for d in sm["damage"]:
        dl = str(d).lower()
        m = re.search(r"\b(?:row|line)\s+(\d+)", dl)
        if m and ln is not None and int(m.group(1)) == ln:
            return False
        if "last line" in dl or "cut short" in dl or "part-way" in dl:
            # last imported row of a cut file is not intact
            rows = [u for u in state.get("txns") or [] if u.get("source") == t.get("source")]
            if rows and t.get("id") == rows[-1].get("id"):
                return False
    return True


def qualify_proof(t, state):
    """Re-derive a proof object from the batch, or None. Does not read t['auto_proof']."""
    if t.get("recovered"):
        return None
    if t.get("date") is None or t.get("amount") is None:
        return None
    if is_copy_for_proof(t, state):
        return None
    sm = _by_file(state).get(t.get("source"))
    acc = t.get("account")
    if sm and sm.get("account") == acc and _file_complete_tying(sm):
        return {"kind": "complete_file", "file": t["source"], "account": acc,
                "id": t.get("id"), "date": t.get("date"), "amount": t.get("amount")}
    if _own_row_intact(t, state):
        return {"kind": "own_row_intact", "file": t["source"], "account": acc,
                "id": t.get("id"), "date": t.get("date"), "amount": t.get("amount")}
    # transfer / bank-proves proofs are attached only when the desk already recorded
    # a confident pair or a bank_proves path; the checker re-verifies the other side.
    pr = _pair_for(t, state)
    if pr and pr.get("auto"):
        other = _other_of_pair(t, pr, state)
        if other is not None and not is_copy_for_proof(other, state):
            osm = _by_file(state).get(other.get("source"))
            if osm and _file_complete_tying(osm) and other.get("account") != acc:
                return {"kind": "transfer_pair", "file": t["source"], "account": acc,
                        "id": t.get("id"), "other_id": other.get("id"),
                        "other_file": other.get("source"), "date": t.get("date"),
                        "amount": t.get("amount")}
    return None


def _pair_for(t, state):
    tid = t.get("id")
    for p in state.get("pairs") or []:
        if p.get("out") == tid or p.get("in") == tid:
            return p
    return None


def _other_of_pair(t, pr, state):
    oid = pr.get("in") if pr.get("out") == t.get("id") else pr.get("out")
    for o in state.get("txns") or []:
        if o.get("id") == oid:
            return o
    return None


def verify_auto_proof(t, state, proof=None):
    """True only if a freshly derived proof still holds. Ignores a stale or forged object."""
    got = qualify_proof(t, state)
    if not got:
        return False
    if proof and proof.get("kind") not in PROOF_KINDS:
        return False
    return True


def unproven_held_autos(state):
    """Automatic lines on a damaged or unproven account that have no re-verified proof."""
    held = held_accounts(state)
    bad = []
    for t in state.get("txns") or []:
        if t.get("status") != "auto" or t.get("account") not in held:
            continue
        if not verify_auto_proof(t, state, t.get("auto_proof")):
            bad.append(t)
    return bad


def apply_held_auto_proofs(state):
    """Attach a re-derived proof to each auto on a held account, or demote it to review."""
    held = held_accounts(state)
    n = 0
    for t in state.get("txns") or []:
        t.pop("auto_proof", None)
        if t.get("status") != "auto" or t.get("account") not in held:
            continue
        proof = qualify_proof(t, state)
        if proof:
            t["auto_proof"] = proof
        else:
            t["status"] = "review"
            t.setdefault("flags", {})["unproven_auto"] = (
                "this automatic line is on a damaged or unproven account and has no "
                "re-checkable proof that it is a unique, complete-file line; it stays in review"
            )
            n += 1
    return n


def assert_export_allowed(state):
    bad = unproven_held_autos(state)
    if bad:
        ids = ", ".join(t.get("id") or "?" for t in bad[:8])
        more = "" if len(bad) <= 8 else f" and {len(bad) - 8} more"
        raise ExportRefused(
            f"refusing to export: {len(bad)} unproven automatic line(s) on a damaged or "
            f"unproven account ({ids}{more})"
        )
