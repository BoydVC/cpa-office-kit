"""Pass 11 held wording (ninth set), built by a sixth method: a BILINGUAL FORM GLOSSARY. Each W-9 concept is named
the way US bilingual (English/Spanish) supplier and payroll forms print it: an English term and its Spanish
counterpart, joined in one of four patterns ('English / Español', 'Español (English)', 'English - Español',
English with the Spanish beneath on the same line run), with bilingual tax-status options. Paired with a layout no
earlier pass or dev set used: 'leaders' (synth/subrender.py), the label on the left, dot leaders across the row and
the value right-aligned at the far edge, with a check-box classification list; a quarter of pages use the old
'stacked' layout. Written after the round 9 reader froze (04:23 EST Nov 23), never run through the reader or the
label model. Not Boyd-signed."""

TERMS = {
    "name": [("Legal name", "Nombre legal"), ("Name as shown on your tax return", "Nombre según su declaración"),
             ("Full legal name of payee", "Nombre legal completo del beneficiario"),
             ("Registered owner", "Titular registrado")],
    "business": [("Business or trade name", "Nombre comercial"), ("Doing business as", "Opera bajo el nombre"),
                 ("Company name, if different", "Nombre de la empresa, si es distinto")],
    "address": [("Street address", "Dirección"), ("Number and street", "Número y calle"),
                ("Mailing address (street)", "Dirección postal (calle)")],
    "citystatezip": [("City, state and ZIP", "Ciudad, estado y código postal"), ("City / State / ZIP",
                     "Ciudad / Estado / Código postal"), ("Town, state, ZIP code", "Población, estado, código postal")],
    "ssn": [("Social Security number", "Número de Seguro Social"), ("SSN", "Núm. de Seguro Social")],
    "ein": [("Employer ID number (EIN)", "Número de identificación patronal (EIN)"),
            ("EIN", "Número patronal federal")],
    "tin": [("Taxpayer ID number", "Número de identificación del contribuyente"),
            ("Tax ID (SSN or EIN)", "Identificación fiscal (SSN o EIN)")],
    "classification": [("Federal tax classification", "Clasificación tributaria federal"),
                       ("Type of taxpayer", "Tipo de contribuyente"), ("Business structure", "Estructura del negocio")],
    "llc_code": [("LLC tax code (C, S, P)", "Código fiscal de la LLC (C, S, P)")],
    "exempt_code": [("Exempt payee code", "Código de beneficiario exento"),
                    ("Exemption code, if any", "Código de exención, si aplica")],
    "title": [("Supplier Tax Information", "Información Fiscal del Proveedor"),
              ("Payee Tax Form", "Formulario Fiscal del Beneficiario"),
              ("Vendor Registration - Tax", "Registro de Proveedor - Impuestos")],
}
JOINS = ["{en} / {es}", "{es} ({en})", "{en} - {es}", "{en}  {es}"]
OPTIONS = {
    "individual": ["Individual / Individuo", "Sole proprietor (Propietario único)"],
    "c_corp": ["C Corporation / Corporación C", "Corporación C (C Corp)"],
    "s_corp": ["S Corporation / Corporación S", "Corporación S (S Corp)"],
    "partnership": ["Partnership / Sociedad", "Sociedad colectiva (Partnership)"],
    "trust": ["Trust or estate / Fideicomiso o sucesión", "Fideicomiso (Trust)"],
    "llc": ["LLC / Compañía de responsabilidad limitada", "Compañía de resp. limitada (LLC)"],
}


def pool(rng):
    join = rng.choice(JOINS)
    out = {}
    for key in ("name", "business", "classification", "address", "citystatezip", "ssn", "ein", "tin", "llc_code",
                "exempt_code", "title"):
        en, es = rng.choice(TERMS[key])
        out[key] = [f"{en} / {es}" if key == "title" else join.format(en=en, es=es)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["leaders", "leaders", "leaders", "stacked"]
    return out


def all_phrases():
    out = []
    for key, pairs in TERMS.items():
        for en, es in pairs:
            out += [j.format(en=en, es=es) for j in (JOINS if key != "title" else ["{en} / {es}"])]
    return out + [o for v in OPTIONS.values() for o in v]
