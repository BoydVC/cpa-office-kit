"""Pass 10 held wording (eighth set), built by a fifth method: an INTERNATIONAL PAYABLES TERMINOLOGY GLOSSARY. Each W-9
concept is named with the vocabulary of supplier set-up forms used outside the US (UK, Irish, Canadian, Australian and
New Zealand accounts-payable practice: 'sole trader', 'trading name', 'postcode', 'tax reference', 'registered
office'), then placed in one of four phrase frames and one of three case styles. Paired with a FORM-LAYOUT no earlier
pass used: 'grid' (synth/subrender.py), a table whose column headers are the labels with the values in the row under
them, three to a row; a quarter of pages use the old 'stacked' layout. Written after the round 8 reader froze
(02:24 EST Nov 23), never run through the reader or the label model, and not compared with the reader's vocabulary,
the model prompt or any dev wording. Not Boyd-signed."""

GLOSSARY = {
    "name": ["registered name of supplier", "supplier's full legal title", "name as held by the tax office",
             "legal person or entity as registered", "name on tax registration"],
    "business": ["trading name", "trading style", "name you trade under", "shop or brand name (where different)"],
    "address": ["registered office or home street", "street and house number", "premises address (first line)",
                "postal street line"],
    "citystatezip": ["town / state / postcode", "locality, region, postcode", "suburb, state and postcode",
                     "town, county or state, postal code"],
    "ssn": ["personal tax reference (SSN)", "individual's national insurance-style number (SSN)"],
    "ein": ["company tax reference (EIN)", "employer registration number (EIN)"],
    "tin": ["tax reference number (SSN or EIN)", "US tax registration number"],
    "classification": ["supplier type for tax", "trading status", "legal status of supplier", "tax status of business"],
    "llc_code": ["LLC: elected tax status letter (C, S or P)", "if LLC, tax election letter"],
    "exempt_code": ["withholding exemption reference", "payee exemption reference (if held)"],
    "title": ["New Supplier Form - Tax Details", "Supplier Account Opening: Tax Section",
              "Creditor Set-Up Sheet (US tax)"],
}
FRAMES = ["{t}", "Your {t}", "{t} (as registered)", "Please state {t}"]
OPTIONS = {
    "individual": ["Sole trader (individual)", "Self-employed individual (sole trader)"],
    "c_corp": ["Limited company - C corporation", "Incorporated company (C)"],
    "s_corp": ["Incorporated company electing S status", "Limited company - S corporation"],
    "partnership": ["Partnership / firm", "Trading partnership"],
    "trust": ["Trust or deceased estate", "Settlement / trust"],
    "llc": ["Limited liability company (state the letter)", "LLC trading entity"],
}


def pool(rng):
    case = rng.choice(["sentence", "title", "upper"])
    out = {}
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
                "exempt_code"):
        t = rng.choice(GLOSSARY[key])
        frame = rng.choice(FRAMES) if key not in ("llc_code",) else "{t}"
        p = frame.format(t=t)
        p = p[0].upper() + p[1:]
        p = p.title() if case == "title" else (p.upper() if case == "upper" else p)
        out[key] = [p]
    out["title"] = [rng.choice(GLOSSARY["title"])]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["grid", "grid", "grid", "stacked"]
    return out


def all_phrases():
    out = []
    for key, terms in GLOSSARY.items():
        frames = ["{t}"] if key in ("title", "llc_code") else FRAMES
        for t in terms:
            for f in frames:
                p = f.format(t=t)
                p = p[0].upper() + p[1:]
                out += [p, p.title(), p.upper()]
    return out + [o for v in OPTIONS.values() for o in v]
