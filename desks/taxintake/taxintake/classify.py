"""Which form is this? Evidence: the form's printed title, its form code, and how many of its box labels are on
the page. Pay stubs, cover letters and bills mention the same words in sentences, so evidence only counts from
short, label-like lines, and a form needs a title or code plus labels to win. Otherwise: OTHER."""
import re

from . import doctypes as DT
from .textnorm import label_halves, label_score, squash

TITLE_W, CODE_W, LABEL_W = 3.0, 2.0, 4.0
MIN_SCORE = 3.6


def _year_follows(s, j):
    """'w22025' is the code W2 then the tax year, not a longer number. OCR often reads the rule or bar between the
    code and the year as one stray '1', 'l' or 'i' ('k1|2025' -> 'k112025'): that still is the code then the year."""
    return bool(re.match(r"[1li|]?20[2-3]\d(?:(?!\d)|(?=[1li|][a-z]))", s[j:]))


CODE_WORDS = ("schedule", "form", "copyb")


def _code_prefix(pre):
    """The letters before a code are its word ('Schedule', 'Form'), possibly garbled by a fax ('Selecule')."""
    for w in CODE_WORDS:
        if pre == w or (len(w) >= 6 and len(pre) >= len(w) - 1 and label_score(w, pre[-len(w):]) >= 0.6):
            return True
    return False


TIN_RX = re.compile(r"(?<!\d)(\d{2}-\d{7}|\d{3}-\d{2}-\d{4}|[x*]{3}-[x*]{2}-\d{4})(?!\d)(?![1lI|][A-Za-z])|"
                    r"(?<!\d)(\d{2}-\d{7}|\d{3}-\d{2}-\d{4})(?=[1lI|][A-Za-z])", re.I)   # '|' read as 1
MONEY_RX = re.compile(r"(?<![\d.])\$?\(?-?\d{1,3}(,\d{3})*\.\d{2}\)?(?!\d)")


_CONF = {"1": "[1li|]", "i": "[il1|]", "l": "[li1|]", "0": "[0o]", "o": "[o0]"}


def _code_rx(cs):
    """A form code as a regex; long codes tolerate the OCR swaps 1/l/i and 0/o ('1099-DlV', 'l098')."""
    if len(cs) < 6:
        return re.compile(re.escape(cs))
    return re.compile("".join(_CONF.get(ch, re.escape(ch)) for ch in cs))


SUFFIXES = None


def _near_1099(raws):
    """A '1099-XXX' code whose suffix is one letter off exactly one known suffix ('1099-NEL' is 1099-NEC)."""
    global SUFFIXES
    if SUFFIXES is None:
        SUFFIXES = [t.code.split("-")[1].lower() for t in DT.TYPES if t.code.startswith("1099-")]
    hits = set()
    for raw in raws:
        for m in re.finditer(r"[1li|]\s?[0o]\s?9\s?9\s?-\s?([a-z0-9/|!$]{1,4}?)(?=[^a-z0-9/|!$]|$|[.:,;]?\s?[1li|]?\s?20[2-3]\d)", raw.lower()):
            suf = m.group(1)
            if suf in SUFFIXES:
                continue
            # digits and strokes OCR makes of letters inside the suffix: 'MI5C', 'D/V', 'D|V'
            suf = suf.translate(str.maketrans({"5": "s", "$": "s", "0": "o", "1": "i", "/": "i", "|": "i", "!": "i", "8": "b"}))
            if suf in SUFFIXES:
                hits.add("1099-" + suf.upper())
                continue
            if not suf.isalpha() or len(suf) < 3:
                continue          # a one-letter suffix is matched only exactly ('1099-8' read for '1099-B' above)
            near = [s for s in SUFFIXES if len(s) == len(suf) and sum(a != b for a, b in zip(s, suf)) == 1]
            if len(near) == 1:
                hits.add("1099-" + near[0].upper())
    return hits


W2_RATES = (0.062, 0.0145)


def _w2_arithmetic(raws):
    """Only a W-2 prints both social security tax (6.2% of its wages) and Medicare tax (1.45%) to the cent."""
    vals = set()
    for s in raws:
        for m in MONEY_RX.finditer(s.replace(" ", "")):
            try:
                vals.add(round(float(m.group(0).strip("$()").replace(",", "")), 2))
            except ValueError:
                pass
    big = [v for v in vals if v >= 1000]
    def fits(rate):
        return any(abs(round(w * rate, 2) - t) < 0.005 for w in big for t in vals if t > 0 and t != w)
    return all(fits(r) for r in W2_RATES)


def _form_like(pages):
    """A tax form carries a TIN or several amounts; a cover letter that names the form does not."""
    raw = [t["t"] for p in pages[:3] for t in p["tokens"]]
    tins = sum(1 for s in raw if TIN_RX.search(s))
    money = sum(1 for s in raw if MONEY_RX.search(s.replace(" ", "")))
    codes = {squash(c) for t in DT.TYPES for c in t.codes if len(squash(c)) >= 4}
    alone = any(squash(s) in codes for s in raw)        # the code on a line of its own, as forms print it
    return tins >= 1 or money >= 2 or (alone and money >= 1)


def _money_label_frac(t, toks_sq):
    fs = [f for f in t.fields if f.kind == "money"]
    if not fs:
        fs = list(t.fields)
    hit = 0
    for f in fs:
        best = 0.0
        for p in f.labels:
            ps = squash(p)
            for s in toks_sq:
                if len(s) > len(ps) + 26:
                    continue
                best = max(best, label_score(ps, s))
            if best >= 0.86:
                break
        hit += best >= 0.86
    return hit / len(fs)


CUES = {"1099-INT": r"interestearned|interestincome|interestpaid|interestyouearned",
        "1099-B": r"salesproceeds|grossproceeds|securitiessold|securitysold|proceedsfrombroker",
        "1099-NEC": r"nonemployee|contractorpay|contractorpaym",
        "1099-DIV": r"dividends?paid|ordinarydividend|totaldividend|qualifieddividend",
        "1098": r"mortgageinterest",
        "1099-MISC": r"rentspaid|rentsreceived|royalties",
        "1095-A": r"marketplace.{0,40}premium|enrollmentpremium",
        "1095-C": r"offerofcoverage|employerprovidedhealth",
        "K-1": r"partnersshare|shareofincome"}


def _content_cue(joined, raws):
    """No code or title could be read (an old fax), but the page carries a TIN and an amount and the words of
    exactly one form ('Interest earned', 'Sales proceeds'): that form, at a review-only confidence."""
    if not any(TIN_RX.search(s) for s in raws) or \
            not any(re.search(r"\d{1,3}(?:[.,]\d{3})*[.,]\d{2}(?!\d)", s.replace(" ", "")) for s in raws):
        return None      # amounts as an old fax prints them too ('2.075.44')
    hits = [t for t, rx in CUES.items() if re.search(rx, joined)]
    return hits[0] if len(hits) == 1 else None


def classify(pages):
    """(code, confidence 0-1, evidence dict)."""
    toks = []
    for i, p in enumerate(pages[:3]):
        toks += [squash(t["t"]) for t in p["tokens"]]
    raws = [t["t"] for p in pages[:3] for t in p["tokens"]]
    # each wording of a two-language line is also read on its own ('Amount realized \u00b7 Produit')
    toks += [squash(h) for r in raws for h in label_halves(r)]
    toks = [s for s in toks if s]
    scores, ev = {}, {}
    for t in DT.TYPES:
        title = 0.0
        for ph in t.titles:
            ps = squash(ph)
            for s in toks:
                if len(s) <= len(ps) + 22:
                    title = max(title, label_score(ps, s))
        code = 0.0
        for c in t.codes:
            cs = squash(c)
            rx = _code_rx(cs)
            for s in toks:
                # the code may be anywhere in a short token, or start a long one, or end a long one ('your w-2 for
                # the year 2025 w-2', a title banner read as one line)
                ms = list(rx.finditer(s))
                m = next((m for m in ms if len(s) <= len(cs) + 14 or m.start() == 0 or s[:m.start()] in ("form", "copyb")
                          or _code_prefix(s[:m.start()])
                          # 'year-end statement (form w-2) - 2025' read as one token: the word Form, the code, the year
                          or (s[:m.start()].endswith(("form", "copyb")) and _year_follows(s, m.end()))
                          or (len(cs) >= 3 and (m.start() == 0 or not s[m.start() - 1].isalpha()) and _year_follows(s, m.end()))
                          or (m.end() == len(s) and (m.start() == 0 or not s[m.start() - 1].isalpha() or s[m.start() - 4:m.start()].isdigit()))), None)
                if m:
                    s = s[:m.start()] + cs + s[m.end():]
                    # '1098' must not be read out of '10985...' or a 1099 code
                    i = s.find(cs)
                    after = s[i + len(cs):i + len(cs) + 1]
                    if cs.endswith(("1098", "w2", "k1")) and after.isdigit() and not _year_follows(s, i + len(cs)):
                        continue
                    code = 1.0
        if not code and t.code in _near_1099(raws):
            code = 0.9
        if not code and t.code.startswith("1099-"):
            # a fax garbles the digits of '1099' but rarely the letters: '1GR9-NEC', '199-NEc'
            suf = t.code.split("-")[1].lower()
            rxf = re.compile(r"([0-9a-z]{2,4})\s?-\s?" + suf + r"\b")
            for raw in raws:
                m = rxf.search(raw.lower())
                if m and (m.group(1).endswith("9") or re.fullmatch(r"[1li|][0o][0-9o]{2}", m.group(1))) and \
                        sum(ch.isdigit() for ch in m.group(1)) >= 2:
                    code = 0.9
                    break
        frac = _money_label_frac(t, toks)
        sc = TITLE_W * (title if title >= 0.8 else 0) + CODE_W * code + LABEL_W * frac
        scores[t.code] = round(sc, 3)
        ev[t.code] = {"title": round(title, 2), "code": code, "labels": round(frac, 2)}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, s1 = ranked[0]
    s2 = ranked[1][1] if len(ranked) > 1 else 0
    e = ev[best]
    strong = (e["title"] >= 0.8 or e["code"] >= 1) and (e["labels"] >= 0.3 or s1 - s2 >= 4.0)
    joined = "".join(toks)
    mentioned = {t.code for t in DT.TYPES if any(squash(c) in joined for c in t.codes if len(squash(c)) >= 4)}
    if any(re.match(r"^(form)?w2(20[2-3]\d)?$|^(form|schedule)?k1(1065|1120s|1041)?$", s) for s in toks):
        mentioned |= {"W2"}
    from .extract import is_lowres
    formish = _form_like(pages) or any(is_lowres(p) for p in pages[:1])
    if e["code"] and s1 < MIN_SCORE and s2 <= 0.5 and len(mentioned - {best}) == 0 and formish:
        # only the form code was readable (a fax): take it, but send the type to review
        return best, 0.55, {"scores": scores, "best": best}
    if s1 < MIN_SCORE or not strong:
        # A form code printed on a label-like line, with box wording we do not know: still that form, to review.
        # Never a sure "not a form" while form-code text is on the page.
        coded = sorted((t for t in ev if ev[t]["code"]), key=lambda t: -scores[t])
        # a letter that names forms in its sentences ('this package may include Form 1099-DIV, Form 1099-INT') is
        # not one of them: the code must stand on a short line, or the page must carry a TIN or amounts
        allc = [squash(c) for t in DT.TYPES for c in t.codes if len(squash(c)) >= 4]
        code_line = any(len(r.split()) <= 6 and (any(c in squash(r) for c in allc) or re.search(r"\d9\s?-\s?[a-z]{1,4}\b", r.lower()))
                        for r in raws)
        if coded and formish and (_form_like(pages) or code_line):
            c = coded[0]
            alt = len(coded) > 1 and scores[coded[1]] >= scores[c] - 0.5
            return c, (0.45 if alt else 0.55), {"scores": scores, "best": c, "why": "form code readable, labels unfamiliar"}
        stub = re.search(r"payperiod|netpay|paydate|ytd|yeartodate|earningsstatement|paystub|checkno|hours", "".join(toks))
        if formish and not stub and _w2_arithmetic(raws) and not mentioned - {"W2"}:
            return "W2", 0.55, {"scores": scores, "best": "W2", "why": "social security and Medicare tax fit the wages (W-2 arithmetic)"}
        cue = _content_cue(joined, raws) if formish and not stub else None
        if cue:
            return cue, 0.5, {"scores": scores, "best": cue, "why": "no code or title readable; the page's TIN, amounts and words fit this form"}
        conf = 0.9 if s1 < 2.5 else 0.6
        if mentioned or _form_like(pages) or any(_form_like([p]) for p in pages[1:4]):
            conf = min(conf, 0.6)      # a code named, or a page carrying TINs/amounts: not sure it is no form
        if len(pages) > 1:
            # a cover sheet, letter or transmission page in front of the form: read the pages after it on their own
            for k in range(1, min(len(pages), 4)):
                c2, conf2, ev2 = classify(pages[k:])
                if c2 != DT.OTHER:
                    ev2 = dict(ev2, why=f"form found from page {k + 1} on (a cover page in front)")
                    return c2, round(min(conf2, 0.7), 3), ev2
        return DT.OTHER, conf, {"scores": scores, "best": best}
    margin = s1 - s2
    conf = max(0.5, min(0.995, 0.6 + 0.12 * margin + 0.05 * (s1 - MIN_SCORE)))
    return best, round(conf, 3), {"scores": scores, "best": best}
