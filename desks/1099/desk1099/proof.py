"""External proof for automatic 1099 drafts.

Rule readers lose to unseen wording. An automatic draft is allowed only when at least two
independent sources agree on the recipient's TIN, name and address, that agreement is
re-derived here (a stored proof object is never trusted), and the drafted recipient comes
from the agreement. One source is never enough. Anything unproven goes to review, not a guess.

Sources the desk will take: the payment ledger, a confirmed current W-9 (recipgate silent and
complete), prior_year.json (last year's issued 1099 register), and bank_payments.csv (coded
vendor payments, including a Bank Rec Desk export for the same invented client).

Not Boyd-signed. Not tax, accounting, or legal advice.
"""
import csv
import json
import os
import re

from . import names as N
from . import recipgate as RG
from . import rules as R

NAME_MIN = 0.88

# Soft flags are about an untrusted W-9 read. When the draft recipient comes from a
# re-derived agreement that does not use those W-9 values, they no longer block auto.
SOFT = {
    "recipient_unconfirmed", "unread_text", "label_unsure", "low_confidence", "ocr_spelling",
    "name_fragment", "fuzzy_name", "name_cut", "recipient_incomplete", "address_mismatch",
    "name_mismatch", "ocr_corrected", "label_in_recipient",
}
SOFT_CLASS = {"llc_corp"}
# These still block an automatic draft even when identity is proven.
HARD = {
    "substitute_no_cert", "substitute_unconfirmed", "missing_w9", "w9_said_on_file", "no_tin", "year_unknown",
    "split_payee", "tin_mismatch", "tin_problem", "w9_shared", "shared_name_check",
    "bad_amount", "unknown_type", "w9_elsewhere", "exempt_code", "class_other",
    "llc_no_code", "attorney", "medical_corp", "llc_partnership", "class_unclear",
    "line3_unread", "unread_printed_field", "entity_judgment",
}

BANK_PAYEE = ("payee", "vendor", "vendor / payee (dba)", "vendor/payee", "remit-to name", "pay to",
              "beneficiary", "name", "supplier")
BANK_TIN = ("tin", "tin (ssn/ein)", "tax id", "tax id #", "ein/ssn", "federal id", "fed tax id",
            "taxpayer id no.", "taxpayer id")
BANK_AMT = ("amount", "amt paid", "payment amount", "disbursed ($)", "net pmt amt", "total spend",
            "debit", "debit amt")
BANK_DATE = ("date", "check date", "txn date")
BANK_CODE = ("code", "account", "gl account", "expense category", "type")


class ExportRefused(RuntimeError):
    """The batch still has an automatic draft that does not re-derive."""


def tin9(v):
    d = re.sub(r"\D", "", v or "")
    return d if len(d) == 9 else ""


def names_agree(a, b):
    """Two payee names refer to the same person or business, strictly enough to auto-draft."""
    cands_a = [x for x in (a, N.norm_name(a or ""), N.dba_part(a or "") or "") if x]
    cands_b = [x for x in (b, N.norm_name(b or ""), N.dba_part(b or "") or "") if x]
    if not cands_a or not cands_b:
        return False
    for x in cands_a:
        for y in cands_b:
            if N.compact(x) and N.compact(x) == N.compact(y):
                return True
            if N.similarity(x, y) >= NAME_MIN or N.similarity(N.compact(x), N.compact(y)) >= NAME_MIN:
                return True
    return False


def names_of(rec):
    out = []
    for k in ("name", "business"):
        v = (rec.get(k) or "").strip()
        if v:
            out.append(v)
    for v in rec.get("names") or []:
        if v and v not in out:
            out.append(v)
    return out


def any_name_agree(a, b):
    return any(names_agree(x, y) for x in names_of(a) or [""] for y in names_of(b) or [""])


def addr_agree(a, b):
    if not (a.get("address") and b.get("address")):
        return None
    return N.same_address(a.get("address"), a.get("citystatezip"),
                          b.get("address"), b.get("citystatezip"))


def is_corp(cls, llc_code=""):
    return cls in ("c_corp", "s_corp") or (cls == "llc" and llc_code in ("C", "S"))


def _flag(code, extra=""):
    from .engine import FLAG_TEXT, INFO, HOLD
    lvl = "info" if code in INFO else ("hold" if code in HOLD else "review")
    text = FLAG_TEXT.get(code, code)
    if extra:
        text = f"{text} {extra}".strip()
    return {"code": code, "level": lvl, "text": text}


def words(s):
    return " ".join((s or "").replace(",", " ").split()).casefold()


def recipient_exact(a, b):
    """Printed name, TIN and address match the re-derived agreement exactly (word for word)."""
    if not a or not b:
        return False
    if tin9(a.get("tin")) != tin9(b.get("tin")) or not tin9(a.get("tin")):
        return False
    if words(a.get("name")) != words(b.get("name")) or not words(a.get("name")):
        return False
    if words(a.get("business")) != words(b.get("business")):
        return False
    if words(a.get("address")) != words(b.get("address")) or not words(a.get("address")):
        return False
    if words(a.get("citystatezip")) != words(b.get("citystatezip")):
        return False
    return True


def printed_matches_proof(v, proof, sources=None, w9=None):
    """The printed name, TIN and address must match the re-derived agreement exactly.

    Exact means word-for-word identity with the proof recipient, or with at least
    one of the agreeing sources; every other source in the agreement must still
    agree (same TIN, names_agree, addresses agree). This lets a TIN-backed
    spelling correction print the ledger street when the W-9 only agrees fuzzily,
    and still blocks a printed street that no agreeing source actually states.
    """
    printed = v.get("recipient") or {}
    rec = (proof or {}).get("recipient") or {}
    if recipient_exact(printed, rec):
        return True
    if not proof:
        return False
    parts, _ = _available(v, w9 if w9 is not None else v.get("_w9"), sources or {})
    used = [p for p in parts if p.get("origin") in set(proof.get("origins") or [])]
    if len(used) < 2 and used:
        # bank-only second source may still be in parts
        used = [p for p in parts if p.get("origin") in set(proof.get("origins") or [])]
    def identity_exact(p):
        if tin9(printed.get("tin")) != tin9(p.get("tin")) or not tin9(p.get("tin")):
            return False
        if words(printed.get("name")) != words(p.get("name") or "") and words(printed.get("name")) != words(p.get("business") or ""):
            return False
        if not (p.get("address") or "") or words(printed.get("address")) != words(p.get("address") or ""):
            return False
        if words(printed.get("citystatezip")) != words(p.get("citystatezip") or ""):
            return False
        if (p.get("business") or "") and words(printed.get("business") or "") not in ("", words(p.get("business"))):
            return False
        return True
    if not any(identity_exact(p) for p in used):
        return False
    for p in used:
        if tin9(p.get("tin")) and tin9(p.get("tin")) != tin9(printed.get("tin")):
            return False
        if names_of(p) and not any_name_agree(printed, p):
            return False
        if p.get("address") and addr_agree(printed, p) is False:
            return False
    return True


def recipient_shape_ok(rec):
    """The values that would print must be name/address-shaped and not form text."""
    fake = {"fields": {"name": rec.get("name") or "", "business": rec.get("business") or "",
                       "address": rec.get("address") or "", "citystatezip": rec.get("citystatezip") or ""},
            "source": "proof", "substitute": None}
    return not RG.problems(fake)


def w9_confirmed(w9):
    if not w9 or w9.get("error") or not (w9.get("fields") or {}):
        return False
    f = w9["fields"]
    if RG.problems(w9):
        return False
    if not (f.get("name") or "").strip():
        return False
    if not (f.get("address") or "").strip() or not (f.get("citystatezip") or "").strip():
        return False
    from .engine import w9_tin
    t, _, _ = w9_tin(f)
    return bool(tin9(t))


def _w9_rec(w9):
    from .engine import w9_tin
    f = w9["fields"]
    t, typ, _ = w9_tin(f)
    return {"origin": "w9", "name": f.get("name") or "", "business": f.get("business") or "",
            "tin": tin9(t), "tin_type": typ, "address": f.get("address") or "",
            "citystatezip": f.get("citystatezip") or "", "classification": f.get("classification") or "",
            "llc_code": f.get("llc_code") or ""}


def _ledger_rec(v):
    return {"origin": "ledger", "name": v.get("name") or "", "business": "",
            "names": list(v.get("names") or [v.get("name") or ""]),
            "tin": tin9(v.get("tin")), "tin_type": "", "address": v.get("address") or "",
            "citystatezip": v.get("citystatezip") or "", "classification": "", "llc_code": "",
            "total": round(sum((v.get("totals") or {}).values()), 2)}


def load_prior_year(path):
    if not path or not os.path.isfile(path):
        return []
    with open(path) as f:
        data = json.load(f)
    forms = data.get("forms") if isinstance(data, dict) else data
    out = []
    for row in forms or []:
        out.append({
            "origin": "prior_year", "name": row.get("name") or "", "business": row.get("business") or "",
            "tin": tin9(row.get("tin")), "tin_type": row.get("tin_type") or "",
            "address": row.get("address") or "", "citystatezip": row.get("citystatezip") or "",
            "classification": row.get("classification") or "", "llc_code": row.get("llc_code") or "",
            "form": row.get("form") or "", "boxes": row.get("boxes") or {},
            "amount": float(row.get("amount") or 0),
        })
    return out


def _norm_header(h):
    return re.sub(r"\s+", " ", (h or "").strip().lower())


def _pick(row, names):
    want = set(names)
    for k, v in row.items():
        if _norm_header(k) in want:
            return v
    return ""


def load_bank_payments(path):
    """A csv or json list of coded vendor payments. Column names are matched loosely so a Bank Rec
    export or a simple payee/tin/amount sheet both load."""
    if not path or not os.path.isfile(path):
        return []
    if path.lower().endswith(".json"):
        with open(path) as f:
            data = json.load(f)
        rows = data.get("payments") if isinstance(data, dict) else data
        rows = list(rows or [])
    else:
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        payee = str(_pick(r, BANK_PAYEE) or r.get("payee") or r.get("vendor") or "")
        tin = tin9(_pick(r, BANK_TIN) or r.get("tin") or "")
        raw_amt = _pick(r, BANK_AMT) or r.get("amount") or 0
        try:
            amt = float(str(raw_amt).replace(",", "").replace("$", "") or 0)
        except ValueError:
            continue
        out.append({
            "origin": "bank", "name": payee, "business": "", "tin": tin, "tin_type": "",
            "address": str(_pick(r, ("address", "street", "remit-to street")) or r.get("address") or ""),
            "citystatezip": str(_pick(r, ("citystatezip", "city/st/zip", "city state zip")) or
                                r.get("citystatezip") or ""),
            "amount": amt, "date": str(_pick(r, BANK_DATE) or r.get("date") or ""),
            "code": str(_pick(r, BANK_CODE) or r.get("code") or ""),
        })
    return out


def load_from_client(client, payment_path=None):
    """Sidecar files live in the client folder (next to client.json or the payment list)."""
    client = client or {}
    folder = client.get("_dir") or ""
    if not folder and payment_path:
        folder = os.path.dirname(os.path.abspath(payment_path))
    prior = client.get("prior_year") or (os.path.join(folder, "prior_year.json") if folder else "")
    bank = client.get("bank_payments") or ""
    if not bank and folder:
        for name in ("bank_payments.csv", "bank_payments.json"):
            p = os.path.join(folder, name)
            if os.path.isfile(p):
                bank = p
                break
    prior_path = prior if (prior and os.path.isfile(prior)) else ""
    bank_path = bank if (bank and os.path.isfile(bank)) else ""
    return {"prior": load_prior_year(prior_path), "bank": load_bank_payments(bank_path)}


def _index_hits(items, v):
    """Rows that belong to this vendor: same 9-digit TIN, or a unique name agreement when no TIN hits."""
    t = tin9(v.get("tin"))
    if t:
        hits = [r for r in items if r.get("tin") == t]
        if hits:
            return hits
    named = [r for r in items if any_name_agree(v, r)]
    tins = {r.get("tin") for r in named if r.get("tin")}
    if len(tins) > 1:
        placed = [r for r in named if addr_agree(v, r) is True]
        if len(placed) == 1:
            return placed
        return []
    return named


def _pair_agree(a, b):
    """TIN (if both have one) and name agree; address does not disagree.

    Two sources that both state a street must agree on it. A source that has no
    street does not by itself block agreement; the printed recipient must still
    exact-match a source that does state the street (see printed_matches_proof).
    """
    ta, tb = tin9(a.get("tin")), tin9(b.get("tin"))
    if ta and tb and ta != tb:
        return False
    if not any_name_agree(a, b):
        return False
    if addr_agree(a, b) is False:
        return False
    return True


def _conflict(recs):
    """Any two identity sources that both state a TIN, name, or address and disagree."""
    for i, a in enumerate(recs):
        for b in recs[i + 1:]:
            origins = {a.get("origin"), b.get("origin")}
            if "bank" in origins:
                continue
            ta, tb = tin9(a.get("tin")), tin9(b.get("tin"))
            if ta and tb and ta != tb:
                return "tin"
            if names_of(a) and names_of(b) and not any_name_agree(a, b):
                return "name"
            if addr_agree(a, b) is False:
                return "address"
    return None


def _bank_for(v, bank_lines):
    hits = _index_hits(bank_lines, v)
    if not hits:
        return None, None
    total = round(sum(r["amount"] for r in hits), 2)
    ledger_total = round(sum((v.get("totals") or {}).values()), 2)
    tied = abs(total - ledger_total) <= 0.01
    bundle = {"origin": "bank", "name": hits[0].get("name") or v.get("name") or "",
              "business": "", "tin": next((r["tin"] for r in hits if r.get("tin")), ""),
              "tin_type": "", "address": next((r["address"] for r in hits if r.get("address")), ""),
              "citystatezip": next((r["citystatezip"] for r in hits if r.get("citystatezip")), ""),
              "total": total, "tied": tied, "lines": len(hits)}
    return bundle, tied


def _class_from(parts):
    """A classification we will trust: confirmed W-9 first, else prior year, if they do not conflict."""
    w9c = next((p for p in parts if p.get("origin") == "w9" and p.get("classification")), None)
    pr = next((p for p in parts if p.get("origin") == "prior_year" and p.get("classification")), None)
    if w9c and pr:
        if is_corp(w9c.get("classification"), w9c.get("llc_code")) != is_corp(pr.get("classification"), pr.get("llc_code")):
            return None, "", "conflict"
        return w9c.get("classification"), w9c.get("llc_code") or "", "w9"
    if w9c:
        return w9c.get("classification"), w9c.get("llc_code") or "", "w9"
    if pr:
        return pr.get("classification"), pr.get("llc_code") or "", "prior_year"
    return None, "", None


def _pick_recipient(parts):
    """Prefer a confirmed W-9, then the prior-year register, then the ledger. All must already agree."""
    for origin in ("w9", "prior_year", "ledger"):
        p = next((x for x in parts if x.get("origin") == origin), None)
        if not p:
            continue
        rec = {"name": p.get("name") or "", "business": p.get("business") or "",
               "tin": tin9(p.get("tin")), "tin_type": p.get("tin_type") or "",
               "address": p.get("address") or "", "citystatezip": p.get("citystatezip") or ""}
        if origin == "ledger" and not rec["business"]:
            # ledger often has a single payee name; leave business empty
            pass
        # address must be present; if this source lacks one, try the next
        if rec["name"] and rec["address"] and rec["citystatezip"] and rec["tin"]:
            if not rec["tin_type"]:
                rec["tin_type"] = next((x.get("tin_type") for x in parts if x.get("tin_type")), "")
            return rec, origin
    return None, None


def _usable_conflict_rec(w9):
    """Fields on a matched W-9 that can veto an automatic draft even when recipgate
    will not confirm the page for printing. Form-text names are ignored; a 9-digit
    TIN or a real-looking street still counts as a stated value."""
    if not w9 or w9.get("error") or not (w9.get("fields") or {}):
        return None
    rec = _w9_rec(w9)
    rec["origin"] = "w9_conflict"
    name_probe = {"fields": {"name": rec["name"], "business": rec["business"],
                             "address": "", "citystatezip": ""}, "source": "w9", "substitute": None}
    if RG.problems(name_probe):
        rec["name"] = ""
        rec["business"] = ""
    addr_probe = {"fields": {"name": "", "business": "",
                             "address": rec["address"], "citystatezip": rec["citystatezip"]},
                  "source": "w9", "substitute": None}
    if RG.problems(addr_probe):
        rec["address"] = ""
        rec["citystatezip"] = ""
    if not rec["tin"] and not rec["address"]:
        return None
    return rec


def _available(v, w9, sources):
    parts = [_ledger_rec(v)]
    if w9 and w9_confirmed(w9):
        parts.append(_w9_rec(w9))
    prior_hits = _index_hits(sources.get("prior") or [], v)
    # also try confirmed W-9 TIN if the ledger had none
    if not prior_hits and w9 and w9_confirmed(w9):
        prior_hits = _index_hits(sources.get("prior") or [], _w9_rec(w9))
    if len(prior_hits) == 1:
        row = dict(prior_hits[0])
        row.setdefault("origin", "prior_year")
        parts.append(row)
    elif len({r.get("tin") for r in prior_hits if r.get("tin")}) > 1:
        return parts, "prior_ambiguous"
    bank, tied = _bank_for(v, sources.get("bank") or [])
    if bank is not None:
        parts.append(bank)
        if tied is False:
            return parts, "bank_total"
    why = _conflict([p for p in parts if p.get("origin") != "bank"])
    if why:
        return parts, why
    # A messy but matched W-9 still vetoes auto when its usable TIN or street
    # disagrees with the other identity sources.
    if w9 and not any(p.get("origin") == "w9" for p in parts):
        cr = _usable_conflict_rec(w9)
        if cr:
            why = _conflict([p for p in (parts + [cr]) if p.get("origin") != "bank"])
            if why:
                return parts, why
    return parts, None


def qualify_proof(v, sources, w9=None):
    """Build a proof from the sources, ignoring any stored auto_proof on the vendor."""
    sources = sources or {}
    w9 = w9 if w9 is not None else (v.get("_w9") or None)
    parts, why = _available(v, w9, sources)
    if why:
        return None
    # need two sources that agree, covering TIN, name and address
    identity = [p for p in parts if p.get("origin") in ("ledger", "w9", "prior_year")]
    bank = next((p for p in parts if p.get("origin") == "bank"), None)
    agreeing = []
    for i, a in enumerate(identity):
        for b in identity[i + 1:]:
            if _pair_agree(a, b):
                pair = [a, b]
                if bank and bank.get("tied") and (any_name_agree(a, bank) or (tin9(a.get("tin")) and tin9(a.get("tin")) == tin9(bank.get("tin")))):
                    pair = pair + [bank]
                agreeing.append(pair)
        if bank and bank.get("tied") and _pair_agree(a, bank):
            # bank can be a second source only when it also carries an address, or a third
            if bank.get("address") and bank.get("citystatezip"):
                agreeing.append([a, bank])
    if not agreeing:
        return None
    # prefer a pair that includes a confirmed W-9, then prior year, then the longest
    def rank(pair):
        origins = {p["origin"] for p in pair}
        return (("w9" in origins) + ("prior_year" in origins) + ("bank" in origins), len(pair))
    pair = sorted(agreeing, key=rank, reverse=True)[0]
    rec, used = _pick_recipient(pair)
    if not rec or not used:
        return None
    if not recipient_shape_ok(rec):
        return None
    cls, llc, cls_from = _class_from(pair)
    if cls_from == "conflict":
        return None
    origins = [p["origin"] for p in pair]
    kind = "+".join(origins)
    return {
        "kind": kind,
        "origins": origins,
        "recipient": rec,
        "recipient_from": used,
        "classification": cls or "",
        "llc_code": llc,
        "class_from": cls_from or "",
        "totals_tie": bool(bank and bank.get("tied")) if bank else None,
    }


def verify_auto_proof(v, sources, proof=None, w9=None):
    """Re-derive the proof. A stored object is not itself evidence."""
    fresh = qualify_proof(v, sources, w9=w9)
    proof = proof if proof is not None else v.get("auto_proof")
    if not fresh or not proof:
        return False, "no proof"
    if set(fresh.get("origins") or []) != set(proof.get("origins") or []):
        return False, "origins"
    fr, pr = fresh.get("recipient") or {}, proof.get("recipient") or {}
    if tin9(fr.get("tin")) != tin9(pr.get("tin")):
        return False, "tin"
    if not names_agree(fr.get("name"), pr.get("name")):
        return False, "name"
    if addr_agree(fr, pr) is False:
        return False, "address"
    if not recipient_shape_ok(pr):
        return False, "shape"
    return True, "ok"


def _w9_for(v, w9s_by_id=None):
    if v.get("_w9"):
        return v["_w9"]
    return None


def _apply_recipient(v, proof):
    rc = dict(proof["recipient"])
    v["recipient"] = {
        "name": rc.get("name") or "", "business": rc.get("business") or "",
        "tin": tin9(rc.get("tin")), "tin_type": rc.get("tin_type") or v.get("recipient", {}).get("tin_type") or "",
        "address": rc.get("address") or "", "citystatezip": rc.get("citystatezip") or "",
        "classification": proof.get("classification") or v.get("recipient", {}).get("classification") or "",
    }
    return v


def _downgrade_soft(v, proof):
    """Soft reading flags stay on the record as info so a reviewer can still see them."""
    # Only downgrade when the printed recipient is not taken from the unconfirmed W-9.
    if proof.get("recipient_from") == "w9":
        # still allow a proven class to quiet an unclear-class flag
        for f in v.get("flags") or []:
            if proof.get("class_from") == "prior_year" and f.get("code") in SOFT_CLASS and f.get("level") in ("review", "hold"):
                f["level"] = "info"
        return
    for f in v.get("flags") or []:
        if f.get("code") in SOFT and f.get("level") in ("review", "hold"):
            f["level"] = "info"
        if proof.get("class_from") == "prior_year" and f.get("code") in SOFT_CLASS and f.get("level") in ("review", "hold"):
            f["level"] = "info"


def _remaining_hard(v):
    return [f for f in v.get("flags") or [] if f.get("code") in HARD and f.get("level") in ("review", "hold")]


def apply_corp_from_proof(v, proof, year):
    """If a proven class is a corporation, drop corp-exempt boxes (same rule as a confirmed W-9)."""
    if not proof or not is_corp(proof.get("classification"), proof.get("llc_code")):
        return v
    if any(f.get("code") == "substitute_no_cert" for f in v.get("flags") or []):
        return v
    forms = v.get("forms") or []
    reportable = dict(v.get("reportable") or {})
    if not reportable and forms:
        # rebuild reportable from forms
        for fm in forms:
            for box, amt in (fm.get("boxes") or {}).items():
                # leave as-is if we cannot map; engine already filled reportable on issue/hold
                pass
    kept = {}
    dropped = []
    for k, a in (v.get("reportable") or {}).items():
        kd = R.kind(k)
        if kd and kd.get("corp_exempt"):
            dropped.append(k)
        else:
            kept[k] = a
    if not dropped:
        return v
    v["reportable"] = kept
    # rebuild forms from kept
    out = {}
    for k, amt in kept.items():
        kd = R.kind(k)
        if not kd or not kd.get("form"):
            continue
        fm = out.setdefault(kd["form"], {"form": kd["form"], "boxes": {}})
        fm["boxes"][kd["box"]] = round(fm["boxes"].get(kd["box"], 0.0) + amt, 2)
    v["forms"] = [out[k] for k in sorted(out)]
    if not any(f.get("code") == "corp_exempt" for f in v.get("flags") or []):
        v.setdefault("flags", []).append(_flag("corp_exempt", "(" + ", ".join(sorted(set(dropped))) + ")"))
    if not kept:
        v["decision"] = "no_form"
    return v


def _demote(v, why):
    flags = v.setdefault("flags", [])
    if not any(f.get("code") == "unproven" for f in flags):
        flags.append(_flag("unproven", why))
    v["review"] = True
    v["status"] = "pending"
    v["auto_proof"] = None
    return v


def apply_vendor_proofs(vendors, sources, year, w9s_by_id=None):
    """Attach re-derived proof, apply a proven corporate exception, demote unproven autos,
    and promote a pending issue/no_form only when proof holds and no hard flag remains."""
    sources = sources or {}
    for v in vendors:
        w9 = None
        if w9s_by_id and v.get("w9"):
            w9 = w9s_by_id.get(v["w9"])
        w9 = w9 or v.get("_w9")
        if w9 and w9.get("substitute"):
            from . import subanchors as SA
            w9 = SA.accept_fields(v, w9, sources)
            # keep the vendor's stored fields in step with the accepted page
            if v.get("w9"):
                v.setdefault("recipient", {})
                # fields used downstream live on the W-9 object already referenced
        from . import classtype as CT
        CT.apply_type_signals(v, w9, sources, year)
        proof = qualify_proof(v, sources, w9=w9)
        ok = False
        if proof:
            ok, _ = verify_auto_proof(v, sources, proof, w9=w9)
        v["auto_proof"] = proof if ok else None
        if v["auto_proof"]:
            apply_corp_from_proof(v, v["auto_proof"], year)
        if v.get("decision") == "hold":
            if v.get("status") == "auto":
                _demote(v, "hold is not an automatic draft")
            from . import readfields as RF
            RF.apply_gate(v, w9, sources)
            continue
        if v.get("decision") == "no_form":
            # nothing is being drafted: identity proof is not required, but an
            # unread field on a matched current W-9, or an entity type that
            # needs judgment, still forces review.
            from . import readfields as RF
            RF.apply_gate(v, w9, sources)
            continue
        if v.get("status") == "auto" and not v["auto_proof"]:
            _demote(v, "no two sources agree on TIN, name and address")
            from . import readfields as RF
            RF.apply_gate(v, w9, sources)
            continue
        if v["auto_proof"]:
            # fill recipient from proof when not already taken from a confirmed W-9 that is in the pair
            if v["auto_proof"].get("recipient_from") != "w9" or not (v.get("recipient") or {}).get("name"):
                _apply_recipient(v, v["auto_proof"])
            if v.get("status") == "pending":
                _downgrade_soft(v, v["auto_proof"])
            if v.get("status") == "auto" and v["auto_proof"].get("recipient_from") != "w9":
                # even an already-auto line must print the proven recipient, not an untrusted read
                _apply_recipient(v, v["auto_proof"])
            if _remaining_hard(v):
                v["review"] = True
                v["status"] = "pending"
                from . import readfields as RF
                RF.apply_gate(v, w9, sources)
            else:
                # classification must be proven to auto an issue; a no_form corp-exempt may auto
                # when the proven class is what dropped the boxes
                cls_ok = bool(v["auto_proof"].get("class_from")) or v.get("decision") == "no_form"
                if not cls_ok and v.get("decision") == "issue":
                    # still auto if a confirmed W-9 in the original flags had a clear class
                    if not (v.get("recipient") or {}).get("classification"):
                        v["review"] = True
                        v["status"] = "pending"
                        if not any(f.get("code") == "unproven" for f in v.get("flags") or []):
                            v["flags"].append(_flag("unproven", "classification is not proven"))
                        from . import readfields as RF
                        RF.apply_gate(v, w9, sources)
                        continue
                v["review"] = any(f["level"] in ("review", "hold") for f in v.get("flags") or [])
                v["status"] = "pending" if v["review"] else "auto"
                if v["status"] == "auto" and not recipient_shape_ok(v.get("recipient") or {}):
                    _demote(v, "proven recipient failed the shape check")
                if v.get("status") == "auto" and not printed_matches_proof(v, v.get("auto_proof"), sources, w9):
                    _demote(v, "printed recipient does not exactly match the re-derived agreement")
                from . import readfields as RF
                RF.apply_gate(v, w9, sources)
    return vendors


def unproven_autos(batch):
    out = []
    sources = batch.get("_proof_sources") or load_from_client(batch.get("client") or {}, batch.get("payment_list"))
    w9s = {w["id"]: w for w in batch.get("w9s") or [] if w.get("id")}
    for v in batch.get("vendors") or []:
        if v.get("status") != "auto" or v.get("decision") != "issue":
            continue
        w9 = w9s.get(v.get("w9"))
        ok, why = verify_auto_proof(v, sources, v.get("auto_proof"), w9=w9)
        if not ok:
            out.append((v.get("id"), why))
        elif not printed_matches_proof(v, v.get("auto_proof"), sources, w9):
            out.append((v.get("id"), "printed"))
        else:
            from . import readfields as RF
            why = RF.why_not_auto(v, w9, sources)
            if why:
                out.append((v.get("id"), why))
    return out


def assert_export_allowed(batch):
    bad = unproven_autos(batch)
    if bad:
        ids = ", ".join(i for i, _ in bad[:8])
        raise ExportRefused(f"export refused: automatic drafts without re-derived proof ({ids})")
    return True
