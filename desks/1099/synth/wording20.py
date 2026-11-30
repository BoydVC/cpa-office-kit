"""Pass 20 held wording (eighteenth set), built by a fifteenth method: a SPANISH-ONLY
FICHA DEL PROVEEDOR.

No earlier official set did this. Pass 11 was bilingual English/Spanish with an English
gloss on the label. Labels here are written only in Spanish, the way a Spanish or
Latin-American accounts-payable supplier file names the same W-9 ideas
('Denominación social', 'Nombre comercial', 'Forma jurídica',
'Número de identificación fiscal'), composed per page from a short glossary and one
of three frames (label then colon; 'Consigne: …'; 'Casilla …:'). Tax-status options
are Spanish descriptions. There is no English gloss on the label (pass 14 was
French-only; pass 16 was German-only; pass 18 is Italian-only; pass 19 is
Portuguese-only). Paired with existing layouts only (no new renderer): 'table' on
three pages in four, the rest the old 'stacked' layout.
Written after the sidecar-TIN / small-pay desk froze (22:55:41 EST 24 Nov 2026),
never run through the reader or the label model. Name set 21 only. Not Boyd-signed.
"""

FRAMES = ["{label}:", "Consigne: {label}:", "Casilla {label}:"]

LABELS = {
    "name": ["Denominación social", "Nombre legal del beneficiario", "Nombre que figura en el registro"],
    "business": ["Nombre comercial, si es distinto", "Rótulo de la actividad", "Denominación usada en el trato"],
    "classification": ["Forma jurídica", "Encuadre fiscal", "Tipo de sujeto pasivo"],
    "llc_code": ["Letra de la sociedad de responsabilidad limitada", "Letra fiscal de la limitada"],
    "exempt_code": ["Código de exención, si lo hay", "Nota de dispensa"],
    "address": ["Calle y número", "Domicilio para correspondencia (calle)"],
    "citystatezip": ["Localidad, región y código postal", "Municipio y código postal"],
    "ssn": ["Número personal de nueve cifras", "Identificador personal de nueve dígitos"],
    "ein": ["Número del empleador (nueve cifras)", "Identificador de la entidad"],
    "tin": ["Número de identificación fiscal", "Identificador fiscal"],
}

OPTIONS = {
    "individual": ["persona física sin sociedad", "titular individual por cuenta propia"],
    "c_corp": ["sociedad de capitales de tipo C", "entidad colectiva de la especie C"],
    "s_corp": ["sociedad de capitales de tipo S", "entidad colectiva de la especie S"],
    "partnership": ["sociedad de personas", "asociación de varios partícipes"],
    "trust": ["fideicomiso o herencia", "fondo o patrimonio sucesorio"],
    "llc": ["sociedad de responsabilidad limitada (indicar la letra)", "sociedad limitada — sigue la letra fiscal"],
}

TITLES = ["Ficha del proveedor (formulario sustituto W-9)", "Datos fiscales del proveedor",
          "Beneficiario del pago — W-9 sustituto"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
