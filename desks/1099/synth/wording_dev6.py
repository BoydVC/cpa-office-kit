"""Round 8 DEV wording (dev6): terse ERP-style field captions, abbreviated tax-classification labels and options, and
the caption layout (value above its label) on about half the pages. For tuning only; never a held pass. Checked
against every spent held pool and earlier dev pools for exact repeats only. Not Boyd-signed."""

PHRASES = {
    "name": ["payee_legal_name", "Lgl name of payee", "Payee (as on tax return)", "Recipient legal nm",
             "Name per IRS records"],
    "business": ["dba_name", "DBA / trading nm", "Doing-business-as (opt.)", "Trade nm, if any"],
    "address": ["remit_street", "Street addr (remit)", "Street for remittance", "Addr line one"],
    "citystatezip": ["remit_city_st_zip", "City / ST / ZIP code", "Remit city, st, zip", "Twn, state, zip"],
    "ssn": ["ssn_individual", "Indiv SSN", "SSN (persons only)"],
    "ein": ["fein_entity", "Entity FEIN", "FEIN (cos. only)"],
    "tin": ["tax_id_any", "TIN (SSN or FEIN)", "Tax ident. no."],
    "classification": ["fed_tax_class", "Tax classif. (mark one)", "IRS entity type", "Fed tax cls (one)",
                       "Entity tax type"],
    "llc_code": ["llc_tax_letter", "LLC treatment (C/S/P)", "If LLC: C, S or P"],
    "exempt_code": ["exempt_payee_cd", "Exempt payee cd (if any)", "Backup w/h exemption cd"],
    "title": ["Vendor Onboarding - Tax Section", "Payee Tax Capture Sheet", "ERP Vendor Tax Fields (W-9 data)"],
}
OPTIONS = {
    "individual": ["Indiv / sole owner", "Sole proprietor (person)", "Single person, no entity", "Person (indiv.)"],
    "c_corp": ["C-corporation (std)", "Corp, C-std", "Corporation - C status"],
    "s_corp": ["S-corporation (elected)", "Corp, S-elect", "Corporation - S status"],
    "partnership": ["Partnership (1065)", "Ptnrshp", "Ptnrship, 2+ owners"],
    "trust": ["Trust / decedent estate", "Estate/trust (fiduciary)", "Trst / est."],
    "llc": ["LLC - enter letter", "LLC (ltd liab)", "LLC (see letter box)"],
}


def pool(rng):
    how = rng.choice(["as is", "as is", "upper", "lower"])
    out = {}
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
                "exempt_code"):
        p = rng.choice(PHRASES[key])
        out[key] = [p.upper() if how == "upper" else (p.lower() if how == "lower" else p)]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    if rng.random() < 0.5:
        out["_layouts"] = ["caption"]
    return out


def all_phrases():
    return [p for v in PHRASES.values() for p in v] + [o for v in OPTIONS.values() for o in v]
