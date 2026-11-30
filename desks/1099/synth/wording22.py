"""Pass 22 held wording (twentieth set), built by a seventeenth method: a WELSH-ONLY
FFEIL CYFLENWR.

No earlier official set did this. Labels are written only in Welsh, the way a Welsh
accounts-payable supplier file names the same W-9 ideas ('Enw cyfreithiol',
'Enw masnachol', 'Ffurf gyfreithiol', 'Rhif adnabod treth'), composed per page
from a short glossary and one of three frames (label then colon; 'Rhowch: …';
'Maes …:'). Tax-status options are Welsh descriptions. There is no English gloss
on the label (pass 14 was French-only; pass 16 was German-only; pass 18 is
Italian-only; pass 19 is Portuguese-only; pass 20 is Spanish-only; pass 21 is
Dutch-only). Paired with existing layouts only (no new renderer): 'table' on
three pages in four, the rest the old 'stacked' layout.
Written after the unread-field / entity-judgment desk froze (23:46:07 EST 24 Nov
2026), never run through the reader or the label model. Name set 23 only.
Not Boyd-signed.
"""

FRAMES = ["{label}:", "Rhowch: {label}:", "Maes {label}:"]

LABELS = {
    "name": ["Enw cyfreithiol", "Enw swyddogol y buddiolwr", "Enw sydd ar y gofrestr"],
    "business": ["Enw masnachol, os yw'n wahanol", "Arwydd yr ymgymeriad", "Enw a ddefnyddir yn y fasnach"],
    "classification": ["Ffurf gyfreithiol", "Dosbarth treth", "Math o drethdalwr"],
    "llc_code": ["Llythyren y cwmni cyfyngedig", "Llythyren dreth y cwmni cyfyngedig"],
    "exempt_code": ["Cod esemptiad, os oes un", "Nodyn rhyddhad"],
    "address": ["Heol a rhif y tŷ", "Cyfeiriad gohebiaeth (heol)"],
    "citystatezip": ["Tref, sir a chod post", "Plwyf a chod post"],
    "ssn": ["Rhif personol naw ffigur", "Dynodydd personol naw lle"],
    "ein": ["Rhif y cyflogwr (naw ffigur)", "Dynodydd y corff"],
    "tin": ["Rhif adnabod treth", "Dynodydd treth"],
}

OPTIONS = {
    "individual": ["unigolyn heb gwmni", "deiliad unigol ar ei gyfrif ei hun"],
    "c_corp": ["cwmni cyfalaf o fath C", "corff o'r math C"],
    "s_corp": ["cwmni cyfalaf o fath S", "corff o'r math S"],
    "partnership": ["partneriaeth", "cyd-fenter nifer o gyfranogwyr"],
    "trust": ["ymddiriedolaeth neu ystad", "cronfa neu ystad etifeddol"],
    "llc": ["cwmni cyfrifoldeb cyfyngedig (rhowch y llythyren)", "cwmni cyfyngedig — dilyn y llythyren dreth"],
}

TITLES = ["Ffeil y cyflenwr (ffurflen ddirprwy W-9)", "Manylion treth y cyflenwr",
          "Buddiolwr y taliad — W-9 dirprwy"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["table"] if rng.random() < 0.75 else ["stacked"]
    return out
