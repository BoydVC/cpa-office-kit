"""Held-out adversarial wording for dev tests only. A different method from wording_holdout
(the Latin glossary) and from every official and dev pool: WAREHOUSE BIN-TAG CAPTIONS, the
way a stock-room tag names a slot ('BIN-A14', 'SLOT-B2'). Never used to tune the reader,
never a held official pass, never added to a name-set wording hook. Not Boyd-signed.
"""

KEYS = {
    "name": ["BIN-A14:", "SLOT-A14:", "TAG-A14:"],
    "business": ["BIN-B22:", "SLOT-B22:", "TAG-B22:"],
    "classification": ["BIN-C03:", "SLOT-C03:", "TAG-C03:"],
    "llc_code": ["BIN-C03B:", "SLOT-C03B:"],
    "exempt_code": ["BIN-D04:", "SLOT-D04:"],
    "address": ["BIN-E05:", "SLOT-E05:", "TAG-E05:"],
    "citystatezip": ["BIN-E06:", "SLOT-E06:", "TAG-E06:"],
    "ssn": ["BIN-F11:", "SLOT-F11:"],
    "ein": ["BIN-F12:", "SLOT-F12:"],
    "tin": ["BIN-F10:", "SLOT-F10:", "TAG-F10:"],
}

OPTIONS = {
    "individual": ["ONE-UNBOUND", "SOLO-UNIT"],
    "c_corp": ["KIND-C-BODY", "BODY-C"],
    "s_corp": ["KIND-S-BODY", "BODY-S"],
    "partnership": ["MULTI-UNIT", "PLURAL-BODY"],
    "trust": ["HELD-ESTATE", "FIDUCIA-BIN"],
    "llc": ["LTD-RESP-BODY", "SRL-BIN"],
}

TITLES = ["STOCK-TAG FILE (sub W-9)", "BIN SHEET — vendor slot"]


def pool(rng):
    out = {k: [rng.choice(v)] for k, v in KEYS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"]
    return out


def all_phrases():
    return [p for v in KEYS.values() for p in v] + [o for v in OPTIONS.values() for o in v] + TITLES
