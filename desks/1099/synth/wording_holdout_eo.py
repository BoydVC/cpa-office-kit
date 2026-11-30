"""Held-out adversarial wording for dev tests only. A different method from
wording_holdout (Latin glossary), wording_holdout_bin (warehouse bin-tag captions),
and every official and dev pool: ESPERANTO-ONLY field labels, the way an Esperanto
accounts-payable file names the same W-9 ideas ('Jura nomo', 'Komerca nomo',
'Fiska numero'). Never used to tune the reader, never a held official pass, never
added to a name-set wording hook. Not Boyd-signed.
"""

KEYS = {
    "name": ["Jura nomo:", "Oficiala nomo de la pagito:", "Registrita persononomo:"],
    "business": ["Komerca nomo, se alia:", "Firmeja ŝildo:", "Nomo en komerco:"],
    "classification": ["Fiska klasifiko:", "Speco de la pagito:", "Jura formo:"],
    "llc_code": ["Litero de la limigita kompanio:", "Fiska litero de la LLC-simila:"],
    "exempt_code": ["Kodo de escepto, se estas:", "Marko de liberiĝo:"],
    "address": ["Strato kaj numeron de la domo:", "Poŝta strato:"],
    "citystatezip": ["Urbo, regiono kaj poŝtkodo:", "Loĝloko kaj poŝtkodo:"],
    "ssn": ["Persona naŭ-cifera numero:", "Persona fiska numero:"],
    "ein": ["Dungista naŭ-cifera numero:", "Numero de la entrepreno:"],
    "tin": ["Fiska numero:", "Identiga numero por la imposto:"],
}

OPTIONS = {
    "individual": ["natura persono sen kompanio", "unuopa pagito je propra konto"],
    "c_corp": ["kapitala societo de tipo C", "korporacio laŭ ĉapitro C"],
    "s_corp": ["kapitala societo de tipo S", "korporacio laŭ ĉapitro S"],
    "partnership": ["kunulistaro", "grupo de pluraj kunuloj"],
    "trust": ["fido aŭ heredaĵo", "fonduso aŭ heredaĵa havaĵo"],
    "llc": ["limigita kompanio (literon indiku)", "kompanio kun limigita respondeco"],
}

TITLES = ["Dosiero de la liveranto (anstataŭa W-9)", "Fiskaj donitaĵoj de la pagito"]


def pool(rng):
    out = {k: [rng.choice(v)] for k, v in KEYS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"]
    return out


def all_phrases():
    return [p for v in KEYS.values() for p in v] + [o for v in OPTIONS.values() for o in v] + TITLES
