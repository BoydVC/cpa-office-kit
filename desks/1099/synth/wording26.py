"""Pass 26 held wording (twenty-fourth set), built by a twenty-first method: a ROMANIAN-ONLY
FIȘĂ FURNIZOR.

No earlier official set did this. Labels are written only in Romanian, the way a
Romanian accounts-payable supplier file names the same W-9 ideas ('Denumire legală',
'Formă juridică', 'Cod de identificare fiscală'), composed per page from a short
glossary and one of three frames (label then colon; 'Completați: …'; 'Rubrica …:').
Tax-status options are Romanian descriptions. No English gloss (14 French, 16 German,
18 Italian, 19 Portuguese, 20 Spanish, 21 Dutch, 22 Welsh, 23 Polish, 24 Finnish,
25 Swedish). Romanian was committed in logs/pass26-27-language-commitment.txt at
00:49:44 EST, before the class lexicon was built, and is not in it. Paired with existing
layouts only: 'table' on three pages in four, the rest 'stacked'. Written after the
class-reading desk froze (02:04:41 EST 25 Nov 2026), never run through the reader or the
label model. Name set 27 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Completați: {label}:", "Rubrica {label}:"]

LABELS = {
    "name": ["Denumire legală a beneficiarului", "Numele înscris în registru", "Titularul plății (nume oficial)"],
    "business": ["Denumire comercială, dacă diferă", "Firma sub care lucrează", "Emblema comercială"],
    "classification": ["Formă juridică", "Încadrare fiscală", "Categoria contribuabilului"],
    "llc_code": ["Litera de impozitare a societății cu răspundere limitată", "Litera fiscală a acelei societăți"],
    "exempt_code": ["Cod de scutire, dacă există", "Mențiune privind scutirea"],
    "address": ["Strada și numărul", "Adresa de corespondență (stradă)"],
    "citystatezip": ["Localitate, regiune și cod poștal", "Oraș și cod poștal"],
    "ssn": ["Cod personal din nouă cifre", "Identificator personal de nouă cifre"],
    "ein": ["Număr de angajator (nouă cifre)", "Identificatorul persoanei juridice"],
    "tin": ["Cod de identificare fiscală din nouă cifre", "Număr fiscal al beneficiarului"],
}

OPTIONS = {
    "individual": ["persoană fizică fără societate", "titular unic, pe cont propriu"],
    "c_corp": ["societate pe acțiuni de tip C", "persoană juridică din categoria C"],
    "s_corp": ["societate pe acțiuni de tip S", "persoană juridică din categoria S"],
    "partnership": ["societate în nume colectiv", "asociere a mai multor membri"],
    "trust": ["fiduciar sau masă succesorală", "fond fiduciar ori moștenire"],
    "llc": ["societate cu răspundere limitată (indicați litera)", "astfel de societate — apoi litera fiscală"],
}

TITLES = ["Fișă furnizor (înlocuitor al formularului W-9)", "Datele fiscale ale furnizorului",
          "Beneficiarul plății — formular înlocuitor W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
