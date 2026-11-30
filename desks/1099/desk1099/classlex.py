"""Explicit written taxpayer classes in languages the desk has already seen on scored official passes.

Built only from English plus the ten already-scored official wording languages (French, German, Italian,
Portuguese, Spanish, Dutch, Welsh, Polish, Finnish, Swedish) and the scored romaji set. It is a reading of
an explicit written class, not an inference: a line counts only if exactly one class's words are written on
it, and a corporation counts only with its own C or S letter written beside the corporation words. An LLC
line gives 'llc'; its tax letter is taken only from a written 'taxed as X' / '(X)' / 'tax classification X'.
Never from the name, an 'Inc' suffix, the ledger or the prior year. Not Boyd-signed.
"""
import re
import unicodedata

INDIVIDUAL = [
    "personnephysique", "entrepreneurindividuel", "naturlicheperson", "einzelperson", "kojinde", "hitoride",
    "personafisica", "soggettoindividuale", "pessoasingular", "titularindividual", "natuurlijkpersoon",
    "zelfstandigeop", "unigolynheb", "deiliadunigol", "osobafizyczna", "wlascicielindywidualny",
    "yksityishenkilo", "itsenainenelinkeinonharjoittaja", "fysiskperson", "enskildnaringsidkare",
]
CORP = [
    "societedecapitaux", "personnemorale", "kapitalgesellschaft", "korperschaft", "shokainohojin", "kubunnokaisha",
    "societadicapitali", "entecollettivo", "sociedadedecapitais", "entidadecoletiva", "sociedaddecapitales",
    "entidadcolectiva", "kapitaalvennootschap", "rechtspersoon", "cwmnicyfalaf", "corffo", "spolkakapitalowa",
    "osobaprawna", "paaomayhtio", "oikeushenkilo", "kapitalbolag", "juridiskperson",
]
PARTNERSHIP = [
    "societedepersonnes", "groupementdeassocies", "personengesellschaft", "zusammenschlussmehrerer", "kumiaisoshiki",
    "fukusunoshain", "societadipersone", "associazionedipiu", "sociedadedepessoas", "associacaodevarios",
    "sociedaddepersonas", "asociaciondevarios", "personenvennootschap", "samenwerkingsverband", "partneriaeth",
    "cydfenter", "spolkaosobowa", "wspolneprzedsiewziecie", "henkiloyhtio", "useanosallisen", "handelsbolag",
    "gemensamtatagande",
]
TRUST = [
    "fiducieousuccession", "patrimoinefiduciaire", "treuhandoder", "stiftungoder", "shintaku", "fiduciaoeredita",
    "patrimonioereditario", "fiduciaouheranca", "patrimoniosucessorio", "fideicomiso", "patrimoniosucesorio",
    "trustofnalatenschap", "nalatenschapsvermogen", "ymddiriedolaeth", "ystadetifeddol", "trustlubspadek",
    "majatekspadkowy", "trustitaikuolinpesa", "rahastotaijaamisto", "trustellerdodsbo", "fondellerkvarlatenskap",
]
LLC = [
    "societearesponsabilitelimitee", "gesellschaftmitbeschrankterhaftung", "yugensekinin",
    "societaaresponsabilitalimitata", "sociedadederesponsabilidadelimitada", "sociedadelimitada",
    "sociedadderesponsabilidadlimitada", "sociedadlimitada", "vennootschapmetbeperkte", "cwmnicyfrifoldeb",
    "cwmnicyfyngedig", "spolkazograniczona", "spolkazoo", "spokazoo", "rajavastuuyhtio", "bolagmedbegransatansvar",
]
LLC_TOKEN = re.compile(r"(?<![A-Za-z])(gmbh|s\.?r\.?l\.?|bv|llc|l\.l\.c\.?)(?![A-Za-z])", re.I)
TAX_LETTER = re.compile(r"(?i)(?:taxed\s*as|tax\s*classification|classification)\s*[:(]?\s*([CSP])\b|\(\s*([CSP])\s*\)")
CORP_LETTER = re.compile(r"(?<![A-Za-z])([CS])(?![A-Za-z])")


def norm(t):
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.replace("ł", "l").replace("Ł", "L").replace("ø", "o").replace("ß", "ss")
    return re.sub(r"[^a-z]", "", t.lower())


def _hit(comp, roots):
    return any(r in comp for r in roots)


def written_class(text):
    """(class, llc_letter) when exactly one class is explicitly written on this line; else (None, '')."""
    t = (text or "").strip()
    if not t or len(t) > 120:
        return None, ""
    comp = norm(t)
    llc = _hit(comp, LLC) or bool(LLC_TOKEN.search(t))
    found = set()
    if llc:
        found.add("llc")
    if _hit(comp, INDIVIDUAL):
        found.add("individual")
    if _hit(comp, PARTNERSHIP):
        found.add("partnership")
    if _hit(comp, TRUST):
        found.add("trust")
    if not llc and _hit(comp, CORP):
        letters = {m.group(1) for m in CORP_LETTER.finditer(t)}
        if letters == {"C"}:
            found.add("c_corp")
        elif letters == {"S"}:
            found.add("s_corp")
        else:
            return None, ""                 # corporation words without exactly one written C/S letter
    if len(found) != 1:
        return None, ""
    cls = found.pop()
    letter = ""
    if cls == "llc":
        m = TAX_LETTER.search(t)
        if m:
            letter = (m.group(1) or m.group(2) or "").upper()
    return cls, letter
