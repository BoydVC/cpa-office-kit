"""Substitute Form W-9s: a vendor's or requester's own layout instead of the official form.

The Instructions for the Requester of Form W-9 (Rev. March 2024, p. 2, "Substitute Form W-9") allow a substitute
whose content is substantially similar to the official form, provided it carries the payee's name and TIN and the
certifications under penalties of perjury. The reader here does not line the page up with the official form. It
finds printed labels by their words (name, business name, address, TIN, classification and so on) and takes the
value written beside or under each one. It also reports whether the certification wording is present; a substitute
without it is held, never relied on.
"""
import math
import re

import numpy as np

from . import certmean as CM
from . import labelmodel as LM

OPT_COMPACT = {"llc": r"limitedliability|llc", "individual": r"individual|soleproprietor", "c_corp": r"ccorp|corporationc$",
               "s_corp": r"scorp", "partnership": r"partnership", "trust": r"trust|estate", "other": r"other"}
FUZZY = [("tin", "taxpayeridentificationnumber"), ("ein", "employeridentificationnumber"),
         ("ssn", "socialsecuritynumber"), ("exempt_code", "exemptpayeecode"), ("citystatezip", "citystateandzip"),
         ("citystatezip", "citystatezip"), ("name", "nameasshownonyourincometaxreturn"),
         ("address", "addressnumberstreetandaptorsuiteno")]
OPTIONS = [
    ("llc", r"(limited|ltd\.?) liability|llc\b|l\.? ?l\.? ?c\b"),
    ("individual", r"individual|sole proprietor|single.member,? individual|sole owner|just me|me,? personally"),
    ("c_corp", r"c ?-? ?corp|corp(oration)?\.? ?(\(c\)|- ?c\b|type c\b|c\b)"),
    ("s_corp", r"s ?-? ?corp|corp(oration)?\.? ?(\(s\)|- ?s\b|type s\b|s\b)"),
    ("partnership", r"((general|limited|general or limited) )?partnership"),
    ("trust", r"trust|estate"),
    ("other", r"other\b"),
]
MARKS = ("[x]", "[X]", "(x)", "(X)", "☒", "☑", "✔", "✓", "■", "x ", "X ")
NUMBERING = re.compile(r"^\s*(line\s*)?(\d{1,2}[a-z]?|[a-z])[.)]?\s+(?=[A-Za-z])", re.I)


def _clean(t):
    return re.sub(r"\s+", " ", (t or "").strip())


# ---------------------------------------------------------------- labels by meaning
# A label is recognized by what it is about, not by one phrasing: the text is normalized (numbering, hints and
# punctuation dropped, abbreviations spelled out), then checked for the ideas each field is made of, in an order that
# settles overlaps ('Taxpayer name' is a name; 'TIN (SSN or EIN)' is a TIN; 'Exempt payee code' is not a payee).
ABBR = [(r"\bsoc\b", "social"), (r"\bsec\b", "security"), (r"\b(no|num|nbr|nr)\b", "number"),
        (r"\bi d\b", "identification"), (r"\bid\b", "identification"), (r"\bfed\b", "federal"),
        (r"\baddr\b", "address"), (r"\borg\b", "organization"), (r"\bss\b", "social security"),
        (r"\bd b a\b", "doing business as"), (r"\bdba\b", "doing business as"), (r"\btradename\b", "trade name"),
        (r"\bprop\b", "proprietor"), (r"\bl l c\b", "llc"), (r"\b(tel|ph)\b", "phone"), (r"\bzipcode\b", "zip code"),
        (r"\btaxpayer i\b", "taxpayer identification"),
        # round 8: terse ERP / screen abbreviations
        (r"\bnm\b", "name"), (r"\b(tx)\b", "tax"), (r"\b(cls|clss|clsf|classif|class)\b", "classification"),
        (r"\bident\b", "identification"), (r"\b(lgl)\b", "legal"), (r"\b(recip|rcpt)\b", "recipient"),
        (r"\b(pye|pyee)\b", "payee"), (r"\b(biz|bus)\b", "business"), (r"\b(twn)\b", "town"),
        (r"\b(cd)\b", "code"), (r"\b(indiv)\b", "individual")]
TITLE = re.compile(r"\b(request|certification|(?<!legal )(?<!business )(?<!entity )(?<!organization )(?<!company )form|w 9|w9|substitute|equivalent|profile|setup|set up|questionnaire|"
                   r"in lieu)\b")
HINT = re.compile(r"\((required|optional|please print|print clearly|print|see instructions|if any|if applicable)\)|"
                  r"\s?[-*]\s*required\b|\s\*+\s*$|\*", re.I)
ACRONYMS = ("tin", "st")            # round 10: 'Ssn', 'Ein' in title case are still the acronyms (never words)
CUES = [
    ("sign", r"\b(signature|sign here|signed)\b|^date( signed)?$|^date$"),
    ("contact", r"\b(phone|telephone|email|e mail|fax number|contact|website|web site)\b"),
    ("fatca_code", r"\bfatca\b"),
    ("account", r"\baccount numbers?\b"),
    ("requester", r"\brequester\b"),
    ("exempt_code", r"\bexempt(ion)?\b.*\b(payee|code|backup)\b|\b(payee|backup)\b.*\bexempt(ion)?\b"),
    ("llc_code", r"\b(llc|limited liability)\b.*\b(code|classification|class|taxed|tax|enter c|c s (or )?p)\b|"
                 r"\b(for|if) (an )?(llc|limited liability)|\bllc (letter|type)\b"),
]
BUSINESS_STRONG = (r"\b(doing business|trade name|trading as|assumed|fictitious|operating name|brand|store name|"
                   r"alternate|other name|disregarded|if different|if other than|different from|trading|trade under|"
                   r"trade as|shop name|shop|storefront|advertise|advertised|advertising|another name|alias|aka|"
                   r"operating as|operates as|goes by|known as)\b")
BUSINESS_WEAK = r"\b(business name|company name|name of business|name of company)\b"
NAME_INTENT = (r"\b(who (are|is) (we|being|getting) pa\w*|being paid|to be paid|getting paid|receiving (the )?payments?|"
               r"party (being )?paid|person (being )?paid|whose name|who (do|will|should) we pay|"
               r"as (shown |it appears |filed )?on (your )?(income )?tax return)\b")
NAME_LEGAL = r"\b(legal|registered|irs|tax return|individual|payee|taxpayer|owner|person)\b"
SSN_RX = r"\b(social security|ssn)\b"
EIN_RX = r"\b(employer identification|ein|fein|federal employer)\b"
TIN_RX = (r"\b(taxpayer (identification|number)|tax identification|tin|tax number|tax no|federal (tax |taxpayer )?identification|federal taxpayer|"
          r"taxpayer identification)\b")
CSZ_RX = r"\b(city|town|municipality|locality|zip|postal code|post code)\b"
CLS_RX = (r"\b(classification|structure|entity type|type of (entity|business|organization|ownership)|"
          r"organization type|ownership type|tax status|tax treatment|organized as|kind of entity|business type|"
          r"tax entity|check one|entity|file with the irs|files? with (the )?irs|filing status|how (you|do you|does \w+) file|tax type|type of tax|entity tax|irs entity|form of (business|organization)|describes? you|best describes|organized|organised)\b|"
          r"^entity$|^type$")
ADDR_RX = (r"\b(address|street|mailing|remit|suite|apt)\b|\breceive (your )?mail\b|\bwhere\b.*\b(mail|send|reach)\b|"
           r"\b1099 (go|be sent|be mailed)\b")
VOCAB = sorted(set(re.findall(r"[a-z]{3,}", re.sub(r"\\[bdsw]", " ", " ".join(
    [rx for _, rx in CUES] + [BUSINESS_STRONG, BUSINESS_WEAK, NAME_INTENT, NAME_LEGAL, SSN_RX, EIN_RX, TIN_RX, CSZ_RX, CLS_RX,
     ADDR_RX])))) | {"name", "number", "code", "state", "and", "your", "income", "return", "shown", "payee", "vendor",
                    "supplier", "contractor", "recipient", "print", "full"})


FIX_TO = None   # set below VOCAB: label words a slip may be corrected to (not 'signed': 'Design' is a word)
STOP = {"and", "your", "number", "code", "state", "shown", "return", "income", "full", "print"}


FIX_TO = [w for w in VOCAB if len(w) >= 4 and not w.startswith("sign") and
          w not in ("mail", "web", "site", "contact", "than", "other")]


def _norm_label(head):
    """'3) SOC. SEC. #  (required)' -> 'social security number'."""
    t = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", head)      # OCR glue: 'NamePerTaxFiling'
    t = HINT.sub(" ", t)
    t = re.sub(r"^\s*(line\s*\d+[a-z]?\s*[:.)-]?|\d{1,2}[a-z]?\s*[.)]|[a-z]\))\s*", "", t, flags=re.I)
    t = t.replace("#", " number ").replace("&", " and ").replace("+4", "")
    words = re.findall(r"[A-Za-z0-9]+", t)
    # short acronyms count only in capitals, so a business called 'Tin Roof Works' is not a TIN label
    snake = bool(re.search(r"[a-z]_[a-z]", head))        # 'ssn_individual': a field identifier, acronyms count
    words = [w.lower() if (w.lower() not in ACRONYMS or w.isupper() or snake) else w.lower() + "_" for w in words]
    t = " ".join(words)
    for rx, rep in ABBR:
        t = re.sub(rx, rep, t)
    return re.sub(r"\s+", " ", t).strip()


def classify_label(lab):
    """Normalized label text -> field key, or None."""
    if not lab or TITLE.search(lab):
        return None
    for key, rx in CUES:
        if re.search(rx, lab):
            return key
    has_name = re.search(r"\bnames?\b", lab) or re.search(NAME_INTENT, lab)
    strong = re.search(BUSINESS_STRONG, lab)
    weak = re.search(BUSINESS_WEAK, lab) and not re.search(r"\b(legal|registered|irs|tax return)\b", lab)
    if strong or weak:
        return "business"
    if has_name:
        return "name"
    s, e = re.search(SSN_RX, lab), re.search(EIN_RX, lab)
    if s and e:
        return "tin"
    if s:
        return "ssn"
    if e:
        return "ein"
    if re.search(TIN_RX, lab):
        return "tin"
    if re.search(CSZ_RX, lab):
        return "citystatezip"
    if re.search(CLS_RX, lab):
        return "classification"
    if re.search(ADDR_RX, lab):
        return "address"
    if re.fullmatch(r"(full )?(payee|vendor|supplier|contractor|recipient)( legal)?", lab):
        return "name"
    return None


_SEG = []


def _seg_words():
    """Label words plus the common-word list, for splitting run-together capitals ('NAMEOFPERSONORCOMPANYPAID')."""
    if not _SEG:
        from . import spell
        _SEG.extend(sorted(set(VOCAB) | {"of", "or", "as", "id", "if", "no", "to", "per", "the", "for", "line",
                                         "paid", "person", "from"} |
                           {w for w in spell.base_lexicon() if 2 <= len(w) <= 14 and w.isalpha()}))
    return _SEG


def _segment_words(comp):
    """'exemptpayeecode' -> 'exempt payee code' when it splits wholly into label words, else ''."""
    best = {0: []}
    words = _seg_words()
    for i in range(len(comp)):
        if i not in best:
            continue
        for w in words:
            if comp.startswith(w, i) and (i + len(w) not in best or len(best[i]) + 1 < len(best[i + len(w)])):
                best[i + len(w)] = best[i] + [w]
    return " ".join(best[len(comp)]) if len(comp) in best else ""


STREET_VALUE = re.compile(r"(?i)^\s*\d{1,5}\s+\S.*(\b(st|street|rd|road|ave|avenue|ln|lane|dr|drive|ct|court|way|blvd|"
                          r"pl|place|ter|terrace|row|walk|cir|circle|pkwy|hwy)\.?\s*$|\b(ste|suite|apt|unit)\.?\s*#?\s*\d)")


def _valueish(head):
    """A filled-in answer rather than a printed label: starts with a number, holds a ZIP, ends with an entity suffix,
    or is a classification option."""
    h = head.strip()
    return bool(re.match(r"^\d", h) or re.search(r"\b\d{5}\b", h) or
                re.search(r"(?i)\b(llc|l\.l\.c\.|inc|corp|co|ltd|llp|lp|pllc|p\.?c|trust|estate|partners)\.?\s*$", h) or
                _option_of(h)[0])


CHECK_HEADING = re.compile(r"(?i)check\s*(the|one|only|a|any|all)?\s*(box|one|that)|select\s*(tax|one|the|your|status|class|box|kind)|\bone\s*only\b|"
                           r"\bmark\s*(one|the)\b")


def _model_labelish(text):
    """Printed form text, by the model, never taken as a label's value: a label it leans toward below the threshold
    ('Item3-Entityform' at 0.69) or a heading it is sure of. Value-looking lines are exempt."""
    t = _clean(text)
    h = t.partition(":")[0].strip() if ":" in t else t
    if CHECK_HEADING.search(h) and not _option_rules(h):
        return True                                       # 'Sec.3 Check the box that fits': an instruction, not a value
    lm = LM.lookup(h)
    if lm is None or _valueish(h):
        return False
    # a field label at >= 0.5, or a heading / certification line the model is sure of ('ENTITY FORM' as a title)
    # name / business guesses are left out: real names and trade names look like them ('Bellweather Tile Works' 0.52)
    return bool((lm[0] and lm[0] not in ("name", "business") and lm[1] >= 0.5) or (len(lm) > 2 and lm[2] in ("title", "cert") and lm[1] >= 0.8))


def _refine(fld, lab):
    """The model's coarse class, made exact by the rules: SSN / EIN / TIN; an LLC letter apart from the classification."""
    if fld == "tin":
        s_, e_ = re.search(SSN_RX, lab), re.search(EIN_RX, lab)
        return "tin" if (s_ and e_) or not (s_ or e_) else ("ssn" if s_ else "ein")
    if fld == "classification" and (classify_label(lab) == "llc_code" or
                                    re.search(r"\bllc\b.*\b(letter|code|election|c s (or )?p)\b|\bc s (or )?p\b", lab)):
        return "llc_code"
    return fld


def _label_of(text):
    """(key, value-after-colon) when the text is a printed label, else (None, None)."""
    t = _clean(text)
    t = re.sub(r"^\s*(line\s*\d+[a-z]?\s*[:.)-]\s*)", "", t, flags=re.I)        # 'Line 3: Tax ID' keeps its colon
    head, sep, rest = t.partition(":")
    if not head.strip() or re.match(r"^\s*\d{3}", head):
        return None, None
    if not sep and STREET_VALUE.search(head):
        return None, None                                    # '44 Q Street', '8 Elm Ct Ste 2': a filled-in street
    words = len(head.split())
    digits = len(re.findall(r"\d", re.sub(r"(?i)1099|\bw-?9\b", "", head)))
    if words > 12 or (not sep and words > 10) or (not sep and digits >= 3):
        return None, None
    lab = _norm_label(head)
    lm = LM.lookup(head)
    if lm is not None:
        fld, p, _ = lm
        # a line that looks like a filled-in value never becomes a label on the model's word alone
        if p >= LM.THRESH and not (fld and not sep and _valueish(head)):
            if fld:
                mk = _refine(fld, lab)
                with LM.rules_only():
                    rk = _label_of(text)[0]
                tins = ("ssn", "ein", "tin")
                if rk and rk != "sign" and rk != mk and not (rk in tins and mk in tins):
                    return rk, (_clean(rest) if sep else "")   # round 8: an explicit rule match wins a disagreement
                return mk, (_clean(rest) if sep else "")
            return None, None
    if PROSE.search(head) and words > 6 and not re.search(r"(?i)^\W*(signature|sign)", head):
        return None, None
    if TITLE.search(lab):
        return None, None                                    # a form title, not a field ('Request for Taxpayer ID ...')
    key = classify_label(lab)
    # without a colon a label is made mostly of label words: 'Main Street Bakery' in a box is a value. Round 10: an
    # SSN/EIN acronym in a short line is a label on its own ('COMPANY EIN (9 DIGITS)', 'ssn (persons only)')
    if key and (sep or _label_share(lab) >= 0.5 or
                (key in ("ssn", "ein", "tin") and re.search(r"\b(ssn|ein|fein|itin)\b", lab) and len(lab.split()) <= 6)):
        return key, (_clean(rest) if sep else "")
    # OCR drops the spaces in small print ('Exemptpayeecode', 'Mailingaddress line') or slips letters ('Payce namc')
    import difflib
    if sep:
        parts = [(_segment_words(w) or w) if len(w) >= 8 and w not in VOCAB else w for w in lab.split()]
        lab_s = " ".join(parts)
        if lab_s != lab and classify_label(lab_s):
            return classify_label(lab_s), _clean(rest)
    comp = re.sub(r"[^a-z]", "", lab)
    if " " not in lab.strip() and len(comp) >= 8:
        seg = _segment_words(comp)
        if seg and classify_label(seg):
            return classify_label(seg), (_clean(rest) if sep else "")
    if len(lab.split()) <= 9 and not re.search(r"\d{3}", t):
        fixed = []
        for wd in lab.split():
            w2 = wd.translate(str.maketrans("0158", "oisb")) if re.search(r"[a-z]", wd) else wd
            if w2 in VOCAB or len(w2) < 3:
                fixed.append(w2)
                continue
            near = difflib.get_close_matches(w2, FIX_TO, n=1, cutoff=0.7 if sep else 0.74)
            fixed.append(near[0] if near else w2)
        lab2 = " ".join(fixed)
        # a corrected label needs a colon after it or two content label words, one of them read without a slip,
        # so a name like 'Nan Dee' stays a name and prose like 'to be issued to me; and' stays prose
        content = [w for w in fixed if w in VOCAB and w not in STOP]
        kept = [w for w in lab.split() if w in VOCAB and w not in STOP]
        if lab2 != lab and ((sep and (kept or _label_share(lab2) >= 0.75)) or (len(content) >= 2 and kept)):
            k2 = classify_label(lab2)
            if k2:
                return k2, (_clean(rest) if sep else "")
    for key, phrase in FUZZY:
        need = 0.86 if len(phrase) < 20 else 0.72               # long printed phrases survive more slips
        head_c = comp[:int(len(phrase) * 1.15) + 1]
        if len(comp) >= len(phrase) - 2 and difflib.SequenceMatcher(None, head_c, phrase).ratio() >= need:
            return key, (_clean(rest) if sep else "")
    return None, None


# whole option phrases first, so the words inside one ('Trust or estate', 'General or limited partnership',
# 'Individual/sole proprietor') never start a second option
OPT_START = re.compile(r"(?i)(trust ?(or |/) ?estate|estate ?(or |/) ?trust|(general or limited |general |limited )?"
                       r"partnership(/llp| \(incl\. llp\))?|individual ?/ ?sole prop\w*|single.member,? individual|"
                       r"individual|sole proprietor\w*|[cs] ?-? ?corp(oration)?\.?|corp(oration)?\.? ?(\([cs]\)|- ?[cs]\b)|"
                       r"trust|estate|limited liability|\bllc\b|l\.l\.c\.|other\b)")


def split_options(segs):
    """'Individual/sole proprietor C corporation S corporation' read as one piece: one piece per option."""
    out = []
    for sg in segs:
        t = sg[0]
        starts = [m.start() for m in OPT_START.finditer(t)]
        # 'sole proprietor' belongs to 'Individual/'; 'trust' starts 'Trust/estate'
        starts = [p for p in starts if not re.match(r"(?i)sole", t[p:]) or not re.search(r"(?i)individual\W*$", t[:p])]
        if len(starts) < 2 or len(t.split()) > 24:
            out.append(sg)
            continue
        # a field line that merely contains option words ('Legal Entity Or Individual Name: Featherstone Family
        # Trust') is not a row of options: split only when what comes before the first option is a mark, nothing,
        # or a classification label
        head = re.sub(r"[\[\]()☐☒☑✔✓■_xX\s:.-]", "", t[:starts[0]])
        lab_head, colon, _ = t.partition(":")
        whole = _label_of(lab_head + ":")[0] if colon else None
        if (whole and whole != "classification") or \
                (head and _label_of(t[:starts[0]].rstrip() + ":")[0] not in ("classification",)):
            out.append(sg)
            continue
        cuts = [0] + starts[1:] + [len(t)]
        b = sg[1]
        for a, z in zip(cuts, cuts[1:]):
            piece = t[a:z].strip()
            if not piece:
                continue
            xa = b[0] + (b[2] - b[0]) * a / len(t)
            xz = b[0] + (b[2] - b[0]) * z / len(t)
            rest = list(sg[2:])
            if len(sg) > 3:                       # the image box too, following the line's slope
                ib = sg[3]
                slope = ib[4] if len(ib) > 4 else 0.0
                x0n = ib[0] + (ib[2] - ib[0]) * a / len(t)
                x1n = ib[0] + (ib[2] - ib[0]) * z / len(t)
                dy = ((x0n + x1n) / 2 - (ib[0] + ib[2]) / 2) * slope
                rest[1] = (x0n, ib[1] + dy, x1n, ib[3] + dy, slope)
            out.append((piece, (xa, b[1], xz, b[3])) + tuple(rest))
    return out


def split_merged(segs):
    """OCR sometimes reads two label/value pairs as one piece ('City/State/ZIP: Towson, MD 21204 Taxpayer
    Identification Number (TIN) 98 ...'). Split such a piece where a second label starts."""
    out = []
    for sg in segs:
        t = sg[0]
        cut = None
        if ":" in t[:60]:
            for m in re.finditer(r"(?<=\s)(?=[A-Z])", t):
                if m.start() > t.index(":") + 3:
                    k, _ = _label_of(t[m.start():])
                    if k in ("tin", "ssn", "ein", "citystatezip", "address", "name", "business", "exempt_code",
                             "classification"):
                        cut = m.start()
                        break
        if cut is None:
            out.append(sg)
            continue
        b = sg[1]
        f = cut / max(1, len(t))
        xm = b[0] + (b[2] - b[0]) * f
        out.append((t[:cut].strip(), (b[0], b[1], xm, b[3])) + tuple(sg[2:]))
        out.append((t[cut:].strip(), (xm, b[1], b[2], b[3])) + tuple(sg[2:]))
    return out


COMMA_ENTITY_END = re.compile(r"(?i),\s*(inc|llc|l\.l\.c|corp|corporation|co|ltd|lp|llp|pc|pllc|plc)\.?$")


def _option_of(text, promote=False):
    """(classification key or None, had a box: True / False / None). The model decides when sure, but it may turn an
    unboxed line the rules do not see as an option into one only when promote is set (the check-one list scan), so a
    name like 'Foxhollow Framing Corp.' stays a value for the name label."""
    t = _clean(text)
    mark = None
    for m in MARKS:
        if t.startswith(m):
            mark, t = True, t[len(m):].strip()
            break
    if re.match(r"^\[\s?\]|^\(\s?\)|^☐", t):
        mark, t = False, re.sub(r"^\[\s?\]|^\(\s?\)|^☐", "", t).strip()
    elif mark is None and re.match(r"^\[\s?[JjIl1|]?\s?\]?\s*(?=[A-Za-z])", t):
        mark, t = False, re.sub(r"^\[\s?[JjIl1|]?\s?\]?\s*", "", t).strip()   # OCR box: '[ J Limited liability
    rk = _option_rules(t) or (_option_loose(t) if promote == "loose" else None) or _option_written(t)
    lo = LM.option_lookup(t)
    if lo is not None and lo[1] >= LM.THRESH:      # the model, when sure (round 7); otherwise the rules below
        if lo[0] and (rk or mark is not None or promote):
            return lo[0], mark
        if not lo[0] and mark is None:
            return None, None                       # sure it is not a taxpayer-kind choice
    return (rk, mark) if rk else (None, None)


# round 10: an option worded in plain language ('Corporation filing as S', 'One person, no company', 'Firm owned by
# partners'). Matched anywhere in the line, so only in the check-one scan (promote) and never for a line already used
# as a value; a name like 'Foxhollow Framing Corp.' has no C/S status and 'Smith & Jones Partners' is a used value.
LOOSE = [
    ("s_corp", r"\bcorp(oration)?\b.*(\b(filing|files|taxed|treated) as (an? )?s\b|\bs[- ](status|election|type)\b|\(s\)|"
               r"\bs election\b|\bsubchapter s\b)|\bs[- ](type|status) corp"),
    ("c_corp", r"\bcorp(oration)?\b.*(\b(filing|files|taxed|treated) as (an? )?c\b|\bc[- ](status|type)\b|\(c\)|"
               r"\b(taxed|filing) c\b)|\bc[- ](type|status) corp|\b(regular|standard|ordinary) (c[- ])?corp"),
    ("llc", r"\bllc\b|limited liability"),
    ("individual", r"\b(one|single)[- ]person\b|\bperson (working )?alone\b|\bsole prop|\bself[- ]employed\b|"
                   r"\bindividual\b|\bno company\b"),
    ("partnership", r"\bpartners(hip)?\b"),
    ("trust", r"\btrust\b|\bestate\b|\bfiduciary\b"),
]


def _option_written(t):
    """An explicit written class in a language already seen on scored passes (desk1099/classlex.py)."""
    from . import classlex as CL
    return CL.written_class(t)[0]


def _option_loose(t):
    low = _clean(t).lower()
    if not low or low[0] in "([" or len(low.split()) > 12 or re.search(r"\d{3}", low):   # '(estate)': a tail, not an option
        return None
    for key, rx in LOOSE:
        if re.search(rx, low):
            return key
    return None


def _option_rules(t):
    low = t.lower()
    if len(low.split()) > 16 or low.lstrip().startswith("("):        # '(estate)': the tail of an option, not one
        return None
    comp = re.sub(r"[^a-z]", "", low)
    for key, rx in OPTIONS:
        # an option starts with its class word ('Trust/estate'), so 'Kowalczyk Family Trust' is a name, not an option
        if re.match(r"\W*(" + rx + ")", low) or re.match(OPT_COMPACT[key], comp):
            return key
    return None


# ---------------------------------------------------------------- segments
LEADERS = re.compile(r"(?:\s*[.\u00b7\u2026_\u2024\u2027]\s*){4,}")     # dot leaders: '. . . .', '....', '____', '……'


def split_leaders(segs):
    """A label followed by dot leaders (and maybe its value) is one run of text: split it at the leaders, so the
    label reads as a label and the value as a value. Boxes are cut in proportion to the characters."""
    out = []
    for seg in segs:
        text, b = seg[0], seg[1]
        if not LEADERS.search(text):
            out.append(seg)
            continue
        n = max(1, len(text))
        pos = 0
        for m in list(LEADERS.finditer(text)) + [None]:
            end = m.start() if m else len(text)
            piece = text[pos:end].strip()
            if piece:
                a, z = pos / n, end / n
                nb = (b[0] + (b[2] - b[0]) * a, b[1], b[0] + (b[2] - b[0]) * z, b[3])
                rest = list(seg[2:])
                if len(seg) > 3:
                    ib = seg[3]
                    rest[1] = (ib[0] + (ib[2] - ib[0]) * a, ib[1], ib[0] + (ib[2] - ib[0]) * z, ib[3]) + tuple(ib[4:])
                out.append((piece, nb) + tuple(rest))
            if m:
                pos = m.end()
    return out


def segments_from_words(words):
    """pdftotext words [(text, (x0, top, x1, bottom))] -> line segments split at wide gaps."""
    ws = sorted(words, key=lambda w: ((w[1][1] + w[1][3]) / 2, w[1][0]))
    lines = []
    for t, b in ws:
        h = b[3] - b[1]
        cy = (b[1] + b[3]) / 2
        for ln in lines:
            if abs(ln["cy"] - cy) < 0.45 * max(h, ln["h"]):
                ln["w"].append((t, b))
                break
        else:
            lines.append({"cy": cy, "h": h, "w": [(t, b)]})
    segs = []
    for ln in lines:
        cur = None
        for t, b in sorted(ln["w"], key=lambda w: w[1][0]):
            h = b[3] - b[1]
            if cur and b[0] - cur[1][2] <= 1.1 * h:
                cur = (cur[0] + " " + t, (cur[1][0], min(cur[1][1], b[1]), b[2], max(cur[1][3], b[3])), 0.995)
            else:
                if cur:
                    segs.append(cur)
                cur = (t, b, 0.995)
        if cur:
            segs.append(cur)
    return split_leaders(segs)


def segments_from_ocr(lines):
    """OCR lines -> (text, deskewed box, score) plus the angle used."""
    angs = []
    for text, score, box, quad in lines:
        (x0, y0), (x1, y1) = quad[0], quad[1]
        if math.hypot(x1 - x0, y1 - y0) > 3 * max(1.0, box[3] - box[1]) * 0.5:
            angs.append(math.atan2(y1 - y0, x1 - x0))
    a = float(np.median(angs)) if angs else 0.0
    ca, sa = math.cos(-a), math.sin(-a)
    segs = []
    for text, score, box, quad in lines:
        q = np.array(quad, dtype=float)
        w = float(np.hypot(*(q[1] - q[0])))
        h = float(np.hypot(*(q[3] - q[0])))
        cx, cy = q.mean(axis=0)
        rx, ry = cx * ca - cy * sa, cx * sa + cy * ca
        # image box: the text's own size around its centre (not the bounding box of a tilted line), and the slope
        ib = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, math.tan(a))
        segs.append((text, (rx - w / 2, ry - h / 2, rx + w / 2, ry + h / 2), float(score), ib))
    return split_leaders(segs), a


SMALL = {"of", "or", "as", "if", "the", "a", "an", "any", "to", "for", "on", "per", "from", "s", "c", "p"}
SUFFIX = {"llc", "inc", "co", "corp", "company", "ltd", "pllc", "llp", "lp", "pc", "pa"}     # part of a name


def _label_share(lab):
    """Share of the words that are label words: 'kind of entity' 1.0, 'main street bakery' 0.33."""
    words = [w for w in lab.split() if len(w) > 1]          # 'P.C.' -> 'p c': initials, not label words
    hits = sum(1 for w in words if (w in VOCAB or w in STOP or w in SMALL) and w not in SUFFIX)
    return hits / len(words) if words else 0.0


def looks_like_label(v):
    """A value that is really printed form text: a label before a colon ('FEIN: 98-...'), prose or a form title, or
    a phrase made mostly of label words ('Doing business as'). A payee called 'Main Street Bakery' or 'Brand Design
    Co' is not one: most of its words are not label words."""
    v = _clean(v)
    if not v:
        return False
    if re.match(r"(?i)^\s*line\s*\d+[a-z]?\s*[:.)]", v):
        return True                                       # 'Line 3: Organization': printed numbering, not a value
    head, sep, _ = v.partition(":")
    if sep and _label_of(head + ":")[0]:
        return True
    if PROSE.search(v) or TITLE.search(_norm_label(v)):
        return True
    if _option_of(v)[0]:
        return False
    lab = _norm_label(v)
    k, _ = _label_of(v)
    if k:
        return _label_share(lab) >= 0.6
    # no field matched, but three or more words that are nearly all label words are still printed form text
    # ('Entity status for tax purposes'); a payee name rarely is ('Federal Tax Services' is two of three)
    return len(lab.split()) >= 3 and _label_share(lab) >= 0.75


CERT_WORDS = re.compile(r"(?i)backup|withh|perjur|citizen|fatca|notified|certif|u\.? ?s\.? ?person|requester")


def label_ish(v):
    """Stricter test for the official-form path, where a wrong rejection makes a real W-9 unreadable: a label before a
    colon ('FEIN: 98-...'), certification words, or a phrase of at least two words that is three-quarters label
    words once small OCR slips are fixed ('Exemt paye cole'). 'Name Brand Outlet' and 'Federal Street Partners' pass."""
    v = _clean(v)
    if not v:
        return False
    head, sep, _ = v.partition(":")
    if sep and _label_of(head + ":")[0]:
        return True
    if CERT_WORDS.search(v):
        return True
    import difflib
    words = [w for w in _norm_label(re.sub(r"\([^)]*\)?", " ", v)).split() if len(w) >= 3]
    def fix(w):
        if w in VOCAB or w in STOP or len(w) < 4:
            return w
        near = [x for x in difflib.get_close_matches(w, FIX_TO, n=3, cutoff=0.75) if x[0] == w[0]]
        return near[0] if near else w
    fixed = [fix(w) for w in words]
    lab2 = " ".join(fixed)
    hits = sum(1 for w in fixed if (w in VOCAB or w in STOP) and w not in SUFFIX)
    return len(fixed) >= 2 and hits >= 2 and _label_share(lab2) >= 0.75 and bool(classify_label(lab2))


def looks_like(texts):
    """True when the page reads like a W-9 (official or not): a name and a TIN label and W-9/certification words,
    or the certification meaning plus a TIN when the field labels themselves are unfamiliar."""
    low = " ".join(texts).lower()
    has_w9 = ("w-9" in low or "w9" in low or "taxpayer" in low or "penalties of perjury" in low or
              bool(re.search(r"\b(tax id|tin|ein|fein|ssn|social security|employer id)", low)) or
              CM.looks_like_w9(texts))
    if not has_w9:
        return False                                 # not a W-9 at all (or upside down): no model time spent
    LM.prime(texts)                                  # the label model (cached per line; off in rules mode)
    keys = {_label_of(t)[0] for t in texts}
    others = keys & {"business", "address", "citystatezip", "classification", "exempt_code", "llc_code"}
    if "name" in keys and (bool(keys & {"tin", "ssn", "ein"}) or len(others) >= 3):
        return True
    # unseen wording: still a W-9 when the certification meaning (or the title) is there and a TIN is on the page
    return CM.looks_like_w9(texts) and (CM.has_tin_digits(texts) or bool(keys & {"tin", "ssn", "ein", "name"}))

# ---------------------------------------------------------------- parse
PROSE = re.compile(r"perjury|certify|withholding|signature|requester|do not send|this form", re.I)


def plausible(key, v):
    """Could v be the value of this field? Used to skip a neighbour that is clearly something else."""
    v = _clean(v)
    if not v or PROSE.search(v) or len(v.split()) > 9:
        return False
    digs = sum(c.isdigit() for c in v)
    if key in ("ssn", "ein", "tin"):
        return 7 <= digs <= 11 or v.lower() in ("n/a", "none")
    if key == "exempt_code":
        return bool(re.fullmatch(r"\(?\d{1,2}\)?|n/?a|none|-+", v, re.I))
    if key == "llc_code":
        return bool(re.fullmatch(r"\(?[CSPcsp]\)?|n/?a|-+", v))
    if key == "citystatezip":
        return bool(re.search(r"[A-Za-z]{2}\W*[\dlIiOoSB|]{5}", v))       # round 10: '21i49', '2li97' are ZIPs
    if key == "address":
        return bool(re.match(r"\s*(\d|[lIOS](?=[\dlIO]{1,5}\b)|p\.?\s?o\.?\s?box|one |two |rr )", v, re.I))
    if key in ("name", "business"):
        return digs <= 2 and not re.search(r"\d{2}/\d{2}/\d{2,4}", v)
    return True


def _headerish(t):
    """A printed header for grid geometry: a label by the rules or the model, label-shaped, or made only of form words;
    never a tax-status answer written in a cell ('One person (no company)')."""
    k, opt = _label_of(t)[0], _option_of(t, promote=True)[0]
    if k and not (opt and k in ("classification", "llc_code") and opt != "other"):
        return True             # 'Other name used' is a label; 'Individual owner, no entity' or 'LLC (give tax letter),
                                # taxed as S' (round 10) written under or beside a status label is the answer
    if opt:
        return False
    from . import recipgate as RG               # form-word coverage, de-spaced (imported here: recipgate imports us)
    return bool(_model_labelish(t) or looks_like_label(t) or RG.form_words(t))


def _col_bounds(i, segs):
    """(left, right) x-limits of label i's column when other headers share its row (a grid of labels with values
    beneath): a value below must start inside the column, and a join stops at the next column. (None, None) else."""
    b = segs[i][1]
    h = max(1.0, b[3] - b[1])
    cy = (b[1] + b[3]) / 2
    left = right = None
    for k, s in enumerate(segs):
        sb = s[1]
        if k == i or abs((sb[1] + sb[3]) / 2 - cy) >= 0.6 * h or not _headerish(s[0]):
            continue
        if sb[0] >= b[2] - 0.5 * h:
            right = sb[0] if right is None else min(right, sb[0])
        elif sb[2] <= b[0] + 0.5 * h:
            left = sb[2] if left is None else max(left, sb[2])
    return left, right


def _in_header_row(j, segs):
    """Line j sits on a row with another printed header (a grid's next header row): not a value cell."""
    b = segs[j][1]
    h = max(1.0, b[3] - b[1])
    cy = (b[1] + b[3]) / 2
    return any(k != j and abs((s[1][1] + s[1][3]) / 2 - cy) < 0.6 * h and _headerish(s[0]) for k, s in enumerate(segs))


def _list_span(opts, segs, used, valued):
    """Indexes of option-shaped lines the reader did not recognize, in the same run of lines as the recognized
    options (between them, or directly above or below them until a label, a used value or the certification)."""
    if not opts:
        return []
    from . import usaddr as UA
    idx = sorted(o[4] for o in opts)
    lo, hi = idx[0], idx[-1]

    def option_shaped(j):
        if j < 0 or j >= len(segs) or j in used or j in valued:
            return False
        t = _clean(segs[j][0])
        if not t or _label_of(t)[0] or CERT_START.search(t) or len(t.split()) > 10 or re.search(r"\d{3}", t):
            return False
        if t.rstrip().endswith(":") or re.search(r"(?i)check\s*one", t):
            return False                      # a label line ('... laji: (check one):'), not an option
        if UA.parse_street(t) or UA.parse_csz(t):
            return False
        return len(re.findall(r"[A-Za-z]", t)) >= 3
    span = set(j for j in range(lo, hi + 1) if option_shaped(j))
    j = lo - 1
    while option_shaped(j):
        span.add(j); j -= 1
    j = hi + 1
    while option_shaped(j):
        span.add(j); j += 1
    return sorted(span - set(idx))


def _unread_option_darker(opts, segs, used, valued, img, scale):
    """True when an option-shaped line the reader does not recognize sits in the same check-one list and its box is
    not clearly emptier than the darkest recognized option's. Then a darkness comparison among recognized options
    alone could pick an unchecked option (official 24: 'trusti tai kuolinpesa' read as trust, truth individual)."""
    if img is None or not opts:
        return False
    best = max(o[2] for o in opts)
    for j in _list_span(opts, segs, used, valued):
        box = segs[j][3] if len(segs[j]) > 3 else segs[j][1]
        if _dark_left(img, box, scale) >= best - 0.06:
            return True
    return False


def _has_list(segs):
    """A check-one list: three or more lines that read as taxpayer-kind options."""
    return sum(1 for x in segs if _option_of(x[0], promote="loose")[0]) >= 3


def _value_for(i, segs, used, key=None):
    t, b = segs[i][0], segs[i][1]
    col_l, col_r = _col_bounds(i, segs)
    h = max(1.0, b[3] - b[1])
    cy = (b[1] + b[3]) / 2
    right, below = [], []
    for j, s in enumerate(segs):
        if j == i or j in used:
            continue
        sb = s[1]
        scy = (sb[1] + sb[3]) / 2
        # the model sure a plain line by 'Entity classification' is a kind ('Person filing Schedule C'): its value
        po = _option_of(s[0], promote="loose") if key == "classification" else (None, None)
        # round 10: a plain option line under the label is the written answer unless the page has a check-one list
        written_opt = bool(po[0]) and po[1] is None and (_option_rules(_clean(s[0])) is None or not _has_list(segs))
        if col_r is not None and sb[0] >= col_r - 0.5 * h or col_l is not None and sb[0] <= col_l - 0.5 * h:
            continue                     # round 9: in a grid, anything past another header belongs to that header
        if abs(scy - cy) < 0.6 * h and sb[0] > max(b[2] - 0.5 * h, (b[0] + b[2]) / 2):   # OCR boxes can overlap
            # beside the label: a value, unless it is itself a printed label ('Exempt payee code' next to an empty
            # name box); a classification option beside its label is a value ('Limited liability company (P)')
            if (_label_of(s[0])[0] is None and not _model_labelish(s[0])) or _option_of(s[0])[0] or written_opt:
                right.append((sb[0] - b[2], j))
            continue
        if not written_opt and (_label_of(s[0])[0] or _option_of(s[0])[0] or _model_labelish(s[0])):
            continue
        if _in_header_row(j, segs):
            continue                     # round 9: a line sharing its row with other headers is a header, not a value
        if sb[1] > b[3] - 0.3 * h and sb[1] - b[3] < 2.4 * h and sb[0] < b[2] + 2 * h and sb[2] > b[0] - 2 * h:
            # a value on the same row as another label, to its right, is that label's value, not this one's
            owned = any(k != i and abs((segs[k][1][1] + segs[k][1][3]) / 2 - scy) < 0.6 * h
                        and segs[k][1][2] <= sb[0] + 0.5 * h and _label_of(segs[k][0])[0]
                        for k in range(len(segs)))
            if not owned:
                below.append((sb[1] - b[3] + abs(sb[0] - b[0]) * 0.05, j))
    for group in (sorted(right), sorted(below)):
        for _, j in group[:2]:
            joined = " ".join([segs[j][0]] + [segs[k][0] for k in _same_row_after(j, segs, used | {i}, col_r)])
            if key is None or key == "classification" or plausible(key, joined):
                return j
    return None


def _above_for(i, segs, used, key=None):
    """The value printed ABOVE its label (a caption under a rule): the nearest unused, non-label line just above that
    overlaps the label horizontally, plausible for the field."""
    b = segs[i][1]
    h = max(1.0, b[3] - b[1])
    best = None
    for j, s in enumerate(segs):
        if j == i or j in used:
            continue
        sb = s[1]
        if not (sb[3] <= b[1] + 0.3 * h and b[1] - sb[3] < 2.4 * h and sb[0] < b[2] + 2 * h and sb[2] > b[0] - 2 * h):
            continue
        if _label_of(s[0])[0] or _model_labelish(s[0]) or (_option_of(s[0])[0] and key != "classification"):
            continue
        d = b[1] - sb[3] + abs(sb[0] - b[0]) * 0.05
        if best is None or d < best[0]:
            best = (d, j)
    if best is None:
        return None
    j = best[1]
    if key is None or key == "classification" or plausible(key, _clean(segs[j][0])):
        return j
    return None


TYPED = ("address", "citystatezip", "ssn", "ein", "tin")


def _orientation(segs):
    """'above' when the page prints values above their labels: for typed fields (street, city/ZIP, TIN) a plausible
    value sits above the label more often than below. Geometry plus content, decided once per page."""
    up = down = 0
    for i, s in enumerate(segs):
        k = _label_of(s[0])[0]
        if k not in TYPED:
            continue
        a = _above_for(i, segs, set(), k)
        bl = _value_for(i, segs, set(), k)
        if a is not None and bl is None:
            up += 1
        elif bl is not None and a is None:
            down += 1
    return "above" if up >= 2 and up > down else "below"


def _tin(digs, label, raw):
    if len(digs) != 9:
        return "", "", digs
    if label == "ssn" or re.search(r"\d{3}\D+\d{2}\D+\d{4}", raw):
        return digs, "", None
    if label == "ein" or re.search(r"\d{2}\D+\d{7}", raw):
        return "", digs, None
    return "", "", digs


def _dark_left(img, box, scale):
    """Ink inside the check box printed just left of an option's text (0 when empty or no box is found).

    The box is found, not assumed: the nearest square outline left of the text, about the text's height."""
    if img is None:
        return 0.0
    import cv2
    g = np.asarray(img.convert("L"), dtype=np.uint8)
    x0, y0, x1, y1 = [v * scale for v in box[:4]]
    slope = box[4] if len(box) > 4 else 0.0
    y0, y1 = y0 - 2.0 * (y1 - y0) * slope, y1 - 2.0 * (y1 - y0) * slope     # the box sits ~2 heights left: same line
    h = max(4.0, y1 - y0)
    a, b = int(max(0, x0 - 3.5 * h)), int(max(0, x0 + 1.2 * h))      # OCR boxes sometimes take in the box
    c, d = int(max(0, y0 - 0.5 * h)), int(min(g.shape[0], y1 + 0.5 * h))
    crop = g[c:d, a:b]
    if crop.size == 0:
        return 0.0
    bw = (crop < 150).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
    best = None
    for k in range(1, n):
        x, y, w, hh, area = stats[k]
        if 0.55 * h <= w <= 1.7 * h and 0.55 * h <= hh <= 1.7 * h and 0.75 <= w / max(1, hh) <= 1.33:
            if best is None or x < best[0]:                      # the left-most square: the box precedes the text
                best = (x, y, w, hh)
    if best is None:
        # no printed box: brackets typed with the text ('[X] C corporation'); compare the ink where the mark sits
        ya, yb = int(max(0, y0 - 0.1 * h)), int(min(g.shape[0], y1 + 0.1 * h))
        xa = int(max(0, x0 - 0.6 * h))
        lead = g[ya:yb, xa:int(max(0, x0 + 2.6 * h))]
        if lead.size == 0:
            return 0.0
        lb = (lead < 150).astype(np.uint8)
        n2, _, st2, _ = cv2.connectedComponentsWithStats(lb, 8)
        bars = sorted((st2[k][0], st2[k][0] + st2[k][2]) for k in range(1, n2)
                      if st2[k][3] >= 0.75 * h and st2[k][2] <= 0.4 * h)
        if len(bars) >= 2 and bars[1][0] - bars[0][1] >= 0.25 * h:
            inner = lead[int(0.2 * lead.shape[0]):int(0.8 * lead.shape[0]), bars[0][1] + 1:bars[1][0] - 1]
            return float((inner < 150).mean()) if inner.size else 0.0
        # brackets touching the mark: the ink of the '[ ]' cell itself, compared across the options by the caller
        cell = g[int(y0 + 0.15 * h):int(y1 - 0.15 * h), int(max(0, x0)):int(max(0, x0 + 1.0 * h))]
        return float((cell < 150).mean()) if cell.size else 0.0
    x, y, w, hh = best
    ix, iy = max(1, int(w * 0.22)), max(1, int(hh * 0.22))
    inner = crop[y + iy:y + hh - iy, x + ix:x + w - ix]
    return float((inner < 150).mean()) if inner.size else 0.0


def _same_row_after(j, segs, used, xmax=None):
    b = segs[j][1]
    h = max(1.0, b[3] - b[1])
    cy = (b[1] + b[3]) / 2
    out, right = [], b[2]
    for k in sorted(range(len(segs)), key=lambda k: segs[k][1][0]):
        sb = segs[k][1]
        if k == j or k in used or abs((sb[1] + sb[3]) / 2 - cy) > 0.45 * h or sb[0] < right - 0.5 * h:
            continue
        if (sb[0] - right > 2.5 * h or _label_of(segs[k][0])[0] or _option_of(segs[k][0])[0] or
                (xmax is not None and sb[0] >= xmax - 0.5 * h)):           # never across into the next column
            break
        out.append(k)
        right = sb[2]
    return out


def _near(comp, phrase, need=0.84):
    """phrase (letters only) appears in comp, allowing OCR slips."""
    if phrase in comp:
        return True
    import difflib
    n = len(phrase)
    for i in range(0, max(1, len(comp) - n + 1)):
        if comp[i] == phrase[0] or comp[i + 1:i + 2] == phrase[1:2]:
            if difflib.SequenceMatcher(None, comp[i:i + n], phrase).ratio() >= need:
                return True
    return False


GLYPH_DIGIT = str.maketrans("lIi|OoSB", "11110058")


DIGITISH = re.compile(r"(?<![A-Za-z0-9])[\dlIi|OoSB]{3,}(?![A-Za-z0-9])")


def _digit_glyphs(v):
    """'21i49' -> '21149', 'S6l9' -> '5619': a run that is at least half digits (two or more) with look-alikes."""
    def fix(m):
        t = m.group(0)
        n = sum(c.isdigit() for c in t)
        return t.translate(GLYPH_DIGIT) if n >= 2 and 2 * n >= len(t) else t
    return DIGITISH.sub(fix, v)


def glyph_fix(v, key):
    """Round 10: OCR look-alikes fixed by context. Digits inside a ZIP, house number or TIN; letters inside a word
    ('Qui1lhaven' -> 'Quillhaven', 'B0okbinding' -> 'Bookbinding'); full-width punctuation."""
    v = (v or "").translate(str.maketrans({"\uff0c": ",", "\uff1a": ":", "\uff0e": ".", "\u3001": ","}))
    if key in ("ssn", "ein", "tin") and sum(c.isdigit() for c in v) >= 5:
        v = v.translate(GLYPH_DIGIT)                     # a TIN value is all digits: every look-alike is one
    elif key in ("citystatezip", "address"):
        v = _digit_glyphs(v)
    if key in ("name", "business", "address", "citystatezip"):
        v = re.sub(r"(?<=[a-z])1(?=[a-z])", "l", v)
        v = re.sub(r"(?<=[A-Za-z])0(?=[a-z])", "o", v)
    if key == "citystatezip":
        v = re.sub(r"(?<=[a-z])\s*[.,;:]\s*(?=[A-Z]{2}[\s.:,]*\d{5}\b)", ", ", v)    # 'Mill.MD 21129'
        v = re.sub(r"\b([A-Z]{2})[\s.:,']*(\d{5})\b", r"\1 \2", v)                 # "MD'21197"
    return v


def _ocr_tidy(v):
    v = re.sub(r"(?<=[A-Za-z])\s*\.{2,}\s*(?=[A-Za-z])", " ", v)          # 'Halloran..Tent'
    v = re.sub(r"\s+[.,'`]+(?=[A-Za-z])", " ", v)                          # 'Tent .Rentals'
    v = re.sub(r"(?<=[a-z]{3})'(?=[A-Z])", " ", v)                           # "Wren'Halloran" (not O'Brien)
    v = re.sub(r"\s*:\s*(?=[A-Z]{2}\b)", " ", v)                           # 'Arnold, : MD'
    v = re.sub(r",\s*,", ",", v)
    v = re.sub(r"(?<=[a-z]{2})\.(?=[A-Z][a-z])", " ", v)                       # 'Rosalind.Galloway'
    v = re.sub(r"(?<=\b[A-Z]):(?=[A-Z]\b)", ".", v)                          # P:C read for P.C
    v = re.sub(r"\b[\dlIO]{5}(?:-[\dlIO]{4})?\b",                              # ZIP '210l2'
               lambda m: m.group(0).translate(str.maketrans("lIO", "110")) if sum(c.isdigit() for c in m.group(0)) >= 3
               else m.group(0), v)
    v = v.lstrip(" .,:;'`_-|").rstrip(" ,:;'`_-|")
    if v.endswith(".") and not re.search(r"(\b(inc|co|corp|ltd|jr|sr|st|ave|rd|dr|ln|ct|pl)|[A-Za-z]\.[A-Za-z])\.$", v, re.I):
        v = v[:-1]
    return re.sub(r"\s+", " ", v)


FIELD_KEYS = ("name", "business", "address", "citystatezip", "ssn", "ein", "tin", "classification")
CERT_START = re.compile(r"(?i)penalt\w*\s+of\s+perj|perjury|\bI\s+certify|\bcertif(y|ication)\b.*:")
DATE_RX = re.compile(r"^\s*\d{1,2}\s*[/.-]\s*\d{1,2}\s*[/.-]\s*\d{2,4}\s*$")


def _field_filled(key, text):
    if key in ("ssn", "ein", "tin"):
        return any(text.get(k) for k in ("ssn", "ein", "tin"))
    return bool(text.get(key))


STOPWORDS = re.compile(r"(?i)\b(the|of|any|is|are|that|to|and|above|below|you|your|please|we|our|this|if|for|in)\b")
GLUED_PROSE = re.compile(r"that|the|above|information|confirm|correct|please|notify|change|complete")
NAME_SUFFIX = re.compile(r"(?i)\b\w+\W+\w+.*\b(inc|llc|l\.l\.c|corp|co|ltd|llp|lp|pllc|pc|p\.c|group|trust|estate|"
                         r"partners|company)\.?\s*$")


def _unaccounted(segs, used, valued, opt_lines):
    """Value-looking lines that are neither a used value nor printed text the RULES recognise. Lines above the first
    label (page title) and from the certification on are printed form text. A label only the model saw, with no
    value, counts as printed text only when it ends with ':' or is the one label line for its field: a second
    colon-less 'label' for a field (pass 9: the trade name read as a business label) may be the value itself.
    An option the classification scan found counts unless it is shaped like a name ('Rasmussen Family Trust')."""
    with LM.rules_only():
        rl = [_label_of(s[0])[0] for s in segs]
    ml = [_label_of(s[0])[0] for s in segs]
    per_key = {}
    for k in ml:
        if k:
            per_key[k] = per_key.get(k, 0) + 1
    tops = [s[1][1] for s in segs]
    first = min((t for i, (t, k) in enumerate(zip(tops, rl)) if (k and k != "sign") or i in valued), default=None)
    certy = min((t for s, t in zip(segs, tops) if CERT_START.search(s[0])), default=None)
    out = []
    for i, s in enumerate(segs):
        if i in used or i in valued or rl[i]:
            continue
        t = _clean(s[0])
        if first is not None and tops[i] < first - 1:
            continue
        if certy is not None and tops[i] >= certy - 1:
            continue
        if len(re.findall(r"[A-Za-z]", t)) < 3 and not re.search(r"\d{3}", t):
            continue                                       # OCR debris
        if (PROSE.search(t) or CERT_WORDS.search(t) or TITLE.search(_norm_label(t)) or CHECK_HEADING.search(t)
                or DATE_RX.match(t)):
            continue
        if len(t.split()) >= 6 and len(STOPWORDS.findall(t)) >= 2:
            continue                                       # a printed sentence ('Please notify Accounts Payable ...')
        if len(re.sub(r"[^A-Za-z]", "", t)) >= 28 and len(GLUED_PROSE.findall(t.lower())) >= 2:
            continue                                       # a sentence OCR glued together ('Iconfirmthattheinformation')
        if s[0] in opt_lines and not NAME_SUFFIX.search(t):
            continue                                       # an option of the check-one list
        if ml[i] and (t.rstrip().endswith(":") or per_key.get(ml[i], 0) == 1):
            continue                                       # a label only the model knows, alone for its field
        with LM.rules_only():
            if _option_of(t)[0]:
                continue
        out.append(t)
    return out


def parse(segs, img=None, scale=1.0, source="text"):
    """segs: [(text, box, score[, image box])]. Returns a raw read for w9read._finish, or None."""
    raw_segs = segs
    segs = split_options(split_merged(segs))
    texts = [s[0] for s in segs]
    secs = LM.prime(texts)
    if not looks_like(texts):
        return None
    text, conf, used = {}, {}, set()
    valued = set()                     # label lines that produced a value
    unsure = []                        # (line, field) the model was unsure about
    orient = _orientation(segs)
    doubt = set()
    tin_label = {}
    for i, s in enumerate(segs):
        if i in used:
            continue
        key, after = _label_of(s[0])
        lm = LM.lookup(_clean(s[0]).partition(":")[0].strip() if ":" in s[0] else _clean(s[0]))
        if lm is not None and lm[1] < LM.THRESH and (key or lm[0]) and not _valueish(_clean(s[0]).partition(":")[0]):
            unsure.append((s[0], key or _refine(lm[0], _norm_label(s[0]))))   # kept only if the line goes unread
        if not key or key == "sign" or text.get(key):
            continue
        if after and ((not plausible(key, after) and key != "classification") or
                      (_label_of(after)[0] and not _option_of(after)[0])):
            after = ""                         # 'Address (number, street, and apt: or suite no.)': not a value
        if not after and key in ("tin", "ssn", "ein"):
            m = re.search(r"\d[\d\s-]{6,}\d\s*$", s[0])        # 'Taxpayer Identification Number (TIN) 98 7654321'
            after = m.group(0).strip() if m else ""
        if after:
            val, sc = after, s[2]
        else:
            j = _above_for(i, segs, used, key) if orient == "above" else _value_for(i, segs, used, key)
            if j is None:
                text.setdefault(key, "")
                continue
            used.add(j)
            val, sc = _clean(segs[j][0]), segs[j][2]
            for k in _same_row_after(j, segs, used, _col_bounds(i, segs)[1]):   # 'Ave' read as its own piece
                used.add(k)
                val, sc = val + " " + _clean(segs[k][0]), min(sc, segs[k][2])
        text[key], conf[key] = val, sc
        valued.add(i)
    # TINs
    ssn = ein = ""
    for key in ("ssn", "ein", "tin"):
        raw = glyph_fix(text.get(key, ""), key) if source == "ocr" else text.get(key, "")
        digs = re.sub(r"\D", "", raw)
        s_, e_, unk = _tin(digs, key, raw)
        ssn, ein = ssn or s_, ein or e_
        if unk and not (ssn or ein):
            tin_label["unknown"] = unk
    c_tin = min([conf.get(k, 1.0) for k in ("ssn", "ein", "tin") if text.get(k)] or [1.0])
    if not ssn and not ein:
        for i, s in enumerate(segs):
            if i in used or i in valued:
                continue
            s_, e_, unk = _tin(re.sub(r"\D", "", s[0]), "tin", s[0])
            if s_ or e_:
                ssn, ein = ssn or s_, ein or e_
                used.add(i)
                break
    # classification: a written value, or a list of options with one marked
    checks = {k: False for k, _ in OPTIONS}
    checks["foreign"] = False
    cconf = 1.0
    written = text.get("classification", "")
    picked = _option_of(written, promote="loose")[0] if written else None
    opts = []
    for i, s in enumerate(segs):
        is_written = bool(written) and _clean(s[0]) == written
        k, mark = _option_of(s[0], promote="loose" if (i not in used or is_written) else True)
        lo = LM.option_lookup(s[0])
        if (lo is not None and lo[1] < LM.THRESH and i not in used and (k or lo[0]) and k != lo[0]
                and _label_of(s[0])[0] in (None, "llc_code")):
            doubt.add("classification")              # the model was unsure about a taxpayer-kind choice
        sure_opt = bool(k and lo is not None and lo[0] == k and lo[1] >= LM.THRESH)   # '[X] Individual, no separate entity'
        # round 10: an option whose words also read as the classification label ('Individual owner, no entity')
        # counts when another line is the list's label
        cls_opt = (_label_of(s[0])[0] == "classification" and i not in valued and
                   sum(1 for x in segs if _label_of(x[0])[0] == "classification") >= 2)
        if k and mark is None and not is_written and COMMA_ENTITY_END.search(_clean(s[0])):
            k = None       # 'Escapefusee Partners, Inc.' is a payee name, never a class answer (no class from a name)
        if k and (i not in used or is_written) and (_label_of(s[0])[0] in (None, "llc_code") or is_written or
                                                    cls_opt or (sure_opt and _label_of(s[0])[0] == "classification")):
            box = s[3] if len(s) > 3 else s[1]
            opts.append((k, mark, _dark_left(img, box, scale), s[0], i))
    if picked and len(opts) >= 3:          # a check-one list: the 'value' under its label is just the first option
        picked = None
    if (not picked and len(opts) == 1 and opts[0][1] is None and not _has_list(segs)
            and not _list_span(opts, segs, used, valued)):
        picked, cconf = opts[0][0], 0.8        # round 10: one option, no box and no list: a written answer
        # (and no unrecognized option lines beside it: one known option in a list of unknown ones is not an answer)
    if not picked and opts:
        marked = [o for o in opts if o[1]]
        if len(marked) == 1:
            picked = marked[0][0]
        elif not marked and _unread_option_darker(opts, segs, used, valued, img, scale):
            cconf = 0.3          # a mark may sit beside an option the reader does not recognize: class unread
        elif not marked:
            order = sorted(opts, key=lambda o: -o[2])
            # one option alone is not a comparison: it must carry a clear mark (round 10: 'Trust account' with an
            # empty box was picked when the other options were not recognized)
            if (order[0][2] >= (0.08 if len(order) > 1 else 0.25) and
                    (len(order) == 1 or order[0][2] - order[1][2] >= 0.06)):
                picked = order[0][0]
                second = order[1][2] if len(order) > 1 else 0.0
                cconf = 1.0 if order[0][2] >= 0.2 and second < 0.08 else 0.8     # clean mark, empty others
            else:
                cconf = 0.3
        else:
            cconf = 0.3
    if picked:
        checks[picked] = True
    elif written:
        cconf = 0.3
    if unknown := tin_label.get("unknown"):
        if picked == "individual":
            ssn = unknown
        elif picked:
            ein = unknown
    low = " ".join(texts).lower()
    llc = text.get("llc_code", "")
    m = re.search(r"\b([CSP])\b", llc.upper()) if llc else None
    if not m and picked == "llc":
        for o in opts:
            if o[0] == "llc":
                m = re.search(r":\s*([CSP])\s*$", o[3]) or re.search(r"(?:taxed as|treated as)\W+([CSP])\b", o[3], re.I)
    if not m and picked == "llc" and written:
        m = (re.search(r":\s*([CSP])\b", written) or
             re.search(r"(?:taxed as|treated as|classification)\W+([CSP])\b", written, re.I))
    if not m and picked == "llc":
        from . import classlex as CL
        for line in [written] + [o[3] for o in opts if o[0] == "llc"]:
            m = CL.TAX_LETTER.search(line or "")
            if m:
                m = re.match(r"([CSP])", (m.group(1) or m.group(2) or "").upper())
                break
    llc = m.group(1).upper() if m else ""
    comp = re.sub(r"[^a-z]", "", low)
    cert_legacy = (_near(comp, "penaltiesofperjury") and _near(comp, "backupwithholding") and
                   (_near(comp, "uscitizen") or _near(comp, "otheruspersor") or _near(comp, "usperson")))
    verdict = CM.inspect(texts)
    # 'certification' is whether the Part II meaning (or the long-standing exact wording) is present.
    # Confirmation also needs a signature block and a date; without them the page is unconfirmed.
    cert = bool(verdict["meaning"] or cert_legacy)
    verdict["unconfirmed"] = not (cert and verdict["signature"] and verdict["date"])
    if source == "ocr":
        for k in ("name", "business", "address", "citystatezip"):
            text[k] = glyph_fix(_ocr_tidy(text.get(k, "")), k)
    for k in ("name", "business", "address", "citystatezip"):
        if text.get(k) and looks_like_label(text[k]):
            text[k], conf[k] = "", 0.0                  # a printed label is never a payee's name or address
    out = {"name": text.get("name", ""), "business": text.get("business", ""), "address": text.get("address", ""),
           "citystatezip": text.get("citystatezip", ""), "llc_code": llc, "exempt_code": text.get("exempt_code", ""),
           "fatca_code": text.get("fatca_code", ""), "ssn": ssn, "ein": ein, "account": text.get("account", ""),
           "requester": text.get("requester", ""), "other_text": ""}
    for k in ("exempt_code", "fatca_code"):
        if re.fullmatch(r"(n/?a|none|-+|—)", out[k].strip().lower() or "x"):
            out[k] = ""
    # round 8, by structure: every value-looking line is accounted for by the RULES (a label, option, heading or
    # certification text) or was used as a value. Anything else -- a model-only label with no value ('Brinborne Anvil
    # Mending' at p 0.79), a line a model guard skipped -- may be a dropped value: never drafted unseen.
    unread = _unaccounted(segs, used, valued, {o[3] for o in opts})
    for line, k in unsure:
        if _clean(line) in unread:
            doubt.add(k)                   # the model was unsure about a line nothing else explains
    for i, s_ in enumerate(segs):
        with LM.rules_only():
            rk = _label_of(s_[0])[0]
        if rk in FIELD_KEYS and i not in valued and not _field_filled(rk, text) and _label_of(s_[0])[0] != rk:
            doubt.add(rk)                  # the rules saw a label here, the model overruled them, and the field is blank
    cf = {k: conf.get(k, 1.0) for k in ("name", "business", "address", "citystatezip", "exempt_code", "llc_code")}
    cf["ssn"] = cf["ein"] = c_tin
    from . import usaddr as UA
    UA.fill_fields(out, leftover=unread, segs=segs)
    names = {_clean(out.get(k) or "").lower() for k in ("name", "business")} - {""}
    if picked and any(o[0] == picked and _clean(o[3]).lower() in names for o in opts):
        checks[picked] = False             # the class came from the line read as the payee's name: never a class read
        cconf = 0.3
    sub = {"certification": cert, "unconfirmed": bool(verdict["unconfirmed"] and not cert),
           "labels": sorted(k for k in text if text.get(k)),
           "label_doubt": sorted(doubt), "label_model_s": round(secs, 3), "label_mode": LM.mode(),
           "unread": unread[:24], "leftover": list(unread), "orientation": orient,
           "cert_meaning": verdict["meaning"], "cert_signature": verdict["signature"], "cert_date": verdict["date"]}
    if LM.enabled():
        # round 9: the same page read by the rules alone, kept raw (before spelling fixes) beside this reading, so the
        # engine can refuse an automatic draft when the two disagree on the recipient (desk1099/recipgate.py)
        sub["model_read"] = _reading(out, checks)
        with LM.rules_only():
            rr = parse(raw_segs, img, scale, source)
        sub["rules_read"] = _reading(rr["text"], rr["checks"]) if rr else {"none": True}
    raw = {"source": source, "text": out, "conf": cf, "checks": checks, "check_conf": cconf, "substitute": sub}
    from . import subanchors as SA
    SA.attach_to_parse(raw, segs, used | valued)
    return raw


def _reading(out, checks):
    r = {k: out.get(k, "") for k in ("name", "business", "address", "citystatezip", "ssn", "ein")}
    picked = [k for k, v in checks.items() if v and k != "foreign"]
    r["classification"] = picked[0] if len(picked) == 1 else ""
    return r
