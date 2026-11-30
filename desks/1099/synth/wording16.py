"""Pass 16 held wording (fourteenth set), built by an eleventh method: a GERMAN-ONLY
LIEFERANTENAKTE.

No earlier set did this. Labels are written only in German, the way a German or Austrian
accounts-payable supplier file names the same W-9 ideas ('Rechtsname', 'Handelsname',
'Rechtsform', 'Steuerliche Identifikationsnummer'), composed per page from a short glossary
and one of three frames (label then colon; 'Bitte angeben: …'; 'Feld …:'). Tax-status
options are German descriptions. There is no English gloss on the label (pass 11 was
bilingual English/Spanish; pass 14 was French-only). Paired with existing layouts only
(no new renderer): 'table' on three pages in four, the rest the old 'stacked' layout.
Written after the type/anchor desk froze (21:45:22 EST 24 Nov 2026), never run through
the reader or the label model. Name set 17 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Bitte angeben: {label}:", "Feld {label}:"]

LABELS = {
    "name": ["Rechtsname", "Offizielle Bezeichnung des Zahlungsempfängers", "Name laut Register"],
    "business": ["Handelsname, falls abweichend", "Firma im Geschäftsverkehr", "Ladenschild"],
    "classification": ["Rechtsform", "Steuerliche Einordnung", "Art des Steuerpflichtigen"],
    "llc_code": ["Buchstabe der Gesellschaft mit beschränkter Haftung", "Steuerbuchstabe der GmbH"],
    "exempt_code": ["Freistellungskennzeichen, falls vorhanden", "Hinweis auf eine Befreiung"],
    "address": ["Straße und Hausnummer", "Anschrift für Schriftverkehr (Straße)"],
    "citystatezip": ["Ort, Region und Postleitzahl", "Wohnort und Postleitzahl"],
    "ssn": ["Persönliche Kennnummer (neun Stellen)", "Sozialversicherungsnummer"],
    "ein": ["Arbeitgeberkennnummer (neun Stellen)", "Betriebsnummer"],
    "tin": ["Steuerliche Identifikationsnummer", "Steuernummer"],
}

OPTIONS = {
    "individual": ["natürliche Person ohne Gesellschaft", "Einzelperson auf eigene Rechnung"],
    "c_corp": ["Kapitalgesellschaft nach Unterkapitel C", "Körperschaft der Art C"],
    "s_corp": ["Kapitalgesellschaft nach Unterkapitel S", "Körperschaft der Art S"],
    "partnership": ["Personengesellschaft", "Zusammenschluss mehrerer Beteiligter"],
    "trust": ["Treuhand oder Nachlass", "Stiftung oder Nachlassvermögen"],
    "llc": ["Gesellschaft mit beschränkter Haftung (Buchstabe angeben)", "GmbH — Steuerbuchstabe folgt"],
}

TITLES = ["Lieferantenakte (Ersatzformular W-9)", "Steuerliche Angaben des Lieferanten",
          "Zahlungsempfänger — Ersatz-W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out


def all_phrases():
    framed = [f.format(label=p) for f in FRAMES for v in LABELS.values() for p in v]
    opts = [o for v in OPTIONS.values() for o in v]
    return framed + opts + TITLES
