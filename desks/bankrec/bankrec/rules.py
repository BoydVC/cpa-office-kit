"""Load the rule tables in config/rules.toml."""
import json
import os
import tomllib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, "config", "rules.toml")


def load(path=None):
    with open(path or PATH, "rb") as f:
        r = tomllib.load(f)
    phrases = []
    for role, words in r["words"].items():
        for w in words:
            phrases.append((len(w), w.upper(), role))
    phrases.sort(key=lambda x: -x[0])
    r["_phrases"] = phrases
    from bankrec.payee import delete_index, skeleton, stem
    r["_stemmed"] = [(tuple(stem(x) for x in ph.split()), role, ph) for _, ph, role in phrases
                     if not ph.startswith(".")]
    lexnet = os.path.join(os.path.dirname(path or PATH), "lexnet.json")
    r["_lexnet"] = json.load(open(lexnet)) if os.path.exists(lexnet) else {}
    vocab = {w for _, ph, _ in phrases for w in ph.split() if w.isalpha() and len(w) >= 3}
    r["_vocab"] = vocab
    r["_by_skel"] = {}
    for w in vocab:
        r["_by_skel"].setdefault(skeleton(w), set()).add(w)
    r["_del_index"] = {} if os.environ.get("BANKREC_NO_TYPO") else delete_index(vocab)  # off: dev comparisons only
    blk = os.path.join(os.path.dirname(path or PATH), "typo_block.txt")
    r["_typo_block"] = frozenset(l.strip() for l in open(blk) if l.strip() and not l.startswith("#")) \
        if os.path.exists(blk) else frozenset()
    return r
