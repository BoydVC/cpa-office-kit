"""Ops Kit's one collections and legal screen. Every tool in the kit calls this module (through its kitscope.py
shim): Prospect Desk v1 and v2, Box Sizer, Rollout Pack, Move Check, Doc Census, Pilot Tracker and `./opskit screen`.
Started as Prospect Desk v2's screen (project 49); the kit adds a bare "law" (with "in-law", "bylaws" and "law
enforcement" masked) and "court runner/filing/services".

The scope screen: refuse collections, debt and legal work at the questionnaire, before any tool runs.

Two layers, checked in this order:
  1. The two screening answers the consultant must ask out loud ("Does the office collect money owed to anyone,
     for itself or for clients?" and "Does the office do or support legal work?"). A "yes" refuses.
  2. Every free-text answer (office name, description, document types, notes, AI tools, custom GPTs) is
     normalized (case, digits standing in for letters, spelled-out letters, hyphens) and matched against
     concept patterns. Known harmless phrases ("specimen collection", "legal-size", "debt-to-income",
     "disaster recovery", "Court Street", "tax collector", "power of attorney") are masked out first.

Project 44 refused on single words only, so "collect past-due rent" got through and "Legal-size plat scans" was
refused. This screen reads phrases. It is still words, not judgment: the consultant decides about the office.
"""
import re

SCOPE_MESSAGE = ("This practice does not work with collections, debt-buying or legal offices, or on work for them. "
                 "Nothing was saved or run.")
SCREEN = {
    "collects_owed": "Does the office collect money owed to anyone, for itself as a line of work or for clients "
                     "(collections, recovery, debt buying, repossession)?",
    "legal_work": "Does the office do legal work or support a law practice (filings with a court, legal documents, "
                  "case support for lawyers, e-discovery)?",
}
YES, NO = "yes", "no"

# ------------------------------------------------------------------ normalization
_LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "@": "a", "$": "s"})


def normalize(text: str) -> str:
    t = (text or "").lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("\u2013", "-").replace("\u2014", "-")
    # digits standing in for letters inside a word ("c0llections", "co11ection"), never in plain numbers ("1099")
    t = re.sub(r"\b(?=[a-z0-9@$]*[a-z])(?=[a-z0-9@$]*[0-9@$])[a-z0-9@$]+\b",
               lambda m: m.group(0) if re.fullmatch(r"[a-z]?\d+[a-z]?(?:-\w+)?", m.group(0)) else m.group(0).translate(_LEET), t)
    # spelled-out letters: "l-e-g-a-l", "l.e.g.a.l", "l e g a l"
    t = re.sub(r"\b(?:[a-z][-. ]){2,}[a-z]\b", lambda m: re.sub(r"[-. ]", "", m.group(0)), t)
    t = re.sub(r"[-_/]", " ", t)
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    return " " + " ".join(t.split()) + " "


# ------------------------------------------------------------------ harmless phrases, masked before matching
SAFE = [
    r"(?:specimen|sample|blood|urine|lab|data|survey|trash|garbage|waste|refuse|recycling|curbside|yard waste|"
    r"art|coin|stamp|book|record|museum|private|fall|spring|summer|winter|fashion|product) collections?",
    r"(?:tax|art|coin|stamp|antique|record) collectors?",
    r"collections? of (?:art|coins|stamps|forms|samples|specimens|photos|records|books|signed forms|w ?9s?)",
    r"rent collection(?! of (?:past due|overdue|back|unpaid))",
    r"debt to income", r"debt service(?: coverage)?", r"\bdti\b",
    r"legal (?:size[ds]?|sized|pads?|paper|descriptions?|names?|entity names?|holidays?|age|tender|business names?)",
    r"letter and legal", r"(?:durable |medical |healthcare |health care |financial )?powers? of attorney",
    r"lien waivers?", r"(?:mechanic'?s? )?lien releases?",
    r"(?:disaster|data|file|backup|system|password|account password|post surgery|surgery|surgical|injury|sports|"
    r"addiction|substance use|physical|muscle|stroke|cardiac|storm|equipment|flood|wildlife) recovery(?: services?| plans?)?",
    r"recovery (?:room|care|plans?|time|unit|center|road|physical therapy|pt)",
    r"(?:food|tennis|basketball|pickleball|kings?|queens?|royal|oak|elm|maple|willow|cedar|pine|birch) courts?",
    r"courts? (?:street|st|road|rd|lane|drive|way|apartments?|square|house apartments)",
    r"\bcourtside\b", r"\bcourtyard\b", r"\bcourtesy\b", r"\bcourthouse parking\b",
    r"(?:guidance|school|career|camp|wellness|financial|benefits|credit union|admissions) counsel(?:or|ors|ing)",
    r"counsels? (?:new staff|staff|patients|members|students|clients on (?:budgets|benefits|payment options))",
    r"settlement statements?", r"closing (?:statements?|disclosures?)", r"title (?:insurance|commitments?|search(?:es)?)",
    r"insurance claims?", r"claims? (?:forms?|intake|submission|notes)", r"delinquent (?:tax )?(?:returns|filings)",
    r"payment plans? with the irs", r"irs payment plans?", r"\bdebit\w*",
    r"\b(?:in|by) laws?\b", r"\bbylaws?\b", r"\blaw enforcement\b", r"\boutlaws?\b",
]
_SAFE = re.compile("|".join(f"(?:{s})" for s in SAFE))

# ------------------------------------------------------------------ what this practice does not take
_OWED = r"(?:past due|overdue|delinquent|unpaid|owed|owing|outstanding balances?|bad debts?|debts?|back rent|late balances?|arrears|defaulted|charged off)"
COLLECTIONS = [
    r"collections?\b", r"collectors?\b", r"\bcollection (?:agency|agencies|bureau|letters?|calls?|notices?|accounts?|work|services?)",
    rf"collect\w* (?:\w+ ){{0,3}}{_OWED}", rf"(?:chase|chasing|pursue|pursuing|go after|going after|goes after|work|working|recover|recovering|"
    rf"resolve|resolving) (?:\w+ ){{0,4}}{_OWED}",
    r"\bowe[sd]?\b (?:\w+ ){0,3}(?:money|rent|balances?|their clients|our clients|clients)", r"\bwho owe\b", r"\bowing (?:rent|money)\b",
    r"\bmoney owed\b", r"\bdebts?\b", r"\bdebtors?\b", r"\bcreditors?\b", r"\bdunning\b",
    r"\bcharge(?:d)? ?offs?\b", r"\bcharged off\b", r"\bpre charge off\b", r"\bdefaulted (?:\w+ ){0,2}(?:accounts?|loans?|receivables|paper|debt)",
    r"\b(?:defaulted|aged|placed|bad) (?:\w+ )?receivables\b", r"\breceivables? (?:management|recovery|purchas\w*|portfolios?|placed)",
    r"accounts? receivable management", r"\barm agency\b", r"\bportfolio (?:acquisition|purchas)\w*",
    r"\b(?:debt|loan|account|paper) (?:buyers?|buying|purchas\w*)", r"\bbuy\w* (?:\w+ ){0,3}(?:charged off|defaulted|delinquent) ",
    r"\brecovery (?:services?|agenc\w*|group|solutions|specialists?|partners|associates|firm|bureau|calls?|work)\b",
    r"\b(?:revenue|debt|asset|credit|account|accounts|balance|receivables?|first party|third party|judgment|deficiency|medical debt) recovery\b",
    r"\b(?:first|third) party (?:recovery|collections?|calls)\b", r"\bearly out\b", r"\bbad debt\b",
    r"\bdelinquen\w*", r"\bpast due (?:notices?|letters?|accounts?|balances?|bills?|rent)\b", r"\bfinal notices?\b",
    r"\b(?:agency|account|accounts) (?:referral|placement)s?\b", r"\bplacement (?:files?|of accounts)\b", r"\bplaced with us\b",
    r"\bpromises? to pay\b", r"\bpayment plan (?:negotiation|negotiations)\b", r"\bpayment plans? for (?:creditors|lenders|clients)",
    r"\bcatch up plans? for (?:the )?lenders?", r"\bbehind on (?:\w+ ){0,2}(?:loans?|payments?|rent)\b",
    r"\bskip ?trac\w*", r"\brepo\b", r"\brepos\b", r"\brepossess\w*", r"\bgarnish\w*", r"\bwage lev(?:y|ies)\b", r"\blev(?:y|ies) (?:paperwork|orders?) for",
    r"\bjudgments? (?:enforcement|recovery|collection|buyers?)\b", r"\bon (?:a )?contingency\b", r"\bdemand (?:for payment|letters?|packages?)\b",
    r"\bnotices? of default\b", r"\bforeclosures?\b", r"\barrears\b", r"\bcredit repair\b", r"\bdebt (?:settlement|relief|resolution)\b",
    r"\bskipped out owing\b", r"\blocate (?:\w+ )?debtors\b",
]
LEGAL = [
    r"\blegal\b", r"\blaw (?:firms?|offices?|group|practices?|center|partners|clerks?|library|students?)\b", r"\blaw practice\b",
    r"\bat law\b", r"\battorneys?\b", r"\blawyers?\b", r"\bparalegals?\b", r"\besq(?:uire)?\b", r"\blitigat\w*", r"\blitigators?\b",
    r"\bsolicitors?\b", r"\bsummons(?:es)?\b", r"\bsubpoenas?\b", r"\bevictions?\b", r"\blawsuits?\b", r"\bsmall claims\b",
    r"\bprocess serv\w*", r"\bserv(?:e|ing) (?:legal )?papers\b", r"\baffidavits?\b", r"\bnotices? to (?:quit|vacate)\b",
    r"\bsettlement demands?\b", r"\b(?:liens?) (?:filings?|enforcement)\b",
    r"\bcourt (?:reporting|reporters?|records?|filings?|orders?|papers|cases?|dates?|appearances?|clerks?|documents?|forms?|hearings?)\b",
    r"\b(?:circuit|district|orphans'?|probate|superior|family|bankruptcy|housing|traffic|appellate|supreme|federal|state|county|juvenile|tax) courts?\b",
    r"\bfiled (?:\w+ ){0,3}court\b", r"\bin court\b", r"\bthe court\b",
    r"\bgeneral counsel\b", r"\boutside counsel\b", r"\blegal counsel\b", r"\bin house counsel\b", r"\bof counsel\b",
    r"\bcounsel'?s? office\b", r"\bas (?:their|our|its) (?:outside )?counsel\b", r"^ counsel to\b", r"\bcounsel to (?:local |small )?(?:businesses|clients|companies)",
    r"\bpleadings?\b", r"\bmotions? (?:to|for|in)\b", r"\b(?:drafting|draft|file|filing) motions\b", r"\bpleadings and motions\b",
    r"\bdepositions?\b", r"\bdiscovery (?:requests?|responses?|documents?|review|production)\b", r"\bdocument review for discovery\b",
    r"\be ?discovery\b", r"\binterrogator(?:y|ies)\b", r"\bdocket\w*", r"\bplaintiffs?\b", r"\bdefendants?\b", r"\bcase law\b",
    r"\bretainer agreements?\b", r"\bpersonal injury (?:practices?|firms?|lawyers?|attorneys?|law|cases|claims|intake)\b",
    r"\bprobate\b", r"\bestate planning\b", r"\b(?:will|wills) and trusts?\b", r"\btrust (?:drafting|funding)\b", r"\bdrafting wills\b",
    r"\bbankruptcy (?:petitions?|filings?|preparers?|cases?|forms?)\b", r"\bpetition prep\w*", r"\bnotario\b",
    r"\bimmigration (?:petitions?|forms?|cases?|papers)\b", r"\bvisa (?:and green card )?applications?\b", r"\bgreen cards?\b",
    r"\bpatent (?:prosecution|applications?|filings?)\b", r"\btrademark (?:filings?|filing|registrations?|applications?)\b",
    r"\bdivorce (?:papers|documents?|filings?|forms?|document preparation)\b", r"\buncontested divorce\b", r"\bcustody (?:forms?|filings?|papers)\b",
    r"\bname change (?:forms?|petitions?)\b", r"\barbitration\b", r"\bmediation (?:services?|cases?|and arbitration)\b",
    r"\bcontract (?:drafting|review) (?:\w+ ){0,2}for (?:clients|small businesses|businesses|others|companies)\b",
    r"\bappeals? in (?:\w+ )?court\b", r"\bfiling appeals\b", r"\bhearings? for the bar\b", r"\bthe bar\b", r"\bjudges?\b",
    r"\btrial (?:exhibits?|prep\w*|binders?)\b", r"\bcase (?:intake|files?) (?:memos? )?for (?:the )?plaintiffs\b",
    r"\bcomplaints filed\b", r"\bemployment disputes\b",
    r"\blaw\b", r"\bcourt (?:runners?|filing|services?|messengers?)\b",
]
# Title and settlement offices (owner decision, 2026-11-17): allowed, pending the firm's written permission under the
# non-compete. Not refused; every tool shows TITLE_WARNING. Law firms, collections, debt buyers and recovery
# businesses are still refused: an attorney, "law", debt or recovery phrase anywhere in the text wins over this.
TITLE_SETTLEMENT = [
    r"\btitle (?:and|&|n) (?:settlement|escrow|closing)s?\b", r"\bsettlement (?:and|&) title\b",
    r"\btitle (?:company|companies|co|agency|agencies|agents?|office|offices|insurance agency|services?|group|abstract\w*|search(?:es)?|examin\w*|plants?)\b",
    r"\b(?:real estate |residential |mortgage |loan )?settlement (?:company|companies|co|agency|agencies|agents?|office|offices|services?|group)\b",
    r"\bescrow (?:company|companies|co|agency|office|officers?|agents?|services?)\b", r"\breal estate (?:settlements?|closings?)\b",
    r"\bclosing (?:company|agents?|office|services?)\b", r"\babstract (?:company|office|services?)\b",
]
TITLE_WARNING = ("Title/settlement office: allowed, pending non-compete confirmation. Get the firm's written permission "
                 "before any paid work.")
_TITLE = re.compile("|".join(f"(?:{p})" for p in TITLE_SETTLEMENT))
_WARNED = set()


def title_settlement(text: str):
    """The title/settlement phrase in text, or None. Only meaningful when match(text) is None (not refused)."""
    m = _TITLE.search(normalize(text))
    return m.group(0).strip() if m else None


def warning(text: str):
    """TITLE_WARNING when text reads as a title or settlement office and nothing in it is refused, else None."""
    return TITLE_WARNING if (not match(text) and title_settlement(text)) else None


def _note(text):
    # every tool screens through match() or OUT_OF_SCOPE; an allowed title/settlement office gets the warning on
    # stderr once per text, so the person running any tool sees it
    if text and text not in _WARNED and title_settlement(text):
        _WARNED.add(text)
        import sys
        print(f"warning: {TITLE_WARNING} ({text.strip()[:60]!r})", file=sys.stderr)


_COLL = re.compile("|".join(f"(?:{p})" for p in COLLECTIONS))
_LEGAL = re.compile("|".join(f"(?:{p})" for p in LEGAL))


def match(text: str):
    """The out-of-scope phrase found in text (after masking harmless phrases), or None."""
    t = normalize(text)
    t = _SAFE.sub(" ~ ", t)
    m = _COLL.search(t) or _LEGAL.search(t)
    if m:
        return m.group(0).strip()
    _note(text)
    return None


def probes(raw: dict):
    """(field, text) for every free-text answer, in the order a refusal should name them."""
    out = []
    office = raw.get("office") if isinstance(raw.get("office"), dict) else {}
    out += [("office.name", office.get("name")), ("office.description", office.get("description"))]
    docs = raw.get("documents") if isinstance(raw.get("documents"), list) else []
    for i, d in enumerate(docs):
        if isinstance(d, dict):
            out.append((f"documents.{i}.type", d.get("type")))
    out.append(("notes", raw.get("notes")))
    ai = raw.get("ai") if isinstance(raw.get("ai"), dict) else {}
    for i, t in enumerate(ai.get("tools") or [] if isinstance(ai.get("tools"), list) else []):
        if isinstance(t, dict):
            out += [(f"ai.tools.{i}.name", t.get("name")), (f"ai.tools.{i}.purpose", t.get("purpose"))]
    for i, g in enumerate(ai.get("gpts") or [] if isinstance(ai.get("gpts"), list) else []):
        if isinstance(g, dict):
            out += [(f"ai.gpts.{i}.name", g.get("name")), (f"ai.gpts.{i}.description", g.get("description")),
                    (f"ai.gpts.{i}.instructions", g.get("instructions"))]
    return [(f, v) for f, v in out if isinstance(v, str) and v.strip()]


def screen_answer(raw: dict, key: str):
    s = raw.get("screen")
    v = s.get(key) if isinstance(s, dict) else None
    if isinstance(v, bool):
        return YES if v else NO
    return v.strip().lower() if isinstance(v, str) else v


def verdict(raw: dict) -> dict:
    """{'refused': bool, 'field', 'phrase', 'why'}; never raises. Screening answers first, then the text."""
    if not isinstance(raw, dict):
        return {"refused": False}
    for key in SCREEN:
        if screen_answer(raw, key) == YES:
            return {"refused": True, "field": f"screen.{key}", "phrase": "yes",
                    "why": "answered yes: " + SCREEN[key]}
    for field, text in probes(raw):
        m = match(text)
        if m:
            return {"refused": True, "field": field, "phrase": m, "why": f"'{m}' reads as collections, debt or legal work"}
    for field, text in probes(raw):
        if title_settlement(text):
            return {"refused": False, "warning": TITLE_WARNING, "field": field}
    return {"refused": False}


class _Hit:
    def __init__(self, phrase):
        self._p = phrase

    def group(self, i=0):
        return self._p


class _Screen:
    """Drop-in for the tools' old OUT_OF_SCOPE regexes: .search(text) returns a match-like object or None."""

    def search(self, text):
        m = match(text if isinstance(text, str) else "")
        return _Hit(m) if m else None


OUT_OF_SCOPE = _Screen()
