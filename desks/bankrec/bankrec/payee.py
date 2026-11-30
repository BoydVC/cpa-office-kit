"""Turn a raw bank line into a payee key for memory, and into words for the rule tables."""
import os
import re

PREFIXES = [
    r"POS (PURCHASE|DEBIT|PUR|WITHDRAWAL)", r"DEBIT CARD (PURCHASE|PURCH|DEBIT)", r"DBT CRD \d*", r"CHECKCARD( \d\d/?\d\d)?",
    r"CHECK CARD( PURCHASE)?", r"PURCHASE AUTHORIZED ON \d\d/\d\d", r"PURCHASE( \d\d/\d\d)?", r"RECURRING( PAYMENT| PMT)?",
    r"VISA DDA PUR", r"VISA (PURCHASE|DEBIT)", r"MC (PURCHASE|DEBIT)", r"CARD PURCHASE( WITH PIN| WITHOUT PIN| W/O PIN| W/ PIN)?", r"ACH (DEBIT|WEB|PPD|CCD)",
    r"ELECTRONIC (PAYMENT|WITHDRAWAL)", r"PREAUTHORIZED (DEBIT|ACH)", r"ONLINE (PMT|PAYMENT) TO", r"BILL ?PAY(MENT)?( TO)?",
    r"WEB PMT", r"EXTERNAL WITHDRAWAL", r"WITHDRAWAL", r"DEBIT", r"SQ ?\*", r"TST ?\*", r"SP ?\*", r"PP ?\*", r"PAYPAL ?\*",
    r"IN ?\*", r"CKO ?\*", r"BT ?\*", r"POS", r"PMT TO", r"PAYMENT TO",
]
_PFX = re.compile(r"^(?:(?:" + "|".join(PREFIXES) + r")(?:(?<=\*)|\b)[\s*:#-]*)+", re.I)
STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
             "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
NOISE = {"INC", "LLC", "CO", "CORP", "LTD", "THE", "OF", "AND", "&", "USA", "US", "COM", "WWW", "LLP", "PC", "PLLC"}


def clean(desc):
    s = (desc or "").upper()
    s = re.sub(r"\b(X{2,}|\*{2,})\d{2,4}\b", " ", s)
    s = _PFX.sub("", s.strip())
    s = re.sub(r"\bON \d\d/\d\d\b", " ", s)
    s = re.sub(r"https?://|WWW\.", " ", s)
    s = re.sub(r"\.(COM|NET|ORG|IO|CO)\b", r" \1", s)
    s = re.sub(r"[^A-Z0-9&' -]+", " ", s)
    return " ".join(s.split())


def tokens(desc):
    toks = [t for t in clean(desc).split() if not re.search(r"\d", t) and t not in ("-", "'")]
    toks = [t.strip("'-") for t in toks if t.strip("'-")]
    if len(toks) >= 3 and toks[-1] in STATES:  # trailing "CITY ST"
        toks = toks[:-1]
    return toks


AMBIGUOUS_STATES = {"CO", "IN", "OR", "ME", "OK", "HI", "OH", "LA", "ID", "AL", "DE", "MA", "PA", "MO", "MI"}


def learn_places(descs, not_places=frozenset()):
    """Town names learned from the lines themselves: a word (or two) that sits right before a state code after
    several different payees is a place, not part of a payee's name."""
    one, two = {}, {}
    for d in descs:
        raw = clean(d).split()
        while raw and re.fullmatch(r"\d+", raw[-1]):  # a ZIP or reference number after the state
            raw = raw[:-1]
        if not raw or raw[-1] not in STATES or raw[-1] in AMBIGUOUS_STATES or len(raw) < 3 or raw[-2] in ACH_CODES:
            continue  # 'PAINT CO' is not Colorado, 'WEB ID 12345' is not Idaho
        toks = [t for t in raw if not re.search(r"\d", t)]
        if len(toks) < 3:
            continue
        one.setdefault(toks[-2], set()).add(toks[-3])
        if len(toks) >= 4:
            two.setdefault((toks[-3], toks[-2]), set()).add(toks[-4])
    places = {w for w, prev in one.items() if len(prev) >= 2 and w not in not_places} | SEED_PLACES
    places |= {f"{a} {b}" for (a, b), prev in two.items() if len(prev) >= 2 and b not in places
               and a not in not_places and b not in not_places}
    return places


_SEED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "places.txt")
SEED_PLACES = frozenset(l.strip().upper() for l in open(_SEED) if l.strip() and not l.startswith("#")) \
    if os.path.exists(_SEED) else frozenset()
ACH_CODES = {"PPD", "CCD", "WEB", "TEL", "ARC", "BOC", "CTX", "ID", "PMT", "ACH", "AUTOPAY", "RECURRING", "EPAY"}


def _norm(tok):
    return "#" if re.search(r"\d", tok) else tok.strip("'-")


BANK_WORDS = {"DEBIT", "CREDIT", "CARD", "PURCHASE", "PURCH", "PUR", "POS", "VISA", "MC", "MASTERCARD", "ACH", "EFT",
              "WITHDRAWAL", "PAYMENT", "PMT", "ONLINE", "MOBILE", "WEB", "INTERNET", "RECURRING", "PREAUTHORIZED",
              "ELECTRONIC", "CHECKCARD", "CONTACTLESS", "PIN", "SIGNATURE", "SIG", "TXN", "TRANSACTION", "AUTH",
              "AUTHORIZED", "BILL", "PAY", "DBT", "CRD", "DDA", "SALE", "INTL", "DIGITAL", "WALLET", "BY", "VIA", "CASH",
              "#"}


NO_PAYEE = BANK_WORDS | {"CHECK", "CHK", "CHEQUE", "CK", "DEPOSIT", "DEP", "ATM", "WIRE", "TRANSFER", "XFER", "TRF",
                          "COUNTER", "TELLER", "BRANCH", "REMOTE", "ITEM", "ITEMS", "IN", "OUT", "TO", "FROM", "INCOMING",
                          "OUTGOING", "FUNDS", "ADJUSTMENT", "REVERSAL", "RETURN", "MISC", "OTHER", "NO", "FED", "REF",
                          "INTERNAL", "EXTERNAL", "OUTSIDE", "MERCHANT", "SERVICE", "ORIG", "CO", "NAME", "ENTRY", "DESCR"}


def names_no_payee(key):
    """True when a payee key is only bank wording, check words and numbers ('CHECK', 'ATM WITHDRAWAL', 'DEPOSIT'):
    memory of such a key remembers the bank's wording, not a business, so it must never code a line by itself."""
    toks = [t for t in key.split() if not re.search(r"\d", t)]
    return all(t in NO_PAYEE for t in toks)


def learn_wrappers(descs, not_wrappers=frozenset()):
    """Bank wording learned from the lines themselves: one to five leading words (numbers read as '#') followed by
    at least four different words, where either every word is ordinary bank vocabulary ('MOBILE PURCHASE',
    'CARD # PURCHASE') or at least three of the words that follow also start other lines (the same payees appear
    elsewhere without it). A shared brand name ('MARROWFIELD CAR WASH', 'MARROWFIELD FUEL STOP') fails both tests.
    A wrapper that is itself a phrase in the rule tables ('MOBILE DEPOSIT') is not learned."""
    nxt, lines = {}, []
    for d in descs:
        toks = [n for n in (_norm(t) for t in clean(d).split()) if n]
        lines.append(toks)
        for n in range(1, 6):
            if len(toks) <= n or toks[n] == "#":
                continue
            nxt.setdefault(tuple(toks[:n]), set()).add(toks[n])
    out = set()
    for g, follow in nxt.items():
        if len(follow) < 4 or " ".join(g) in not_wrappers or g == ("#",):
            continue
        if all(w in BANK_WORDS for w in g):
            out.add(g)
            continue
        starts = {t[0] for t in lines if t and tuple(t[:len(g)]) != g}
        if len(follow & starts) >= 3:
            out.add(g)
    return frozenset(out)


def unwrap(desc, wrappers=frozenset()):
    """The cleaned line with learned leading bank wording removed (longest first, repeatedly)."""
    raw = clean(desc).split()
    while wrappers:
        norm = [_norm(t) for t in raw]
        cut = next((n for n in (5, 4, 3, 2, 1) if tuple(norm[:n]) in wrappers and
                    any(x not in ("#", "") for x in norm[n:])), 0)
        if not cut:
            break
        raw = raw[cut:]
    return " ".join(raw)


def key(desc, places=frozenset(), wrappers=frozenset(), limit=4):
    """Payee key: the name with the bank's wrapping, ACH codes, store numbers and the town removed."""
    toks = [t for i, t in enumerate(tokens(unwrap(desc, wrappers))) if i == 0 or t not in ACH_CODES]
    if places:
        for i in range(1, len(toks)):
            two = " ".join(toks[i:i + 2])
            last = i == len(toks) - 1
            if toks[i] in places or two in places or \
                    (last and len(toks[i]) >= 3 and any(p.startswith(toks[i]) for p in places)):
                toks = toks[:i]
                break
    while len(toks) > 1 and (len(toks[-1]) == 1 or toks[-1] in STATES and len(toks) >= 3):
        toks = toks[:-1]  # a state code or a letter left by the bank's field length
    toks = [t for t in toks if t not in NOISE]
    return " ".join(toks[:limit] if limit else toks)


def words_text(desc, memo=""):
    """Upper-case text with single spaces and padding, for whole-word phrase lookups."""
    s = re.sub(r"[^A-Z0-9&.' -]+", " ", f"{desc} {memo}".upper())
    s = re.sub(r"(?<=\w)\.(?=\w)", " .", s)
    return " " + " ".join(s.split()) + " "


def has_phrase(text, phrase):
    p = phrase.upper()
    if p.startswith("."):
        return (" " + p + " ") in text or (" " + p[1:] + " ") in text
    return (" " + p + " ") in text


def stem(w):
    """Crude English stem so plural and trade forms meet: ELECTRICIANS/ELECTRICIAN, DRYWALLERS/DRYWALL,
    FRAMERS/FRAMING, SUPPLIES/SUPPLY."""
    w = w.upper()
    for suf, rep, minlen in (("IES", "Y", 5), ("ATORS", "AT", 8), ("ATION", "AT", 8), ("ERS", "", 6), ("ING", "", 6), ("ER", "", 6), ("ES", "", 6), ("S", "", 4)):
        if w.endswith(suf) and len(w) >= minlen and not w.endswith("SS"):
            return w[: len(w) - len(suf)] + rep
    return w


# ------------------------------------------------------------------------------------------- abbreviation matching
_VOWELS = set("AEIOU")


def skeleton(w):
    """First letter, then consonants only, doubles collapsed: SUPPLY -> SPLY, LUMBER -> LMBR."""
    w = w.upper()
    s = w[0] + "".join(c for c in w[1:] if c not in _VOWELS)
    return re.sub(r"(.)\1+", r"\1", s)


def _subseq(short, long):
    it = iter(long)
    return all(c in it for c in short)


def abbrev_candidates(tok, vocab, by_skel):
    """Lexicon words a processor-shortened token could stand for, best reading first: (1) same consonant skeleton
    with the letters in order (vowel drop: SPLY, LMBR, GLS), else (2) a cut-off start of at least 4 letters, or of 3
    when only one word fits (truncation: INSU, LUMB), else (3) a vowel-free token whose letters appear in order in
    the word with the same first and last letter (KTCHN, CMNCTNS). Returns a set; empty for a real word."""
    t = tok.upper()
    if t in vocab or len(t) < 3 or not t.isalpha():
        return set()
    tier = {w for w in by_skel.get(skeleton(t), ()) if _subseq(t, w) and len(w) > len(t)}
    if tier:
        return tier
    tier = {w for w in vocab if w.startswith(t) and len(w) > len(t)}
    if len(t) >= 4 or len(tier) == 1:
        if tier:
            return tier
    if not (set(t[1:]) & _VOWELS):
        return {w for w in vocab if w[0] == t[0] and w[-1] == t[-1] and len(w) > len(t) and _subseq(t, w)}
    return set()


def split_joined(tok, vocab, by_skel):
    """A processor may join two words (TIRECENTER, AUTOPRTS): split where both halves are words or abbreviations."""
    t = tok.upper()
    out = []
    if len(t) < 7 or not t.isalpha() or t in vocab:
        return out
    for i in range(3, len(t) - 2):
        a, b = t[:i], t[i:]
        ca = {a} if a in vocab else abbrev_candidates(a, vocab, by_skel)
        cb = {b} if b in vocab else abbrev_candidates(b, vocab, by_skel)
        if ca and cb and (a in vocab or b in vocab):
            out += [f"{x} {y}" for x in sorted(ca) for y in sorted(cb)]
    return out[:8]


# ------------------------------------------------------------------------------------------------ one-letter typos
TYPO_MIN = 5  # a 4-letter word one edit from another is too often a different real word or a name
_OCR = (("RN", "M"), ("CL", "D"), ("VV", "W"), ("II", "U"))


def _deletes(w):
    return {w[:i] + w[i + 1:] for i in range(len(w))}


def delete_index(vocab):
    """Each lexicon word of TYPO_MIN letters or more, and each form with one letter deleted -> the words."""
    idx = {}
    for w in vocab:
        if len(w) >= TYPO_MIN - 1 and w.isalpha():
            for k in _deletes(w) | {w}:
                idx.setdefault(k, set()).add(w)
    return idx


def osa1(a, b):
    """True when a and b differ by exactly one edit: a letter changed, added or dropped, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]]
                                  and a[diff[1]] == b[diff[0]])
    s, l = (a, b) if len(a) < len(b) else (b, a)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def typo_candidates(tok, vocab, idx, block, min_len=TYPO_MIN):
    """Lexicon words a token could be a one-letter slip of (PHARAMCY, SUPPY, RESTARANT, HOTTEL), or an OCR misread
    (RN for M, CL for D). Not for real English words (config/typo_block.txt), short tokens or tokens already known.
    The first and last letters must survive unless the word is long. Suggestions only."""
    t = tok.upper()
    if len(t) < min_len or not t.isalpha() or t in vocab or t in block:
        return set()
    forms = {t} | {t.replace(a, b) for a, b in _OCR if a in t}
    out = set()
    for f in forms:
        if f != t and (f in vocab or f.endswith("S") and f[:-1] in vocab):
            out.add(f if f in vocab else f[:-1])  # SYSTERNS: an OCR misread of SYSTEMS
            continue
        for k in _deletes(f) | {f}:
            for w in idx.get(k, ()):
                if osa1(f, w) and (len(w) >= 7 or (w[0] == f[0] and w[-1] == f[-1])):
                    out.add(w)
    return out
