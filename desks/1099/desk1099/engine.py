"""Match payments to W-9s, apply the published rules, and decide per vendor: draft a form, no form, or hold.

Everything doubtful or incomplete is flagged for review; nothing is filed or sent. Rule sources: config/rules.toml."""
import re

from . import labelguard as LG
from . import names as N
from . import recipgate as RG
from . import rules as R

KEY_FIELDS = ("name", "classification", "address", "citystatezip", "ssn", "ein", "llc_code", "exempt_code")
CONF_OK = 0.85
FUZZY_MIN = 0.84

FLAG_TEXT = {
    "missing_w9": "No W-9 in this batch for a vendor paid at or above a threshold. Draft request letter ready.",
    "w9_said_on_file": "The payment list says a W-9 is on file, but none in this batch matches. Find it or request one.",
    "no_tin": "W-9 has no TIN. Request a corrected W-9; backup withholding rules may apply (Pub. 1099).",
    "tin_problem": "TIN looks malformed on the W-9.",
    "tin_mismatch": "TIN on the payment list differs from the W-9.",
    "corp_exempt": "C or S corporation on the W-9: generally no 1099-NEC/MISC for these payments (i1099mec Exceptions).",
    "llc_corp": "LLC taxed as a corporation (code C or S): corporate exception likely applies. Confirm the code.",
    "llc_partnership": "LLC taxed as a partnership (code P): reportable. Confirm.",
    "llc_no_code": "LLC box checked with no C/S/P code. A disregarded entity should check its owner's box (W-9 line 3a).",
    "class_other": "'Other' classification on the W-9. Check the entry.",
    "class_unclear": "Tax classification is blank, unreadable or more than one box.",
    "exempt_code": "Exempt payee code on the W-9 (backup withholding exemption). Check whether a 1099 is still needed.",
    "attorney": "Attorney or legal fees: the corporate exception does not apply (i1099mec Payments to attorneys).",
    "medical_corp": "Medical or health care payments to a corporation are still reportable (i1099mec box 6).",
    "name_fragment": "A word in the name read from this image starts in lower case: the reader may have split or "
                     "misread the name. Check the name on the W-9 before drafting.",
    "label_unsure": "The label model was not sure what some printed labels on this substitute W-9 ask for. Check the "
                    "fields named before drafting.",
    "unread_text": "Some text on this substitute W-9 was not read as any field, and the rules do not know it as printed "
                   "form text: it may be a name, trade name or address the reader dropped. Check the W-9 before "
                   "drafting. Lines:",
    "recipient_unconfirmed": "The recipient block as read did not pass the automatic-draft gate (every name and address "
                             "line shaped like one, none like printed form text, and the rules-only reading not "
                             "contradicting the model's). Check the W-9 before drafting:",
    "name_cut": "The payment list names this payee with words the W-9 name as read lacks, and every word read is in the "
                "list name: the read may have cut the name short. Check the name on the W-9 before drafting.",
    "label_in_recipient": "The name or business line as read is printed form text (a label, question or field prompt), "
                          "not the payee. It was left blank. Fill it in from the W-9 before drafting.",
    "recipient_incomplete": "The W-9 as read is missing the recipient's name, street or city/state/ZIP. Fill it in from "
                            "the W-9 before drafting.",
    "ocr_spelling": "The W-9 was read from an image and its spelling differs slightly from the payment list. Check the "
                    "spelling that will print on the draft.",
    "shared_name": "Another vendor on this list has the same name; the desk kept them apart by TIN or address and each "
                   "matched its own W-9.",
    "shared_name_check": "Another vendor on this list has the same name and different TIN or address rows; the desk kept "
                         "them apart. Confirm they are different payees (one payee who moved should be merged).",
    "ocr_corrected": "The payee name on this image-read W-9 was spelling-corrected and the TIN on the payment list does "
                     "not confirm it. Check the name that will print on the draft.",
    "spelling_fixed": "OCR spelling slips on this W-9 were corrected from the payment list or the word list.",
    "fuzzy_name": "Matched to a W-9 by a similar name, not an exact one.",
    "name_mismatch": "Name on the payment list does not resemble the W-9 name.",
    "address_mismatch": "Address on the payment list differs from the W-9. Drafts use the W-9 address.",
    "unknown_type": "Payment type not recognised; the desk cannot tell which box it belongs in.",
    "bad_amount": "A payment row has an amount the desk could not read.",
    "low_confidence": "Part of the W-9 was hard to read. Check the highlighted fields.",
    "w9_elsewhere": "A W-9 with this name is already used by another vendor at a different address; not reused. "
                    "If it is the same payee, link it in review.",
    "substitute_w9": "Substitute W-9 (not the IRS layout). It carries the certifications under penalties of perjury "
                     "(Instructions for the Requester of Form W-9, Substitute Form W-9).",
    "substitute_no_cert": "Substitute W-9 without the certification wording (penalties of perjury, backup withholding, "
                          "U.S. person). Not a valid W-9 for the file; request the official form.",
    "w9_shared": "This W-9 also matches another vendor line (possible duplicate vendor).",
    "split_payee": "Rows under this vendor name disagree; it may be two payees sharing a name. Split or confirm before drafting.",
    "year_unknown": "No published threshold encoded for this tax year. Enter it before drafting.",
    # info only (never sends to review)
    "below_threshold": "Below the reporting threshold for the year.",
    "card_paid": "Paid by card or a payment app: reported on Form 1099-K by the payment settlement entity (i1099mec).",
    "goods": "Merchandise, freight, telephone or storage: not reportable on 1099-NEC/MISC (i1099mec Exceptions).",
    "no_w9_small": "No W-9 on file; under the threshold so no form is needed.",
    "foreign_partners": "Line 3b checked (foreign partners, owners or beneficiaries).",
    "unproven": "The automatic draft was not backed by two independent sources agreeing on this recipient's TIN, name and address. Check the W-9, the payment ledger and, when present, last year's 1099 or the bank-coded vendor payments before drafting.",
    "substitute_unconfirmed": "Substitute W-9 without confirmed certification meaning plus a signature and date. Marked substitute, unconfirmed; request a complete certified form, or confirm it in review.",
    "corp_signal": "A corporation signal (W-9 line 3, a Corp/Inc name ending, or last year's register) is present. Corp-exempt boxes were not drafted; review unless two sources agree on the entity type.",
    "line3_unread": "Official W-9 line 3 (the tax-classification checkboxes) was not read. Confirm the entity type before drafting.",
    "type_unproven": "The entity type is not proven by two agreeing sources (line 3 plus a name ending or last year's register). Confirm it before drafting.",
    "unread_printed_field": "A printed field (name, TIN, street or city/state/ZIP) on the matched current W-9 was not positively read, or does not agree with a second source. Confirm the recipient before drafting; an unread field is not filled from last year's register or the payment list.",
    "entity_judgment": "This entity type needs a look (LLC taxed as a partnership, a medical or health-care corporation, or an unclear classification) before an automatic draft.",
}

INFO = {"substitute_w9", "spelling_fixed", "shared_name", "below_threshold", "card_paid", "goods", "no_w9_small", "foreign_partners", "corp_exempt"}
HOLD = {"substitute_no_cert", "substitute_unconfirmed", "missing_w9", "w9_said_on_file", "no_tin", "year_unknown", "split_payee"}


def _flag(code, extra=""):
    lvl = "info" if code in INFO else ("hold" if code in HOLD else "review")
    t = FLAG_TEXT[code] + (f" {extra}" if extra else "")
    return {"code": code, "level": lvl, "text": t}


def w9_names(f):
    out = [N.norm_name(f.get("name")), N.norm_name(f.get("business"))]
    for s in (f.get("name"), f.get("business")):
        d = N.dba_part(s)
        if d:
            out.append(d)
    return [x for x in out if x]


def w9_tin(f):
    return R.tin_check(f.get("ssn", ""), f.get("ein", ""))


def _spelling(v, f):
    """Near-misses between the list and an image-read W-9 ('Okafor Courler' vs 'Okafor Courier'): likely OCR slips."""
    import difflib
    off = []
    vn = [N.compact(N.norm_name(n)) for n in v["names"]]
    for k in ("name", "business"):
        w = N.compact(N.norm_name(f.get(k)))
        if not w or not vn:
            continue
        best = max(difflib.SequenceMatcher(None, w, a).ratio() for a in vn)
        if 0.8 <= best < 1.0 and w not in vn:
            # only when no list name matches this or the other W-9 name exactly
            other = N.compact(N.norm_name(f.get("business" if k == "name" else "name")))
            if other not in vn:
                off.append(f"{k} '{f.get(k)}'")
    for k, a, b in (("address", v.get("address"), f.get("address")), ("city", v.get("citystatezip"), f.get("citystatezip"))):
        x, y = N.compact(N.norm_street(a)), N.compact(N.norm_street(b))
        if x and y and x != y and difflib.SequenceMatcher(None, x, y).ratio() >= 0.8:
            off.append(f"{k} '{b}'")
    return off


PARTICLES = {"de", "del", "della", "di", "da", "dos", "das", "du", "la", "le", "van", "von", "der", "den", "y", "e",
             "and", "of", "the", "for", "at", "on", "in", "dba", "d/b/a", "a", "an", "to", "by"}


def _name_fragments(f):
    """Words in an image-read name that start in lower case ('Anouk Yos hida'): OCR split or mangled the name, so the
    printed recipient name cannot be trusted without a look."""
    out = []
    for k in ("name", "business"):
        for w in (f.get(k) or "").split():
            if re.match(r"[a-z]", w) and w.lower().strip(".,") not in PARTICLES:
                out.append(f"{k} '{w}'")
    return out


ENTITY_WORDS = {"trust", "estate", "llc", "inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "llp",
                "lp", "pllc", "pc", "pa", "partners", "partnership", "foundation", "association", "group"}


def _entity_word_dropped(v, f):
    """Every word of the W-9 name as read is in the payment-list name, and the list name has more real words that
    neither W-9 line holds: the read probably cut the name short."""
    got = " ".join([(f.get("name") or ""), (f.get("business") or "")])
    gw = set(re.findall(r"[a-z0-9]+", got.lower()))
    nw = set(re.findall(r"[a-z0-9]+", (f.get("name") or "").lower()))
    if not nw:
        return ""
    for name in v.get("names") or [v.get("name") or ""]:
        lw = re.findall(r"[a-z0-9]+", name.lower())
        if nw <= set(lw):
            # every W-9 name word is in the list name, and the list name has a real word the W-9 lines lack
            # ('Rasmussen' vs 'Cormac Rasmussen'; 'Featherstone Family' vs '... Family Trust')
            miss = [w for w in lw if w not in gw and not w.isdigit() and len(w) > 1 and w not in LIST_NOISE]
            if miss:
                return f"('{f.get('name')}' vs '{name}')"
    return ""


LIST_NOISE = {"dba", "acct", "account", "no", "the", "and", "of", "vendor", "inv", "ref", "attn", "c", "o", "svcs",
              "assoc", "mgmt", "eng"}


def _respell(w9, v):
    """The W-9 with OCR slips fixed toward this vendor's own payment-list words, plus every change made (the reader's
    word-list fixes and these)."""
    from . import spell as SP
    lex = SP.base_lexicon() | SP.ledger_words(*v["names"], v.get("address"), v.get("citystatezip"))
    f = dict(w9["fields"])
    changes = list(w9.get("spelled") or [])
    for k in ("name", "business", "address", "citystatezip"):
        new, ch = SP.fix_text(f.get(k, ""), lex)
        if ch:
            changes.append({"field": k, "was": f.get(k, ""), "now": new})
            f[k] = new
    if not changes:
        return w9, []
    return {**w9, "fields": f}, changes


def match(vendors, w9s, sources=None):
    """Assign each vendor a W-9 (index into w9s) and how: tin, name, fuzzy, or none."""
    ok = [i for i, w in enumerate(w9s) if not w.get("error")]
    tins = {}
    for i in ok:
        t, _, _ = w9_tin(w9s[i]["fields"])
        if len(t) == 9:
            tins.setdefault(t, i)
    res = {}
    used = {}
    # 1. TIN
    for v in vendors:
        if v["tin"] and v["tin"] in tins:
            i = tins[v["tin"]]
            res[v["id"]] = (i, "tin", 1.0)
            used.setdefault(i, []).append(v["id"])
    # 1b. unique prior-year / bank TIN when the list has none
    from . import sidecartin as ST
    ST.assign(vendors, w9s, ok, res, used, sources)
    # 2–3. unique name, then unique fuzzy, across all candidates including cousins
    from . import uniquematch as UM
    UM.assign(vendors, w9s, ok, res, used)
    for v in vendors:
        res.setdefault(v["id"], (None, "none", 0.0))
    return res, used


def decide(v, w9, how, shared, year):
    """Forms, flags and decision for one vendor. w9 is the read W-9 dict or None."""
    flags = []
    forms = {}
    tot = v["totals"]
    if v.get("card_total"):
        flags.append(_flag("card_paid", f"${v['card_total']:,.2f}"))
    if tot.get("goods"):
        flags.append(_flag("goods", f"${tot['goods']:,.2f}"))
    if tot.get("unknown"):
        flags.append(_flag("unknown_type", f"${tot['unknown']:,.2f} ({', '.join(v.get('type_raw') or []) or 'blank'})"))
    if v.get("bad_amounts"):
        flags.append(_flag("bad_amount", "rows " + ", ".join(str(r) for r in v["bad_amounts"])))
    if v.get("conflicts"):
        flags.append(_flag("split_payee", "(" + "; ".join(v["conflicts"]) + ")"))
    if R.threshold(year, "nec") is None:
        flags.append(_flag("year_unknown", str(year)))
        return {"forms": [], "flags": flags, "decision": "hold", "reportable": {}}
    reportable = {}
    for k, amt in tot.items():
        kd = R.kind(k)
        if not kd or not kd.get("form") or amt <= 0:
            continue
        if amt >= R.threshold(year, kd["threshold"]) - 0.004:
            reportable[k] = amt
    f = (w9 or {}).get("fields") or {}
    cls = f.get("classification", "")
    corp = cls in ("c_corp", "s_corp") or (cls == "llc" and f.get("llc_code") in ("C", "S"))
    if w9:
        conf = w9.get("conf") or {}
        low = [k for k in KEY_FIELDS if conf.get(k, 1.0) < CONF_OK]
        if low:
            flags.append(_flag("low_confidence", "(" + ", ".join(low) + ")"))
        if f.get("foreign_partners"):
            flags.append(_flag("foreign_partners"))
        if how == "fuzzy":
            flags.append(_flag("fuzzy_name", f"'{v['name']}' ~ '{f.get('name')}'"))
        if how == "tin":
            vn = [N.norm_name(n) for n in v["names"]]
            s = max(N.similarity(a, b) for a in vn for b in w9_names(f) or [""])
            if s < 0.6:
                flags.append(_flag("name_mismatch", f"'{v['name']}' vs '{f.get('name')}'"))
        t, typ, probs = w9_tin(f)
        if v["tin"] and len(t) == 9 and v["tin"] != t:
            flags.append(_flag("tin_mismatch"))
        if w9.get("source") == "ocr":
            off = _spelling(v, f)
            if off:
                flags.append(_flag("ocr_spelling", "(" + "; ".join(off) + ")"))
            frag = _name_fragments(f)
            if frag:
                flags.append(_flag("name_fragment", "(" + ", ".join(frag) + ")"))
        unsure = (w9.get("substitute") or {}).get("label_doubt") or []
        if unsure:
            flags.append(_flag("label_unsure", "(" + ", ".join(unsure) + ")"))
        unread = (w9.get("substitute") or {}).get("unread") or []
        if unread:
            # round 8, by structure: a line no field took and no rule explains blocks automatic drafting
            flags.append(_flag("unread_text", "; ".join(f"'{t[:40]}'" for t in unread[:4])))
        gate = RG.problems(w9)
        if gate:
            # round 9, by structure: no automatic draft unless the recipient block passes desk1099/recipgate.py
            flags.append(_flag("recipient_unconfirmed", "; ".join(gate[:4])))
        cut = _entity_word_dropped(v, f)
        if cut:
            flags.append(_flag("name_cut", cut))
        gap = [k for k in ("name", "address", "citystatezip") if not (f.get(k) or "").strip()]
        if gap:
            # a 1099 needs the recipient's name and full address from the W-9: never drafted unseen with a blank
            flags.append(_flag("recipient_incomplete", "(" + ", ".join(gap) + ")"))
        same = N.same_address(v.get("address"), v.get("citystatezip"), f.get("address"), f.get("citystatezip"))
        if same is False:
            flags.append(_flag("address_mismatch"))
        if shared:
            flags.append(_flag("w9_shared"))
    if not reportable:
        if not w9:
            flags.append(_flag("no_w9_small") if tot else _flag("below_threshold"))
        else:
            flags.append(_flag("below_threshold"))
        # doubts that do not change "no form" are dropped to info, except an unknown payment type or bad amount
        keep = [x for x in flags if x["level"] == "info" or x["code"] in ("unknown_type", "bad_amount")]
        return {"forms": [], "flags": keep, "decision": "no_form", "reportable": {}}
    # reportable from here
    if not w9:
        flags.append(_flag("w9_said_on_file") if v.get("w9_flag") else _flag("missing_w9"))
        if v.get("w9_elsewhere"):
            flags.append(_flag("w9_elsewhere", f"({v['w9_elsewhere']})"))
        return {"forms": _forms(reportable), "flags": flags, "decision": "hold", "reportable": reportable}
    sub = w9.get("substitute")
    if sub:
        if sub.get("certification") and not sub.get("unconfirmed"):
            flags.append(_flag("substitute_w9"))
        elif sub.get("certification") and sub.get("unconfirmed"):
            flags.append(_flag("substitute_unconfirmed"))
        else:
            flags.append(_flag("substitute_no_cert"))
    t, typ, probs = w9_tin(f)
    if not t:
        flags.append(_flag("no_tin"))
    elif probs:
        flags.append(_flag("tin_problem", "; ".join(probs)))
    if f.get("exempt_code"):
        flags.append(_flag("exempt_code", f"(code {f['exempt_code']})"))
    if cls == "llc":
        code = f.get("llc_code")
        flags.append(_flag("llc_corp" if code in ("C", "S") else "llc_partnership" if code == "P" else "llc_no_code"))
    elif cls == "other":
        flags.append(_flag("class_other", f"('{f.get('other_text', '')}')"))
    elif cls in ("", "multiple"):
        flags.append(_flag("class_unclear"))
    if "attorney_fees" in reportable or "attorney_proceeds" in reportable:
        flags.append(_flag("attorney"))
    if corp and "medical" in reportable:
        flags.append(_flag("medical_corp"))
    if sub and (not sub.get("certification") or sub.get("unconfirmed")):
        # an uncertified or unconfirmed substitute is not a valid W-9, so its corporation box cannot exempt anything:
        # hold for a proper W-9 with the full drafts behind the hold
        return {"forms": _forms(reportable), "flags": flags, "decision": "hold", "reportable": reportable}
    if corp:
        kept = {k: a for k, a in reportable.items() if not R.kind(k).get("corp_exempt")}
        dropped = sorted(set(reportable) - set(kept))
        if dropped:
            flags.append(_flag("corp_exempt", "(" + ", ".join(dropped) + ")"))
        reportable = kept
    if not reportable:
        return {"forms": [], "flags": flags, "decision": "no_form", "reportable": {}}
    dec = "hold" if not t or v.get("conflicts") or (sub and not sub.get("certification")) else "issue"
    return {"forms": _forms(reportable), "flags": flags, "decision": dec, "reportable": reportable}


def _forms(reportable):
    out = {}
    for k, amt in reportable.items():
        kd = R.kind(k)
        fm = out.setdefault(kd["form"], {"form": kd["form"], "boxes": {}})
        fm["boxes"][kd["box"]] = round(fm["boxes"].get(kd["box"], 0.0) + amt, 2)
    return [out[k] for k in sorted(out)]


def build(vendors, w9s, year, sources=None):
    """Vendor decisions plus the W-9 table. Each vendor gets review=True when any flag is review or hold."""
    m, used = match(vendors, w9s, sources)
    out = []
    for v in vendors:
        i, how, score = m[v["id"]]
        w9 = w9s[i] if i is not None else None
        spelled = []
        if w9 and w9.get("source") == "ocr":
            w9, spelled = _respell(w9, v)
        hits = LG.check(w9["fields"]) if w9 else []
        if hits:
            # printed form text never becomes a recipient line: blank it, and hold the vendor for a look
            w9 = dict(w9, fields={**w9["fields"], **{k: "" for k, _, _ in hits}})
        d = decide(v, w9, how, i is not None and len(used.get(i, [])) > 1, year)
        if hits:
            d["flags"].append(_flag("label_in_recipient", "(" + "; ".join(f"{k} '{val}': {why}" for k, val, why in hits) + ")"))
        rec = dict(v)
        rec.update({"w9": w9s[i]["id"] if w9 else None, "match": {"how": how, "score": score}, **d})
        if w9:
            t, typ, _ = w9_tin(w9["fields"])
            rec["recipient"] = {"name": w9["fields"].get("name", ""), "business": w9["fields"].get("business", ""),
                                "tin": t, "tin_type": typ, "address": w9["fields"].get("address", ""),
                                "citystatezip": w9["fields"].get("citystatezip", ""),
                                "classification": w9["fields"].get("classification", "")}
        else:
            rec["recipient"] = {"name": v["name"], "business": "", "tin": v["tin"], "tin_type": "", "address": v["address"],
                                "citystatezip": v["citystatezip"], "classification": ""}
        if spelled:
            named = [c for c in spelled if c["field"] in ("name", "business")]
            if named and how != "tin":
                d["flags"].append(_flag("ocr_corrected", "(" + "; ".join(f"{c['was']} -> {c['now']}" for c in named) + ")"))
            else:
                d["flags"].append(_flag("spelling_fixed", "(" + "; ".join(f"{c['was']} -> {c['now']}" for c in spelled) + ")"))
            rec["spelled"] = spelled
        rec["review"] = any(f["level"] in ("review", "hold") for f in d["flags"])
        rec["status"] = "pending" if rec["review"] else "auto"
        out.append(rec)
    by_id = {r["id"]: r for r in out}
    for r in out:
        sib = [by_id[x] for x in r.get("shares_name_with") or [] if x in by_id]
        if not sib:
            continue
        group = [r] + sib
        w9ids = [g["w9"] for g in group]
        if all(w9ids) and len(set(w9ids)) == len(w9ids):
            r["flags"].append(_flag("shared_name", "(" + ", ".join(g["id"] for g in sib) + ")"))
        else:
            tot = sum(sum(g["totals"].values()) for g in group)
            r["flags"].append(_flag("shared_name_check", f"({', '.join(g['id'] for g in sib)}; ${tot:,.2f} together)"))
        r["review"] = any(f["level"] in ("review", "hold") for f in r["flags"])
        r["status"] = "pending" if r["review"] else "auto"
    for w in w9s:
        w["used_by"] = [vid for i, vids in used.items() if w9s[i] is w for vid in vids]
    from . import proof as PR
    PR.apply_vendor_proofs(out, sources or {}, year, w9s_by_id={w["id"]: w for w in w9s if w.get("id")})
    from . import smallpay as SP
    SP.apply_noform_when_under(out, sources or {}, year)
    return out
