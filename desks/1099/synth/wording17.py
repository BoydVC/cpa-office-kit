"""Pass 17 held wording (fifteenth set), built by a twelfth method: ROMAJI SUPPLIER
CAPTIONS.

No earlier set did this. Each W-9 idea is named in Hepburn romanization of ordinary
Japanese accounts-payable captions ('seishiki no shiharaisaki mei', 'zeimu shikibetsu
bango'), composed per page from a caption and one of three frames (caption then colon;
'kinyu-ran: …'; '… wo kinyu'). Tax-status options are short romanized predicates.
This is not English, not French, not German, and not a bilingual gloss. Paired with
existing layouts only (no new renderer): 'twoacross' on three pages in four, the rest
the old 'inline' layout. Written after the type/anchor desk froze (21:45:22 EST
24 Nov 2026), never run through the reader or the label model. Name set 18 only.
Not Boyd-signed.
"""

FRAMES = ["{label}:", "kinyu-ran: {label}:", "{label} wo kinyu:"]

LABELS = {
    "name": ["seishiki no shiharaisaki mei", "toroku-jo no seishiki mei", "shiharai aite no seishiki"],
    "business": ["shogo ga chigau baai", "torihiki-jo no hyoki", "kanban no namae"],
    "classification": ["zeimu-jo no soshiki", "hojin keitai", "nazei kubun"],
    "llc_code": ["yugen sekinin gaisha no zeimu moji", "LLC zeimu kigo"],
    "exempt_code": ["menjo kigo ga areba", "hi-kazei no shirushi"],
    "address": ["soso saki no banchi", "tsucho no jubun (banchi)"],
    "citystatezip": ["shikuchoson to yubin bango", "jusho no shikuchoson to bango"],
    "ssn": ["kojin no kyu-keta shikibetsu", "nenkin bango"],
    "ein": ["jigyosha no kyu-keta shikibetsu", "jigyo-nushi bango"],
    "tin": ["zeimu shikibetsu bango", "kokuzei no shikibetsu"],
}

OPTIONS = {
    "individual": ["kojin de kaisha wo tsukuranai", "hitori de ukeru"],
    "c_corp": ["C-shokai no hojin", "C kubun no kaisha"],
    "s_corp": ["S-shokai no hojin", "S kubun no kaisha"],
    "partnership": ["kumiai soshiki", "fukusu no shain"],
    "trust": ["shintaku mata wa sozoku zaisan", "shintaku / sozoku"],
    "llc": ["yugen sekinin gaisha (moji wo kinyu)", "LLC — zeimu moji wa shita"],
}

TITLES = ["Shiharaisaki file (daitai W-9)", "Shiire-saki zeimu sheet",
          "Vendor kinyu-hyo — daitai W-9"]


def pool(rng):
    frame = rng.choice(FRAMES)
    out = {k: [frame.format(label=rng.choice(v))] for k, v in LABELS.items()}
    out["title"] = [rng.choice(TITLES)]
    out["options"] = {k: rng.choice(v) for k, v in OPTIONS.items()}
    out["_layouts"] = ["twoacross"] if rng.random() < 0.75 else ["inline"]
    return out


def all_phrases():
    framed = [f.format(label=p) for f in FRAMES for v in LABELS.values() for p in v]
    opts = [o for v in OPTIONS.values() for o in v]
    return framed + opts + TITLES
