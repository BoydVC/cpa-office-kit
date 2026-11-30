"""Pass 13 held wording (eleventh set), built by an eighth method: a SECTIONED QUESTIONNAIRE.

No earlier set did this. Each W-9 field is a numbered item under a lettered section, the way a government
or bank onboarding questionnaire asks one question per line ('Section A. Payee identity / Item 2. Under
what name is this payee recorded with the tax authority?'). The item is composed per page from a section
letter, an item frame and a question stem, with tax-status options written as short answers to a
classification question ('The payee is one person acting on their own'). Paired with existing layouts
only (no new renderer): 'stacked' on three pages in four, the rest the old 'letter' layout. Written
after the proof-layer desk froze, never run through the reader or the label model. Not Boyd-signed."""

SECTIONS = {
    "name": ("A", "Payee identity"),
    "business": ("A", "Payee identity"),
    "classification": ("B", "Tax status"),
    "llc_code": ("B", "Tax status"),
    "exempt_code": ("B", "Tax status"),
    "address": ("C", "Where to write"),
    "citystatezip": ("C", "Where to write"),
    "ssn": ("D", "Taxpayer number"),
    "ein": ("D", "Taxpayer number"),
    "tin": ("D", "Taxpayer number"),
}

STEMS = {
    "name": ["What is the legal name of the person or entity?",
             "Under what name is this payee recorded with the tax authority?",
             "Which name should year-end forms show for this payee?",
             "What name does the payee use on a tax return?"],
    "business": ["Does the payee also trade under another name? If so, which?",
                 "What second name, if any, does this business operate as?",
                 "Is there a trading style different from the legal name?",
                 "What d/b/a, if any, should be listed?"],
    "classification": ["How is this payee taxed for federal purposes?",
                       "Which tax status applies to the payee?",
                       "What kind of taxpayer is the payee?"],
    "llc_code": ["If the payee is an LLC, what tax letter applies (C, S or P)?",
                 "For an LLC, which letter shows how it is taxed?"],
    "exempt_code": ["If the payee claims a backup-withholding exemption, what code?",
                    "What exemption code, if any, does the payee use?"],
    "address": ["What street should year-end forms be mailed to?",
                "Where is the payee's mailing street?",
                "What number and street should be used for the payee?"],
    "citystatezip": ["What city, state and postal code go with that street?",
                     "Which town, two-letter state and ZIP complete the address?",
                     "What city / state / ZIP belongs with the mailing street?"],
    "ssn": ["What Social Security number belongs to the owner?",
            "If the payee uses an SSN, what are the nine digits?"],
    "ein": ["What Employer Identification Number belongs to the business?",
            "If the payee uses an EIN, what are the nine digits?"],
    "tin": ["What taxpayer identification number does the payee report income under?",
            "Which nine-digit TIN (SSN or EIN) identifies this payee?"],
}

FRAMES = ["Item {n}. {stem}", "Section {letter}.{n} — {stem}", "Q{n} ({section}): {stem}",
          "{letter}{n}) {stem}", "({letter}) {n}. {stem}"]

OPTIONS = {
    "individual": ["The payee is one person acting on their own",
                   "One person — not organized as a company",
                   "An individual or sole proprietor"],
    "c_corp": ["The payee is a C corporation", "A corporation taxed under subchapter C",
               "A C-corporation taxpayer"],
    "s_corp": ["The payee is an S corporation", "A corporation with an S election",
               "An S-corporation taxpayer"],
    "partnership": ["The payee is a partnership", "Two or more partners filing a partnership return",
                    "A partnership taxpayer"],
    "trust": ["The payee is a trust or an estate", "A trust/estate taxpayer",
              "An estate or a trust"],
    "llc": ["The payee is an LLC (give the tax letter)", "A limited liability company, taxed as the letter below",
            "An LLC — letter of tax status follows"],
}

TITLES = ["Payee Questionnaire (substitute W-9)", "Vendor Onboarding Questions — Tax Details",
          "Sectioned Payee Form: Answer Each Item"]


def _item(rng, key, n):
    letter, section = SECTIONS[key]
    stem = rng.choice(STEMS[key])
    frame = rng.choice(FRAMES)
    return frame.format(n=n, letter=letter, section=section, stem=stem)


def pool(rng):
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code"), 1):
        out[key] = [_item(rng, key, n)]
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"] if rng.random() < 0.75 else ["letter"]
    return out


def all_phrases():
    stems = [s for v in STEMS.values() for s in v]
    opts = [o for v in OPTIONS.values() for o in v]
    return stems + opts + TITLES
