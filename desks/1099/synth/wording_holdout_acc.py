"""Held-out adversarial wording for dev tests only. A different method from
wording_holdout (Latin glossary), wording_holdout_bin (warehouse bin-tag captions),
wording_holdout_eo (Esperanto-only), wording_holdout_ca (Catalan-only), and every
official and dev pool: MUSEUM ACCESSION-CARD CAPTIONS, the way a registrar's
object record names the same ideas ('Object title', 'Attributed maker',
'Repository thoroughfare', 'vicinage and dispatch code'). Never used to tune
the reader, never a held official pass, never added to a name-set wording hook.
Not Boyd-signed.
"""

KEYS = {
    "name": ["Object title:", "Work heading:", "Principal entry:"],
    "business": ["Maker attributed separately:", "Variant heading:"],
    "classification": ["Kind of object:", "Holdings category:"],
    "llc_code": ["Fiscal letter of the limited body:", "Holdings letter:"],
    "exempt_code": ["Disposition note:", "Release mark:"],
    "address": ["Repository thoroughfare:", "Keeping-place thoroughfare:"],
    "citystatezip": ["Vicinage and dispatch code:", "Keeping-place vicinage and dispatch code:"],
    "ssn": ["Personal record control (nine digits):", "Personal accession (nine digits):"],
    "ein": ["Corporate record control (nine digits):", "Corporate accession (nine digits):"],
    "tin": ["Record control number:", "Accession control number:"],
}

OPTIONS = {
    "individual": ["unincorporated maker", "sole fabricator"],
    "c_corp": ["body of type C", "collective body, species C"],
    "s_corp": ["body of type S", "collective body, species S"],
    "partnership": ["several makers in common", "joint fabricators"],
    "trust": ["held estate or bequest", "fiduciary holding"],
    "llc": ["limited-responsibility body (give the letter)", "limited body — follows the fiscal letter"],
}

TITLES = ["ACCESSION CARD (vendor file)", "OBJECT RECORD — supplier copy"]


def pool(rng):
    out = {k: [rng.choice(v)] for k, v in KEYS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"]
    return out


def all_phrases():
    return [p for v in KEYS.values() for p in v] + [o for v in OPTIONS.values() for o in v] + TITLES
