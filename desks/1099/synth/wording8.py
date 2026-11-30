"""Pass 8 held wording (sixth set): built by a third method. Each field is a concept made of slots (modifier, head
noun, owner); every slot has a synonym list from a small hand-written lexicon, and the slots are laid out in one of
several word orders (permutations). Written for pass 8 before the seal, hashed into Custody, never run through the
reader and not compared against the reader's vocabulary or any dev wording. Not Boyd-signed."""
import itertools

OWNERS = ["recipient", "payee", "contractor", "remittee", "income recipient"]
LEX = {
    "name": (["legal", "official", "registered", "lawful"], ["name", "designation", "appellation"]),
    "business": (["assumed", "trade", "commercial", "secondary"], ["name", "style", "banner"]),
    "classification": (["federal tax", "income tax", "IRS"], ["classification", "status", "category"]),
    "address": (["mailing", "postal", "delivery"], ["address", "street line", "street location"]),
    "ssn": (["social security"], ["number", "no."]),
    "ein": (["employer identification", "federal employer"], ["number", "no."]),
    "tin": (["taxpayer identification", "federal taxpayer"], ["number", "no."]),
    "exempt_code": (["exempt payee", "payee exemption"], ["code", "indicator"]),
}
ORDERS = ["{M} {N} of {O}", "{O} {M} {N}", "{N}, {M} ({O})", "{M} {N} - {O}", "{N} of {O}, {M}"]
CSZ_PARTS = [["city", "town", "locality"], ["state"], ["ZIP", "ZIP code", "postal code"]]
CSZ_JOIN = [", ", " / ", " + "]
CSZ_PERMS = [(0, 1, 2), (2, 0, 1), (1, 0, 2)]
LLC = ["LLC tax treatment letter", "Letter for LLC tax treatment", "Tax treatment of LLC (C/S/P)",
       "Treatment letter, LLC (C, S or P)"]
TITLES = ["Remittee Tax Particulars", "Contractor Taxpayer Statement (in place of Form W-9)",
          "Income Recipient Tax Record", "Payee Certification Sheet"]
OPTIONS = {
    "individual": ["Natural person / sole proprietorship", "Sole proprietorship (natural person)"],
    "c_corp": ["Corporation, subchapter C", "C-chapter corporation"],
    "s_corp": ["Corporation, subchapter S", "S-chapter corporation"],
    "partnership": ["Partnership (general or limited)", "Partnership firm"],
    "trust": ["Estate or trust (fiduciary)", "Fiduciary: trust/estate"],
    "llc": ["Limited liability co. (LLC)", "LLC (limited liability)"],
}
NUMBER = [None, None, "hash", "pt", "close"]
FIELDS = ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
          "exempt_code")


def _cap(s):
    return s[:1].upper() + s[1:]


def _concept(key, mod, noun, owner, order):
    return _cap(order.format(M=mod, N=noun, O=owner))


def _csz(parts, join, perm):
    return _cap(join.join(parts[i] for i in perm))


def pool(rng):
    case = rng.choice(["as is", "as is", "upper", "title"])
    how = rng.choice(NUMBER)
    order = rng.choice(ORDERS)               # one word order per page, as one office's form would keep
    out = {}
    for n, key in enumerate(FIELDS):
        if key == "citystatezip":
            s = _csz([rng.choice(p) for p in CSZ_PARTS], rng.choice(CSZ_JOIN), rng.choice(CSZ_PERMS))
        elif key == "llc_code":
            s = rng.choice(LLC)
        else:
            mods, nouns = LEX[key]
            s = _concept(key, rng.choice(mods), rng.choice(nouns), rng.choice(OWNERS), order)
        s = s.upper() if case == "upper" else (s.title() if case == "title" else s)
        if how == "hash":
            s = f"#{n + 1} {s}"
        elif how == "pt":
            s = f"Pt. {n + 1} {s}"
        elif how == "close":
            s = f"{n + 1}) {s}"
        out[key] = [s]
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    return out


def all_phrases():
    """Every label this lexicon can print before numbering and case (for the scorer's form-text check), plus titles."""
    out = set(TITLES) | set(LLC)
    for key, (mods, nouns) in LEX.items():
        for m, n, o, order in itertools.product(mods, nouns, OWNERS, ORDERS):
            out.add(_concept(key, m, n, o, order))
    for parts in itertools.product(*CSZ_PARTS):
        for j, p in itertools.product(CSZ_JOIN, CSZ_PERMS):
            out.add(_csz(list(parts), j, p))
    return sorted(out)
