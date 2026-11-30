"""Pass 18 held wording (sixteenth set), built by a thirteenth method: an ITALIAN-ONLY
SCHEDA FORNITORE.

No earlier set did this. Labels are written only in Italian, the way an Italian
accounts-payable supplier file names the same W-9 ideas ('Denominazione legale',
'Nome commerciale', 'Forma giuridica', 'Codice fiscale'), composed per page from a
short glossary and one of three frames (label then colon; 'Indicare: …'; 'Campo …:').
Tax-status options are Italian descriptions. There is no English gloss on the label
(pass 11 was bilingual English/Spanish; pass 14 was French-only; pass 16 was
German-only). Paired with existing layouts only (no new renderer): 'table' on three
pages in four, the rest the old 'stacked' layout.
Written after the unique-match desk froze (22:19:53 EST 24 Nov 2026), never run
through the reader or the label model. Name set 19 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Indicare: {label}:", "Campo {label}:"]

LABELS = {
    "name": ["Denominazione legale", "Nome ufficiale del beneficiario", "Nome risultante dal registro"],
    "business": ["Nome commerciale, se diverso", "Insegna dell'attività", "Denominazione usata negli affari"],
    "classification": ["Forma giuridica", "Inquadramento fiscale", "Tipo di soggetto passivo"],
    "llc_code": ["Lettera della società a responsabilità limitata", "Codice fiscale della S.r.l."],
    "exempt_code": ["Codice di esenzione, se presente", "Nota di esonero"],
    "address": ["Via e numero civico", "Indirizzo per la corrispondenza (via)"],
    "citystatezip": ["Comune, regione e CAP", "Località e codice postale"],
    "ssn": ["Numero personale di nove cifre", "Codice identificativo personale"],
    "ein": ["Numero del datore di lavoro (nove cifre)", "Partita del soggetto collettivo"],
    "tin": ["Codice fiscale", "Identificativo fiscale"],
}

OPTIONS = {
    "individual": ["persona fisica senza società", "soggetto individuale in proprio"],
    "c_corp": ["società di capitali di tipo C", "ente collettivo della specie C"],
    "s_corp": ["società di capitali di tipo S", "ente collettivo della specie S"],
    "partnership": ["società di persone", "associazione di più partecipanti"],
    "trust": ["fiducia o eredità", "fondo o patrimonio ereditario"],
    "llc": ["società a responsabilità limitata (indicare la lettera)", "S.r.l. — segue la lettera fiscale"],
}

TITLES = ["Scheda fornitore (modulo sostitutivo W-9)", "Dati fiscali del fornitore",
          "Beneficiario del pagamento — W-9 sostitutivo"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
