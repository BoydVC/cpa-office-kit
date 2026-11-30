"""Pass 5 substitute W-9 label wording (replaces the retired synth/wording5.py). Written after the round 3 reader was
sealed for pass 5 (Custody), so the reader under test could not be fit to it. No phrase repeats the dev, dev2, held
(pass 4) or wording5 pools. Some phrasings are ones a real requester might print even though they are awkward to
read ('Form of business', 'Commercial name', 'Indiv.'). Imports nothing from desk1099. Name set 6 only."""

PHRASES = {
    "name": ["Name (as it appears on your tax return)", "Individual's or entity's name", "Legal name of vendor",
             "Name of entity/individual", "Payee legal name (first, middle, last)", "Business or individual legal name",
             "Name used for tax reporting", "Registered name", "Vendor's full name", "Commercial name"],
    "business": ["Trade name / DBA, if applicable", "Business name or d/b/a (if other than legal name)",
                 "Name of business (optional)", "Secondary business name", "Firm name, if different"],
    "address": ["Street address or P.O. box", "Address 1", "Mailing address (street)", "Physical address",
                "Billing address", "Address where 1099 should be mailed", "Street line"],
    "citystatezip": ["City, state ZIP code", "City / Province / Postal code", "City  ST  ZIP", "Town or city, state, ZIP",
                     "Zip / City / State"],
    "ssn": ["Social security no. (sole proprietors)", "SSN #", "Individual taxpayer SSN", "Soc Sec Number"],
    "ein": ["Federal ID # (EIN)", "Employer ID (EIN)", "Company EIN", "EIN / Federal tax ID"],
    "tin": ["Taxpayer identification (SSN or EIN)", "Tax ID number", "TIN #", "Federal tax identification number",
            "IRS tax ID"],
    "classification": ["Business entity type", "Federal tax status", "Type of organization",
                       "Entity status for tax purposes", "Tax classification (check one)", "Form of business"],
    "llc_code": ["If LLC, indicate C, S or P", "LLC tax treatment (C/S/P)", "Limited liability company tax code"],
    "exempt_code": ["Exempt payee code, if any", "Exemption code (backup withholding)", "Code for exempt payee"],
    "title": ["Vendor Registration - Tax Information", "Substitute W-9: Payee Certification",
              "Taxpayer Identification Request", "Independent Contractor W-9 Data Sheet", "Supplier Tax Form"],
}
OPTIONS = {
    "individual": ["Individual / sole proprietor or single-member LLC", "Sole proprietor", "Indiv."],
    "c_corp": ["C Corporation", "Corporation - C", "C Corp"],
    "s_corp": ["S Corporation", "Corporation - S", "S Corp"],
    "partnership": ["Partnership", "LLP / Partnership"],
    "trust": ["Trust / Estate", "Estate or trust"],
    "llc": ["Limited Liability Co. (LLC)", "LLC", "Ltd. liability company"],
}
HINTS = ["", "", " (mandatory)", " - please print", " \u2020"]


def _case(s, how):
    if how == "upper":
        return s.upper()
    if how == "title":
        return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in s.split(" "))
    return s


def pool(rng):
    """One page's wording, in the shape synth/subrender.py takes: a one-item list per field, plus option text."""
    how = rng.choice(["as is", "as is", "title", "upper"])
    number = rng.choice([None, None, "box", "paren"])
    hint = rng.choice(HINTS)
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = _case(rng.choice(PHRASES[key]), how)
        if number == "box":
            p = f"Box {n + 1} {p}"
        elif number == "paren":
            p = f"({n + 1}) {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
