"""Pass 25 held wording (twenty-third set), built by a twentieth method: a SWEDISH-ONLY
LEVERANTÖRSKORT.

No earlier official set did this. Labels are written only in Swedish, the way a
Swedish accounts-payable supplier file names the same W-9 ideas ('Juridiskt namn',
'Handelsnamn', 'Juridisk form', 'Skattenummer med nio tecken'), composed per page
from a short glossary and one of three frames (label then colon; 'Ange: …';
'Fält …:'). Tax-status options are Swedish descriptions. There is no English
gloss on the label (pass 14 was French-only; pass 16 was German-only; pass 18 is
Italian-only; pass 19 is Portuguese-only; pass 20 is Spanish-only; pass 21 is
Dutch-only; pass 22 is Welsh-only; pass 23 is Polish-only; pass 24 is Finnish-only).
Paired with existing layouts only (no new renderer): 'table' on three pages in
four, the rest the old 'stacked' layout. Written after the address-grammar desk
froze (00:20:52 EST 25 Nov 2026), never run through the reader or the label model.
Name set 26 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Ange: {label}:", "Fält {label}:"]

LABELS = {
    "name": ["Juridiskt namn", "Officiellt namn på mottagaren", "Namn som står i registret"],
    "business": ["Handelsnamn, om annat", "Firma", "Benämning som används i rörelsen"],
    "classification": ["Juridisk form", "Skatterättslig indelning", "Typ av skattesubjekt"],
    "llc_code": ["Bokstav för bolag med begränsat ansvar", "Skattebokstav för sådant bolag"],
    "exempt_code": ["Befrielsekod, om sådan finns", "Anteckning om befrielse"],
    "address": ["Gata och husnummer", "Korrespondensadress (gata)"],
    "citystatezip": ["Ort, region och postnummer", "Kommun och postnummer"],
    "ssn": ["Personligt niosiffrigt nummer", "Personlig identifierare med nio tecken"],
    "ein": ["Arbetsgivarnummer (nio tecken)", "Identifierare för juridisk person"],
    "tin": ["Skattenummer med nio tecken", "Skatterättslig beteckning"],
}

OPTIONS = {
    "individual": ["fysisk person utan bolag", "enskild näringsidkare"],
    "c_corp": ["kapitalbolag av typ C", "juridisk person av slaget C"],
    "s_corp": ["kapitalbolag av typ S", "juridisk person av slaget S"],
    "partnership": ["handelsbolag", "gemensamt åtagande av flera deltagare"],
    "trust": ["trust eller dödsbo", "fond eller kvarlåtenskap"],
    "llc": ["bolag med begränsat ansvar (ange bokstav)", "sådant bolag — därefter skattebokstaven"],
}

TITLES = ["Leverantörskort (ersättande blankett W-9)", "Leverantörens skatteeuppgifter",
          "Mottagare av betalning — ersättande W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
