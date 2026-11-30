"""Pass 14 held wording (twelfth set), built by a ninth method: a FRENCH-ONLY SUPPLIER FILE.

No earlier set did this. Labels are written only in French, the way a continental accounts-payable
supplier file names the same W-9 ideas ('raison sociale', 'enseigne', 'forme juridique',
'identifiant fiscal'), composed per page from a short glossary and one of three phrase frames
(label then colon; 'Indiquer …'; 'Champ : …'). Tax-status options are French descriptions, not
English class names. There is no English gloss on the label (pass 11 was bilingual English/Spanish).
Paired with existing layouts only (no new renderer): 'stacked' on three pages in four, the rest the
old 'leaders' layout. Written after the structure/cert reader froze (21:11:13 EST 24 Nov 2026),
never run through the reader or the label model, and not compared with the reader's vocabulary.
Name set 15 only. Not Boyd-signed.
"""

FRAMES = ["{label} :", "Indiquer {label} :", "Champ : {label}"]

LABELS = {
    "name": ["raison sociale", "nom fiscal du prestataire", "dénomination officielle du bénéficiaire",
             "identité du titulaire du dossier"],
    "business": ["enseigne", "nom commercial s'il diffère", "dénomination usuelle"],
    "classification": ["forme juridique", "statut fiscal du bénéficiaire", "catégorie d'assujetti"],
    "llc_code": ["lettre fiscale de la société à responsabilité limitée", "code de régime de la SRL"],
    "exempt_code": ["code d'exonération s'il en existe un", "mention d'exonération"],
    "address": ["voie et numéro", "adresse de correspondance (rue)"],
    "citystatezip": ["localité, région et code postal", "ville, État et code postal"],
    "ssn": ["identifiant personnel à neuf chiffres", "numéro d'assurance sociale"],
    "ein": ["identifiant d'employeur à neuf chiffres", "numéro d'employeur"],
    "tin": ["identifiant fiscal", "numéro d'identification fiscale"],
}

OPTIONS = {
    "individual": ["personne physique, sans société", "entrepreneur individuel"],
    "c_corp": ["société de capitaux relevant du sous-chapitre C", "personne morale de type C"],
    "s_corp": ["société de capitaux relevant du sous-chapitre S", "personne morale de type S"],
    "partnership": ["société de personnes", "groupement de associés"],
    "trust": ["fiducie ou succession", "patrimoine fiduciaire ou successoral"],
    "llc": ["société à responsabilité limitée (indiquer la lettre)", "SRL — lettre de régime ci-dessous"],
}

TITLES = ["Fiche fournisseur (formulaire substitutif W-9)", "Dossier fiscal du prestataire",
          "Renseignements du bénéficiaire — substitut W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["stacked"] if rng.random() < 0.75 else ["leaders"]
    return out


def all_phrases():
    framed = [f.format(label=p) for f in FRAMES for v in LABELS.values() for p in v]
    opts = [o for v in OPTIONS.values() for o in v]
    return framed + opts + TITLES
