"""Pass 24 held wording (twenty-second set), built by a nineteenth method: a FINNISH-ONLY
TOIMITTAJAKORTTI.

No earlier official set did this. Labels are written only in Finnish, the way a Finnish
accounts-payable supplier file names the same W-9 ideas ('Virallinen nimi',
'Toiminimi', 'Oikeudellinen muoto', 'Verotunniste'), composed per page from a
short glossary and one of three frames (label then colon; 'Kirjoita: …';
'Kenttä …:'). Tax-status options are Finnish descriptions. There is no English
gloss on the label (pass 14 was French-only; pass 16 was German-only; pass 18 is
Italian-only; pass 19 is Portuguese-only; pass 20 is Spanish-only; pass 21 is
Dutch-only; pass 22 is Welsh-only; pass 23 is Polish-only). Paired with existing
layouts only (no new renderer): 'table' on three pages in four, the rest the old
'stacked' layout. Written after the address-grammar desk froze (00:20:52 EST
25 Nov 2026), never run through the reader or the label model. Name set 25 only.
Not Boyd-signed.
"""

FRAMES = ["{label}:", "Kirjoita: {label}:", "Kenttä {label}:"]

LABELS = {
    "name": ["Virallinen nimi", "Rekisteriin merkitty nimi", "Oikeushenkilön nimi"],
    "business": ["Toiminimi, jos eri", "Kauppanimi", "Liiketoiminnassa käytetty nimitys"],
    "classification": ["Oikeudellinen muoto", "Verotuksellinen luokittelu", "Verovelvollisen laji"],
    "llc_code": ["Rajavastuuyhtiön kirjain", "Osakeyhtiön verokirjain"],
    "exempt_code": ["Vapautuskoodi, jos sellainen on", "Merkintä vapautuksesta"],
    "address": ["Katuosoite ja talon numero", "Kirjeosoite (katu)"],
    "citystatezip": ["Paikkakunta, alue ja postinumero", "Kunta ja postinumero"],
    "ssn": ["Henkilökohtainen yhdeksän merkin tunnus", "Henkilökohtainen yhdeksänkohdainen tunniste"],
    "ein": ["Työnantajan numero (yhdeksän merkkiä)", "Oikeushenkilön tunniste"],
    "tin": ["Verotunniste", "Verotuksellinen tunniste"],
}

OPTIONS = {
    "individual": ["yksityishenkilö ilman yhtiötä", "itsenäinen elinkeinonharjoittaja"],
    "c_corp": ["C-tyyppinen pääomayhtiö", "C-lajin oikeushenkilö"],
    "s_corp": ["S-tyyppinen pääomayhtiö", "S-lajin oikeushenkilö"],
    "partnership": ["henkilöyhtiö", "usean osallisen yhteishanke"],
    "trust": ["trusti tai kuolinpesä", "rahasto tai jäämistö"],
    "llc": ["rajavastuuyhtiö (ilmoita kirjain)", "rajavastuuyhtiö — seuraa verokirjain"],
}

TITLES = ["Toimittajakortti (korvaava lomake W-9)", "Toimittajan verotiedot",
          "Maksun saaja — korvaava W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
