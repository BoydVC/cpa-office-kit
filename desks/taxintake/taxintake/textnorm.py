"""Text helpers: squashing for label matching, fuzzy partial match, and value parsers that undo common OCR slips."""
import re
from difflib import SequenceMatcher

DASHES = "\u2010\u2011\u2012\u2013\u2014\u2212\u00b7\u2022~_"


def squash(s):
    s = (s or "").lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", s)


def partial_ratio(p, t):
    """Best similarity of p against any window of t of about p's length (p, t already squashed)."""
    if not p or not t:
        return 0.0
    if p in t:
        return 1.0
    n, m = len(p), len(t)
    if m <= n:
        return SequenceMatcher(None, p, t).ratio()
    best = 0.0
    step = max(1, n // 6)
    for i in range(0, m - n + 1, step):
        r = SequenceMatcher(None, p, t[i:i + n]).ratio()
        if r > best:
            best = r
    # last window
    best = max(best, SequenceMatcher(None, p, t[m - n:]).ratio())
    return best


def label_score(phrase_sq, token_sq):
    """How well a printed label phrase matches a token: fuzzy containment, discounted when the token is much longer
    than the phrase (a title or a sentence that merely mentions the words)."""
    if not token_sq:
        return 0.0
    r = partial_ratio(phrase_sq, token_sq)
    # a label that starts the token (optionally after a box number like '1' or 'box 1a') is not discounted
    head = re.sub(r"^(box)?\d{1,2}[a-e]?(?=[a-z])", "", token_sq)
    if len(phrase_sq) < 8:
        # short labels ('Payer', 'Lender') must be nearly the whole token
        if len(head) <= len(phrase_sq) + 3:
            return SequenceMatcher(None, phrase_sq, head).ratio()
        return min(r, 0.5)
    if len(head) >= len(phrase_sq) and SequenceMatcher(None, phrase_sq, head[:len(phrase_sq)]).ratio() >= 0.86:
        return max(r if len(token_sq) - len(phrase_sq) <= 6 else 0.0, SequenceMatcher(None, phrase_sq, head[:len(phrase_sq)]).ratio())
    extra = len(token_sq) - len(phrase_sq)
    if extra > 6:
        r *= min(1.0, ((len(phrase_sq) + 6) / len(token_sq)) ** 0.5)
    return r


_MONEY = re.compile(r"^\(?-?\$?\(?-?\s*[\d][\d,.\s]*\)?$")


def parse_money(s):
    """'$12,345.67' / '(1,234.00)' / '12.345.67' (OCR read the comma as a period) -> ('12345.67', fixes) or None.
    Plain integers without a separator are not money (box numbers, years)."""
    if s is None:
        return None
    raw = s.strip()
    fixes = 0
    if re.fullmatch(r"\$?\d{1,3}(?:,\d{3})+\s\d{2}", raw):
        # a fax lost the decimal point and left a gap: '158,854 24' (the comma groups show where the cents start)
        raw = raw[:raw.rfind(" ")] + "." + raw[raw.rfind(" ") + 1:]
        fixes += 1
    t = raw.replace(" ", "")
    # dotted leaders run into the value: '$.64,846.30.' or '.13,290.00.'
    t2 = re.sub(r"^(\$?)[.:·]+", r"\1", t).rstrip(".:·")
    if t2 != t and sum(c.isdigit() for c in t2) >= 3:
        t = t2
    # a dollar sign read as 'S' or '5' in front of a properly grouped amount: 'S128.798.23', '5128,798.23'
    m = re.fullmatch(r"(?:S|s|5(?=\d{3}[.,]\d{3}))(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})", t)
    if m and not re.fullmatch(r"\d{1,3}(?:,\d{3})*\.\d{2}", t):
        t = "$" + m.group(1)
        fixes += 1
    if re.search(r"[OoSlIB]", t) and re.fullmatch(r"[\d$,.()\-OoSlIB]+", t) and sum(c.isdigit() for c in t) >= 3:
        t2 = t.translate(str.maketrans({"O": "0", "o": "0", "S": "5", "l": "1", "I": "1", "B": "8"}))
        fixes += sum(1 for a, b in zip(t, t2) if a != b)
        t = t2
    if not _MONEY.match(t):
        return None
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.startswith("$-") or t.startswith("($")
    body = t.strip("()$-").replace("$", "")
    body = re.sub(r"[.,]{2,}", lambda m: m.group(0)[-1], body)
    if body.count("$"):
        return None
    m = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})*|\d+)[.,](\d{2})", body)
    if not m and len(re.findall(r"[.,]", body)) >= 2 and re.fullmatch(r"[\d.,]+[.,]\d{2}", body):
        # separators in the wrong places ('9,06.9.33'): the digits are right, the last two are cents
        digits = re.sub(r"[.,]", "", body)
        return (("-" if neg and int(digits) else "") + f"{int(digits[:-2])}.{digits[-2:]}"), fixes + 2
    if m:
        whole = re.sub(r"[.,]", "", m.group(1))
        seps = re.findall(r"[.,]", m.group(1))
        if seps and any(c == "." for c in seps):
            fixes += 1
        if body[-3] == ",":
            fixes += 1
        v = f"{int(whole)}.{m.group(2)}"
    else:
        m = re.fullmatch(r"\d{1,3}(?:,\d{3})+", body)
        if not m:
            return None
        v = f"{int(body.replace(',', ''))}.00"
    if neg and float(v) != 0:
        v = "-" + v
    return v, fixes


def norm_dashes(s):
    return "".join("-" if c in DASHES else c for c in s)


def parse_tin(s, want=None):
    """SSN 'ddd-dd-dddd', EIN 'dd-ddddddd' or a masked SSN 'XXX-XX-dddd' -> (value, fixes) or None."""
    if not s:
        return None
    t = norm_dashes(s.strip().rstrip(".,;:")).replace(" ", "-").replace(".", "-").replace(",", "-").replace("_", "-")
    t = t.translate(str.maketrans({"\u2605": "*", "\u2606": "*", "\u2731": "*", "\u2732": "*", "\u2217": "*", "\u273d": "*"}))
    t = re.sub(r"-+", "-", t)
    fixes = 0
    m = re.fullmatch(r"([*xX\u2022]{3})-?([*xX\u2022]{2})-?(\d{4})", t)
    if m:
        return f"XXX-XX-{m.group(3)}", 0
    m = re.fullmatch(r"[:;\"'`\u201c\u201d]*([^\x00-\x2f\x30-\x39A-WYZa-wyz]|[*xX\-]){2,9}?-?(\d{4})", t)
    if m and sum(c in "*xX\u2022" or ord(c) > 127 for c in t[:-4]) >= 2:
        return f"XXX-XX-{m.group(2)}", 1        # a masked SSN with its stars misread ('*\u706b\u706b*-9221', '***.**-8458')
    t2 = t.translate(str.maketrans({"O": "0", "o": "0", "S": "5", "l": "1", "I": "1"}))
    if t2 != t:
        fixes += 1
        t = t2
    m = re.fullmatch(r"(\d{3})-?(\d{2})-?(\d{4})", t)
    if m and (want != "ein" or "-" in t[:4]):
        if want == "ein" and re.fullmatch(r"\d{9}", t):
            return f"{t[:2]}-{t[2:]}", fixes + 1
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", fixes
    m = re.fullmatch(r"(\d{2})-?(\d{7})", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}", fixes
    return None


def find_inline_value(text):
    """'Taxpayer ID: XXX-XX-1234' or 'Wages ........ 52,340.17' -> (label part, value part) or None."""
    t = norm_dashes(text.strip())
    m = re.match(r"^(.*?[A-Za-z].*?)[\s:.\u2026\uff1a]*(\(?-?\$?\s?[\d][\d,.]*\d\)?|[*xX\u2022]{3}[-._]?[*xX\u2022]{2}[-._]?\d{4}|\d{3}-\d{2}-\d{4}|\d{2}-\d{7})\s*$", t)
    if not m:
        return None
    lab, val = m.group(1), m.group(2)
    if len(squash(lab)) < 3:
        return None
    return lab, val


def letters_ratio(s):
    s = s.strip()
    return sum(c.isalpha() for c in s) / max(1, len(s))


def name_key(s):
    return " ".join(re.sub(r"[^a-z ]", " ", (s or "").lower()).split())


def similar(a, b):
    return SequenceMatcher(None, name_key(a), name_key(b)).ratio()


LABEL_END = re.compile(r"\b(for|by|to|from|of|no|id|number|tin|ein|ssn)\.?\s*:?\s*$|\btaxpayer\b|\bprepared\b", re.I)


def not_name(s):
    """A sentence or a label line, not a name: more than six words, ends like a sentence, or ends with a word
    that introduces a value ('Prepared for', 'Issued by', 'Your taxpayer no.')."""
    s = s.strip()
    return len(s.split()) > 6 or (s.endswith(".") and len(s.split()) > 3) or bool(LABEL_END.search(s)) or \
        slash_label(s) or role_label(s) or bool(re.match(r"\W*caution\b", s, re.I)) or _dash_role(s)


def _dash_role(s):
    """'Company -Werkgever', 'Loan servicer-Hypotheekverstrekker': a role label joined by a dash to its second
    wording (OCR often drops the spaces). A hyphenated surname ('Vasquez-Hale') has no role word in either half."""
    parts = [p for p in re.split(r"\s*[-\u2013\u2014]\s*", s) if p.strip()]
    return len(parts) >= 2 and any(role_label(p) for p in parts)


# words that name a party's role on a form, never the party itself
ROLE_NOUNS = {"issuer", "recipient", "payer", "payee", "employer", "employee", "staff", "member", "company", "partner",
              "partnership", "borrower", "lender", "servicer", "loan", "homeowner", "insured", "covered", "person",
              "you", "worker", "trustee", "filer", "student", "beneficiary", "client", "customer", "taxpayer",
              "account", "holder", "owner", "institution", "agent", "sender", "contractor", "business", "plan",
              "sponsor", "enrollee", "shareholder", "investor", "provider", "insurer", "mortgagor", "mortgagee"}
ROLE_GLUE = {"from", "to", "for", "by", "of", "the", "your", "de", "del", "la", "le", "du", "a", "para", "por",
             "pour", "paid", "issued", "sent", "name", "names", "info", "information", "details", "s", "or",
             "and", "primary", "this", "statement", "record", "copy"}


def role_label(s):
    """Label text that names a role, not a party: 'From (issuer)', 'To (staff member)', 'Recipient', 'Paid to',
    'Payer's information'. Every word is a role word or glue, or the line is a short preposition / role word
    followed by a short lower-case parenthetical (OCR may join or garble it: 'From (loanservicer)')."""
    s = s.strip()
    words = re.findall(r"[A-Za-z\u00c0-\u00ff]+", s.lower())
    if not words or len(words) > 6:
        return False
    if all(w in ROLE_NOUNS or w in ROLE_GLUE for w in words) and any(w in ROLE_NOUNS for w in words):
        return True
    m = re.match(r"^([A-Za-z' ]{1,20})\(\s*([a-z][a-z ]{0,28})\s*\)\s*:?$", s)
    if m:
        outer = re.findall(r"[a-z]+", m.group(1).lower())
        return bool(outer) and all(w in ROLE_NOUNS or w in ROLE_GLUE for w in outer)
    return False


ROLE_PREFIX = re.compile(r"^\s*((?:[A-Za-z']+\s*){1,3}\(\s*[a-z][a-z ]{0,28}\)|(?:[A-Za-z']+\s*){1,4}:)\s*(\S.*)$")


def strip_role(s):
    """'From (issuer) Harbor Co' -> 'Harbor Co', 'Payer: Harbor Co' -> 'Harbor Co': a role label printed on the
    same line as the party's name is removed; text with no role label in front is returned unchanged."""
    m = ROLE_PREFIX.match(s or "")
    if m and role_label(m.group(1).rstrip(": ")):
        return m.group(2).strip()
    return s


SLASH = re.compile(r"[A-Za-z]{2,}\.?\s*/\s*[A-Za-z]{2,}")
# other joiners between two wordings of one label: a middle dot or bullet, a bar ('Income tax taken \u00b7 Impot retenu')
JOINER = re.compile(r"\s*[\u00b7\u2022|]\s*|\s+[-\u2013\u2014]\s*|\s*[-\u2013\u2014]\s+")


def slash_label(s):
    """'Paid by / Pagado por', 'Worker/Trabajador': two wordings joined by a slash (a bilingual form, or 'and/or'
    wording) is label text. Names are not written that way ('c/o' has one letter before the slash)."""
    return bool(SLASH.search(s))


def label_halves(s):
    """The parts of a label line printed in two wordings ('Income tax kept / Impuesto retenido'), each read on
    its own; [] when the line has no such slash."""
    if slash_label(s):
        parts = re.split(r"\s*/\s*", s)
    elif JOINER.search(s):
        parts = JOINER.split(s)
    else:
        return []
    parts = [p for p in parts if len(squash(p)) >= 3]
    return parts if len(parts) >= 2 else []
