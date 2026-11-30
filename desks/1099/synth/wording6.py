"""Pass 6 substitute W-9 label wording (fourth set). Written 2026-11-22 ~19:35 EST, before the pass 6 seal, as its own
phrase list. It was not compared against the reader's vocabulary and was not run through the reader (desk1099) at any
point; it imports nothing from desk1099. Phrases are the kind a requester's vendor-onboarding form might print.
Name set 7 only. Not Boyd-signed."""

PHRASES = {
    "name": ["Payee's name exactly as filed with the IRS", "Name shown on your income tax return", "Payee / vendor name",
             "Name of the person or entity to be paid", "Person or company being paid", "Name for IRS reporting purposes",
             "Recipient name", "Supplier legal name", "Owner name (sole props) or company name",
             "Name of person or business receiving payment"],
    "business": ["Brand you trade under", "Name on your storefront sign", "Operating name (if different)",
                 "Disregarded entity / trade name", "Storefront or brand name", "Other business name used"],
    "address": ["Remit-to address", "Address (number, street, suite or apt.)", "Street / PO Box",
                "Mailing address line 1", "Where should we mail tax documents?", "Payee address",
                "House number & street name"],
    "citystatezip": ["City, State and ZIP", "City / State / Zip+4", "Municipality, state, postal code",
                     "City     State     Zip", "Town, State, Zip Code"],
    "ssn": ["Social Security Number (individuals only)", "Soc. Security No", "Personal SSN", "Your Social Security no."],
    "ein": ["Employer tax number (EIN)", "Company Federal ID", "Federal employer number", "Business EIN"],
    "tin": ["Taxpayer number - SSN or EIN", "Federal tax identification no.", "TIN (nine digits)", "U.S. taxpayer ID",
            "Tax identification #"],
    "classification": ["Entity type (select one)", "Federal tax classification of payee", "How is your business taxed?",
                       "Legal structure of your business", "Organization type for federal tax", "Entity category"],
    "llc_code": ["LLC classification: C, S or P", "For LLCs, tax classification letter", "LLC taxed as (C/S/P)"],
    "exempt_code": ["Exempt payee code (if applicable)", "Code exempting you from backup withholding", "Exemption from 1099 code"],
    "title": ["New Vendor Setup - Tax Information", "Request for Payee Tax ID", "Supplier Onboarding: W-9 Substitute",
              "Contractor Tax Information Form", "Payee Information & Certification"],
}
OPTIONS = {
    "individual": ["Individual / Sole proprietorship", "Sole prop. or single-member LLC", "Individual"],
    "c_corp": ["C-Corp", "Corporation (C)", "C corporation"],
    "s_corp": ["S-Corp", "Corporation (S)", "S corporation"],
    "partnership": ["Partnership (general or limited)", "Partnership / LLP"],
    "trust": ["Trust or estate", "Estate / Trust"],
    "llc": ["Limited liability company", "L.L.C.", "LLC (see classification)"],
}
HINTS = ["", "", " (required)", " *", " - as on tax return"]


def _case(s, how):
    if how == "upper":
        return s.upper()
    if how == "title":
        return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in s.split(" "))
    return s


def pool(rng):
    """One page's wording, in the shape synth/subrender.py takes: a one-item list per field, plus option text."""
    how = rng.choice(["as is", "as is", "title", "upper"])
    number = rng.choice([None, None, "dot", "letter"])
    hint = rng.choice(HINTS)
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = _case(rng.choice(PHRASES[key]), how)
        if number == "dot":
            p = f"{n + 1}. {p}"
        elif number == "letter":
            p = f"{'ABCDEFGHIJ'[n]}. {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
