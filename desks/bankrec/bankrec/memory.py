"""Payee memory for one client: what each payee was coded to before (a prior-period GL plus reviews in this desk).

Raw rows are kept; keys are built at lookup time with the place names learned from all lines, so 'BLUE HERON CAFE
ANNAPOLIS MD' and 'SQ *BLUE HERON CAFE' land on one payee. A lookup adds up every remembered payee whose key agrees
with this one, so a shared first word with a different business shows up as disagreement, not as a match.
"""
import csv
import os
from collections import Counter

from bankrec import payee
from bankrec.importers import HEAD, _norm_head
from bankrec.parse import cents


class Memory:
    def __init__(self):
        self.rows = []      # {"desc", "code", "amount", "personal", "account", "from"}
        self.checks = {}
        self.prior = {}
        self.places = frozenset()
        self.wrappers = frozenset()
        self.words = {}
        self.index = None

    def add(self, desc, code, amount, personal=False, account=None, prior=False):
        self.rows.append({"desc": desc, "code": code, "amount": amount, "personal": personal, "account": account,
                          "from": "prior" if prior else "review"})
        self.index = None

    def add_check(self, account, amount, code):
        e = self.checks.setdefault(f"{account}|{abs(amount)}", {})
        e[code] = e.get(code, 0) + 1

    def build(self, extra_descs=()):
        from bankrec import rules
        phrases = {ph for _, ph, _ in rules.load()["_phrases"]}
        words = {w for ph in phrases for w in ph.split()}  # 'PAINT' is a trade, not a town
        descs = [r["desc"] for r in self.rows] + list(extra_descs)
        self.wrappers = payee.learn_wrappers(descs, phrases)
        self.places = frozenset(payee.learn_places([payee.unwrap(d, self.wrappers) for d in descs], words))
        idx = {}
        for r in self.rows:
            k = payee.key(r["desc"], self.places, self.wrappers)
            if k:
                idx.setdefault(k, []).append(r)
        self.index = idx
        self._word_codes()

    def _word_codes(self):
        """Descriptor words this client's own books use: a word (after the first, which is usually the brand) found
        in at least two different payees that were nearly always coded the same way. Suggestions only."""
        seen = {}
        for k, rows in self.index.items():
            codes = Counter(r["code"] for r in rows)
            code = codes.most_common(1)[0][0]
            for w in set(payee.stem(x) for x in k.split()[1:] if len(x) >= 4):
                seen.setdefault(w, Counter())[code] += 1
        self.words = {}
        for w, c in seen.items():
            code, n = c.most_common(1)[0]
            if n >= 2 and n / sum(c.values()) >= 0.8:
                self.words[w] = (code, n)

    @property
    def payees(self):
        if self.index is None:
            self.build()
        return self.index

    def key(self, desc):
        if self.index is None:
            self.build()
        return payee.key(desc, self.places, self.wrappers)

    def lookup(self, desc):
        """Return (entry, kind). kind: 'exact' (same key), 'prefix' (one key starts the other, or a cut-off last word),
        'near' (first two words agree) or None. entry sums every agreeing payee."""
        k = self.key(desc)
        if not k:
            return None, None
        kt = k.split()
        # a name cut by the field length can leave a stub the key drops ('DRIFTWOOD BAY U'): the stub must fit
        raw = payee.clean(desc).split()
        stub = raw[-1] if raw and len(raw[-1]) <= 2 and raw[-1].isalpha() and raw[-1] != kt[-1] else ""
        hits = {"exact": [], "prefix": [], "near": []}
        longer = False  # a prefix hit where memory knows more words than this line shows
        for mk, rows in self.payees.items():
            mt = mk.split()
            n = 0
            for i, (a, b) in enumerate(zip(kt, mt)):
                if a == b:
                    n += 1
                    continue
                last = i == min(len(kt), len(mt)) - 1
                if last and len(a) >= 3 and len(b) >= 3 and (a.startswith(b) or b.startswith(a)):
                    n += 1  # a word cut short by the bank's field length
                    continue
                break
            short = min(len(kt), len(mt))
            if mk == k:
                hits["exact"] += rows
            elif n == short and len(kt) <= len(mt) and (n >= 2 or (n == 1 and len(kt[0]) >= 6)):
                if stub and len(mt) > len(kt) and not mt[len(kt)].startswith(stub):
                    hits["near"] += rows  # 'DRIFTWOOD BAY U' is not 'DRIFTWOOD BAY TOYS'
                    continue
                hits["prefix"] += rows  # this line is the remembered payee, cut short
                longer = longer or len(mt) > len(kt)
            elif n == short and n >= 2:
                hits["near"] += rows    # this line has more words than the remembered payee: maybe another business
            elif n >= 2:
                hits["near"] += rows
        full = payee.key(desc, self.places, self.wrappers, limit=None).split()
        for kind in ("exact", "prefix", "typo", "near"):
            if kind == "typo":
                embedded = any(len(full) - off >= 2 and " ".join(full[off:off + 4]) in self.payees for off in (1, 2, 3))
                hit = None if embedded else self._typo(full)
                if hit:  # one slip in a whole remembered name beats 'the first two words agree'
                    e = _entry(self.payees[hit[0]])
                    e["typo"] = hit[1]
                    return e, "typo"
                continue
            if hits[kind]:
                rows = hits[kind] + (hits["prefix"] if kind == "exact" else [])
                e = _entry(rows)
                e["longer"] = kind == "prefix" and longer
                return e, kind
        # unknown bank wording in front of a remembered name of two words or more ('DBT PCH BRAMBLEWICK WIRELESS'),
        # read on the whole name: the four-word key would cut 'ELECTRQNIC PAYMENT HOLLIN BAY PROPERTIES' short
        for off in (1, 2, 3):
            sub = " ".join(full[off:off + 4])
            if len(full) - off >= 2 and sub in self.payees:
                return _entry(self.payees[sub]), "embedded"
        return None, None

    def _typo(self, full):
        """One remembered payee whose name differs from this line's by a single slip in one word of five letters or
        more ('HOLLIN BAY PROPERTEIS'), with any unknown bank wording in front. Returns (key, 'A->B') only when
        exactly one remembered payee fits; such a match never posts itself (see coder)."""
        found = {}
        for off in (0, 1, 2, 3):
            sub = full[off:off + 4]
            if len(sub) < 2:
                break
            for mk in self.payees:
                mt = mk.split()
                if len(mt) != len(sub):
                    continue
                diff = [(a, b) for a, b in zip(sub, mt) if a != b]
                if len(diff) == 1 and min(len(diff[0][0]), len(diff[0][1])) >= 5 and payee.osa1(*diff[0]) \
                        and diff[0][0][0] == diff[0][1][0]:
                    found[mk] = f"{diff[0][0]}->{diff[0][1]}"
            if found:
                break
        return next(iter(found.items())) if len(found) == 1 else None


def _entry(rows):
    codes = Counter(r["code"] for r in rows)
    return {"codes": dict(codes), "amounts": [r["amount"] for r in rows if r["from"] == "prior"],
            "personal": sum(1 for r in rows if r["personal"]), "example": rows[0]["desc"], "n": len(rows)}


def top_code(entry):
    c = Counter(entry["codes"])
    (code, n), = c.most_common(1)
    return code, n, n / max(1, sum(c.values()))


GL_HEAD = dict(HEAD)
GL_HEAD["code"] = ["account code", "gl code", "gl account", "category", "account", "acct", "split", "coded to",
                   "gl acct", "expense account"]
GL_HEAD["bank"] = ["bank account", "source account", "paid from", "funding account", "bank"]


def learn_prior_gl(mem, path, chart, bank_codes=()):
    """Learn payee codes from a prior period's coded transactions (CSV: date, payee/description, amount, account)."""
    rows = list(csv.reader(open(path, newline="", encoding="utf-8-sig")))
    heads = [_norm_head(h) for h in rows[0]]
    col = {}
    for f in ("date", "desc", "amount", "debit", "credit", "code", "bank", "memo"):
        for name in GL_HEAD[f]:
            if name in heads and heads.index(name) not in col.values():
                col[f] = heads.index(name)
                break
    if "desc" not in col or "code" not in col:
        raise ValueError(f"{os.path.basename(path)}: needs a description/payee column and an account/category column")
    totals, n = {}, 0
    for r in rows[1:]:
        if len(r) <= max(col.values()):
            continue
        code = r[col["code"]].strip().split(" ")[0]
        if not code or code in bank_codes:
            continue
        if "amount" in col:
            a = cents(r[col["amount"]])
        else:
            a = (cents(r[col["credit"]]) or 0) - (cents(r[col["debit"]]) or 0)
        if a is None:
            continue
        desc = r[col["desc"]]
        bank = r[col["bank"]].strip() if "bank" in col else None
        mem.add(desc, code, a, personal=chart.role(code) == "owner_draw", account=bank, prior=True)
        if desc.upper().startswith(("CHECK", "CHK")) and bank:
            mem.add_check(bank, a, code)
        totals[code] = totals.get(code, 0) + a
        n += 1
    mem.prior = totals
    return n
