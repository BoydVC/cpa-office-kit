"""Held-out adversarial wording for dev tests only. A different method from every official and
dev pool: a LATIN FIELD-LABEL GLOSSARY, as a continental notary or civil-law vendor sheet
might print it ('nomen tituli fiscalis:'). Never used to tune the reader, never a held
official pass, never added to a name-set wording hook. Not Boyd-signed.
"""

KEYS = {
    "name": ["nomen tituli fiscalis:", "nomen solvens ut in tabulis:", "designatio principalis personae:"],
    "business": ["appellatio commerciorum:", "nomen negotiationis si aliud:", "inscriptio secundarium:"],
    "classification": ["condicio tributorum:", "genus personae fiscalis:", "ordo tributarius:"],
    "llc_code": ["littera societatis:", "nota fiscalis societatis:"],
    "exempt_code": ["tessera exemptionis:", "numerus exemptionis si quis:"],
    "address": ["via inscriptionis:", "platea et numerus domus:"],
    "citystatezip": ["urbs regio et cursus:", "municipium provincia et praescriptio:"],
    "ssn": ["numerus socialis:", "tessera socialis personae:"],
    "ein": ["numerus officinae:", "tessera officinae:"],
    "tin": ["signum tributarium:", "numerus agnitionis fiscalis:"],
}

OPTIONS = {
    "individual": ["persona unica sine societate", "homo unus non societas"],
    "c_corp": ["societas capitis C", "corpus sub capite C"],
    "s_corp": ["societas capitis S", "corpus sub capite S"],
    "partnership": ["societas plurium", "consortium sociorum"],
    "trust": ["fideicommissum aut hereditas", "fiducia vel hereditas"],
    "llc": ["societas responsabilitatis limitatae", "srl littera tributorum"],
}

TITLES = ["Schedula venditoris (substituta W-9)", "Formula fiscalis transalpina"]


def pool(rng):
    out = {k: [rng.choice(v)] for k, v in KEYS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"]
    return out


def all_phrases():
    return [p for v in KEYS.values() for p in v] + [o for v in OPTIONS.values() for o in v] + TITLES
