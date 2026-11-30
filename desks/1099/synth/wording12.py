"""Pass 12 held wording (tenth set), built by a seventh method: INSTRUCTION SENTENCES. No earlier set did this. Each
W-9 field is labelled the way a form's filling guide tells the payee what to do: an imperative verb, an object that
names the field, and sometimes a constraint ('Print the name exactly as it appears on your tax return'). The
sentence is composed per page from those three slots, with an optional step marker ('Step 3 -', '(c)'). Tax status
is a first-person statement list ('I am a C corporation'). Paired with a layout no earlier pass or dev set used:
'gutter' (synth/subrender.py), the instruction right-aligned against a centre gutter, the value left-aligned on the
far side over a thin rule; three pages in four, the rest the old 'inline' layout. Written after the round 10 reader
froze (08:07:07 EST Nov 23), never run through the reader or the label model. Not Boyd-signed."""

VERBS = ["Enter", "Print", "Write", "Give", "Provide", "Fill in"]
OBJECTS = {
    "name": ["the name exactly as it appears on your tax return", "the full legal name you file taxes under",
             "the payee's legal name", "the name the IRS knows you by"],
    "business": ["any trade name you use", "the business name you operate under, if not the same",
                 "your d/b/a, if you have one", "a second name your business uses"],
    "address": ["the street address where forms should be mailed", "your number and street",
                "the mailing street for year-end forms"],
    "citystatezip": ["the city, state and ZIP for that address", "your town, two-letter state and ZIP",
                     "city, state and ZIP of the mailing address"],
    "ssn": ["your Social Security number", "the owner's nine-digit SSN"],
    "ein": ["the business's Employer Identification Number", "your nine-digit EIN"],
    "tin": ["your taxpayer identification number", "the SSN or EIN you report income under"],
    "classification": ["the box that describes how you are taxed", "one box for your federal tax status",
                       "the tax status that applies to you"],
    "llc_code": ["the LLC's tax letter (C, S or P)", "the letter for how the LLC is taxed (C, S, P)"],
    "exempt_code": ["your exempt payee code, if any", "a backup withholding exemption code, if one applies"],
}
CLS_VERBS = ["Check", "Mark", "Tick", "Select"]
CONSTRAINTS = ["", "", "", " (required)", " - one line only", " (as on IRS records)", " (no P.O. boxes)"]
STEPS = ["", "", "Step {n} - ", "({c}) ", "{n}. "]
OPTIONS = {
    "individual": ["I am an individual or sole proprietor", "I work for myself as one person",
                   "I am a sole proprietor or single-member LLC owner taxed as an individual"],
    "c_corp": ["I am a C corporation", "We are a corporation taxed under subchapter C", "We file as a C corporation"],
    "s_corp": ["I am an S corporation", "We are a corporation with an S election", "We file as an S corporation"],
    "partnership": ["We are a partnership", "We file a partnership return", "We are partners in a partnership"],
    "trust": ["We are a trust or an estate", "This is an estate or trust", "We are a trust/estate"],
    "llc": ["We are an LLC (enter the tax letter)", "We are a limited liability company (letter below)",
            "We are an LLC taxed as shown"],
}
TITLES = ["How to Fill In This Payee Form (substitute W-9)", "Payee Tax Form - Instructions in Each Line",
          "Complete Every Line: Vendor Tax Details"]


def _sentence(rng, key, n):
    verb = rng.choice(CLS_VERBS if key == "classification" else VERBS)
    obj = rng.choice(OBJECTS[key])
    con = rng.choice(CONSTRAINTS) if key in ("name", "address", "citystatezip") else ""
    step = rng.choice(STEPS).format(n=n, c="abcdefghij"[n - 1])
    return f"{step}{verb} {obj}{con}"


def pool(rng):
    out = {}
    for n, key in enumerate(("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin",
                             "llc_code", "exempt_code"), 1):
        out[key] = [_sentence(rng, key, n)]
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["gutter"] if rng.random() < 0.75 else ["inline"]
    return out


def all_phrases():
    objs = [o for v in OBJECTS.values() for o in v]
    return objs + [o for v in OPTIONS.values() for o in v] + TITLES
