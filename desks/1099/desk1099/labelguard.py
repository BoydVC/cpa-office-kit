"""Label-value guard for the recipient lines. A W-9 value that is really printed form text must never become the
name or business line of a draft, whatever else the page holds. Independent of the field reader: it judges the
value alone. Hits are blanked and raise a review flag (label_in_recipient), so the vendor is never drafted unseen.
Not Boyd-signed."""
import re

from . import subw9 as S

ASK = re.compile(r"(?i)^\W*(how|what|where|which|who|whom|whose|when|why|is|are|do|does|did|has|have|will|can|should|"
                 r"please|kindly|enter|provide|indicate|select|choose|check|tick|mark|print|write|type|give|list|"
                 r"state|tell|describe|attach|fill)\b(?!')")
NUMBERED = re.compile(r"(?i)^\s*(\(?\d{1,2}[a-z]?\s*[.):]|(line|box|item|field|part|q|question|section|step|no\.?)"
                      r"\s*#?\s*\d{1,2}[a-z]?\b\s*[:.)\-]?)\s*\S")
LETTERED = re.compile(r"^\s*\(?([A-Za-z])[.)]\s+(\S.*)$")
GLUED = re.compile(r"[A-Z0-9/&#'\-]{9,}[?:.]?")


def _labelish_words(rest):
    lab = S._norm_label(rest)
    if not lab:
        return False
    if S.classify_label(lab):
        return S._label_share(lab) >= 0.5
    return len(lab.split()) >= 2 and S._label_share(lab) >= 0.6


def label_text(v):
    """Why this value is printed form text, or None. Checked on name and business lines only."""
    v = (v or "").strip()
    if not v:
        return None
    if v.endswith("?") or v.rstrip(" .").endswith("?"):
        return "question"
    if v.endswith(":"):
        return "ends with a colon"
    if " " not in v and GLUED.fullmatch(v) and sum(c.isalpha() for c in v) >= 9:
        return "capital letters run together"
    if NUMBERED.match(v):
        return "numbered prompt"
    m = LETTERED.match(v)
    if m and _labelish_words(m.group(2)):
        return "lettered prompt"
    if ASK.match(v) and len(v.split()) >= 3:
        return "question or instruction"
    if S.looks_like_label(v):
        return "label wording"
    if _labelish_words(v):
        return "label wording"
    return None


def check(fields):
    """[(field, value, reason)] for the name and business lines that are form text."""
    out = []
    for k in ("name", "business"):
        why = label_text(fields.get(k))
        if why:
            out.append((k, fields.get(k), why))
    return out
