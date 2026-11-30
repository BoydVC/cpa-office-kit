"""Held-out adversarial wording for dev tests only. A different method from
wording_holdout (Latin glossary), wording_holdout_bin (warehouse bin-tag captions),
wording_holdout_eo (Esperanto-only), and every official and dev pool: CATALAN-ONLY
field labels, the way a Catalan accounts-payable supplier file names the same
W-9 ideas ('Raó social', 'Nom comercial', 'Número d'identificació fiscal').
Never used to tune the reader, never a held official pass, never added to a
name-set wording hook. Not Boyd-signed.
"""

KEYS = {
    "name": ["Raó social:", "Nom legal del beneficiari:", "Nom que figura al registre:"],
    "business": ["Nom comercial, si és distint:", "Rètol de l'activitat:", "Denominació usada en el tracte:"],
    "classification": ["Forma jurídica:", "Enquadrament fiscal:", "Tipus de subjecte passiu:"],
    "llc_code": ["Lletra de la societat de responsabilitat limitada:", "Lletra fiscal de la limitada:"],
    "exempt_code": ["Codi d'exempció, si n'hi ha:", "Nota de dispensa:"],
    "address": ["Carrer i número:", "Domicili per a correspondència (carrer):"],
    "citystatezip": ["Població, vegueria i clau d'enviament:", "Indret i clau d'enviament:"],
    "ssn": ["Número personal de nou xifres:", "Identificador personal de nou dígits:"],
    "ein": ["Número de l'ocupador (nou xifres):", "Identificador de l'entitat:"],
    "tin": ["Número d'identificació fiscal:", "Identificador fiscal:"],
}

OPTIONS = {
    "individual": ["persona física sense societat", "titular individual per compte propi"],
    "c_corp": ["societat de capitals de tipus C", "entitat col·lectiva de l'espècie C"],
    "s_corp": ["societat de capitals de tipus S", "entitat col·lectiva de l'espècie S"],
    "partnership": ["societat de persones", "associació de diversos partícips"],
    "trust": ["fideïcomís o herència", "fons o patrimoni successori"],
    "llc": ["societat de responsabilitat limitada (indicar la lletra)", "societat limitada — segueix la lletra fiscal"],
}


def all_phrases():
    out = []
    for v in KEYS.values():
        out.extend(v)
    for v in OPTIONS.values():
        out.extend(v)
    return out
