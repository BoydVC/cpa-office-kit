"""Unique W-9 assignment by a register TIN when the payment list has none.

If the payment ledger has no 9-digit TIN, the prior-year register has exactly one
TIN for this payee, bank-coded payments do not state a different TIN, and exactly
one unused readable W-9 in the batch carries that same TIN, that page is a TIN
match. This does not write a TIN onto the payment list, and it does not loosen
name uniqueness or any automatic-draft proof rule. Not Boyd-signed.
"""
import re

from . import proof as P


def _digits(v):
    d = re.sub(r"\D", "", v or "")
    return d if len(d) == 9 else ""


def _w9_tin(w9):
    from .engine import w9_tin
    t, _, _ = w9_tin(w9.get("fields") or {})
    return t if len(t) == 9 else ""


def _prior_hits(v, sources):
    return P._index_hits((sources or {}).get("prior") or [], v)


def sidecar_tin(v, sources):
    """The 9-digit TIN proven for this vendor by the prior-year register, or None.

    Refuses when the list already has a TIN, when prior is missing or ambiguous,
    or when bank-coded payments state a different TIN.
    """
    if _digits(v.get("tin")):
        return None
    sources = sources or {}
    prior_hits = _prior_hits(v, sources)
    pts = {_digits(r.get("tin")) for r in prior_hits if _digits(r.get("tin"))}
    if len(pts) != 1:
        return None
    pt = next(iter(pts))
    bank, _ = P._bank_for(v, sources.get("bank") or [])
    bt = _digits((bank or {}).get("tin"))
    if bt and bt != pt:
        return None
    return pt


def _unique_claimant(t, vendors, sources):
    """Vendors who uniquely own sidecar TIN t, after an address tie-break among cousins."""
    cands = [v for v in vendors if sidecar_tin(v, sources) == t]
    if len(cands) <= 1:
        return cands
    placed = []
    for v in cands:
        hits = [r for r in _prior_hits(v, sources) if _digits(r.get("tin")) == t]
        if hits and all(P.addr_agree(v, r) is True for r in hits):
            placed.append(v)
    return placed if len(placed) == 1 else []


def assign(vendors, w9s, ok, res, used, sources=None):
    """Fill res/used with unique sidecar-TIN matches for vendors not already assigned."""
    sources = sources or {}
    tin_to_i = {}
    for i in ok:
        if i in used:
            continue
        t = _w9_tin(w9s[i])
        if t:
            tin_to_i.setdefault(t, []).append(i)
    claimed = {}
    for v in vendors:
        if v["id"] in res:
            continue
        t = sidecar_tin(v, sources)
        if t:
            claimed.setdefault(t, []).append(v)
    for t, vs in claimed.items():
        pages = tin_to_i.get(t) or []
        if len(pages) != 1:
            continue
        owners = vs if len(vs) == 1 else _unique_claimant(t, [v for v in vendors if v["id"] not in res], sources)
        if len(owners) != 1:
            continue
        i = pages[0]
        vid = owners[0]["id"]
        if vid in res or i in used:
            continue
        res[vid] = (i, "tin", 1.0)
        used.setdefault(i, []).append(vid)
    return res, used
