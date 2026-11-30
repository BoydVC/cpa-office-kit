"""Combined statements: one file that carries several forms (a brokerage's consolidated 1099 with 1099-DIV, 1099-INT
and 1099-B sections). Each section becomes its own document; the parties printed above the first section (payer,
recipient, TINs, account) belong to every one of them.

A section starts at a heading line: a short line (a title, not a sentence) that names one of these form codes and is
followed by amounts. A file is split only when two or more different codes head sections, so an official form that
names one code in several places (title, footer, copy marks) is never split, and neither is a letter that mentions
forms in a sentence."""
import re

from .textnorm import partial_ratio, squash

CODES = {"div": "1099-DIV", "int": "1099-INT", "b": "1099-B", "misc": "1099-MISC", "nec": "1099-NEC"}
HEAD_RX = re.compile(r"(?:^|[^0-9]|^20\d\d|[^0-9]20\d\d)1[o0il]99[-]?(div|int|misc|nec|b)(?![a-z]?[0-9])")
MONEY_RX = re.compile(r"\d[\d,]*\.\d{2}\b")
TITLES = [("1099-DIV", "dividendsanddistributions"), ("1099-INT", "interestincome"), ("1099-B", "proceedsfrombroker"),
          ("1099-MISC", "miscellaneousinformation"), ("1099-NEC", "nonemployeecompensation")]
FORMISH_RX = re.compile(r"omb|1[o0il]9[9g]|10[9g][9g]|[1il][o0][9g][s5g]")
# the form's OMB number, printed on its heading line: 1545-0110 1099-DIV, -0112 INT, -0715 B, -0115 MISC, -0116 NEC
OMB_RX = re.compile(r"1[s5][4a][0-9a-z]0([1lit][1lit][0o2z56s]|7[1lit][5s])(?![0-9])")
OMB_CODES = {"110": "1099-DIV", "112": "1099-INT", "715": "1099-B", "115": "1099-MISC", "116": "1099-NEC"}
OMB_FIX = str.maketrans("litozs", "111025")
FIGURE_RX = re.compile(r"\d[\d,. ]*[.,] ?\d\d(?![\d])|\d{1,3}(?:[,.]\d{3})+")


def lines(page):
    """Tokens grouped into printed lines, top to bottom: [(y0, y1, [tokens])]."""
    toks = sorted(page["tokens"], key=lambda t: (t["y0"] + t["y1"]) / 2)
    out = []
    for t in toks:
        cy = (t["y0"] + t["y1"]) / 2
        h = max(4.0, t["y1"] - t["y0"])
        if out and abs(cy - (out[-1][0] + out[-1][1]) / 2) < 0.45 * h:
            y0, y1, ts = out[-1]
            out[-1] = (min(y0, t["y0"]), max(y1, t["y1"]), ts + [t])
        else:
            out.append((t["y0"], t["y1"], [t]))
    return [(y0, y1, sorted(ts, key=lambda t: t["x0"])) for y0, y1, ts in out]


def _heading(ts):
    """The form code a printed line heads a section with, or None."""
    text = " ".join(t["t"] for t in ts)
    words = text.split()
    if len(words) > 12 or MONEY_RX.search(text):
        return None
    s = squash(text)
    m = HEAD_RX.search(s)
    if not m or len(words) > 9:
        # a fax garbles the code ('1099-DV', '1ogs B'): the form's own title on a heading line with a form number or
        # OMB block still names the section
        if not FORMISH_RX.search(s) and not OMB_RX.search(s):
            return None
        hits = {c for c, ph in TITLES if partial_ratio(ph, s) >= 0.8}
        omb = OMB_RX.search(s)
        code = OMB_CODES.get(omb.group(1).translate(OMB_FIX)) if omb else None
        if code:
            hits = {code} if not hits or code in hits else set()
        return hits.pop() if len(hits) == 1 else None
    if m.group(1) == "b" and re.search(r"1[o0il]99[-]?b(asis|y|e)", s[m.start():]):
        return None                     # '1099 basis ...', '1099 by ...', not a 1099-B heading
    return CODES[m.group(1)]


def one_section(pages):
    """The form code of a statement page that carries a single form section (its heading line or OMB number, with
    amounts under it), else None. For a page the classifier could not place."""
    codes = {c for _, _, c in _heads(pages)}
    return codes.pop() if len(codes) == 1 else None


def sections(pages):
    """[(code, sub_pages)] when the file is a combined statement, else []. Each sub-page keeps the page image and
    size; its tokens are the section's own plus the parties block above the first section."""
    heads = _heads(pages)
    if len({c for _, _, c in heads}) < 2:
        return []
    return _split(pages, heads)


def _heads(pages):
    """(page index, y0, code) of each section heading line with amounts under it."""
    heads = []
    for pi, p in enumerate(pages[:4]):
        L = lines(p)
        for i, (y0, y1, ts) in enumerate(L):
            code = _heading(ts)
            if not code:
                continue
            below = [t["t"] for _, _, tt in L[i + 1:i + 9] for t in tt]
            if not any(MONEY_RX.search(x) or FIGURE_RX.search(x) for x in below):   # amounts, however garbled
                continue
            if heads and heads[-1][2] == code:     # the same code again (a continued section, a footer)
                continue
            heads.append((pi, y0, code))
    return heads


def _split(pages, heads):
    first_pi, first_y, _ = heads[0]
    header = [t for t in pages[first_pi]["tokens"] if (t["y0"] + t["y1"]) / 2 < first_y - 1]
    out = []
    for k, (pi, y0, code) in enumerate(heads):
        nxt = heads[k + 1] if k + 1 < len(heads) else None
        subs = []
        for qi in range(pi, (nxt[0] if nxt else len(pages) - 1) + 1):
            p = pages[qi]
            lo = y0 - 1 if qi == pi else -1
            hi = nxt[1] - 1 if nxt and qi == nxt[0] else p["h"] + 1
            toks = [t for t in p["tokens"] if lo <= (t["y0"] + t["y1"]) / 2 < hi]
            if qi == pi:
                toks = header + toks
            if toks:
                subs.append({**p, "tokens": toks, "section": code})
        if subs:
            out.append((code, subs))
    return out if len(out) >= 2 else []
