"""Pass 21 held wording (nineteenth set), built by a sixteenth method: a DUTCH-ONLY
LEVERANCIERSFICHE.

No earlier set did this. Labels are written only in Dutch, the way a Dutch or
Flemish accounts-payable supplier file names the same W-9 ideas
('Wettelijke naam', 'Handelsnaam', 'Rechtsvorm', 'Fiscaal identificatienummer'),
composed per page from a short glossary and one of three frames (label then colon;
'Invullen: …'; 'Veld …:'). Tax-status options are Dutch descriptions. There is no
English gloss on the label (pass 14 was French-only; pass 16 was German-only;
pass 18 is Italian-only; pass 19 is Portuguese-only; pass 20 is Spanish-only).
Paired with existing layouts only (no new renderer): 'table' on three pages in four,
the rest the old 'stacked' layout.
Written after the sidecar-TIN / small-pay desk froze (22:55:41 EST 24 Nov 2026),
never run through the reader or the label model. Name set 22 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Invullen: {label}:", "Veld {label}:"]

LABELS = {
    "name": ["Wettelijke naam", "Officiële naam van de begunstigde", "Naam volgens het register"],
    "business": ["Handelsnaam, indien anders", "Uithangbord van de zaak", "Benaming in het verkeer"],
    "classification": ["Rechtsvorm", "Fiscale indeling", "Soort belastingplichtige"],
    "llc_code": ["Letter van de vennootschap met beperkte aansprakelijkheid", "Fiscale letter van de BV"],
    "exempt_code": ["Vrijstellingscode, indien van toepassing", "Toelichting op de vrijstelling"],
    "address": ["Straat en huisnummer", "Correspondentieadres (straat)"],
    "citystatezip": ["Plaats, streek en postcode", "Gemeente en postcode"],
    "ssn": ["Persoonlijk nummer van negen cijfers", "Persoonlijk kenmerk van negen posities"],
    "ein": ["Werkgeversnummer (negen cijfers)", "Kenmerk van de rechtspersoon"],
    "tin": ["Fiscaal identificatienummer", "Fiscaal kenmerk"],
}

OPTIONS = {
    "individual": ["natuurlijk persoon zonder vennootschap", "zelfstandige op eigen naam"],
    "c_corp": ["kapitaalvennootschap van het type C", "rechtspersoon van de soort C"],
    "s_corp": ["kapitaalvennootschap van het type S", "rechtspersoon van de soort S"],
    "partnership": ["personenvennootschap", "samenwerkingsverband van meerdere deelnemers"],
    "trust": ["trust of nalatenschap", "fonds of nalatenschapsvermogen"],
    "llc": ["vennootschap met beperkte aansprakelijkheid (letter vermelden)", "BV — fiscale letter volgt"],
}

TITLES = ["Leveranciersfiche (vervangend W-9-formulier)", "Fiscale gegevens van de leverancier",
          "Begunstigde van de betaling — vervangend W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
