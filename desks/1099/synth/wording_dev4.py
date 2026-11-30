"""Round 6 DEV wording (dev4): written fresh for tuning the label model and its rule fallback. Mixed register:
form-office prose, terse ledger headings, plain-language prompts, legal-ish phrasing. Never used for a held pass;
not drawn from the pass 4 held pool, wording5/5b/6/7 (checked for exact repeats only). Not Boyd-signed."""

PHRASES = {
    "name": ["Name of payee as registered with the IRS", "Recipient (legal name)", "Payable to", "Who is the vendor, legally?",
             "Legal name of supplier", "Payee legal name (must match tax records)", "Your name, as the IRS has it",
             "Registered name of individual or entity", "Vendor of record", "Remit-to party (legal)"],
    "business": ["Operating as (if not the legal name)", "Brand name", "Fictitious business name", "Store or studio name",
                 "Alternate / trade name", "Name on your storefront", "D/B/A (optional)"],
    "address": ["Remittance street address", "Street, apt. or suite", "Mail-to address line", "Where should we send mail?",
                "Number and street", "Postal address (street)"],
    "citystatezip": ["City, state, postal code", "Municipality / State / ZIP+4", "Town and ZIP", "Town or city, then state and postcode"],
    "ssn": ["Social Security number (sole proprietors)", "SSN, individuals only", "Your social"],
    "ein": ["Federal employer ID", "Fed. employer no. (FEIN#)", "EIN, businesses only", "Employer identification no"],
    "tin": ["Taxpayer ID (SSN or EIN)", "Federal taxpayer no. (either kind)", "TIN / tax ID", "Tax ident. number"],
    "classification": ["Legal form of business", "Entity form", "Business structure", "Organization type for tax purposes",
                       "Your tax setup", "Form of ownership"],
    "llc_code": ["LLC - how it elected to be taxed", "If LLC: taxed as?", "LLC classification letter"],
    "exempt_code": ["Payee exemption code (blank if none)", "Withholding exemption, if you have one", "Exemption from FATCA / payee code"],
    "title": ["Supplier Onboarding - Tax Form", "Vendor Tax Profile", "Payee Tax Information (substitute for Form W-9)",
              "New Vendor Setup Form", "Contractor Tax Details"],
}
OPTIONS = {
    "individual": ["Sole proprietor / individual", "Individual (self)", "One-person business"],
    "c_corp": ["Corporation - C", "C-Corp", "Corporation (C election)"],
    "s_corp": ["Corporation - S", "S-Corp", "Corporation (S election)"],
    "partnership": ["Partnership / LLP", "General partnership"],
    "trust": ["Trust or estate", "Estate / trust"],
    "llc": ["Limited liability company", "L.L.C."],
}
HINTS = ["", "", " (required)", " - print clearly", ":"]


def pool(rng):
    how = rng.choice(["as is", "as is", "upper", "title"])
    number = rng.choice([None, None, "item", "letter", "box"])
    hint = rng.choice(HINTS)
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = rng.choice(PHRASES[key])
        p = p.upper() if how == "upper" else (p.title() if how == "title" else p)
        if number == "item":
            p = f"Item {n + 1} - {p}"
        elif number == "letter":
            p = f"{'ABCDEFGHIJ'[n]}) {p}"
        elif number == "box":
            p = f"Box {n + 1}: {p}"
        if key in ("name", "address") and hint and not p.endswith(":"):
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
