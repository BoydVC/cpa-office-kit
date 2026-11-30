"""Round 9 auto-draft gate on the recipient block. An automatic draft is allowed only when every recipient value
(name, business, street, city/state/ZIP) is shaped like a name or an address, is unlike any printed label, and,
for a substitute read with the label model, the rules-only reading of the same page agrees or is silent.
Anything else adds the review flag `recipient_unconfirmed`. The checks judge values only, never a model score.

Label-likeness is judged with spaces, case and punctuation removed, so OCR-glued headers
('TAXSTATUSOFBUSINESS(ASREGISTERED)') look the same as spaced ones. Not Boyd-signed."""
import re
from functools import lru_cache

from . import labelguard as LG
from . import subw9 as S

FIELDS = ("name", "business", "address", "citystatezip")
# Words printed on forms around the recipient block, beyond the reader's own cue vocabulary (S.VOCAB): generic
# header, prompt and tax-status words. Words a payee's name could be made of on its own are fine here: a name made
# ONLY of these words goes to review, which is the safe side.
HEADER_WORDS = """
name names legal registered registration business trade trading style brand shop doing as of for the a an in on to or
by if your you our please state provide enter give write print type tax taxes taxpayer status supplier vendor payee
payees recipient contractor creditor entity entities classification classify class kind category form forms details
detail information info section part line box field held where different applicable required optional office
reference ref number no id identification identifier code exemption exempt exempted withholding backup account
address street premises postal mail mailing house first second town city county locality region suburb province
state zip postcode post code country federal us irs national insurance personal company employer person who what
is are being paid payment payments receive receiving remit remittance new set setup up opening sheet profile
individual sole trader proprietor proprietorship owner self employed corporation corp incorporated limited
liability llc partnership partner firm trust estate deceased settlement election elected letter other organization
organisation structure legal status type
""".split()
OPTION_IN_VALUE = re.compile(r"(?i)\((individual|sole trader|sole proprietor\w*|self[- ]employed|c corp\w*|s corp\w*|"
                             r"trust|estate|partnership|llc|limited company)\b|\b(sole trader|sole proprietor\w*|"
                             r"self[- ]employed|individual|limited company|c corporation|s corporation|"
                             r"incorporated company|deceased estate|trust or estate|tax status|entity type)\b")
CSZ = re.compile(r"^[A-Za-z][A-Za-z .'\-]*,?\s+[A-Z]{2}\s+\d{5}(-\d{4})?$")
STREET = re.compile(r"(?i)^(\d{1,6}[A-Za-z]?\s+\S|p\.?\s?o\.?\s?box\s+\d|rr\s*\d|one |two )")


@lru_cache(maxsize=1)
def _vocab():
    return frozenset(w for w in set(S.VOCAB) | set(HEADER_WORDS) if len(w) >= 2)


def _coverage(letters):
    """Share of the letters covered by label words, best split (dynamic programming, longest words first)."""
    vocab = _vocab()
    n = len(letters)
    best = [0] * (n + 1)
    for i in range(1, n + 1):
        best[i] = best[i - 1]
        for L in range(2, min(16, i) + 1):
            if letters[i - L:i] in vocab:
                best[i] = max(best[i], best[i - L] + L)
    return best[n] / max(1, n)


def form_words(v):
    """v is made only of words printed on forms (spaces, case and punctuation ignored)."""
    letters = re.sub(r"[^a-z]", "", (v or "").lower())
    return len(letters) >= 4 and _coverage(letters) >= 0.85


def label_like(v):
    """Why v reads like printed form text, or None."""
    v = (v or "").strip()
    if not v:
        return None
    why = LG.label_text(v)
    if why:
        return why
    if form_words(v):
        return "made only of form words"
    if any(len(re.sub(r"[^A-Za-z]", "", t)) >= 16 for t in re.split(r"[\s\-/&]+", v)):
        return "words run together"
    if OPTION_IN_VALUE.search(v):
        return "holds tax-status wording"
    return None


def shape_problem(key, v):
    v = (v or "").strip()
    if not v:
        return None
    digs = sum(c.isdigit() for c in v)
    if key in ("name", "business"):
        if not re.search(r"[A-Za-z]{2}", v) or digs > 2 or len(v.split()) > 9 or v.endswith(":"):
            return "not shaped like a name"
    elif key == "address":
        if not STREET.match(v) or not re.search(r"[A-Za-z]{2}", v):
            return "not shaped like a street line"
    elif key == "citystatezip":
        if not CSZ.match(v):
            return "not shaped like 'City, ST 12345'"
    return None


def _comp(v):
    return re.sub(r"[^a-z0-9]", "", (v or "").lower())


def contradictions(model_read, rules_read):
    """Fields where the rules-only reading of the same page holds a different value. Blank on either side is no
    contradiction, and neither is a rules value that is itself printed form text; a page the rules do not read as a
    W-9 at all is one."""
    if rules_read is None or model_read is None:
        return []
    if rules_read.get("none"):
        return ["the rules reader did not read this page as a W-9"]
    out = []
    for k in FIELDS + ("classification",):
        a, b = _comp(model_read.get(k)), _comp(rules_read.get(k))
        if k in ("name", "business") and label_like(rules_read.get(k)):
            continue        # the rules took printed form text for this line: that says nothing about the recipient
        if a and b and a != b:
            out.append(f"{k}: model '{model_read.get(k)}' vs rules '{rules_read.get(k)}'")
    ta = model_read.get("ssn") or model_read.get("ein")
    tb = rules_read.get("ssn") or rules_read.get("ein")
    if ta and tb and ta != tb:
        out.append("TIN differs between the model and rules readings")
    return out


def problems(w9):
    """Everything that stops an automatic draft for this read W-9 (empty list: the recipient block passes)."""
    f = (w9 or {}).get("fields") or {}
    out = []
    for k in FIELDS:
        v = f.get(k) or ""
        why = (label_like(v) if k in ("name", "business") else None) or shape_problem(k, v)
        if why:
            out.append(f"{k} '{v[:40]}' {why}")
    sub = (w9 or {}).get("substitute") or {}
    out += contradictions(sub.get("model_read"), sub.get("rules_read"))
    return out
