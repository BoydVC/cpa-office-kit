"""Party names printed in a statement's letterhead or header rather than in a labelled box.

A year-end package, a bank notice or a portal print puts the payer in its letterhead, often run together with the
address ('Keystone Harbor Securities | 218 Larkspur Bend, ...') or after a role word ('Employer: ...',
'Issued by'). These helpers cut such lines into name candidates; pipeline.payer_from_text matches them against last
year's payer lists."""
import re

from .textnorm import squash

# where a name ends and the address begins: a separator, then a house number and a street word
ADDR_START = re.compile(r"\s*(?:[|/\\\u2022\u00b7]|\s[-\u2013]\s|(?<=[a-z.])[I1l](?=\d)|\s[I1l]\s)\s*\d|\s+\d{2,6}\s+[A-Z][a-z]|"
                        r"(?<=[A-Za-z.])\d{3,6}(?=\s?[A-Z][a-z])|,\s*\d{2,6}\s")
ROLE = re.compile(r"^\s*(employer|payer|issued by|issuer|lender|filer|paid by|from)\s*[:\-]?\s*(.*)$", re.I)
NOT_PAYER_ROLE = re.compile(r"^\s*(employee|recipient|member|prepared for|account holder|taxpayer|borrower|to)\b", re.I)


def lines(page, top=1.0):
    """Printed lines of a page's upper part, as text, top to bottom: [(y0, text)]."""
    toks = sorted((t for t in page["tokens"] if t["y1"] <= top * page["h"]), key=lambda t: (t["y0"] + t["y1"]) / 2)
    out = []
    for t in toks:
        cy, h = (t["y0"] + t["y1"]) / 2, max(4.0, t["y1"] - t["y0"])
        if out and abs(cy - out[-1][0]) < 0.45 * h:
            out[-1][1].append(t)
        else:
            out.append([cy, [t]])
    return [(cy, " ".join(x["t"] for x in sorted(ts, key=lambda x: x["x0"]))) for cy, ts in out]


def name_part(text):
    """The name at the start of a letterhead line, before its address; the text after a payer role word."""
    m = ROLE.match(text)
    if m and m.group(2).strip():
        text = m.group(2)
    elif NOT_PAYER_ROLE.match(text):
        return ""
    a = ADDR_START.search(text)
    if a and a.start() >= 4:
        text = text[:a.start()]
    return text.strip(" |/,;:-\u2013")


def candidates(pages, top=0.3):
    """Name candidates from the top of the first two pages: each whole token, each line, and the name part of each
    line (and the line after an 'Issued by' / 'Employer' line on its own)."""
    out = []
    for p in pages[:2]:
        L = lines(p, top)
        for i, (_, s) in enumerate(L):
            out.append(s)
            n = name_part(s)
            if n and n != s:
                out.append(n)
            if ROLE.match(s) and not ROLE.match(s).group(2).strip() and i + 1 < len(L):
                out.append(name_part(L[i + 1][1]))
        out += [t["t"] for t in p["tokens"] if t["y1"] <= top * p["h"]]
        out += [name_part(t["t"]) for t in p["tokens"] if t["y1"] <= top * p["h"]]
    seen, uniq = set(), []
    for s in out:
        k = squash(s)
        if len(k) >= 4 and k not in seen:
            seen.add(k)
            uniq.append(s)
    return uniq
