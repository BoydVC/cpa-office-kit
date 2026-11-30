"""Round 5 DEV wording (dev3): question-style, instruction-style and very short labels, written fresh for tuning.
Never used for a held pass. Not copied from wording6 or any earlier held set (checked for exact repeats only).
Not Boyd-signed."""

PHRASES = {
    "name": ["What is your legal name?", "Who are we paying?", "Your name or your company's name", "Payee",
             "Name", "Legal name?", "Please enter the name on your tax filings", "Full name of the payee?",
             "Whose name goes on the 1099?", "Party being paid"],
    "business": ["Do you trade under another name?", "DBA?", "Trading name, if any", "Other name you use?",
                 "Business name you advertise under", "Shop name"],
    "address": ["Where do you receive mail?", "Your street", "Mailing street address?", "Address", "Street & number",
                "What address should the 1099 go to?"],
    "citystatezip": ["City/State/ZIP", "City, ST, ZIP?", "Town / State / ZIP", "City & state & zip"],
    "ssn": ["SSN?", "What is your SSN?", "Social Sec. No.", "SSN (if individual)"],
    "ein": ["EIN?", "What is your EIN?", "Employer ID no.", "EIN (if company)"],
    "tin": ["Tax ID?", "What is your tax ID number?", "TIN?", "Tax number (SSN or EIN)", "Taxpayer no."],
    "classification": ["What kind of entity are you?", "Entity?", "Which describes you?", "Tax type",
                       "How are you organized?", "Kind of business entity"],
    "llc_code": ["If an LLC, which letter (C/S/P)?", "LLC letter", "LLC: C, S or P?"],
    "exempt_code": ["Are you an exempt payee? Code:", "Exemption code?", "Exempt code"],
    "title": ["Vendor Questionnaire (W-9 Information)", "Tell Us About Your Business - Tax Details",
              "Payment Setup: Tax Questions", "Who Are We Paying? (W-9 Substitute)"],
}
OPTIONS = {
    "individual": ["Just me (individual)", "Individual or sole owner", "Me, personally"],
    "c_corp": ["C corp", "Regular corporation (C)", "Corp (C)"],
    "s_corp": ["S corp", "S-corporation", "Corp (S)"],
    "partnership": ["Partnership", "Partners (partnership)"],
    "trust": ["Trust / estate", "Estate"],
    "llc": ["LLC", "Limited liability co"],
}
HINTS = ["", "", " (required)", " *"]


def pool(rng):
    how = rng.choice(["as is", "as is", "upper"])
    number = rng.choice([None, None, "q", "paren", "dot"])
    hint = rng.choice(HINTS)
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code")):
        p = rng.choice(PHRASES[key])
        p = p.upper() if how == "upper" else p
        if number == "q":
            p = f"Q{n + 1}. {p}"
        elif number == "paren":
            p = f"({n + 1}) {p}"
        elif number == "dot":
            p = f"{n + 1}. {p}"
        if key in ("name", "address") and hint:
            p += hint
        out[key] = [p]
    out["title"] = [rng.choice(PHRASES["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out
