"""A no-form decision may leave review when complete list totals are under threshold.

The year's published thresholds apply (for 2026, NEC and most 1099-MISC boxes are
$2,000; royalties stay $10; attorney gross proceeds stay $600). Combined totals
for list cousins are used when the rows are not proven to be different taxpayers.
When bank-coded lines exist for an identity, they must tie to the list, or the
list may be short and the path does not fire. This never automatically issues a
1099 and does not loosen issue-draft proof. Not Boyd-signed.
"""
from . import proof as P
from . import rules as R


def _tin(v):
    return P.tin9(v.get("tin"))


def kind_over(totals, year):
    """Reportable kinds in totals that meet or exceed that year's threshold."""
    out = []
    for k, amt in (totals or {}).items():
        kd = R.kind(k)
        if not kd or not kd.get("form"):
            continue
        key = kd.get("threshold")
        if not key:
            continue
        try:
            th = R.threshold(year, key)
        except (KeyError, TypeError):
            th = None
        if th is None:
            # a year without this key is not guessed
            continue
        if amt is not None and float(amt) >= th:
            out.append((k, float(amt), th))
    return out


def merge_totals(group):
    m = {}
    for g in group:
        for k, a in (g.get("totals") or {}).items():
            m[k] = round(m.get(k, 0.0) + float(a or 0), 2)
    return m


def bank_complete(v, sources):
    """True when no bank lines exist for this vendor, or when they exist and tie."""
    bank, tied = P._bank_for(v, (sources or {}).get("bank") or [])
    if bank is None:
        return True
    return tied is True


def cousin_group(v, vendors):
    by = {x["id"]: x for x in vendors}
    return [v] + [by[i] for i in (v.get("shares_name_with") or []) if i in by]


def proven_under(v, vendors, sources, year):
    """This taxpayer's complete totals are under every applicable threshold."""
    if kind_over(v.get("totals") or {}, year):
        return False
    group = cousin_group(v, vendors)
    if len(group) == 1:
        return bank_complete(v, sources)
    combined = kind_over(merge_totals(group), year)
    if not combined:
        return all(bank_complete(g, sources) for g in group)
    # combined kinds are over: only this row, and only when every cousin has a
    # different 9-digit TIN (they are different taxpayers, not one payee split).
    vt = _tin(v)
    if not vt:
        return False
    for g in group:
        if g is v or g.get("id") == v.get("id"):
            continue
        gt = _tin(g)
        if not gt or gt == vt:
            return False
    return bank_complete(v, sources)


KEEP_REVIEW = {"unknown_type", "bad_amount", "year_unknown", "split_payee", "unread_printed_field", "entity_judgment", "class_unclear", "llc_partnership", "medical_corp", "line3_unread"}


def apply_noform_when_under(vendors, sources, year):
    """Drop review on a no_form line whose complete totals are proven under."""
    for v in vendors:
        if v.get("decision") != "no_form" or not v.get("review"):
            continue
        if not proven_under(v, vendors, sources, year):
            continue
        for f in v.get("flags") or []:
            if f.get("code") in KEEP_REVIEW:
                continue
            if f.get("level") in ("review", "hold"):
                f["level"] = "info"
        v["review"] = any(f.get("level") in ("review", "hold") for f in v.get("flags") or [])
        v["status"] = "pending" if v["review"] else "auto"
    return vendors
