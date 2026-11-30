"""One intake batch: read every file in a folder, classify, extract, check, match to clients, find duplicates,
compare against last year's checklist, and build the review queue. Writes <out>/batch.json."""
import datetime as dt
import json
import os
import time
import re
from concurrent.futures import ProcessPoolExecutor

from . import doctypes as DT
from .classify import classify
from .extract import extract
from .read import READ_VERSION, ReadError, read_file, supported
from .textnorm import name_key, similar, squash
from .validate import check

AUTO = 0.80          # fields at or above this confidence are accepted without review (dev-calibrated, see STATUS)
CLASS_AUTO = 0.75


def upgrade_read(path, r, page_dir=None):
    """Read results cached before version 2 lack each scanned page's native resolution (fax detection); before
    version 3, the inverted re-read of white-on-dark banners (done on the saved page image)."""
    from .read import image_meta, banner_tokens
    from PIL import Image
    v = r.get("v", 1)
    meta = image_meta(path) if path.lower().endswith(".pdf") and v < 2 else {}
    for i, p in enumerate(r.get("pages", [])):
        if v < 3 and p.get("source") != "text-layer" and page_dir and p.get("image") \
                and os.path.exists(os.path.join(page_dir, p["image"])):
            img = Image.open(os.path.join(page_dir, p["image"]))
            p["tokens"] = banner_tokens(img, p["tokens"])
            for t in p["tokens"]:
                for a in ("x0", "y0", "x1", "y1"):
                    t[a] = round(t[a], 1)
                t["c"] = round(t["c"], 3)
        if v < 6 and p.get("source") != "text-layer" and page_dir and p.get("image") \
                and os.path.exists(os.path.join(page_dir, p["image"])):
            from .read import code_tokens         # version 6: the 1095-C line-14 strip read again, enlarged
            n0 = len(p["tokens"])
            p["tokens"] = code_tokens(Image.open(os.path.join(page_dir, p["image"])), p["tokens"])
            for t in p["tokens"][n0:]:
                for a in ("x0", "y0", "x1", "y1"):
                    t[a] = round(t[a], 1)
                t["c"] = round(t["c"], 3)
        if p.get("source") == "ocr" and (i + 1) in meta:
            p.setdefault("info", {})["native_ppi"] = list(meta[i + 1]["ppi"])
            if meta[i + 1]["bilevel"]:
                p["info"]["bilevel"] = True
    r["v"] = READ_VERSION


def page_turned(r, page_dir):
    """A read cached before version 5 (no page turning): is any OCR'd page upside down or sideways? Checked on
    the saved page image with the engine's line classifier; only those files are read again."""
    from .read import orientation
    from PIL import Image
    for p in r.get("pages", []):
        if p.get("source") == "text-layer" or not page_dir or not p.get("image"):
            continue
        fn = os.path.join(page_dir, p["image"])
        if os.path.exists(fn) and orientation(Image.open(fn), p.get("tokens", [])):
            return True
    return False


def _read_one(args):
    path, cache, page_dir, key = args
    if os.path.exists(cache):
        try:
            with open(cache) as f:
                r = json.load(f)
            if r.get("v", 1) < 4 and path.lower().endswith((".tif", ".tiff")):
                raise ValueError("re-read: TIFF pages and fax detection are new in read version 4")
            if r.get("v", 1) < 5 and page_turned(r, page_dir):
                raise ValueError("re-read: a page is upside down or sideways (turned since read version 5)")
            if r.get("v", 1) < READ_VERSION:
                upgrade_read(path, r, page_dir)
                with open(cache, "w") as f:
                    json.dump(r, f)
            return r
        except (OSError, ValueError):
            pass
    try:
        r = read_file(path, page_dir=page_dir, key=key)
    except ReadError as e:
        return {"error": str(e)}
    except Exception as e:  # a damaged file must not stop the batch
        return {"error": f"{type(e).__name__}: {e}"}
    tmp = cache + ".tmp"
    with open(tmp, "w") as f:
        json.dump(r, f)
    os.replace(tmp, cache)
    return r


def load_roster(path):
    with open(path) as f:
        r = json.load(f)
    clients = r.get("clients", r if isinstance(r, list) else [])
    for c in clients:
        c.setdefault("people", [])
        c.setdefault("prior_year", [])
    return {"tax_year": r.get("tax_year"), "clients": clients}


def _party_fields(code):
    t = DT.BY_CODE[code]
    rn = next((f.id for f in t.fields if f.party == "recipient" and f.kind == "name"), None)
    rt = next((f.id for f in t.fields if f.party == "recipient" and f.kind == "tin"), None)
    pn = next((f.id for f in t.fields if f.party == "payer" and f.kind == "name"), None)
    pt = next((f.id for f in t.fields if f.party == "payer" and f.kind == "tin"), None)
    return rn, rt, pn, pt


def match_client(doc, roster, pages):
    """(client id or None, confidence, person name, why)."""
    best = (None, 0.0, None, "no name or TIN matched a client")
    if doc["type"] == DT.OTHER:
        text = squash(" ".join(t["t"] for p in pages for t in p["tokens"]))
        for c in roster["clients"]:
            for p in c["people"]:
                if squash(p["first"] + p["last"]) in text:
                    return c["id"], 0.8, f"{p['first']} {p['last']}", "client name appears in the text"
        return best
    rn, rt, _, _ = _party_fields(doc["type"])
    best = _match_fields(doc, roster, rn, rt)
    if best[1] < 0.6:
        slip = _match_slip(doc, roster, pages, rn, rt)
        if slip:
            best = slip
    if best[1] < 0.5:
        fuzzy = _match_fuzzy_last(doc, roster, pages, rn)
        if fuzzy:
            best = fuzzy
    if best[1] < 0.85:
        found = _match_text(roster, pages)
        if found and found[1] > best[1]:
            best = found
            f = doc["fields"].get(rn) if rn else None
            if f is not None and (not f.get("value") or f.get("conf", 0) < 0.5):
                f.update(value=found[2], conf=0.6, fallback=True, box=None)
                f["why"] = [w for w in f.get("why", []) if "not found" not in w] + [f"client name found in the page text ({found[3]})"]
    return best


def _match_slip(doc, roster, pages, rn, rt):
    """A fax that slipped one digit of the SSN (6/8, 0/8, 3/8, 5/6, 1/7) and lost the name: the recipient TIN, or an
    SSN printed on the page, ends one fax-confusable digit away from exactly one client's last four, and no clearly
    read name on the form says otherwise. With the client's last name also on the page, 0.75; alone, 0.6. Both go
    to the reviewer as a guess; an exact last four is handled before this."""
    from .crosscheck import confusable_slip
    seen = []
    tin = ((doc["fields"].get(rt) or {}).get("value") or "") if rt else ""
    if re.fullmatch(r"([X*]{3}|\d{3})-([X*]{2}|\d{2})-\d{4}", tin):
        seen.append(tin[-4:])
    seen += [m.group(3) for p in pages[:3] for t in p["tokens"] for m in SSN_RX.finditer(t["t"])]
    if not seen:
        return None
    people = [(c, p) for c in roster["clients"] for p in c["people"] if p.get("ssn_last4")]
    if any(str(p["ssn_last4"]) == l4 for _, p in people for l4 in seen):
        return None             # an exact last four exists: _match_fields decides
    hits = {(c["id"], f"{p['first']} {p['last']}"): p for c, p in people
            if any(confusable_slip(l4, str(p["ssn_last4"])) for l4 in seen)}
    if len(hits) != 1:
        return None
    (cid, full), p = next(iter(hits.items()))
    N = (doc["fields"].get(rn) or {}) if rn else {}
    if N.get("value") and N.get("conf", 0) >= 0.8 and similar(squash(N["value"]), squash(full)) < 0.6:
        return None
    sq = [squash(t["t"]) for pg in pages[:3] for t in pg["tokens"]]
    ln = squash(p["last"])
    last_hit = len(ln) >= 4 and any(abs(len(s) - len(ln)) <= 2 and similar(s, ln) >= 0.8 for s in sq)
    if last_hit:
        return cid, 0.75, full, "SSN last 4 one fax-slipped digit from this client's, and the last name is on the page"
    return cid, 0.6, full, "SSN last 4 one fax-slipped digit from this client's (guess; name not readable)"


def _match_fuzzy_last(doc, roster, pages, rn):
    """Last resort for a smudged fax: one client's last name (5+ letters) read with a slip or two in the recipient
    name, or else on the page, and no other client's last name comes close. 0.5, so the reviewer decides."""
    F = (doc["fields"].get(rn) or {}) if rn else {}
    N = F.get("value") or ""
    if N and F.get("conf", 0) >= 0.8:
        return None             # a clearly read name: _match_fields already said no
    for words in ([squash(w) for w in N.split()], [squash(t["t"]) for pg in pages[:2] for t in pg["tokens"]]):
        words = [w for w in words if len(w) >= 5]
        score = {}
        for c in roster["clients"]:
            for p in c["people"]:
                ln = squash(p["last"])
                if len(ln) < 5:
                    continue
                s = max((similar(w, ln) for w in words if abs(len(w) - len(ln)) <= 2), default=0)
                key = (c["id"], f"{p['first']} {p['last']}")
                score[key] = max(score.get(key, 0), s)
        ranked = sorted(score.items(), key=lambda kv: -kv[1])
        if ranked and ranked[0][1] >= 0.8:
            others = [v for (cid, _), v in ranked[1:] if cid != ranked[0][0][0]]
            if not others or others[0] < ranked[0][1] - 0.1:
                (cid, full), _ = ranked[0]
                return cid, 0.5, full, "last name read with a slip on a smudged page (guess)"
    return None


def _match_text(roster, pages):
    """A client's name and SSN last four searched anywhere on the page (labels unreadable, e.g. a fax)."""
    toks = [t["t"] for p in pages for t in p["tokens"]]
    sq = [squash(t) for t in toks]
    digits = ["".join(c for c in t if c.isdigit()) for t in toks]
    best = None
    for c in roster["clients"]:
        for p in c["people"]:
            full = f"{p['first']} {p['last']}"
            fs = squash(full)
            ns = max((similar(fs, s) for s in sq if abs(len(s) - len(fs)) <= 4), default=0.0)
            l4 = str(p.get("ssn_last4", ""))
            l4hit = bool(l4) and any(len(d) in (4, 9) and d.endswith(l4) for d in digits)
            if ns >= 0.82 and l4hit:
                cand = (c["id"], 0.9, full, "name and TIN last 4 found on the page")
            elif ns >= 0.88:
                cand = (c["id"], 0.8, full, "name found on the page")
            elif ns >= 0.82:
                cand = (c["id"], 0.6, full, "name close to one on the page")
            else:
                continue
            if not best or cand[1] > best[1]:
                best = cand
    return best


def _match_fields(doc, roster, rn, rt):
    best = (None, 0.0, None, "no name or TIN matched a client")
    name = (doc["fields"].get(rn) or {}).get("value", "") if rn else ""
    tin = (doc["fields"].get(rt) or {}).get("value", "") if rt else ""
    last4 = tin[-4:] if len(tin) >= 4 and tin[-4:].isdigit() else ""
    for c in roster["clients"]:
        for p in c["people"]:
            full = f"{p['first']} {p['last']}"
            ns = similar(squash(full), squash(name)) if name else 0.0
            l4 = bool(last4) and last4 == str(p.get("ssn_last4", ""))
            if l4 and ns >= 0.6:
                conf, why = 0.98, "TIN last 4 and name match"
            elif l4:
                conf, why = 0.7, "TIN last 4 matches, name does not"
            elif ns >= 0.9:
                conf, why = 0.86, "name matches (TIN not readable)"
            elif ns >= 0.8:
                conf, why = 0.6, "name is close"
            else:
                continue
            if conf > best[1]:
                best = (c["id"], conf, full, why)
    return best


def canonical_names(doc, roster, person):
    """Restore a client's name as the roster spells it (OCR drops spaces and slips letters) and a payer's name as
    last year's checklist spells it. Both are noted on the field."""
    if doc["type"] == DT.OTHER:
        return
    rn, _, pn, _ = _party_fields(doc["type"])
    if rn and person and doc.get("client_conf", 0) >= 0.85:
        f = doc["fields"][rn]
        if f.get("value") and squash(f["value"]) != squash(person) and similar(squash(f["value"]), squash(person)) >= 0.75:
            f.setdefault("why", []).append(f"read as {f['value']!r}; roster spelling used")
            f["value"] = person
            f["conf"] = max(f["conf"], 0.9)
        elif f.get("value") and squash(f["value"]) == squash(person):
            f["value"] = person
            f["conf"] = max(f["conf"], 0.9)
    elif rn and person and doc.get("client_conf", 0) >= 0.5:
        # client only guessed (fax slip, TIN without name): a near spelling is put right but stays for review
        f = doc["fields"][rn]
        if f.get("value") and squash(f["value"]) != squash(person) and similar(squash(f["value"]), squash(person)) >= 0.75:
            f.setdefault("why", []).append(f"read as {f['value']!r}; roster spelling used (client is a guess)")
            f["value"] = person
            f["conf"] = min(f.get("conf", 0), 0.6)
    if pn:
        f = doc["fields"][pn]
        v = f.get("value", "")
        if not v:
            return
        known = {it["payer"] for c in roster["clients"] for it in c["prior_year"] if it.get("type") == doc["type"]}
        best = max(known, key=lambda k: similar(squash(k), squash(v)), default=None)
        if best and similar(squash(best), squash(v)) >= 0.84:
            if squash(best) != squash(v):
                f.setdefault("why", []).append(f"read as {v!r}; last year's spelling used")
            f["value"] = best
            f["conf"] = max(f["conf"], 0.9)


def key_amount(doc):
    for f in DT.BY_CODE[doc["type"]].fields:
        if f.kind == "money":
            v = (doc["fields"].get(f.id) or {}).get("value")
            if v:
                return v
    return ""


def page_amounts(pages):
    """Distinct amounts printed on the first pages (digits only, 4 or more digits, not all zeros), for copy checks
    on documents whose type or fields are not settled."""
    import re
    out = set()
    for p in pages[:2]:
        for t in p["tokens"]:
            for m in re.finditer(r"\d[\d,]*\.\d{2}(?!\d)", t["t"].replace(" ", "")):
                s = _digits(m.group(0))
                if len(s) >= 4 and s.strip("0"):
                    out.add(s)
    return sorted(out)


def text_copy(a, b):
    """Copy evidence from the printed amounts alone: 3 or more amounts shared (one OCR digit apart counts), covering
    most of the smaller document's amounts. Used when either document's form type is still unconfirmed."""
    A, B = a.get("page_amounts") or [], b.get("page_amounts") or []
    if len(A) < 2 or len(B) < 2:
        return None
    hits = [x for x in A if any(_close(x, y) for y in B)]
    shared = len(hits)
    if shared >= 3 and shared >= 0.6 * min(len(A), len(B)):
        return f"{shared} printed amounts match"
    # two amounts of six or more digits each, all the smaller document has: no two forms share those by chance
    if shared >= 2 and sum(1 for x in hits if len(x) >= 6) >= 2 and shared >= min(len(A), len(B)):
        return f"{shared} long printed amounts match"
    return None


def same_client_amounts(a, b):
    """Two documents of the same client and form type whose payers do not disagree, where every amount of the one
    with fewer amounts (at least one of 5+ digits) is on the other: a second copy of a form with few amounts."""
    if not a.get("client") or a.get("client") != b.get("client") or a.get("type") != b.get("type") \
            or a.get("type") in (DT.OTHER, None):
        return None
    A, B = sorted([a.get("page_amounts") or [], b.get("page_amounts") or []], key=len)
    if not A or max(len(x) for x in A) < 5 or not all(any(_close(x, y) for y in B) for x in A):
        return None
    _, _, pn, _ = _party_fields(a["type"])
    pa, pb = (a["fields"].get(pn) or {}), (b["fields"].get(pn) or {})
    if pa.get("value") and pb.get("value") and min(pa.get("conf", 0), pb.get("conf", 0)) >= 0.6 \
            and similar(squash(pa["value"]), squash(pb["value"])) < 0.6:
        return None
    return "same client and form, amounts match"


def find_duplicates(docs):
    """Mark later copies of the same form (a scan and a phone photo of one W-2, a fax resent). The copy read best is
    kept: text layer, then scan, then photo, then by mean field confidence."""
    rank = {"text-layer": 0, "ocr": 1, "ocr-photo": 2}

    def quality(d):
        fs = list(d["fields"].values())
        return (rank.get(d["pages"][0]["source"] if d.get("pages") else "", 3), -sum(f.get("conf", 0) for f in fs) / max(1, len(fs)), d["id"])

    def unsure(d):
        return d.get("type_conf", 1) < CLASS_AUTO

    def evidence(k, d):
        if k.get("statement") and d.get("statement") and k.get("sha256") == d.get("sha256"):
            return None          # two forms of one combined statement are not copies of each other
        w = dup_evidence(k, d)
        if w or not (unsure(k) or unsure(d)):
            return w
        if k.get("client") and d.get("client") and k["client"] != d["client"]:
            return None
        return text_copy(k, d) or same_client_amounts(k, d)
    order = sorted([d for d in docs if not d.get("error") and (d.get("type") not in (DT.OTHER, None) or unsure(d))],
                   key=quality)
    kept = []
    for d in order:
        hit = next(((k, w) for k in kept for w in [evidence(k, d)] if w), None)
        if not hit:
            kept.append(d)
            continue
        k, why = hit
        d["duplicate_of"] = k["id"]
        d["duplicate_why"] = why
        if d.get("stranger") or k.get("stranger"):
            d["stranger"] = d.get("stranger") or k.get("stranger")
            k["stranger"] = k.get("stranger") or d.get("stranger")
        elif not d.get("client") and k.get("client"):
            d.update(client=k["client"], client_conf=min(0.84, k.get("client_conf", 0)), person=k.get("person"),
                     client_why=f"copy of {k['id']} ({why})")
        elif not k.get("client") and d.get("client"):
            k.update(client=d["client"], client_conf=min(0.84, d.get("client_conf", 0)), person=d.get("person"),
                     client_why=f"its copy {d['id']} names the client ({why})")


def _digits(v):
    return "".join(c for c in (v or "") if c.isdigit())


def _close(a, b):
    """Two amounts read from two copies: equal, or one OCR slip apart (same length, one digit differs)."""
    a, b = _digits(a), _digits(b)
    if not a or not b or len(a) < 3:
        return False
    if a == b:
        return True
    return len(a) == len(b) >= 5 and sum(x != y for x, y in zip(a, b)) == 1


def dup_evidence(a, b):
    """Why b looks like another copy of a (same form scanned, photographed or faxed), or None."""
    if a["type"] != b["type"] or a["type"] in (DT.OTHER, None):
        return None
    if a.get("client") and b.get("client") and a["client"] != b["client"]:
        return None
    t = DT.BY_CODE[a["type"]]
    money = [f.id for f in t.fields if f.kind == "money"]

    def amt(d, m):  # zero boxes ("0.00") say nothing about which form this is
        s = _digits((d["fields"].get(m) or {}).get("value"))
        return s if s.strip("0") else ""
    both = [m for m in money if amt(a, m) and amt(b, m)]
    same = [m for m in both if _close(amt(a, m), amt(b, m))]
    differ = len(both) - len(same)
    rn, rt, pn, pt = _party_fields(a["type"])

    def v(d, k):
        return (d["fields"].get(k) or {}).get("value", "") if k else ""

    def conf(d, k):
        return (d["fields"].get(k) or {}).get("conf", 0) if k else 0
    payer_sim = similar(squash(v(a, pn)), squash(v(b, pn))) if v(a, pn) and v(b, pn) else 0.0
    tin = len(_digits(v(a, pt))) >= 6 and _digits(v(a, pt)) == _digits(v(b, pt))
    ra, rb = _digits(v(a, rt))[-4:], _digits(v(b, rt))[-4:]
    # two people's forms: both recipient TINs readable and different, or both payers read well and unalike
    if len(ra) == 4 and len(rb) == 4 and ra != rb and min(conf(a, rt), conf(b, rt)) >= 0.6:
        return None
    same_ids = tin and len(ra) == 4 and ra == rb
    if payer_sim and payer_sim < 0.5 and min(conf(a, pn), conf(b, pn)) >= 0.6 and not same_ids:
        return None
    if differ > max(1, len(same) // 2):
        return None
    if len(same) >= 2:
        return f"{len(same)} amounts match"
    if len(same) == 1 and (payer_sim >= 0.8 or tin):
        return "an amount and the payer match"
    if not money or not any(amt(a, m) or amt(b, m) for m in money):
        # forms with no amounts (1095-C): the same payer and the same person on both
        rname = similar(squash(v(a, rn)), squash(v(b, rn))) if v(a, rn) and v(b, rn) else 0.0
        others = [f.id for f in t.fields if f.kind not in ("money", "name", "tin")]
        if (payer_sim >= 0.8 or tin) and ((len(ra) == 4 and ra == rb) or rname >= 0.85) \
                and all(squash(v(a, k)) == squash(v(b, k)) for k in others if v(a, k) and v(b, k)):
            return "same payer, same person, nothing differs"
    return None


def unreadable(doc):
    """Most of the form's fields could not be read (a bad fax): it is here, but someone has to read it."""
    fs = list((doc.get("fields") or {}).values())
    if not fs:
        return False
    def bad(f):
        return f.get("status") not in ("accepted", "corrected") and (f.get("conf", 0) < 0.3 or not f.get("value"))
    money = [f.id for f in DT.BY_CODE[doc["type"]].fields if f.kind == "money"] if doc.get("type") in DT.BY_CODE else []
    no_money = bool(money) and all(bad(doc["fields"].get(m) or {}) for m in money)
    return no_money or sum(1 for f in fs if bad(f)) > 0.5 * len(fs)


SSN_RX = re.compile(r"(?<![\d-])(\d{3})\s?-\s?(\d{2})\s?-\s?(\d{4})(?![\d-])")


def stranger_check(doc, roster, pages):
    """A form addressed to someone who is not a client (misfiled in this folder). With no client matched, the
    recipient's TIN read on the form, or every SSN printed on the page, ending in digits no client has (one
    misread digit allowed), or the recipient's name read clearly and like no client's, marks it a stranger's form:
    it is flagged for review and never guessed onto a client's checklist."""
    if doc.get("type") not in DT.BY_CODE or doc.get("client"):
        return
    from .crosscheck import confusable_slip
    rn, rt, pn, _ = _party_fields(doc["type"])
    everyone = {str(p.get("ssn_last4")) for c in roster["clients"] for p in c["people"] if p.get("ssn_last4")}
    names = [squash(f"{p['first']} {p['last']}") for c in roster["clients"] for p in c["people"]]

    def known(l4):
        return any(l4 == k or confusable_slip(l4, k) for k in everyone)
    R = (doc["fields"].get(rt) or {}) if rt else {}
    N = (doc["fields"].get(rn) or {}) if rn else {}
    payer = ((doc["fields"].get(pn) or {}).get("value") or "") if pn else ""
    rv, nv = R.get("value") or "", N.get("value") or ""
    why = None
    if re.fullmatch(r"([X*]{3}|\d{3})-([X*]{2}|\d{2})-\d{4}", rv) and R.get("conf", 0) >= 0.5 and not known(rv[-4:]):
        why = f"recipient TIN ends {rv[-4:]}, no client's SSN does"
    if why is None:
        seen = [m.group(3) for p in pages[:3] for t in p["tokens"] for m in SSN_RX.finditer(t["t"])]
        if seen and not any(known(x) for x in seen):
            why = f"the SSN on the page ends {seen[0]}, no client's does"
    if why is None and nv and N.get("conf", 0) >= 0.8 and squash(nv) != squash(payer) and \
            max((similar(n, squash(nv)) for n in names), default=0.0) < 0.75:
        why = f"recipient {nv!r} is not on the client list"
    if why:
        doc["stranger"] = why
        doc["client_why"] = f"not one of our clients' forms: {why}"


def link_unreadable(docs, roster):
    """A form with no client whose payer (or, if the payer is unreadable too, form type) fits exactly one item still
    open on any client's list is linked to that client as a guess for the reviewer to confirm. A bad fax W-2 then
    shows as 'present, unreadable' on its client instead of 'missing'."""
    open_items = []
    for c in roster["clients"]:
        have = [d for d in docs if d.get("client") == c["id"]]
        for it in checklist(c, have):
            if it["status"] == "missing":
                open_items.append((c, it))
    for d in docs:
        if d.get("client") or d.get("duplicate_of") or d.get("type") in (DT.OTHER, None) or d.get("error") or d.get("stranger"):
            continue
        _, _, pn, _ = _party_fields(d["type"])
        pf = (d["fields"].get(pn) or {}) if pn else {}
        payer = pf.get("value", "")
        cands = [(c, it) for c, it in open_items if it["type"] == d["type"]]
        by_payer = [(c, it) for c, it in cands if payer and similar(squash(it["payer"]), squash(payer)) >= 0.7]
        pick = by_payer if by_payer else ([] if payer and pf.get("conf", 0) >= 0.4 else cands)
        if len(pick) == 1:
            c, it = pick[0]
            d.update(client=c["id"], client_conf=0.5, person=it.get("person"),
                     client_why=f"guess: the only open {d['type']} on any list" + (f" from {it['payer']}" if by_payer else "")
                     + "; name and TIN not readable")
            open_items.remove(pick[0])
        elif len(cands) > 1:
            d["client_why"] = (d.get("client_why") or "no client") + f"; {len(cands)} clients still need a {d['type']}"


def _weak_payer(f):
    """A payer name that cannot vouch for a payer: barely read, or only filled in from its official box when its label
    was lost (on a smudged fax that first line is often garbled)."""
    return f.get("conf", 0) < 0.4 or (f.get("official") is True and f.get("conf", 0) <= 0.6) or \
        f.get("conf", 0) < 0.6     # half-read, and (where this is asked) like none of the client's payers


def checklist(client, docs):
    items = [dict(it, status="missing", doc=None) for it in client["prior_year"]]
    new = []
    for d in docs:
        if d.get("duplicate_of") or d["type"] in (DT.OTHER, None):
            continue
        _, _, pn, _ = _party_fields(d["type"])
        payer = (d["fields"].get(pn) or {}).get("value", "") if pn else ""
        best, bs = None, 0.0
        for it in items:
            if it["status"] != "missing" or it["type"] != d["type"]:
                continue
            s = similar(squash(it["payer"]), squash(payer)) if payer else 0.0
            if it.get("person") and d.get("person") and squash(it["person"]) != squash(d["person"]):
                s -= 0.3
            if s > bs:
                best, bs = it, s
        if best and bs >= 0.7:
            best["status"] = "unreadable" if unreadable(d) else "received"
            best["doc"] = d["id"]
        else:
            new.append({"type": d["type"], "payer": payer, "person": d.get("person"), "doc": d["id"], "status": "new",
                        "_weak": len(payer) < 4 or _weak_payer((d["fields"].get(pn) or {}))})
    # a form whose payer could not be read fills the one open item of its type (and person), marked as a guess
    for n in list(new):
        if not n.pop("_weak", False):
            continue
        open_items = [it for it in items if it["status"] == "missing" and it["type"] == n["type"]
                      and (not it.get("person") or not n.get("person") or squash(it["person"]) == squash(n["person"]))]
        if len(open_items) == 1:
            it = open_items[0]
            dd = next((x for x in docs if x["id"] == n["doc"]), None)
            it["status"] = "unreadable" if dd and unreadable(dd) else "received"
            it["doc"] = n["doc"]
            it["note"] = "matched by form type; payer name not readable"
            new.remove(n)
    for n in new:
        n.pop("_weak", None)
    return items + new


def review_items(doc, auto=AUTO):
    out = []
    if doc.get("error"):
        return [{"doc": doc["id"], "kind": "document", "field": "file", "why": doc["error"]}]
    if doc["type_conf"] < CLASS_AUTO and not doc.get("type_reviewed"):
        out.append({"doc": doc["id"], "kind": "document", "field": "type", "why": f"form type unsure ({doc['type_conf']:.2f})"})
    if not doc.get("client") and not doc.get("client_reviewed"):
        out.append({"doc": doc["id"], "kind": "document", "field": "client", "why": doc.get("client_why", "no client")})
    elif doc.get("client_conf", 0) < 0.85 and not doc.get("client_reviewed"):
        out.append({"doc": doc["id"], "kind": "document", "field": "client", "why": doc.get("client_why", "")})
    if doc.get("duplicate_of"):
        return out
    for fid, f in (doc.get("fields") or {}).items():
        if f.get("status") in ("accepted", "corrected"):
            continue
        if f["conf"] < auto:
            out.append({"doc": doc["id"], "kind": "field", "field": fid, "why": "; ".join(f.get("why") or []) or f"confidence {f['conf']:.2f}"})
    return out


RUN_ON_NUMBER = re.compile(r"\s+\d{2,6}(?=[A-Z][a-z])")
STREETISH = re.compile(r"[A-Z]{2}\s?\d{5}\b|,\s*[A-Z]{2}\b|(?i:st|ave|rd|dr|ln|ct|way|blvd|spur|pl|ter|hwy|pike|road|street|lane|drive)\b")


def trim_addresses(doc):
    """A name read with its street address run on ('KesiOkafor 8039BittemCoveLn,GlenBurnie'): keep the name."""
    from .letterhead import ADDR_START
    t = DT.BY_CODE.get(doc["type"])
    for f in (t.fields if t else []):
        r = doc["fields"].get(f.id)
        v = (r or {}).get("value") or ""
        if f.kind != "name" or not v:
            continue
        a = ADDR_START.search(v) or RUN_ON_NUMBER.search(v)
        if a and a.start() >= 4 and STREETISH.search(v[a.start():]):
            r.setdefault("why", []).append("the street address run on after the name was cut off")
            r["value"] = v[:a.start()].strip(" |/,;:-\u2013")


def process(pages, roster, section=None):
    code, conf, ev = classify(pages)
    if section and code != section:
        # a statement's section: its heading names the form; the classifier saw only part of the page
        conf, code = min(0.9, max(0.81, conf)), section
    doc = {"type": code, "type_conf": conf, "type_scores": ev.get("scores", {}), "fields": {}}
    if code != DT.OTHER:
        fields = extract(code, pages)
        doc["checks_failed"] = [{"rule": t, "fields": ids} for t, ids in check(code, fields)]
        doc["fields"] = fields
        trim_addresses(doc)
    cid, cconf, person, why = match_client(doc, roster, pages)
    doc.update(client=cid, client_conf=cconf, person=person, client_why=why)
    canonical_names(doc, roster, person)
    payer_from_text(doc, roster, pages)
    payer_by_tin(doc, roster)
    recipient_from_text(doc, person, pages)
    same_party(doc)
    stranger_check(doc, roster, pages)
    masked_tail(doc, roster, pages)
    tin_matches_roster(doc, roster, pages)
    party_guard(doc, roster, pages)
    for f in doc["fields"].values():
        f["status"] = "auto" if f["conf"] >= AUTO else "review"
    return doc


TITLE_WORDS = ("summary", "statement", "information", "copyb", "taxreturn", "form", "omb")


def _title_like(v):
    """A 'payer name' that is really the form's title line: it carries a form code or title words."""
    s = squash(v)
    codes = [squash(c) for t in DT.TYPES for c in t.codes if len(squash(c)) >= 2]
    return any(c in s for c in codes if len(c) >= 4) or any(w in s for w in TITLE_WORDS) or \
        any(s.startswith(c) or s.endswith(c) for c in ("w2", "k1"))


RELATED = ({"1099-DIV", "1099-INT", "1099-B"}, {"W2", "1095-C"}, {"1099-NEC", "1099-MISC"})


def _known_payers(doc, roster):
    """Last year's payers to look for, in tiers: of this form type (every client); on the matched client's list (any
    type); of a related form type (a broker's 1099-DIV payer also sends its 1099-INT and 1099-B)."""
    t = doc["type"]
    rel = next((g for g in RELATED if t in g), {t})
    of_type = sorted({it["payer"] for c in roster["clients"] for it in c["prior_year"] if it.get("type") == t})
    mine = sorted({it["payer"] for c in roster["clients"] if c["id"] == doc.get("client") for it in c["prior_year"]
                   if it.get("payer")} - set(of_type))
    related = sorted({it["payer"] for c in roster["clients"] for it in c["prior_year"] if it.get("type") in rel}
                     - set(of_type) - set(mine))
    return [x for x in (of_type, mine, related) if x] or [[]]


def payer_by_tin(doc, roster):
    """The payer's name is blank or not one we know, but its TIN was read: last year's payer with that TIN (the
    client's own list first, then every client's of this form type) gives the name. Roster entries carry the TIN as
    prior_year[].payer_tin; without it this does nothing."""
    if doc.get("type") not in DT.BY_CODE:
        return
    _, _, pn, pt = _party_fields(doc["type"])
    f, t = doc["fields"].get(pn) if pn else None, doc["fields"].get(pt) if pt else None
    if f is None or not t or not t.get("value") or t.get("conf", 0) < 0.5:
        return
    tiers = _known_payers(doc, roster)
    if f.get("value") and any(similar(squash(k), squash(f["value"])) >= 0.84 for tier in tiers for k in tier):
        return
    digits = re.sub(r"\D", "", t["value"])
    if len(digits) != 9:
        return
    def names(clients, same_type):
        return {it["payer"] for c in clients for it in c.get("prior_year", [])
                if it.get("payer") and re.sub(r"\D", "", it.get("payer_tin") or "") == digits
                and (not same_type or it.get("type") == doc["type"])}
    mine = names([c for c in roster["clients"] if c["id"] == doc.get("client")], False)
    hit = mine or names(roster["clients"], True)
    if len(hit) == 1:
        f.setdefault("why", []).append("the payer TIN read matches last year's payer list")
        f["value"], f["conf"] = hit.pop(), 0.85 if t.get("conf", 0) >= 0.85 else 0.7


def payer_from_text(doc, roster, pages):
    """When the payer read by its label is not a payer we know (or is the form's title), look for last year's
    payers of this form type anywhere in the page text. Exactly one found: that is the payer."""
    if doc.get("type") not in DT.BY_CODE:
        return
    _, _, pn, _ = _party_fields(doc["type"])
    if not pn:
        return
    f = doc["fields"].setdefault(pn, {"value": "", "conf": 0.0, "why": []})
    v = f.get("value", "")
    tiers = _known_payers(doc, roster)
    known = tiers[0]
    if v and _title_like(v):
        f.setdefault("why", []).append(f"{v!r} looks like the form's title, not a payer")
        f["value"], f["conf"], v = "", min(f.get("conf", 0), 0.2), ""
    if v and any(similar(squash(k), squash(v)) >= 0.84 for tier in tiers for k in tier):
        return
    lines = []
    for p in pages[:2]:
        toks = sorted(p["tokens"], key=lambda t: (round((t["y0"] + t["y1"]) / 2 / max(8.0, t["y1"] - t["y0"])), t["x0"]))
        lines += [t["t"] for t in toks]
        for a, b in zip(toks, toks[1:]):
            if abs((a["y0"] + a["y1"]) / 2 - (b["y0"] + b["y1"]) / 2) < 0.5 * (a["y1"] - a["y0"]):
                lines.append(a["t"] + " " + b["t"])
    from .letterhead import candidates
    lines += candidates(pages)          # letterhead lines cut before their address, names after 'Employer:' / 'Issued by'
    for n, tier in enumerate(tiers):
        found = {k for k in tier for s in lines if len(squash(s)) <= len(squash(k)) + 6 and similar(squash(k), squash(s)) >= 0.9}
        if len(found) == 1:
            k = found.pop()
            f.setdefault("why", []).append("payer found in the page text (last year's payer list)" if n == 0 else
                                           "payer found in the page text (on this client's list, or a payer of a related form)")
            f["value"], f["conf"] = k, max(f.get("conf", 0) if similar(squash(k), squash(v)) >= 0.84 else 0, 0.85)
            return
        if found:
            break
    # a fax garbles the payer's line ('Petapsoo Brokerege'): the start of exactly one known payer, read with slips,
    # when what the label gave is address-label text or unsure. A guess for review.
    labelish = bool(v) and re.search(r"postal|telephone|street|address|zip|cityor|apt\.?no|includ", v, re.I)
    if v and not labelish and f.get("conf", 0) >= 0.6:
        return
    found = set()
    for tier in tiers:
        for s in lines:
            ss = squash(s)
            if len(ss) < 8:
                continue
            for k in tier:
                ks = squash(k)
                if len(ss) <= len(ks) and similar(ks[:len(ss)], ss) >= 0.78:
                    found.add(k)
        if found:
            break
    if len(found) == 1:
        k = found.pop()
        f.setdefault("why", []).append("payer's name read with slips; the one payer on last year's lists it starts like")
        f["value"], f["conf"] = k, min(max(f.get("conf", 0), 0.6), 0.6)


BUSINESS = (r"\b(llc|l\.?l\.?c|inc|corp|co|company|bank|savings|federal|credit|union|services|securities|brokerage|"
            r"mortgage|lending|loans?|trust|fund|partners|lp|llp|insurance|health|plan|group)\b|"
            r"(bank|savings|services|securities|brokerage|mortgage|lending|investments?)$")


def recipient_from_text(doc, person, pages):
    """The recipient's name could not be read by its label, but the matched client's full name is printed on the page
    (the client match found it with the SSN's last four): use the roster spelling, for review."""
    if doc.get("type") not in DT.BY_CODE:
        return
    rn, _, pn, _ = _party_fields(doc["type"])
    f = doc["fields"].get(rn) if rn else None
    if f is None:
        return
    v = f.get("value") or ""
    payer = (doc["fields"].get(pn) or {}).get("value") if pn else ""
    junk = bool(v) and (re.search(r"(?i)\b(tax|wages|medicare|withh\w*|federal|state|social|security|compensation|tips|"
                                  r"employer|employee|box)\b", v) or (payer and similar(squash(v), squash(payer)) >= 0.85))
    if v and f.get("conf", 0) >= 0.5 and not junk:
        return
    if junk:
        f.setdefault("why", []).append(f"{v!r} is a box label or the payer, not the recipient's name")
        f["value"], f["conf"] = "", 0.0
    if not person or doc.get("client_conf", 0) < 0.85:
        return
    joined = "".join(squash(t["t"]) for p in pages[:2] for t in p["tokens"])
    parts = [squash(x) for x in person.split() if len(x) >= 2]
    if parts and all(x in joined for x in parts):
        whole = len(parts) >= 2 and ("".join(parts) in joined or "".join(parts[::-1]) in joined)
        f.setdefault("why", []).append("the client's full name is printed on the page; roster spelling used" if whole
                                       else "the client's name is on the page; roster spelling used")
        f["value"], f["conf"] = person, 0.85 if whole else 0.7


MASK_TAIL = re.compile(r"(?i)(?:tin|[i1l]d|ssn|s\.s\.n\.?|number|no\.?)\s*[:#]?[^0-9A-Za-z]{0,10}?[-_.*]\s?(\d{4})\s*$")


MASK_XS = re.compile(r"(?i)(?<![a-z])[x*]{2,3}[\s\-.]{0,2}[x*]{1,2}[\s\-.]{1,2}(\d{4})\s*$")   # 'Xxx Xx-5366'


def masked_tail(doc, roster, pages):
    """A masked SSN whose stars the reader dropped ('Taxpayer ID ***-**-6660' read as 'Taxpayer1D-6660'): a TIN label
    followed by nothing but a dash and four digits, where the four digits are the matched person's last four, is the
    masked TIN XXX-XX-dddd. Left blank otherwise."""
    if doc.get("type") not in DT.BY_CODE or not doc.get("person") or doc.get("client_conf", 0) < 0.85:
        return
    _, rt, _, _ = _party_fields(doc["type"])
    f = doc["fields"].get(rt) if rt else None
    if f is None or f.get("value"):
        return
    c = next((c for c in roster["clients"] if c["id"] == doc["client"]), None)
    last4 = {p.get("ssn_last4") for p in (c or {}).get("people", [])
             if similar(squash(f"{p['first']} {p['last']}"), squash(doc["person"])) >= 0.9}
    tails = {m.group(1) for p in pages[:2] for t in p["tokens"] for rx in (MASK_TAIL, MASK_XS)
             for m in [rx.search(t["t"])] if m}
    hit = tails & last4
    if len(hit) == 1:
        k = hit.pop()
        f.setdefault("why", []).append("a TIN label with only its last four digits printed: the person's last four (roster)")
        f["value"], f["conf"] = f"XXX-XX-{k}", 0.75


def tin_matches_roster(doc, roster, pages=None):
    """A masked recipient TIN (XXX-XX-1234) whose last four are the matched person's: nothing else on it can be
    wrong, so it is accepted. A full SSN whose last four are the person's, read on a scanned or digital page (not a
    fax) at OCR confidence 0.9 or more with no repair, is accepted too: the roster confirms four digits and OCR the
    rest."""
    if doc.get("type") not in DT.BY_CODE or not doc.get("person") or doc.get("client_conf", 0) < 0.85:
        return
    _, rt, _, _ = _party_fields(doc["type"])
    f = doc["fields"].get(rt) if rt else None
    v = (f or {}).get("value") or ""
    if not re.fullmatch(r"([X*]{3}|\d{3})-([X*]{2}|\d{2})-\d{4}", v):
        return
    c = next((c for c in roster["clients"] if c["id"] == doc["client"]), None)
    last4 = {p.get("ssn_last4") for p in (c or {}).get("people", []) if similar(squash(f"{p['first']} {p['last']}"), squash(doc["person"])) >= 0.9}
    from .crosscheck import confusable_slip
    near = [k for k in last4 if k and confusable_slip(v[-4:], k)]
    if v[-4:] not in last4 and len(near) == 1:
        f["value"] = v[:-4] + near[0]
        f["conf"] = min(f.get("conf", 0), 0.6)
        f.setdefault("why", []).append("last four digits one misread digit off the client's (roster); roster digits used")
        return
    if re.fullmatch(r"\d{3}-\d{2}-\d{4}", v) and v[-4:] in last4 and pages:
        from .extract import is_lowres
        why = " ".join(f.get("why") or [])
        from .crosscheck import value_token
        pg = pages[f.get("page", 0)] if f.get("page", 0) < len(pages) else pages[0]
        tok = value_token(pg["tokens"], f)
        exact = pg.get("source") == "text-layer"
        if tok is not None and (exact or tok.get("c", 0) >= 0.9) and not any(is_lowres(p) for p in pages[:3]) and \
                "repair" not in why and "compet" not in why and f.get("conf", 0) >= 0.5:
            f["conf"] = max(f["conf"], 0.85)
            f.setdefault("why", []).append("last four digits are the client's (roster); read clearly")
        return
    if not re.fullmatch(r"[X*]{3}-[X*]{2}-\d{4}", v):
        return
    if v[-4:] in last4:
        f["conf"] = max(f["conf"], 0.9)
        f.setdefault("why", []).append("last four digits are the client's (roster)")


EIN_RX = re.compile(r"(?<!\d)(\d{2})\s?-\s?(\d{7})(?!\d)")
MASKED_RX = re.compile(r"^[X*#]{3}-?[X*#]{2}-?\d{4}$", re.I)


def _digits(v):
    return re.sub(r"\D", "", v or "")


def _client_last4(doc, roster):
    """Last four SSN digits of the matched client's people; with no client matched, of everyone on the roster."""
    cs = [c for c in roster["clients"] if c["id"] == doc.get("client")] or roster["clients"]
    return {p.get("ssn_last4") for c in cs for p in c.get("people", []) if p.get("ssn_last4")}


def party_guard(doc, roster, pages):
    """A value that is the other party's identifier is never accepted. The payer's TIN equal to (or one misread
    digit from) the client's own SSN, or masked like a recipient's SSN, or equal to the recipient TIN read on the
    same form, was read from the recipient's block: it goes to review, and an EIN printed on the page that no other
    field took is offered instead. The same holds the other way round (a recipient TIN equal to the payer's)."""
    if doc.get("type") not in DT.BY_CODE:
        return
    from .crosscheck import confusable_slip
    _, rt, _, pt = _party_fields(doc["type"])
    P = doc["fields"].get(pt) if pt else None
    R = doc["fields"].get(rt) if rt else None
    pv, rv = (P or {}).get("value") or "", (R or {}).get("value") or ""
    pd, rd = _digits(pv), _digits(rv)
    if P is not None and pv:
        last4 = _client_last4(doc, roster)
        why = None
        if MASKED_RX.match(pv.replace(" ", "")):
            why = "masked like a recipient's SSN"
        elif rd and len(pd) >= 4 and (pd == rd or (len(rd) >= 4 and pd[-4:] == rd[-4:])):
            why = "the same number as the recipient's TIN"
        elif len(pd) == 9 and re.fullmatch(r"\d{3}-?\d{2}-?\d{4}", pv.replace(" ", "")) and \
                any(k and (pd[-4:] == k or confusable_slip(pd[-4:], k)) for k in last4):
            why = "ends in the client's own SSN digits"
        if why:
            P["conf"] = min(P.get("conf", 0), 0.5)
            P.setdefault("why", []).append(f"payer TIN {why}: read from the recipient's block")
            taken = {_digits((f or {}).get("value")) for k, f in doc["fields"].items() if k != pt}
            eins = []
            for p in pages[:3]:
                for t in p["tokens"]:
                    for m in EIN_RX.finditer(t["t"]):
                        d = m.group(1) + m.group(2)
                        if d not in taken and d not in eins:
                            eins.append(d)
            if len(eins) == 1:
                P["value"] = f"{eins[0][:2]}-{eins[0][2:]}"
                P["conf"] = 0.6
                P["why"].append("the only other EIN on the page offered instead")
            else:
                P["value"] = "" if why == "masked like a recipient's SSN" else pv
    # an EIN in the recipient's box on a person's form, the payer's box empty: it is the payer's
    if R is not None and P is not None and rv and not P.get("value") and doc.get("person") and \
            doc.get("client_conf", 0) >= 0.85 and re.fullmatch(r"\d{2}-\d{7}", rv.strip()) and \
            rd[-4:] not in _client_last4(doc, roster):
        P.update(value=rv, conf=0.6, box=R.get("box"))
        P.setdefault("why", []).append("an EIN read in the recipient's box on a person's form: the payer's")
        R.update(value="", conf=0.2)
        R.setdefault("why", []).append("the EIN read here is the payer's; the recipient's TIN was not found")
        return
    if R is not None and rv and pd and len(rd) >= 4 and rd == _digits((P or {}).get("value")) and \
            re.fullmatch(r"\d{2}-?\d{7}", rv.replace(" ", "")):
        R["conf"] = min(R.get("conf", 0), 0.5)
        R.setdefault("why", []).append("recipient TIN is the payer's EIN: read from the payer's block")


def batch_checks(docs):
    """The same payer's EIN read alike on two different files (two clients' W-2s from one employer, or a form
    and its copy) is read right on both."""
    seen = {}
    for d in docs:
        if d.get("error") or d.get("type") not in DT.BY_CODE or d.get("type_conf", 0) < CLASS_AUTO:
            continue
        _, _, pn, pt = _party_fields(d["type"])
        p, t = (d["fields"].get(pn) or {}), (d["fields"].get(pt) or {})
        digits = re.sub(r"\D", "", t.get("value") or "")
        ein_form = bool(re.fullmatch(r"\d{2}-\d{7}", (t.get("value") or "").strip()))
        guarded = any("block" in w for w in t.get("why") or [])
        if p.get("conf", 0) >= 0.85 and len(digits) == 9 and ein_form and not guarded:
            seen.setdefault((squash(p["value"]), digits), []).append((d, t))
    for (_, _), group in seen.items():
        if len({d["sha256"] for d, _ in group}) < 2:
            continue
        for d, t in group:
            if t.get("conf", 0) < 0.9:
                t["conf"] = 0.9
                t.setdefault("why", []).append("same EIN read on another file from this payer")
            if t.get("status") in ("auto", "review"):
                t["status"] = "auto" if t["conf"] >= AUTO else "review"


def same_party(doc):
    """A recipient name that is the payer's name was read from the payer's block: send it to review."""
    if doc.get("type") not in DT.BY_CODE:
        return
    rn, _, pn, _ = _party_fields(doc["type"])
    r, p = (doc["fields"].get(rn) or {}), (doc["fields"].get(pn) or {})
    if r.get("value") and p.get("value") and similar(squash(r["value"]), squash(p["value"])) >= 0.85 and \
            doc.get("person") and similar(squash(doc["person"]), squash(p["value"])) >= 0.85:
        # the client's own name read as the payer (a partnership name taken from the partner's block): drop it
        p.setdefault("why", []).append(f"{p['value']!r} is the client's own name, not the payer's")
        p.update(value="", conf=min(p.get("conf", 0), 0.2))
    elif r.get("value") and p.get("value") and similar(squash(r["value"]), squash(p["value"])) >= 0.85:
        r["conf"] = min(r.get("conf", 0), 0.4)
        r.setdefault("why", []).append("same as the payer's name; the payer block was probably read as the recipient")
    elif r.get("value") and r.get("conf", 0) >= AUTO:
        # a label word is never a person's name; a business name is not one unless a roster person confirmed it
        low = r["value"].lower()
        label_word = re.search(r"\b(name|recipient|enrol+ee|enrot+ee|employee|borrower|partner|payee|primary|"
                               r"investor|account|address)\b", low)
        if label_word or (re.search(BUSINESS, low) and not doc.get("client_conf", 0) >= 0.85):
            r["conf"] = 0.6
            r.setdefault("why", []).append("does not look like a person's name")


def statement_sections(pages):
    from .statement import sections
    return sections(pages)


def share_parties(parts):
    """The sections of one combined statement share its header: payer name and TIN, recipient name and TIN. A section
    whose own reading is blank or less sure takes the surest reading of the others (never surer than that reading,
    and never accepted without review on a guess)."""
    roles = [_party_fields(d["type"]) if d.get("type") in DT.BY_CODE else (None,) * 4 for d in parts]
    for i in range(4):
        got = [(d["fields"].get(r[i]), d) for d, r in zip(parts, roles) if r[i] and d["fields"].get(r[i])]
        best = max((x for x in got if x[0].get("value")), key=lambda x: x[0].get("conf", 0), default=None)
        if not best:
            continue
        bf = best[0]
        for f, d in got:
            if f is bf or (f.get("value") and f.get("conf", 0) >= bf.get("conf", 0) - 0.05):
                continue
            if f.get("value") == bf["value"]:
                continue
            f.setdefault("why", []).append(f"read from the statement's {best[1]['type']} section (the same header)")
            f["value"], f["conf"] = bf["value"], min(bf.get("conf", 0), 0.85)
            f["status"] = "auto" if f["conf"] >= AUTO else "review"


def doc_key(d):
    """The key a review action follows a document by across re-reads: the file's hash, plus the form's place on a
    combined statement."""
    k = (d.get("sha256") or "")[:24]
    part = (d.get("statement") or {}).get("part")
    return f"{k}#{part}" if part else k


def run(inbox, roster_path, out, batch_id=None, workers=4, log=print, auto=None):
    global AUTO
    if auto is None:
        try:
            from . import firm
            auto = float(firm.load().get("review", {}).get("auto_threshold", AUTO))
        except Exception:
            auto = AUTO
    AUTO = auto
    roster = load_roster(roster_path)
    os.makedirs(out, exist_ok=True)
    cache_dir = os.path.join(out, ".read")
    page_dir = os.path.join(out, "pages")
    os.makedirs(cache_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(inbox) if not f.startswith("."))
    skipped = [{"file": f, "why": "not a PDF or image"} for f in files
               if os.path.isfile(os.path.join(inbox, f)) and not supported(f)]
    files = [f for f in files if os.path.isfile(os.path.join(inbox, f)) and supported(f)]
    from .read import sha256
    jobs = []
    for i, f in enumerate(files):
        p = os.path.join(inbox, f)
        h = sha256(p)
        jobs.append((p, os.path.join(cache_dir, h[:24] + ".json"), page_dir, h[:16]))
    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max(1, workers)) as ex:
        for k, r in enumerate(ex.map(_read_one, jobs)):
            results.append(r)
            if log and (k + 1) % 10 == 0:
                log(f"  read {k + 1}/{len(jobs)} ({time.time() - t0:.0f}s)")
    docs = []
    for i, (f, r) in enumerate(zip(files, results)):
        did = f"D{i + 1:03d}"
        if r.get("error"):
            docs.append({"id": did, "file": f, "error": r["error"], "type": None, "type_conf": 0, "fields": {},
                         "client": None, "pages": []})
            continue
        shown = [{k: p[k] for k in ("image", "w", "h", "source") if k in p} | {"skew": p["info"].get("skew_deg")}
                 for p in r["pages"]]
        parts = statement_sections(r["pages"])
        if parts:          # a combined statement: one document per form it carries
            for k, (code, sp) in enumerate(parts):
                d = process(sp, roster, section=code)
                d["page_amounts"] = page_amounts(sp)
                d.update(id=did if k == 0 else f"{did}-{k + 1}", file=f, sha256=r["sha256"], pages=shown,
                         statement={"part": k, "of": len(parts), "forms": [c for c, _ in parts]})
                docs.append(d)
            share_parties(docs[-len(parts):])
            continue
        d = process(r["pages"], roster)
        if d.get("type") == "OTHER":
            from .statement import one_section
            code = one_section(r["pages"])
            if code:       # a broker's statement page with one form section the classifier did not place
                d = process(r["pages"], roster, section=code)
        d["page_amounts"] = page_amounts(r["pages"])
        d.update(id=did, file=f, sha256=r["sha256"], pages=shown)
        docs.append(d)
    batch_checks(docs)
    find_duplicates(docs)
    link_unreadable(docs, roster)
    clients = []
    for c in roster["clients"]:
        mine = [d for d in docs if d.get("client") == c["id"]]
        clients.append({"id": c["id"], "name": c.get("name"), "people": c["people"], "address": c.get("address", ""),
                        "checklist": checklist(c, mine), "docs": [d["id"] for d in mine]})
    batch = {"id": batch_id or os.path.basename(os.path.abspath(out)), "created": dt.datetime.now().isoformat(timespec="seconds"),
             "inbox": os.path.abspath(inbox), "roster": os.path.abspath(roster_path), "tax_year": roster.get("tax_year"),
             "auto_threshold": AUTO, "docs": docs, "clients": clients, "skipped": skipped,
             "unmatched": [d["id"] for d in docs if not d.get("client")], "read_seconds": round(time.time() - t0, 1)}
    save(out, batch)
    return batch


def save(out, batch):
    tmp = os.path.join(out, "batch.json.tmp")
    with open(tmp, "w") as f:
        json.dump(batch, f, indent=1)
    os.replace(tmp, os.path.join(out, "batch.json"))


def load(out):
    with open(os.path.join(out, "batch.json")) as f:
        return json.load(f)


def queue(batch):
    items = []
    for d in batch["docs"]:
        items += review_items(d, batch.get("auto_threshold", AUTO))
    return items
