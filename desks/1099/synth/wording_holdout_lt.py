"""Held-out adversarial wording for dev tests only. A different method from wording_holdout (Latin),
wording_holdout_bin (bin-tag captions), wording_holdout_eo (Esperanto), wording_holdout_ca (Catalan),
wording_holdout_acc (accession-card captions) and every official and dev pool: LITHUANIAN-ONLY field labels
and tax-status options. Written after the class lexicon (desk1099/classlex.py) was built, never used to tune
it, never a held official pass, never added to a name-set wording hook. Not Boyd-signed.
"""

KEYS = {
    "name": ["Teisinis pavadinimas:", "Gavėjo vardas ir pavardė registre:"],
    "business": ["Komercinis pavadinimas, jei kitoks:", "Veiklos ženklas:"],
    "classification": ["Teisinė forma:", "Mokesčių mokėtojo rūšis:"],
    "llc_code": ["Ribotos atsakomybės bendrovės raidė:"],
    "exempt_code": ["Atleidimo kodas, jei yra:"],
    "address": ["Gatvė ir namo numeris:", "Susirašinėjimo adresas (gatvė):"],
    "citystatezip": ["Vietovė, regionas ir pašto kodas:"],
    "ssn": ["Asmeninis devynių skaitmenų numeris:"],
    "ein": ["Darbdavio numeris (devyni skaitmenys):"],
    "tin": ["Mokesčių mokėtojo identifikatorius:"],
}

OPTIONS = {
    "individual": ["fizinis asmuo be bendrovės", "individuali veikla savo vardu"],
    "c_corp": ["C tipo kapitalo bendrovė", "C rūšies juridinis vienetas"],
    "s_corp": ["S tipo kapitalo bendrovė", "S rūšies juridinis vienetas"],
    "partnership": ["ūkinė bendrija", "kelių dalyvių bendra veikla"],
    "trust": ["patikos fondas arba palikimas", "turto fondas ar paveldėjimas"],
    "llc": ["ribotos atsakomybės bendrovė (nurodykite raidę)", "ribotos atsakomybės bendrovė — toliau raidė"],
}

TITLES = ["Tiekėjo kortelė (pakaitinė W-9 forma)", "Tiekėjo mokestiniai duomenys"]


def pool(rng, layout="stacked"):
    out = {k: [rng.choice(v)] for k, v in KEYS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = [layout]
    return out


def all_phrases():
    return [p for v in KEYS.values() for p in v] + [o for v in OPTIONS.values() for o in v] + TITLES
