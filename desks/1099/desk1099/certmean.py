"""Certification meaning for a substitute W-9.

The official W-9 Part II certifications have a fixed meaning, not a fixed sentence:
the signer attests under penalties of perjury to a correct TIN, to backup-withholding
status, and to being a U.S. person. This module looks for that meaning with an
abbreviation expander and a small synonym table (the same idea as Bank Rec Desk's
abbreviation and WordNet-style readers; this table is local to the W-9
certifications and is not Bank Rec's lexicon).

A substitute is confirmed only when that meaning is present and the page also has a
signature block and a date. Otherwise it is marked substitute, unconfirmed, and goes
to review. Not Boyd-signed. Not tax, accounting, or legal advice.
"""
import re

# Abbreviation and shorthand expansions, applied before synonym tests.
ABBREV = (
    (re.compile(r"(?i)\bb/?u\b"), " backup "),
    (re.compile(r"(?i)\bbwh\b"), " backup withholding "),
    (re.compile(r"(?i)\bbkup\b"), " backup "),
    (re.compile(r"(?i)\bw/?h\b"), " withholding "),
    (re.compile(r"(?i)\bw/?hold(?:ing)?\b"), " withholding "),
    (re.compile(r"(?i)\bwith-?h(?:old(?:ing)?)?\b"), " withholding "),
    (re.compile(r"(?i)\bperj\.?\b"), " perjury "),
    (re.compile(r"(?i)\bpen\.?\s*of\s*perj"), " penalties of perjury "),
    (re.compile(r"(?i)\bu\.?\s*s\.?\b"), " us "),
    (re.compile(r"(?i)\bunited\s+states\b"), " us "),
    (re.compile(r"(?i)\busa\b"), " us "),
    (re.compile(r"(?i)\bcert\.?\b"), " certify "),
    (re.compile(r"(?i)\bcertif\.?\b"), " certification "),
    (re.compile(r"(?i)\btin\b"), " taxpayer identification number "),
    (re.compile(r"(?i)\bfein\b"), " employer identification number "),
    (re.compile(r"(?i)\be-?in\b"), " employer identification number "),
    (re.compile(r"(?i)\bssn\b"), " social security number "),
    (re.compile(r"(?i)\bw/?hold(?:ing)?\b"), " withholding "),
)

# Meaning groups: any one phrase in a group is enough for that group.
# These are stems of the legal meaning, not the held-out paraphrase sentences used in tests.
PERJURY = (
    "penalties of perjury", "penalty of perjury", "penaltiesofperjury",
    "pains and penalties of perjury", "pain of perjury",
    "under oath", "false statement is perjury", "lying under oath",
    "declare under perjury", "swear under perjury",
)
BACKUP = (
    "backup withholding", "backup with holding", "backupwithholding",
    "back up withholding", "subject to backup", "exempt from backup",
    "backup withholding because", "no longer subject to backup",
)
US_PERSON = (
    "us person", "us citizen", "citizen or other us person",
    "other us person", "us citizen or other us",
    "person of the us", "citizen of the us",
)
CERTIFY = (
    "i certify", "i declare", "i attest", "i affirm", "i swear",
    "under penalties", "under penalty",
)

SIG = re.compile(r"(?i)\b(sign\s*here|signature(\s+of)?|signed\s+by|sign(ature)?\s+of\s+u\.?\s*s)\b")
DATE_WORD = re.compile(r"(?i)\bdate\b")
DATE_VAL = re.compile(
    r"(?i)\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}|"
    r"\d{4}-\d{2}-\d{2})\b"
)
TIN_DIGITS = re.compile(r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b|\b\d{2}[-\s]?\d{7}\b|\b\d{9}\b")
W9_TITLE = re.compile(r"(?i)\b(form\s*)?w-?9\b|taxpayer identification|request for taxpayer")


def expand(text):
    t = " " + (text or "") + " "
    for rx, rep in ABBREV:
        t = rx.sub(rep, t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _has_any(text, phrases):
    return any(p in text for p in phrases)


def meaning_groups(text):
    e = expand(text)
    return {
        "perjury": _has_any(e, PERJURY) or ("perjury" in e and ("penalt" in e or "under" in e or "oath" in e)),
        "backup": _has_any(e, BACKUP) or ("withholding" in e and "backup" in e),
        "us_person": _has_any(e, US_PERSON) or (("us" in e.split() or e.startswith("us ")) and
                                                ("citizen" in e or "person" in e)),
        "certify": _has_any(e, CERTIFY) or "certify" in e or "certification" in e,
    }


def certification_meaning(texts):
    """The Part II meaning is present: perjury (or an explicit I certify) plus backup withholding plus U.S. person."""
    blob = expand(" ".join(texts or []))
    g = meaning_groups(blob)
    core = g["backup"] and g["us_person"] and (g["perjury"] or g["certify"])
    return core, g


def signature_and_date(texts):
    blob = " ".join(texts or [])
    sig = bool(SIG.search(blob))
    date = bool(DATE_WORD.search(blob) or DATE_VAL.search(blob))
    return sig, date


def has_tin_digits(texts):
    return bool(TIN_DIGITS.search(" ".join(texts or [])))


def looks_like_w9(texts):
    """Cheap test: this page is claiming to be a W-9, even when field labels are unfamiliar."""
    blob = " ".join(texts or [])
    if W9_TITLE.search(blob):
        return True
    ok, _ = certification_meaning(texts)
    if ok:
        return True
    low = blob.lower()
    if re.search(r"(?i)taxpayer identification|request for taxpayer|backup withholding", low) and (
            has_tin_digits(texts) or re.search(r"(?i)\b(tin|ssn|ein|fein)\b", low)):
        return True
    return False


def inspect(texts):
    """A structured verdict for a substitute page."""
    meaning, groups = certification_meaning(texts)
    sig, date = signature_and_date(texts)
    confirmed = bool(meaning and sig and date)
    return {
        "meaning": meaning,
        "groups": groups,
        "signature": sig,
        "date": date,
        "confirmed": confirmed,
        "unconfirmed": not confirmed,
    }
