"""Pass 9 held wording (seventh set), built by a fourth method: an ABBREVIATION LEXICON in the telegraphic style of
accounting-software vendor screens ("Alt. bus. nm", "Fed. tx cls.", "Rmt. addr. ln 1"), composed per page from
slot tokens with per-token abbreviation choices, three slot orders and field codes ("F03", "Fld 3", "3/"), plus a
FORM-LAYOUT PARAPHRASE: every page uses one of two layouts no earlier pass used (synth/subrender.py "caption": value
on a rule with the label as a caption below; "twoacross": two label/value pairs per row). Written for pass 9 before
the seal, hashed into Custody, never run through the reader or the label model, and not compared with the reader's
vocabulary, the model prompt or any dev wording. Not Boyd-signed."""
import itertools

SLOTS = {
    "name": [["Payee", "Pye", "Vndr", "Recip."], ["legal", "lgl.", "reg."], ["nm", "nm."]],
    "business": [["Alt.", "Altern.", "2nd"], ["business", "bus.", "biz"], ["name", "nm", "nm."]],
    "classification": [["Fed.", "Federal", "US"], ["tax", "tx"], ["class.", "cls.", "classif."]],
    "address": [["Mail", "Remit", "Rmt."], ["addr.", "address", "street"], ["ln 1", "line 1", "(no./st.)"]],
    "ssn": [["Soc. sec.", "SS"], ["no.", "num.", "nbr"], ["(indiv.)", "(ind.)", "(person)"]],
    "ein": [["Fed. empl. ID", "Empl. ID", "FEIN"], ["no.", "num.", "nbr"], ["(entity)", "(bus.)", "(co.)"]],
    "tin": [["Tax ID", "Taxpayer ID", "Fed. tax ID"], ["no.", "num.", "nbr"], ["(SSN/EIN)", "(any)", "(either)"]],
    "exempt_code": [["Exempt", "Exmpt.", "Exemption"], ["payee", "pye"], ["cd", "cd."]],
}
ORDERS = ["{0} {1} {2}", "{2}, {0} {1}", "{1} {2} - {0}"]
QUAL_LAST = {"ssn", "ein", "tin"}                       # the qualifier stays last, or is left off
QUAL_ORDERS = ["{0} {1} {2}", "{0} {1}"]
CSZ = [["City", "Cty", "Twn"], ["Prov/St", "St/Terr."], ["Postal", "Zip cd", "ZIP+4"]]
CSZ_JOIN = ["/", ", ", " - "]
LLC = ["LLC tax cls. (C/S/P)", "LLC treatmt code", "LLC: tx cls. ltr", "LLC elect. (C/S/P)"]
TITLES = ["Vendor Master - Tax Data", "AP Payee Tax Record (W-9 equiv.)", "Supplier Tax Maint. Form",
          "Payee Tax Setup (sub. W-9)"]
OPTIONS = {
    "individual": ["Indiv./sole prop.", "Sole prop. (indiv.)"],
    "c_corp": ["Corp. - subch. C", "C-corp. (reg.)"],
    "s_corp": ["Corp. - subch. S", "S-corp. (elect.)"],
    "partnership": ["Ptnrshp.", "Ptnrshp./LLP"],
    "trust": ["Trust/est.", "Est./trust (fid.)"],
    "llc": ["Ltd. liab. co.", "LLC (ltd. liab.)"],
}
CODES = [None, "F{n:02d}", "Fld {n}", "{n}/"]
LAYOUTS = ["caption", "twoacross"]
FIELDS = ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
          "exempt_code")


def _cap(s):
    return s[:1].upper() + s[1:]


def _orders(key):
    return QUAL_ORDERS if key in QUAL_LAST else ORDERS


def _label(key, toks, order):
    return _cap(order.format(*toks))


def pool(rng):
    case = rng.choice(["as is", "as is", "upper"])
    code = rng.choice(CODES)
    oi = rng.randrange(len(ORDERS))          # one slot order per page, as one system's screens would keep
    out = {}
    for n, key in enumerate(FIELDS):
        if key == "citystatezip":
            s = rng.choice(CSZ_JOIN).join(rng.choice(p) for p in CSZ)
        elif key == "llc_code":
            s = rng.choice(LLC)
        else:
            ords = _orders(key)
            s = _label(key, [rng.choice(slot) for slot in SLOTS[key]], ords[oi % len(ords)])
        s = s.upper() if case == "upper" else s
        if code:
            s = code.format(n=n + 1) + " " + s
        out[key] = [s]
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = list(LAYOUTS)
    return out


def all_phrases():
    """Every label this lexicon can print before field codes and case (for the scorer's form-text check), plus titles."""
    out = set(TITLES) | set(LLC)
    for key, slots in SLOTS.items():
        for toks in itertools.product(*slots):
            for order in _orders(key):
                out.add(_label(key, list(toks), order))
    for parts in itertools.product(*CSZ):
        for j in CSZ_JOIN:
            out.add(j.join(parts))
    return sorted(out)
