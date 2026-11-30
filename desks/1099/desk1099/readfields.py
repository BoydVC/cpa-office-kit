"""Refuse automatic drafts that would fill unread current W-9 fields from stale sources.

An automatic issue draft is allowed only if every printed field (name, TIN, street,
city/state/ZIP) was positively read on the current W-9 and agrees with a second
source, or no current W-9 is matched and two other sources already agree. Any
matched current W-9 with an unread printed field forces review. Entity types that
need judgment (LLC-Partnership, medical or health-care corporations, entity-type
ambiguity) go to review.

Existing unique-match, exact-export, type-proof and recipgate rules are not loosened.

Not Boyd-signed. Not tax, accounting, or legal advice.
"""

from . import recipgate as RG
from . import proof as P

PRINTED = ("name", "tin", "address", "citystatezip")

JUDGMENT = {
    "llc_partnership", "medical_corp", "class_unclear", "line3_unread",
    "class_other", "llc_no_code", "entity_judgment", "unread_printed_field",
}


def _flag(code, extra=""):
    return P._flag(code, extra)


def matched_page(v, w9=None):
    """A current W-9 is matched to this vendor."""
    if v.get("w9"):
        return True
    how = v.get("match")
    if isinstance(how, dict):
        how = how.get("how")
    return bool(how) and how not in ("none", "")


def _form_text(name="", business="", address="", citystatezip=""):
    probe = {"fields": {"name": name, "business": business, "address": address,
                        "citystatezip": citystatezip}, "source": "w9", "substitute": None}
    return bool(RG.problems(probe))


def positively_read(w9):
    """Which printed identity fields were actually filled from the current page."""
    out = {k: "" for k in PRINTED}
    if not w9 or w9.get("error") or not (w9.get("fields") or {}):
        return out
    rec = P._w9_rec(w9)
    name = (rec.get("name") or "").strip()
    business = (rec.get("business") or "").strip()
    if (name or business) and not _form_text(name=name, business=business):
        out["name"] = name or business
    tin = P.tin9(rec.get("tin"))
    if tin:
        out["tin"] = tin
    addr = (rec.get("address") or "").strip()
    csz = (rec.get("citystatezip") or "").strip()
    if addr and not _form_text(address=addr):
        out["address"] = addr
    if csz and not _form_text(citystatezip=csz):
        out["citystatezip"] = csz
    return out


def unread_printed(w9):
    got = positively_read(w9)
    return [k for k in PRINTED if not got[k]]


def _others(v, sources):
    parts = [P._ledger_rec(v)]
    sources = sources or {}
    hits = P._index_hits(sources.get("prior") or [], v)
    if len(hits) == 1:
        row = dict(hits[0])
        row.setdefault("origin", "prior_year")
        parts.append(row)
    bank, tied = P._bank_for(v, sources.get("bank") or [])
    if bank is not None:
        parts.append(bank)
    return parts


def _field_agrees(field, value, others, w9=None):
    if field == "name":
        rec = P._w9_rec(w9) if w9 else {"name": value, "business": ""}
        return any(P.any_name_agree(rec, p) for p in others if P.names_of(p))
    if not value:
        return False
    for p in others:
        if field == "tin":
            if P.tin9(p.get("tin")) and P.tin9(p.get("tin")) == P.tin9(value):
                return True
        elif field == "address":
            if p.get("address") and P.addr_agree({"address": value, "citystatezip": ""}, p) is True:
                return True
        elif field == "citystatezip":
            if p.get("citystatezip") and (
                P.words(value) == P.words(p.get("citystatezip") or "")
                or P.addr_agree({"address": "x", "citystatezip": value},
                                {"address": "x", "citystatezip": p.get("citystatezip")}) is True
            ):
                return True
    return False


def entity_needs_judgment(v, w9=None):
    codes = {f.get("code") for f in (v.get("flags") or [])}
    if codes & JUDGMENT:
        return True
    cls = (v.get("recipient") or {}).get("classification") or ""
    llc_code = (v.get("recipient") or {}).get("llc_code") or ""
    if w9 and w9.get("fields"):
        cls = cls or (w9["fields"].get("classification") or "")
        llc_code = llc_code or (w9["fields"].get("llc_code") or "")
    if cls in ("llc", "llc_p") and (llc_code or "").upper() == "P":
        return True
    if cls in ("", "other") and v.get("decision") == "issue":
        # a blank or "other" class on an issue draft is an entity-type ambiguity
        if v.get("w9") or w9:
            return True
    reportable = v.get("reportable") or {}
    totals = v.get("totals") or {}
    medical = "medical" in reportable or "medical" in totals
    if medical and (P.is_corp(cls, llc_code) or cls in ("", "other") or "class_unclear" in codes):
        return True
    return False


def _agreement_failures(v, w9, sources):
    others = _others(v, sources)
    got = positively_read(w9)
    return [k for k in PRINTED if not _field_agrees(k, got[k], others, w9=w9)]


def gate_reasons(v, w9, sources=None):
    """All reasons this gate refuses auto (possibly more than one)."""
    reasons = []
    if entity_needs_judgment(v, w9):
        reasons.append(("entity_judgment", "entity type needs judgment"))
    if not matched_page(v, w9):
        return reasons
    unread = unread_printed(w9)
    if unread:
        reasons.append(("unread_printed_field",
                        "unread printed field on the matched current W-9 (" + ", ".join(unread) + ")"))
    elif v.get("decision") == "issue":
        # A no-form line is not a printed draft: fully-read fields need not
        # re-agree with a second source. An issue draft must have that agreement.
        missing = _agreement_failures(v, w9, sources)
        if missing:
            reasons.append(("unread_printed_field",
                            "current W-9 field does not agree with a second source (" + ", ".join(missing) + ")"))
    return reasons


def why_not_auto(v, w9, sources=None):
    """Reason the page-field gate refuses auto, or None if this gate is satisfied.

    Existing identity proof is still required separately for an issue draft.
    A no-form line is refused only for an unread printed field or an entity type
    that needs judgment, not for a fully-read page whose list happens to omit a TIN.
    """
    rs = gate_reasons(v, w9, sources)
    return rs[0][1] if rs else None


def apply_gate(v, w9, sources=None):
    """Force review when the gate fails. Safe to call on no_form as well as issue.
    Always records the structural reason, even if the line is already pending.
    """
    reasons = gate_reasons(v, w9, sources)
    if not reasons:
        return v
    flags = v.setdefault("flags", [])
    for code, why in reasons:
        if not any(f.get("code") == code for f in flags):
            flags.append(_flag(code, why))
        else:
            for f in flags:
                if f.get("code") == code:
                    f["level"] = "review"
    # Only drop a stored proof when this gate is what takes an automatic issue
    # off auto. A pending line may still carry a re-derived proof for the
    # reviewer; export ignores it because status is not auto.
    if v.get("status") == "auto" and v.get("decision") == "issue":
        v["auto_proof"] = None
    v["review"] = True
    v["status"] = "pending"
    return v
