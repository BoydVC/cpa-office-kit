"""Pass 23 held wording (twenty-first set), built by an eighteenth method: a POLISH-ONLY
KARTA DOSTAWCY.

No earlier official set did this. Labels are written only in Polish, the way a Polish
accounts-payable supplier file names the same W-9 ideas ('Nazwa prawna',
'Nazwa handlowa', 'Forma prawna', 'Numer identyfikacji podatkowej'), composed per
page from a short glossary and one of three frames (label then colon; 'Wpisz: …';
'Pole …:'). Tax-status options are Polish descriptions. There is no English gloss
on the label (pass 14 was French-only; pass 16 was German-only; pass 18 is
Italian-only; pass 19 is Portuguese-only; pass 20 is Spanish-only; pass 21 is
Dutch-only; pass 22 is Welsh-only). Paired with existing layouts only (no new
renderer): 'table' on three pages in four, the rest the old 'stacked' layout.
Written after the unread-field / entity-judgment desk froze (23:46:07 EST 24 Nov
2026), never run through the reader or the label model. Name set 24 only.
Not Boyd-signed.
"""

FRAMES = ["{label}:", "Wpisz: {label}:", "Pole {label}:"]

LABELS = {
    "name": ["Nazwa prawna", "Oficjalna nazwa beneficjenta", "Nazwa wpisana w rejestrze"],
    "business": ["Nazwa handlowa, jeśli inna", "Szyld działalności", "Określenie używane w obrocie"],
    "classification": ["Forma prawna", "Klasyfikacja podatkowa", "Rodzaj podatnika"],
    "llc_code": ["Litera spółki z ograniczoną odpowiedzialnością", "Litera podatkowa spółki z o.o."],
    "exempt_code": ["Kod zwolnienia, jeżeli dotyczy", "Adnotacja o zwolnieniu"],
    "address": ["Ulica i numer domu", "Adres korespondencyjny (ulica)"],
    "citystatezip": ["Miejscowość, region i kod pocztowy", "Gmina i kod pocztowy"],
    "ssn": ["Osobisty numer dziewięciu cyfr", "Osobisty identyfikator dziewięciu pozycji"],
    "ein": ["Numer pracodawcy (dziewięć cyfr)", "Identyfikator osoby prawnej"],
    "tin": ["Numer identyfikacji podatkowej", "Identyfikator podatkowy"],
}

OPTIONS = {
    "individual": ["osoba fizyczna bez spółki", "właściciel indywidualny na własny rachunek"],
    "c_corp": ["spółka kapitałowa typu C", "osoba prawna rodzaju C"],
    "s_corp": ["spółka kapitałowa typu S", "osoba prawna rodzaju S"],
    "partnership": ["spółka osobowa", "wspólne przedsięwzięcie kilku uczestników"],
    "trust": ["trust lub spadek", "fundusz lub majątek spadkowy"],
    "llc": ["spółka z ograniczoną odpowiedzialnością (podaj literę)", "spółka z o.o. — dalej litera podatkowa"],
}

TITLES = ["Karta dostawcy (zastępczy formularz W-9)", "Dane podatkowe dostawcy",
          "Beneficjent płatności — zastępczy W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
