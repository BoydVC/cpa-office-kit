"""A W-9 match must be unique across all candidates, including cousins.

A name or fuzzy assignment is made only when, after dropping every pair whose TINs
conflict, exactly one consistent (vendor, page) pairing remains — either because the
address uniquely identifies it, or because this vendor is the only remaining name
candidate for that page among every vendor who shares the name (including cousins
who have not already been assigned a different page by TIN). A leftover unused
page is never handed to a cousin just because it is the only readable page left.
Not Boyd-signed.
"""
import re

from . import names as N


def _digits(v):
    d = re.sub(r"\D", "", v or "")
    return d if len(d) == 9 else ""


def _vendor_names(v):
    vn = {N.norm_name(n) for n in (v.get("names") or [v.get("name") or ""])}
    vn |= {N.dba_part(n) for n in (v.get("names") or []) if N.dba_part(n)}
    return {N.compact(n) for n in vn if n}


def assign(vendors, w9s, ok, res, used):
    """Fill res and used with unique name matches, then unique fuzzy matches.

    res already holds TIN assignments (vendor id -> (index, how, score)).
    used maps a W-9 index to the vendor ids already assigned to it.
    """
    from . import subanchors as SA
    from .engine import FUZZY_MIN, w9_names, w9_tin

    def names_of(i):
        return w9_names(w9s[i]["fields"]) + [N.norm_name(x) for x in SA.extra_names(w9s[i])]

    def tin_of(i):
        t, _, _ = w9_tin(w9s[i]["fields"])
        return t if len(t) == 9 else ""

    def tin_ok(v, i):
        vt, wt = _digits(v.get("tin")), tin_of(i)
        return not (vt and wt and vt != wt)

    def place(v, i):
        return N.same_address(v.get("address"), v.get("citystatezip"),
                              w9s[i]["fields"].get("address"), w9s[i]["fields"].get("citystatezip"))

    def name_hits(v):
        vn = _vendor_names(v)
        return [i for i in ok if tin_ok(v, i) and vn & {N.compact(x) for x in names_of(i) if x}]

    def unassigned_claimants(i, excluding=None):
        out = []
        for v in vendors:
            if v["id"] == excluding or v["id"] in res:
                continue
            if i in name_hits(v):
                out.append(v)
        return out

    # 1. Unique address-agreeing unused pages. Repeat so a later unique pair can
    #    appear after an earlier one is taken.
    changed = True
    while changed:
        changed = False
        for v in vendors:
            if v["id"] in res:
                continue
            hits = [i for i in name_hits(v) if i not in used and place(v, i) is True]
            if len(hits) != 1:
                continue
            i = hits[0]
            if any(place(c, i) is True for c in unassigned_claimants(i, excluding=v["id"])):
                continue
            res[v["id"]] = (i, "name", 1.0)
            used.setdefault(i, []).append(v["id"])
            changed = True

    # 2. Unique remaining claimant for an unused page (TIN conflicts already
    #    dropped). Address may mismatch; that line goes to review. Never assign
    #    when another unassigned cousin or namesake is still a candidate.
    for v in vendors:
        if v["id"] in res:
            continue
        hits = name_hits(v)
        taken_elsewhere = [i for i in hits if i in used and place(v, i) is False]
        if taken_elsewhere and len(taken_elsewhere) == len(hits):
            v["w9_elsewhere"] = w9s[taken_elsewhere[0]].get("file")
        unique = [i for i in hits if i not in used and not unassigned_claimants(i, excluding=v["id"])]
        if len(unique) == 1:
            i = unique[0]
            res[v["id"]] = (i, "name", 1.0)
            used.setdefault(i, []).append(v["id"])

    # 3. Fuzzy, unused pages only, same uniqueness and TIN bar.
    cands = []
    for v in vendors:
        if v["id"] in res:
            continue
        vn = [N.norm_name(n) for n in (v.get("names") or [v.get("name") or ""])]
        for i in ok:
            if i in used or not tin_ok(v, i):
                continue
            if unassigned_claimants(i, excluding=v["id"]):
                # a namesake is still a candidate for this page; fuzzy is not unique
                continue
            wn = names_of(i) or [""]
            s = max(max(N.similarity(a, b), N.similarity(N.compact(a), N.compact(b))) for a in vn for b in wn)
            if s >= FUZZY_MIN:
                cands.append((s, v["id"], i))
    # a vendor with two fuzzy pages, or a page with two fuzzy vendors, is not unique
    by_v, by_i = {}, {}
    for s, vid, i in cands:
        by_v.setdefault(vid, []).append((s, i))
        by_i.setdefault(i, []).append((s, vid))
    for s, vid, i in sorted(cands, reverse=True):
        if vid in res or i in used:
            continue
        if len({p for _, p in by_v.get(vid, [])}) != 1:
            continue
        if len({u for _, u in by_i.get(i, [])}) != 1:
            continue
        res[vid] = (i, "fuzzy", round(s, 3))
        used.setdefault(i, []).append(vid)
    return res, used
