"""Pass 19 held wording (seventeenth set), built by a fourteenth method: a PORTUGUESE-ONLY
FICHA DO FORNECEDOR.

No earlier set did this. Labels are written only in Portuguese, the way a Portuguese or
Brazilian accounts-payable supplier file names the same W-9 ideas ('Denominação legal',
'Nome comercial', 'Forma jurídica', 'Número de identificação fiscal'), composed per
page from a short glossary and one of three frames (label then colon; 'Indicar: …';
'Campo …:'). Tax-status options are Portuguese descriptions. There is no English gloss
on the label (pass 14 was French-only; pass 16 was German-only; pass 18 is Italian-only).
Paired with existing layouts only (no new renderer): 'table' on three pages in four,
the rest the old 'stacked' layout.
Written after the unique-match desk froze (22:19:53 EST 24 Nov 2026), never run
through the reader or the label model. Name set 20 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Indicar: {label}:", "Campo {label}:"]

LABELS = {
    "name": ["Denominação legal", "Nome oficial do beneficiário", "Nome constante do registo"],
    "business": ["Nome comercial, se for diferente", "Tabuleta da atividade", "Designação usada no trato"],
    "classification": ["Forma jurídica", "Enquadramento fiscal", "Tipo de sujeito passivo"],
    "llc_code": ["Letra da sociedade de responsabilidade limitada", "Letra fiscal da sociedade limitada"],
    "exempt_code": ["Código de isenção, se houver", "Nota de dispensa"],
    "address": ["Rua e número da porta", "Morada para correspondência (rua)"],
    "citystatezip": ["Localidade, região e código postal", "Concelho e código postal"],
    "ssn": ["Número pessoal de nove algarismos", "Identificador pessoal de nove casas"],
    "ein": ["Número do empregador (nove algarismos)", "Identificador da entidade coletiva"],
    "tin": ["Número de identificação fiscal", "Identificador fiscal"],
}

OPTIONS = {
    "individual": ["pessoa singular sem sociedade", "titular individual por conta própria"],
    "c_corp": ["sociedade de capitais do tipo C", "entidade coletiva da espécie C"],
    "s_corp": ["sociedade de capitais do tipo S", "entidade coletiva da espécie S"],
    "partnership": ["sociedade de pessoas", "associação de vários participantes"],
    "trust": ["fidúcia ou herança", "fundo ou património sucessório"],
    "llc": ["sociedade de responsabilidade limitada (indicar a letra)", "sociedade limitada — segue a letra fiscal"],
}

TITLES = ["Ficha do fornecedor (formulário substituto W-9)", "Dados fiscais do fornecedor",
          "Beneficiário do pagamento — W-9 substituto"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
