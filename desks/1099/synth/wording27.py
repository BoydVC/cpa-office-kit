"""Pass 27 held wording (twenty-fifth set), built by a twenty-second method: a HUNGARIAN-ONLY
SZÁLLÍTÓI ADATLAP.

No earlier official set did this. Labels are written only in Hungarian, the way a
Hungarian accounts-payable supplier file names the same W-9 ideas ('Hivatalos név',
'Gazdálkodási forma', 'Adóazonosító'), composed per page from a short glossary and one
of three frames (label then colon; 'Kérjük, adja meg: …'; '… rovat:'). Tax-status options
are Hungarian descriptions. No English gloss. Hungarian was committed in
logs/pass26-27-language-commitment.txt at 00:49:44 EST, before the class lexicon was
built, and is not in it. Paired with existing layouts only: 'table' on three pages in
four, the rest 'stacked'. Written after the class-reading desk froze (02:04:41 EST
25 Nov 2026), never run through the reader or the label model. Name set 28 only.
Not Boyd-signed.
"""

FRAMES = ["{label}:", "Kérjük, adja meg: {label}:", "{label} rovat:"]

LABELS = {
    "name": ["A kedvezményezett hivatalos neve", "Nyilvántartás szerinti név", "Jogosult megnevezése"],
    "business": ["Kereskedelmi név, ha eltér", "Üzleti elnevezés", "Cégjelzés"],
    "classification": ["Gazdálkodási forma", "Adózói besorolás", "Az adóalany fajtája"],
    "llc_code": ["A korlátolt felelősségű társaság adóbetűje", "Az ilyen társaság adózási betűjele"],
    "exempt_code": ["Mentességi kód, ha van", "Megjegyzés a mentességről"],
    "address": ["Utca és házszám", "Levelezési cím (utca)"],
    "citystatezip": ["Település, régió és irányítószám", "Helység és irányítószám"],
    "ssn": ["Kilencjegyű személyi azonosító", "Magánszemély kilencjegyű száma"],
    "ein": ["Munkáltatói szám (kilenc jegy)", "Jogi személy azonosítója"],
    "tin": ["Kilencjegyű adóazonosító", "A jogosult adószáma"],
}

OPTIONS = {
    "individual": ["magánszemély, társaság nélkül", "egyéni vállalkozó saját néven"],
    "c_corp": ["C típusú részvénytársaság", "C kategóriájú jogi személy"],
    "s_corp": ["S típusú részvénytársaság", "S kategóriájú jogi személy"],
    "partnership": ["közkereseti társaság", "több tag közös vállalkozása"],
    "trust": ["vagyonkezelő alap vagy hagyaték", "bizalmi vagyon vagy örökség"],
    "llc": ["korlátolt felelősségű társaság (adja meg a betűt)", "ilyen társaság — utána az adóbetű"],
}

TITLES = ["Szállítói adatlap (a W-9 nyomtatványt helyettesíti)", "A szállító adóadatai",
          "Kifizetés jogosultja — helyettesítő W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
