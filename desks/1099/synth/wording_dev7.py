"""Round 9 DEV wording (dev7): procurement-questionnaire phrasing (who the vendor is, how it is organised, where
payments go), with written tax-status answers, on the grid layout (labels as column headers, values beneath; the
spent pass 10 layout) on half the pages and two-across on a fifth. For tuning only; never a held pass. Checked
against every spent held pool and earlier dev pools for exact repeats only. Not Boyd-signed."""

PHRASES = {
    "name": ["Vendor's legal name", "Legal name of the vendor", "Vendor name for tax purposes",
             "Person or entity being paid", "Official vendor name"],
    "business": ["Brand or store name", "Vendor trade name (optional)", "Operating as", "Other name used"],
    "address": ["Vendor street address", "Payment street address", "Street and number", "Mailing street"],
    "citystatezip": ["Vendor city / state / ZIP", "City, state, ZIP of vendor", "Mailing city and ZIP",
                     "City, ST and ZIP"],
    "ssn": ["Owner SSN (sole owners)", "Social security no. of owner"],
    "ein": ["Vendor EIN", "Company federal EIN"],
    "tin": ["Vendor tax ID (SSN/EIN)", "Federal tax number of vendor"],
    "classification": ["How is the vendor organized?", "Vendor organization type", "Organized as",
                       "Vendor tax category"],
    "llc_code": ["LLC tax letter (C, S, P)", "If an LLC, taxed as (C/S/P)"],
    "exempt_code": ["Payee exempt code (if one)", "Exemption code (backup w/h)"],
    "title": ["Vendor Questionnaire - Tax", "Procurement Vendor Profile (W-9 data)", "New Vendor Tax Questions"],
}
OPTIONS = {
    "individual": ["Individual owner, no entity", "One person (no company)", "Sole owner - person"],
    "c_corp": ["Corporation taxed as C", "C corporation company", "Ordinary C-type corporation"],
    "s_corp": ["Corporation taxed as S", "S corporation company", "Corporation with S election"],
    "partnership": ["Partnership with several owners", "Partnership (owners share)", "Two-owner partnership firm"],
    "trust": ["Trust or estate account", "Trust account (estate)", "Fiduciary trust"],
    "llc": ["LLC (give tax letter)", "Ltd. liability company - LLC", "LLC company"],
}


def pool(rng):
    how = rng.choice(["as is", "as is", "upper", "title"])
    out = {}
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
                "exempt_code"):
        p = rng.choice(PHRASES[key])
        out[key] = [p.upper() if how == "upper" else (p.title() if how == "title" else p)]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    r = rng.random()
    if r < 0.5:
        out["_layouts"] = ["grid"]
    elif r < 0.7:
        out["_layouts"] = ["twoacross"]
    return out


def all_phrases():
    return [p for v in PHRASES.values() for p in v] + [o for v in OPTIONS.values() for o in v]
