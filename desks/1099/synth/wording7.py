"""Pass 7 substitute W-9 label wording (fifth set). A different method from sets 1-4: labels are COMPOSED per page
from a small phrase grammar (frame x possessor x head noun x qualifier, then numbering and case), so most printed
labels are combinations no one typed in a list. Written ~20:22 EST 2026-11-22, after the round 5 reader was frozen
and before the pass 7 seal. Not compared against the reader's vocabulary, not run through the reader; imports nothing
from desk1099. Name set 8 only. Not Boyd-signed."""
import itertools

POSS = ["your", "the payee's", "the vendor's", "your firm's", "the supplier's"]
HEADS = {
    "name": ["name for tax filings", "filing name", "name the IRS has on record", "reporting name", "name of record",
             "legal title"],
    "business": ["trade style", "brand or shop name", "name customers know you by", "secondary trading title",
                 "doing-business-as title", "public-facing name"],
    "address": ["street for tax mail", "postal street", "delivery street", "house and street", "street location"],
    "citystatezip": ["city, state and postcode", "locality / state / ZIP", "town and postal code", "place, state, zip code"],
    "ssn": ["social security digits", "SSN digits", "personal social security no."],
    "ein": ["employer ID digits", "EIN digits", "federal employer ID no."],
    "tin": ["taxpayer ID digits", "TIN digits", "federal tax number", "tax ID digits"],
    "classification": ["legal form", "entity kind", "tax entity form", "type of taxpayer", "business form"],
    "llc_code": ["LLC tax election (C, S or P)", "LLC treatment letter", "LLC election letter"],
    "exempt_code": ["code for exempt payees", "backup-withholding exemption", "exempt-payee code"],
}
QUAL = {
    "name": ["as filed with the IRS", "exactly as registered", "for 1099 reporting"],
    "business": ["if one is used", "only if different", "if any"],
    "address": ["for year-end forms", "no P.O. box if possible", "where forms go"],
    "citystatezip": ["", "for mailing"],
    "ssn": ["individuals", "sole owners only"],
    "ein": ["entities", "companies only"],
    "tin": ["SSN or EIN", "nine digits"],
    "classification": ["tick one", "mark one box"],
    "llc_code": ["LLCs only"],
    "exempt_code": ["leave blank if none", "if applicable"],
}
# frames: {p} possessor, {h} head, {q} qualifier. Questions, requests, plain heads and head-with-qualifier.
FRAMES = ["What is {p} {h}?", "Please give {p} {h}", "{H}", "{P} {h}", "{H} ({q})", "{H} - {q}", "Kindly state {p} {h}",
          "{H}, {q}", "Provide {p} {h} below", "Which {h} applies?"]
QUESTION_ONLY = {"classification": ["How is {p} business set up for tax?", "Which {h} applies?"],
                 "address": ["Where should year-end forms be mailed?", "To what street do we mail {p} forms?"]}
NUMBER = [None, None, "field", "hash", "paren", "part"]
TITLES = ["Payee Tax Profile", "Vendor Enrollment - Taxpayer Details", "W-9 Equivalent: Supplier Data",
          "Year-End Reporting Information", "Accounts Payable Tax Sheet"]
OPTIONS = {
    "individual": ["Natural person / sole owner", "Individual (incl. single-owner LLC)", "Sole trader"],
    "c_corp": ["Corporation - type C", "C-type corporation", "Corp. (C)"],
    "s_corp": ["Corporation - type S", "S-type corporation", "Corp. (S)"],
    "partnership": ["Partnership or LLP", "Multi-owner partnership"],
    "trust": ["Estate or trust", "Trust (incl. estate)"],
    "llc": ["Limited liability co.", "LLC - see election"],
}


def _fill(frame, key, rng):
    p = rng.choice(POSS)
    h = rng.choice(HEADS[key])
    q = rng.choice(QUAL[key]) or "required"
    out = frame.format(p=p, P=p[:1].upper() + p[1:], h=h, H=h[:1].upper() + h[1:], q=q)
    return out


def _number(s, n, how):
    if how == "field":
        return f"Field {n}: {s}"
    if how == "hash":
        return f"#{n} {s}"
    if how == "paren":
        return f"{n}) {s}"
    if how == "part":
        return f"Part A-{n} {s}"
    return s


def pool(rng):
    """One page's wording, in the shape synth/subrender.py takes."""
    how = rng.choice(NUMBER)
    case = rng.choice(["as is", "as is", "upper", "lower"])
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code"), 1):
        frames = FRAMES + QUESTION_ONLY.get(key, [])
        if key in ("ssn", "ein", "tin", "llc_code", "exempt_code", "citystatezip"):
            frames = ["{H}", "{H} ({q})", "{H} - {q}", "What is {p} {h}?", "{P} {h}"]
        s = _fill(rng.choice(frames), key, rng)
        s = s.upper() if case == "upper" else (s.lower() if case == "lower" else s)
        out[key] = [_number(s, n, how)]
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out


def all_phrases():
    """Every label this grammar can print before numbering and case (for the scorer's form-text check), plus titles."""
    out = set(TITLES)
    for key, heads in HEADS.items():
        frames = FRAMES + QUESTION_ONLY.get(key, [])
        for fr, p, h, q in itertools.product(frames, POSS, heads, QUAL[key] or ["required"]):
            out.add(fr.format(p=p, P=p[:1].upper() + p[1:], h=h, H=h[:1].upper() + h[1:], q=q or "required"))
    return sorted(out)
