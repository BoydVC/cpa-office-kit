"""Round 10 DEV wording (dev8): supplier-onboarding portal printouts in plain language ('Who should we pay?'), with
plain-language tax-status options ('Just one person, no company'), on every earlier layout (stacked, inline, table,
letter, twoacross, grid, caption, leaders) so no layout is favoured. For tuning only; never a held pass. Checked
against every held pool and earlier dev pools for exact repeats. Not Boyd-signed."""

PHRASES = {
    "name": ["Who should we pay? (legal name)", "Payee legal name on IRS records", "Name the IRS has for you",
             "Your registered legal name", "Supplier legal entity name"],
    "business": ["Any other business name", "Store or brand name (if different)", "Also trading as",
                 "Second name you trade under"],
    "address": ["Where do we mail payments? (street)", "Remittance street", "Street line for mail",
                "Supplier street location"],
    "citystatezip": ["Remittance city, state and ZIP", "City / ST / Postal code", "Town, state & ZIP",
                     "Mail-to city, state, ZIP"],
    "ssn": ["Your SSN (individuals only)", "Social Security # of owner"],
    "ein": ["Company EIN (9 digits)", "Employer ID the IRS gave you"],
    "tin": ["Tax number we report under", "IRS taxpayer number (SSN or EIN)"],
    "classification": ["Which tax status fits you?", "Supplier tax status", "Entity type for 1099s",
                       "How you file with the IRS"],
    "llc_code": ["LLC: which tax letter (C, S, P)?", "LLC filing letter (C, S or P)"],
    "exempt_code": ["Exempt-payee code, if you have one", "Code that exempts you from backup w/h"],
    "title": ["Supplier Onboarding - Tax Details", "Payee Setup Form (substitute W-9)", "Vendor Portal Printout: Tax"],
}
OPTIONS = {
    "individual": ["Just one person, no company", "One-person business (sole prop)", "Person working alone"],
    "c_corp": ["Standard corporation (taxed C)", "Corporation, C status", "Corporation filing as C"],
    "s_corp": ["Corporation filing as S", "Corporation, S status", "Corporation with an S election (S)"],
    "partnership": ["Two or more partners together", "Partners filing a partnership return", "Firm owned by partners"],
    "trust": ["Estate, or a trust you administer", "Trust (incl. estates)", "Trust / estate account"],
    "llc": ["Limited liability company (LLC)", "LLC - give letter", "LLC, taxed per letter"],
}
LAYOUTS = ["stacked", "inline", "table", "letter", "twoacross", "grid", "caption", "leaders"]


def pool(rng):
    how = rng.choice(["as is", "as is", "upper", "title"])
    out = {}
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
                "exempt_code"):
        p = rng.choice(PHRASES[key])
        out[key] = [p.upper() if how == "upper" else (p.title() if how == "title" else p)]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = [rng.choice(LAYOUTS)]
    return out


def all_phrases():
    return [p for v in PHRASES.values() for p in v] + [o for v in OPTIONS.values() for o in v]
