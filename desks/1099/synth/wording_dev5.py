"""Round 7 DEV wording (dev5): fresh labels and, mainly, fresh tax-classification option wordings, for tuning the
model's option path. Never used for a held pass; checked against spent held sets (pass 4 pool, wording5/5b/6/7/8)
for exact repeats only. Not Boyd-signed."""

PHRASES = {
    "name": ["Taxpayer of record", "Party receiving payment (legal)", "Full legal entity or personal name",
             "Name exactly as filed with IRS", "Who receives this income?"],
    "business": ["Name used in trade (if not the above)", "Business alias", "Storefront / marketing name"],
    "address": ["Number, street, unit", "Correspondence street", "Street where you get post"],
    "citystatezip": ["Mailing city, two-letter state, zip", "Postal city & state, then ZIP", "Locale (city, ST, zip)"],
    "ssn": ["SSN for individuals", "Individual's social security no."],
    "ein": ["Entity EIN", "Federal ID no. for businesses"],
    "tin": ["Your federal tax identifier", "Taxpayer number (any kind)"],
    "classification": ["Check the box that fits", "How your business is classified for federal tax",
                       "Select tax status", "Entity classification (one only)"],
    "llc_code": ["LLC: elected treatment letter", "For LLCs - C, S or P"],
    "exempt_code": ["Exempt-payee number, if applicable", "Exemption (backup w/h) code"],
    "title": ["Payee Setup Packet - Tax Page", "Accounts Payable: Taxpayer Form", "Request for Payee Tax Facts"],
}
OPTIONS = {
    "individual": ["Self-employed person", "Individual, no separate entity", "Unincorporated sole owner",
                   "Person filing Schedule C"],
    "c_corp": ["Regular C corporation", "Corp. taxed under subchapter C", "Corporation filing Form 1120"],
    "s_corp": ["Corp. with an S election", "Corporation filing Form 1120-S", "Small business corp. (S)"],
    "partnership": ["Partnership of two or more", "LP / LLP / general partnership", "Partners filing Form 1065"],
    "trust": ["Fiduciary (estate or trust)", "Trust, including estates", "Estate of a deceased person / trust"],
    "llc": ["Limited liability company - see below", "Limited liability company (single or multi-member)", "LLC (any tax treatment)"],
}
HINTS = ["", "", " (required)", " — print"]


def pool(rng):
    how = rng.choice(["as is", "as is", "upper", "title"])
    number = rng.choice([None, None, "sect", "roman"])
    hint = rng.choice(HINTS)
    roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = rng.choice(PHRASES[key])
        p = p.upper() if how == "upper" else (p.title() if how == "title" else p)
        if number == "sect":
            p = f"Sec. {n + 1} {p}"
        elif number == "roman":
            p = f"{roman[n]}. {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
