"""Conservative fixes for OCR spelling slips on faxed and photographed W-9s.

Two kinds of slip, both common on 1-bit faxes and phone photos:
  - confusable letters: l/i/I, rn/m, g/q, t/f, t/l, cl/d, vv/w ("Courler" -> "Courier", "Bottorn" -> "Bottom")
  - joined words: "LeopoldPryor", "3834Old", "OldMill" -> "Leopold Pryor", "3834 Old", "Old Mill"

A word is changed only when it is not already a known word and exactly one candidate within two confusions is.
Known words come from the client's own payment list for this vendor (names, address) and, for addresses and
trade words, from config/lexicon.txt. Nothing here decides anything: the engine still requires a TIN match before a
corrected payee name is accepted without review."""
import functools
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = [("l", "i"), ("i", "l"), ("I", "l"), ("l", "I"), ("1", "l"), ("1", "i"), ("rn", "m"), ("m", "rn"), ("g", "q"),
         ("q", "g"), ("t", "f"), ("f", "t"), ("t", "l"), ("l", "t"), ("cl", "d"), ("vv", "w"), ("ii", "u"), ("c", "e"),
         ("e", "c"), ("a", "o"), ("o", "a"), ("Q", "O"), ("0", "O"), ("9", "g"), ("ll", "ill")]
PREFIXES = ("Mc", "Mac", "De", "Da", "Di", "La", "Le", "Van", "Von", "Du", "St", "O")


@functools.lru_cache(maxsize=1)
def base_lexicon():
    p = os.path.join(HERE, "config", "lexicon.txt")
    with open(p) as f:
        return frozenset(w.strip().lower() for w in f if w.strip() and not w.startswith("#"))


def _variants(w, depth=2):
    out, frontier = set(), {w}
    for _ in range(depth):
        nxt = set()
        for x in frontier:
            for a, b in PAIRS:
                i = x.find(a)
                while i >= 0:
                    nxt.add(x[:i] + b + x[i + len(a):])
                    i = x.find(a, i + 1)
        nxt -= out | {w}
        out |= nxt
        frontier = nxt
    return out


def _case_like(src, word):
    if src.isupper():
        return word.upper()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def fix_word(w, lex):
    """(word, changed). lex: lowercase known words."""
    core = re.sub(r"[^A-Za-z0-9]", "", w)
    if len(core) < 3 or core.lower() in lex or core.isdigit():
        return w, False
    hits = {v.lower() for v in _variants(core) if v.lower() in lex}
    if len(hits) != 1:
        return w, False
    good = _case_like(core, hits.pop())
    return w.replace(core, good), True


def split_joined(w, lex):
    """'3834Old' -> '3834 Old'; 'LeopoldPryor' -> 'Leopold Pryor'; 'OldMill' -> 'Old Mill' (known pieces only)."""
    s = re.sub(r"(?<=[A-Za-z]{2}) ?& ?(?=[A-Za-z]{2})", " & ", w)               # 'Winterbourne &Banerjee'
    s = re.sub(r"(?<=[A-Za-z]),(?=[A-Za-z])", ", ", s)                          # 'Banerjee,Priya'
    s = re.sub(r"(?<=\d)(?=[A-Z][a-z])", " ", s)
    s = re.sub(r"(?<=[a-z])(?=\d{2,}\b)", " ", s)                              # 'Ste200' -> 'Ste 200'
    s = re.sub(r"(?<=[a-z])(?=(?:Ste|Apt|Unit|Fl)\b)", " ", s)                  # 'RdSte' -> 'Rd Ste'
    s = re.sub(r"(?<=[A-Z]{2})(?=[A-Z][a-z]{2,})", " ", s)                         # 'ITSupport' -> 'IT Support'
    s = re.sub(r"(?<=[a-z]{2})(?=(?:LLC|LLP|PLLC|L\.L\.C\.|IT|USA)\b)", " ", s)   # 'PartnersLLC', 'HollingsworthIT'
    s = re.sub(r"(?<=[a-z]{3})(?=(?:St|Rd|Ln|Ct|Dr|Pl|Ave|Cir|Way|Blvd|Ter|Pkwy|Hwy|Pike|Trl|Sq)\.?\b)", " ", s)  # 'GranaryRd'

    def camel(m):
        left = m.group(1)
        if any(left.endswith(p) and len(left) == len(p) for p in PREFIXES):
            return m.group(0)
        return left + " " + m.group(2)
    s = re.sub(r"\b([A-Z][a-z]{2,})([A-Z][a-z]{2,}|[A-Z]\.)", camel, s)
    for _ in range(4):                                                   # 'GlassRepairCorporation': one join per pass
        t = re.sub(r"\b([A-Z][a-z]{2,})([A-Z][a-z]{2,})", camel, s)
        if t == s:
            break
        s = t
    # all-lowercase or all-caps runs: split only into known words
    out = []
    for tok in s.split(" "):
        out.append(_segment(tok, lex) or tok)
    return " ".join(out)


def _segment(tok, lex):
    t = tok.lower()
    if not (tok.islower() or tok.isupper()):      # 'Westover' is a name, not 'West over'
        return None
    if len(t) < 7 or not t.isalpha() or t in lex:
        return None
    best = [None] * (len(t) + 1)
    best[0] = []
    for i in range(1, len(t) + 1):
        for j in range(max(0, i - 20), i - 2):
            if best[j] is not None and t[j:i] in lex and (best[i] is None or len(best[j]) + 1 < len(best[i])):
                best[i] = best[j] + [t[j:i]]
    if not best[-1] or len(best[-1]) < 2:
        return None
    pos, parts = 0, []
    for p in best[-1]:
        parts.append(tok[pos:pos + len(p)])
        pos += len(p)
    return " ".join(parts)


def rejoin_split(text, lex):
    """'Anouk Yos hida' -> 'Anouk Yoshida': OCR put a space inside a word. Two neighbours join only when the joined
    word is known (the base list or this vendor's own ledger words) and at least one half is not a word by itself."""
    words = text.split(" ")
    out = []
    for w in words:
        if out and re.fullmatch(r"[A-Za-z]{2,}", out[-1]) and re.fullmatch(r"[a-z]{2,}", w):
            j = out[-1] + w
            if j.lower() in lex and (out[-1].lower() not in lex or w.lower() not in lex):
                out[-1] = j
                continue
        out.append(w)
    return " ".join(out)


def fix_text(text, lex):
    """(text, [(was, now)]) for one field."""
    if not text:
        return text, []
    s = rejoin_split(split_joined(text, lex), lex)
    changes = [(text, s)] if s != text else []
    words = s.split(" ")
    for i, w in enumerate(words):
        nw, ch = fix_word(w, lex)
        if ch:
            changes.append((w, nw))
            words[i] = nw
    return " ".join(words), changes


def ledger_words(*texts):
    return {w.lower() for t in texts for w in re.findall(r"[A-Za-z]{3,}", t or "")}
