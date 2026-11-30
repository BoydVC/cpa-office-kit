"""Pass 5 substitute W-9 label wording: a separate list, written before the round 3 reader changes and never
edited after its hash was recorded in Custody (see PREREG-PASS5.md). It imports nothing from desk1099.

Each substitute gets its own wording: a phrase per field drawn from the lists below, then one house style for the
whole page (letter case, numbering, a trailing hint). Tax classification options get their own wording too.
Used only for name set 6 (pass 5). Invented data only."""

PHRASES = {
    "name": ["Name of payee", "Payee's legal name", "Name (as registered with the IRS)", "Print name",
             "Individual or organization name", "Taxpayer name", "Legal name of individual/entity",
             "Name on federal tax return", "Supplier's legal name", "Account holder name",
             "Owner or entity name", "Contractor name"],
    "business": ["DBA name", "Fictitious business name", "Trading as", "Brand / trade name (if any)",
                 "Operating name", "Other name used for business", "Alternate business name",
                 "Store or trade name", "Business name, if different", "Disregarded entity name (if any)"],
    "address": ["Street address (no P.O. boxes)", "Address line 1", "Number and street", "Postal address",
                "Business street address", "Address for 1099 mailing", "Remit-to street", "Mailing street address",
                "Street and suite"],
    "citystatezip": ["City / State / Postal code", "City, ST ZIP", "City  State  Zip code",
                     "Municipality, state, ZIP+4", "Locality, state and postal code", "City, state & zip code",
                     "City-State-ZIP"],
    "ssn": ["Social security number (individuals)", "SS#", "Soc. Sec. No.", "SSN (if sole proprietor)",
            "Social Security #"],
    "ein": ["Employer ID number", "EIN (businesses)", "Federal employer ID", "Fed. EIN", "Business tax ID (EIN)",
            "Employer I.D. No."],
    "tin": ["Taxpayer ID number", "TIN (SSN or EIN)", "Tax identification no.", "IRS taxpayer number", "U.S. TIN",
            "Taxpayer I.D. #"],
    "classification": ["Business structure", "Entity classification for tax purposes", "Legal structure",
                       "Federal tax treatment", "Ownership type", "Type of business organization",
                       "Classification (federal)"],
    "llc_code": ["LLC taxed as (C, S or P)", "For LLCs: tax classification code",
                 "If limited liability company, enter C, S, or P"],
    "exempt_code": ["Exempt payee code (see instructions)", "Backup withholding exemption code",
                    "Payee exemption code", "Exemption code (if any)"],
    "title": ["Payee Tax Information (Substitute Form W-9)", "Request for Taxpayer ID and Certification",
              "New Supplier Tax Certification", "Contractor Tax ID Form (W-9 substitute)",
              "Form W-9 Equivalent - Payee Data"],
}
OPTIONS = {
    "individual": ["Sole proprietor / individual", "Individual (sole prop.)", "Single-member, individual",
                   "Individual"],
    "c_corp": ["C-Corp", "Corporation (C)", "C Corporation"],
    "s_corp": ["S-Corp", "Corporation (S)", "S Corporation"],
    "partnership": ["Partnership (incl. LLP)", "General or limited partnership", "Partnership"],
    "trust": ["Trust or estate", "Estate/Trust", "Trust"],
    "llc": ["LLC", "Limited liability co.", "Limited Liability Company"],
}
HINTS = ["", "", " (required)", " (please print)", " *"]


def _case(s, how):
    if how == "upper":
        return s.upper()
    if how == "title":
        return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in s.split(" "))
    return s


def pool(rng):
    """One page's wording, in the shape synth/subrender.py takes: a one-item list per field, plus option text."""
    how = rng.choice(["as is", "as is", "title", "upper"])
    number = rng.random() < 0.35
    hint = rng.choice(HINTS)
    out, n = {}, 0
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                "llc_code", "exempt_code"):
        n += 1
        p = _case(rng.choice(PHRASES[key]), how)
        if number:
            p = f"{n}. {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
