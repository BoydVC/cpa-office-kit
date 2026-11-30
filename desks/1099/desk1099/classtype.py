"""Entity-type proof for 1099 auto-drafts.

An automatic issue draft of a corp-exempt box needs two agreeing sources that the
payee is not a C or S corporation. Sources: official W-9 line 3 (checkbox geometry),
and a second of name suffix / payment-list name / prior-year register. Any corporation
signal from any source drops corp-exempt boxes. An unread official line 3, a lone
signal, or a disagreement goes to review. Not Boyd-signed.
"""
import re

from . import names as N
from . import rules as R

# Plain-corporation endings only. LLC / LLP / trust / partnership are not, by themselves,
# the corporate exception (an LLC still needs its tax letter).
CORP_END = re.compile(
    r"(?i)(?:^|[,\s/&-])(?:inc|incorporated|corp|corporation|p\.?\s*c\.?|p\.?\s*a\.?)\.?(?=$|[,\s/#\d])"
)
LLC_END = re.compile(r"(?i)(?:^|[,\s/&-])(?:l\.?l\.?c\.?|pllc)\.?(?=$|[,\s/#\d])")
PART_END = re.compile(r"(?i)(?:^|[,\s/&-])(?:l\.?l\.?p\.?|\blp\b|partners|partnership)\.?(?=$|[,\s/#\d])")
TRUST_END = re.compile(r"(?i)(?:^|[,\s/&-])(?:trust|estate)\.?(?=$|[,\s/#\d])")

NONEXEMPT = {"individual", "partnership", "trust", "llc_p", "other"}
CORPISH = {"c_corp", "s_corp", "corp", "llc_c", "llc_s"}


def suffix_class(name):
    """What the ending of a printed payee name says about entity type. 'corp' means a plain corporation."""
    s = (name or "").strip()
    if not s:
        return ""
    # strip a trailing account / hash tag so 'Corp. #6866' still reads as a corp
    s = re.sub(r"\s*#\s*\d+\s*$", "", s).strip()
    if CORP_END.search(s):
        return "corp"
    if LLC_END.search(s):
        return "llc"
    if PART_END.search(s):
        return "partnership"
    if TRUST_END.search(s):
        return "trust"
    return "noncorp"


def _norm_cls(cls, llc_code=""):
    cls = (cls or "").strip()
    code = (llc_code or "").strip().upper()
    if cls == "llc" and code in ("C", "S"):
        return "llc_" + code.lower()
    if cls == "llc" and code == "P":
        return "llc_p"
    if cls in ("c_corp", "s_corp"):
        return cls
    if cls == "corp":
        return "corp"
    if cls in ("individual", "partnership", "trust", "other"):
        return cls
    if cls in ("llc",):
        return "llc"
    return ""


def is_corpish(kind):
    return kind in CORPISH


def is_nonexempt(kind):
    """A type that does not, by itself, trigger the corporate exception."""
    return kind in NONEXEMPT or kind == "noncorp" or kind == "llc"


def line3_from_w9(w9):
    """Official line 3 from checkbox geometry (or blank if unread). Substitutes have no official line 3."""
    if not w9 or w9.get("error"):
        return "", "missing"
    if w9.get("substitute"):
        cls = _norm_cls((w9.get("fields") or {}).get("classification"), (w9.get("fields") or {}).get("llc_code"))
        if cls:
            return cls, "page"
        return "", "no_line3"
    conf = (w9.get("conf") or {}).get("classification")
    cls = _norm_cls((w9.get("fields") or {}).get("classification"), (w9.get("fields") or {}).get("llc_code"))
    if not cls or (conf is not None and conf < 0.5):
        return "", "unread"
    return cls, "line3"


def _same_identity(vendor, row):
    """Prior-year row is this payee, not a cousin that shares a token."""
    vt = re.sub(r"\D", "", vendor.get("tin") or (vendor.get("recipient") or {}).get("tin") or "")
    rt = re.sub(r"\D", "", row.get("tin") or "")
    if len(vt) == 9 and vt == rt:
        return True
    names = [vendor.get("name") or ""] + list(vendor.get("names") or [])
    rec = vendor.get("recipient") or {}
    names.append(rec.get("name") or "")
    names.append(rec.get("business") or "")
    left = {N.norm_name(n) for n in names if n}
    right = {N.norm_name(row.get("name") or ""), N.norm_name(row.get("business") or "")}
    left.discard("")
    right.discard("")
    return bool(left & right)


def prior_class(vendor, sources):
    for row in (sources or {}).get("prior") or []:
        if _same_identity(vendor, row):
            return _norm_cls(row.get("classification"), row.get("llc_code")), "prior"
    return "", ""


def suffix_from(vendor, w9):
    names = [vendor.get("name") or ""] + list(vendor.get("names") or [])
    rec = vendor.get("recipient") or {}
    names += [rec.get("name") or "", rec.get("business") or ""]
    if w9 and not w9.get("error"):
        f = w9.get("fields") or {}
        names += [f.get("name") or "", f.get("business") or ""]
    kinds = [suffix_class(n) for n in names if n]
    # a corporation ending on any of the names is the signal that matters
    if "corp" in kinds:
        return "corp", "suffix"
    # otherwise the first definite ending, else noncorp if any name was examined
    for k in kinds:
        if k and k != "noncorp":
            return k, "suffix"
    if kinds:
        return "noncorp", "suffix"
    return "", ""


def signals(vendor, w9, sources=None):
    line, line_how = line3_from_w9(w9)
    suf, suf_how = suffix_from(vendor, w9)
    prior, prior_how = prior_class(vendor, sources)
    return {
        "line3": line,
        "line3_how": line_how,
        "suffix": suf,
        "suffix_how": suf_how,
        "prior": prior,
        "prior_how": prior_how,
    }


def corp_sources(sig):
    out = []
    if is_corpish(sig.get("line3")):
        out.append(sig.get("line3_how") or "line3")
    if is_corpish(sig.get("suffix")):
        out.append("suffix")
    if is_corpish(sig.get("prior")):
        out.append("prior")
    return out


def nonexempt_sources(sig):
    out = []
    if is_nonexempt(sig.get("line3")) and sig.get("line3"):
        out.append(sig.get("line3_how") or "line3")
    if is_nonexempt(sig.get("suffix")) and sig.get("suffix"):
        out.append("suffix")
    if is_nonexempt(sig.get("prior")) and sig.get("prior"):
        out.append("prior")
    return out


def unread_line3(sig):
    return sig.get("line3_how") == "unread"


def drop_exempt_boxes(v, year, extra_flag=None, extra_text=""):
    """Remove corp-exempt reportable boxes (and the forms built from them). Attorney/medical boxes stay."""
    reportable = dict(v.get("reportable") or {})
    if not reportable and v.get("forms"):
        # hold lines still carry forms even when reportable is present; prefer reportable
        pass
    kept, dropped = {}, []
    for k, a in reportable.items():
        kd = R.kind(k)
        if kd and kd.get("corp_exempt"):
            dropped.append(k)
        else:
            kept[k] = a
    if not dropped:
        return v
    v["reportable"] = kept
    out = {}
    for k, amt in kept.items():
        kd = R.kind(k)
        if not kd or not kd.get("form"):
            continue
        fm = out.setdefault(kd["form"], {"form": kd["form"], "boxes": {}})
        fm["boxes"][kd["box"]] = round(fm["boxes"].get(kd["box"], 0.0) + amt, 2)
    v["forms"] = [out[k] for k in sorted(out)]
    flags = v.setdefault("flags", [])
    if not any(f.get("code") == "corp_exempt" for f in flags):
        from .engine import _flag
        flags.append(_flag("corp_exempt", "(" + ", ".join(sorted(set(dropped))) + ")"))
    if extra_flag:
        from .engine import _flag
        if not any(f.get("code") == extra_flag for f in flags):
            flags.append(_flag(extra_flag, extra_text))
    if not kept and v.get("decision") == "issue":
        # nothing reportable remains: this is no form, not an NEC sitting behind a hold.
        # A hold (missing or uncertified W-9) stays a hold so a request letter still goes out.
        v["decision"] = "no_form"
    return v


def apply_type_signals(v, w9, sources, year):
    """Apply the structural type rule to one vendor, including holds with no identity proof."""
    from .engine import _flag
    sig = signals(v, w9, sources)
    v["type_signals"] = {k: sig[k] for k in sig}
    corps = corp_sources(sig)
    nonex = nonexempt_sources(sig)
    flags = v.setdefault("flags", [])

    if unread_line3(sig):
        if not any(f.get("code") == "line3_unread" for f in flags):
            flags.append(_flag("line3_unread"))
        v["review"] = True
        v["status"] = "pending"

    if corps:
        apply_exempt = True
        # an uncertified substitute's own page class must not exempt, but a suffix or prior still may
        if sig.get("line3_how") == "page" and any(f.get("code") in ("substitute_no_cert", "substitute_unconfirmed")
                                                   for f in flags):
            # drop the page class from the corp sources; suffix/prior remain
            if set(corps) <= {sig.get("line3_how"), "page"}:
                apply_exempt = bool(set(corps) - {"page", sig.get("line3_how")})
        if apply_exempt:
            drop_exempt_boxes(v, year, extra_flag="corp_signal",
                              extra_text="(" + ", ".join(corps) + ")")
        # two agreeing corp sources and no disagreement: no_form may stay off review
        # (other hold flags such as missing W-9 still keep it in review)
        disagreed = bool(nonex) and bool(corps)
        two_corp = len(set(corps)) >= 2
        if disagreed or not two_corp or unread_line3(sig):
            v["review"] = True
            v["status"] = "pending"
        return v

    # no corp signal: an issue draft still needs two agreeing non-exempt sources
    if v.get("decision") == "issue":
        if len(set(nonex)) < 2 or unread_line3(sig):
            if not any(f.get("code") == "type_unproven" for f in flags):
                flags.append(_flag("type_unproven"))
            v["review"] = True
            v["status"] = "pending"
    return v
