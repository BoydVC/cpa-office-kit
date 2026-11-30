"""Small-model label classifier for substitute W-9s (rounds 6-7). Primary path for label lines and, since round 7,
for tax-classification checkbox options; the rule classifier in subw9.py is the fallback. Local only: the desk's own
Ollama on 127.0.0.1:11454 (scripts/ollama_up.sh) running Qwen2.5-1.5B-Instruct (Apache-2.0). Nothing leaves the box.

Stage 1 (labels): one short call per candidate line with a cached few-shot prefix, answered with one class word.
Stage 2 (options): a line that starts with a check box, or a short line stage 1 called "other" (no more than 10 words,
at most 2 digits, not shaped like a street or ZIP line), gets a second short call naming the kind of taxpayer or
"none". Confidence = summed probability of the first answer token's alternatives that name the
class. Below THRESH the rules decide and the field goes to review (label_unsure).

Speed (round 7): a page's lines are sent concurrently (the server batches them: OLLAMA_NUM_PARALLEL), one answer
token, a 1,024-token context, bare fragments ("951", ",then") are not asked, and answers are kept in a shared
on-disk cache (cache/labels/<version>.jsonl) so a phrase is asked once per reader version across pages, workers and
runs. DESK_LABEL_CACHE=0 turns the disk cache off. Mode: DESK_LABELS=rules (default since round 9) or model.
Not Boyd-signed."""
import concurrent.futures as cf
import hashlib
import json
import math
import os
import re
import threading
import time
import urllib.request

URL = "http://127.0.0.1:11454/api/chat"
MODEL = os.environ.get("DESK_LABEL_MODEL", "desk-qwen2.5-1.5b")
THRESH = 0.70
PAR = int(os.environ.get("DESK_LABEL_PAR", "4"))
NUM_CTX = 1024
CLASSES = ("name", "business", "entity", "address", "city", "tin", "exempt", "cert", "title", "other")
FIELD = {"name": "name", "business": "business", "entity": "classification", "address": "address",
         "city": "citystatezip", "tin": "tin", "exempt": "exempt_code"}       # cert/title/option/other: not a label
OPT_CLASSES = ("individual", "ccorp", "scorp", "partnership", "trust", "llc", "other", "none")
OPT_KEY = {"individual": "individual", "ccorp": "c_corp", "scorp": "s_corp", "partnership": "partnership",
           "trust": "trust", "llc": "llc", "other": "other"}                 # none: not an option
MARK_RX = re.compile(r"^\s*(\[\s*[xX✓✔]?\s*\]|\(\s*[xX]?\s*\)|[☐☒☑✔✓■□])\s*")

SYSTEM = """You label lines printed on a vendor tax-information form (a substitute IRS Form W-9).
The line is either a printed field label/question, or something else. Classes:
name = asks for the payee's own legal name (person or company)
business = asks for a second, trade, brand or "doing business as" name
entity = asks what kind of taxpayer/entity it is (individual, corporation, partnership, LLC, trust), or an LLC's C/S/P letter
address = asks for the street address / where mail goes
city = asks for city, state and ZIP
tin = asks for a tax ID: SSN, EIN or TIN
exempt = asks for an exemption / exempt payee code
cert = certification or legal text (perjury, backup withholding, signature, date)
title = the heading of the form
other = anything else: a filled-in answer (a person's or company's name, a street, a number), a checkbox option,
phone/email, instructions
Answer with the class word only."""

# few-shot pairs, written fresh for round 6 (round 7 replaced the two example streets with plainly synthetic ones).
# Not taken from any held or spent wording set. Stage 1 is otherwise unchanged from the pass 8 reader.
SHOTS = [("Vendor Information Sheet", "title"), ("Who should the check be made out to?", "name"),
         ("Ostrander Glass LLC", "other"), ("Brand you sell under", "business"), ("Your mailing street", "address"),
         ("9 Example Rd", "other"), ("Town, state and zip", "city"), ("Federal tax ID #", "tin"),
         ("What sort of business are you?", "entity"), ("Sole proprietor", "other"),
         ("Code for exemption from backup withholding", "exempt"), ("Under penalties of perjury, I certify that", "cert"),
         ("Q3) LLC? Which letter (C/S/P)", "entity"), ("Social sec no. (individuals)", "tin"), ("Marta Quill", "other"),
         ("Signature", "cert"), ("Phone", "other"), ("Payee's legal designation", "name"),
         ("Item 5 - remit-to street", "address"), ("Kind of organization", "entity"), ("Assumed or trading name", "business"),
         ("Employer no.", "tin"), ("Postal town / state / code", "city"), ("Exempt code, if any", "exempt"),
         ("Supplier Tax Data Request", "title"), ("Hartwell & Sons, P.C.", "other"), ("Date", "cert"),
         ("Firm's registered title for tax filing", "name"), ("Please list any other name you go by", "business"),
         ("C corporation", "other"), ("8 Sample Ave Ste 4", "other"), ("Lindgren Family Trust", "other"),
         ("Oakhollow, MD 21149", "other"), ("Partnership", "other"), ("Ruth A. Ellery", "other"),
         ("Tradename / DBA", "business"), ("How do you file your taxes - as what kind of entity?", "entity")]

OPT_SYSTEM = """A line from the "kind of taxpayer" check-box list on a vendor tax form (a substitute IRS Form W-9).
Name the kind it offers:
individual = an individual / sole proprietor / single person
ccorp = a C corporation (regular corporation, no S election)
scorp = an S corporation (corporation with an S election)
partnership = a partnership (general, limited, LLP)
trust = a trust or an estate (fiduciary)
llc = a limited liability company
other = some other kind of entity ("other", see instructions)
none = not a choice of taxpayer kind (a name, a label, a number, legal text)
Answer with the word only."""

# option few-shot pairs, written fresh for round 7 (not from dev5 or any held/spent set)
OPT_SHOTS = [("Lone individual (no company)", "individual"), ("Corporation - type C", "ccorp"),
             ("Corporation electing S status", "scorp"), ("Joint venture / partnership", "partnership"),
             ("Decedent's estate or a trust", "trust"), ("Company with limited liability", "llc"),
             ("Other - explain", "other"), ("Pemberton Tool Co.", "none"), ("Proprietor, unincorporated", "individual"),
             ("Ordinary corporation", "ccorp"), ("Fiduciary account", "trust"), ("What kind of entity are you?", "none"),
             ("Limited partnership", "partnership"), ("S-election corp", "scorp"), ("Ashgrove Family Trust", "none"),
             ("Delphine Okafor", "none")]

_MEMO = {}          # stage 1: line text -> (class, prob)
_OMEMO = {}         # stage 2: option text -> (kind, prob)
_STATS = {"calls": 0, "seconds": 0.0, "lines": 0, "options": 0, "errors": 0, "disk_hits": 0}
_DISK = {}
_DISK_OFF = [0]
_LOCK = threading.Lock()


def mode():
    # round 9: the default is the rules-only reader, the configuration with no wrong automatic draft on any held
    # pass (8, 9, 10). DESK_LABELS=model opts in to the label model (gated by desk1099/recipgate.py).
    return os.environ.get("DESK_LABELS", "rules")


_SUSPEND = [0]


def enabled():
    return mode() == "model" and not _SUSPEND[0]


class rules_only:
    """with LM.rules_only(): ... -- answer as the rules-only reader would (round 8: the rules judge what a line is)."""
    def __enter__(self):
        _SUSPEND[0] += 1

    def __exit__(self, *a):
        _SUSPEND[0] -= 1


def version():
    """Part of the reader version: the mode, the model, this file."""
    with open(__file__, "rb") as f:
        body = f.read()
    return f"{mode()}|{MODEL if enabled() else '-'}|{len(body)}|{hashlib.sha256(body).hexdigest()[:12]}"


def key(t):
    return re.sub(r"\s+", " ", (t or "").strip()).lower()


# ---------------------------------------------------------------- shared disk cache
def _disk_path():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "labels")
    return os.path.join(root, hashlib.sha256(version().encode()).hexdigest()[:16] + ".jsonl")


def _disk_on():
    return os.environ.get("DESK_LABEL_CACHE", "1") != "0"


def _disk_load():
    """Read what was appended to the shared cache since the last read (other workers' answers included)."""
    if not _disk_on():
        return
    try:
        with open(_disk_path()) as f:
            f.seek(_DISK_OFF[0])
            while True:
                ln = f.readline()
                if not ln or not ln.endswith("\n"):
                    break                         # nothing more, or a line still being written: read it next time
                _DISK_OFF[0] += len(ln.encode())
                try:
                    st, k, c, p = json.loads(ln)
                    _DISK[(st, k)] = (c, p)
                except ValueError:
                    continue
    except FileNotFoundError:
        pass


def _disk_get(stage, k):
    r = _DISK.get((stage, k))
    if r is not None:
        _STATS["disk_hits"] += 1
    return r


def _disk_put(stage, k, r):
    if not _disk_on() or r[1] == 0.0:            # an error answer is never cached
        return
    _DISK[(stage, k)] = r
    p = _disk_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with _LOCK, open(p, "a") as f:               # one short O_APPEND line per answer: safe across workers
        f.write(json.dumps([stage, k, r[0], r[1]]) + "\n")


# ---------------------------------------------------------------- candidates
def candidates(texts):
    """Label-like lines worth asking about: the part before a colon, or a short line without long digit runs.
    Bare fragments (fewer than 3 letters, or starting with punctuation) are not asked."""
    out = []
    for t in texts:
        t = re.sub(r"\s+", " ", (t or "").strip())
        head = t.partition(":")[0] if ":" in t else t
        head = head.strip()
        if not head or len(head.split()) > 14 or len(head) > 120:
            continue
        if len(re.findall(r"\d", re.sub(r"(?i)\b(1099|w-?9)\b", "", head))) >= 5:
            continue
        if len(re.findall(r"[A-Za-z]", head)) < 3 or re.match(r"^[,;.)\]-]", head):
            continue
        if key(head) not in _MEMO and head not in out:
            out.append(head)
    return out


def option_text(t):
    """(text without its check box, had a box) for a possible option line."""
    t = re.sub(r"\s+", " ", (t or "").strip())
    m = MARK_RX.match(t)
    return (t[m.end():].strip(), True) if m else (t, False)


# ---------------------------------------------------------------- model calls
def _post(system, shots, line):
    msgs = [{"role": "system", "content": system}]
    for q, a in shots:
        msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    msgs.append({"role": "user", "content": line})
    body = {"model": MODEL, "stream": False, "logprobs": True, "top_logprobs": 8, "messages": msgs,
            "options": {"temperature": 0, "num_predict": 1, "seed": 1, "num_ctx": NUM_CTX}, "keep_alive": -1}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def _ask_one(line):
    return _post(SYSTEM, SHOTS, line)


def _ask_opt(line):
    return _post(OPT_SYSTEM, OPT_SHOTS, line)


def _pick(resp, classes):
    """(class, prob) from the first answer token's alternatives; probabilities of tokens naming the same class add."""
    toks = resp.get("logprobs") or []
    if not toks:
        return "other" if "other" in classes else classes[-1], 0.0
    probs = {}
    for alt in toks[0].get("top_logprobs") or [toks[0]]:
        w = alt["token"].strip().lower().lstrip("=")
        c = next((c for c in classes if w and c.startswith(w) and len(w) >= 2), None)
        if c:
            probs[c] = probs.get(c, 0.0) + math.exp(alt["logprob"])
    if not probs:
        return "other" if "other" in classes else classes[-1], 0.0
    best = max(probs, key=probs.get)
    return best, probs[best]


def _class_of(resp):
    return _pick(resp, CLASSES)


def _run(stage, lines, ask, classes, memo):
    """Answer each line: memo, then the disk cache, then the model (lines of a page sent concurrently)."""
    todo = []
    _disk_load()
    for ln in lines:
        k = key(ln)
        if k in memo:
            continue
        r = _disk_get(stage, k)
        if r is not None:
            memo[k] = tuple(r)
        else:
            todo.append(ln)
    if not todo:
        return 0

    def one(ln):
        try:
            return _pick(ask(ln), classes)
        except Exception:
            _STATS["errors"] += 1
            return (classes[-1] if stage == "o" else "other"), 0.0   # unreachable: doubtful, the rules decide
    if PAR > 1 and len(todo) > 1:
        with cf.ThreadPoolExecutor(max_workers=PAR) as ex:
            res = list(ex.map(one, todo))
    else:
        res = [one(ln) for ln in todo]
    for ln, r in zip(todo, res):
        memo[key(ln)] = r
        _disk_put(stage, key(ln), r)
    return len(todo)


def prime(texts):
    """Classify every new candidate line on a page (labels, then options). Returns seconds spent."""
    if not enabled():
        return 0.0
    t0 = time.time()
    lines = candidates(texts)[:96]
    n1 = _run("l", lines, _ask_one, CLASSES, _MEMO)
    opts = []
    for t in texts:
        o, boxed = option_text(t)
        head = re.sub(r"\s+", " ", (t or "").strip())
        head = head.partition(":")[0].strip() if ":" in head else head
        short_other = ((_MEMO.get(key(head)) or ("",))[0] == "other" and len(o.split()) <= 10
                       and len(re.findall(r"\d", o)) <= 2 and not re.search(r"\b\d{5}\b|^\d", o))
        if o and (boxed or short_other) and len(o.split()) <= 12 and key(o) not in _OMEMO and o not in opts:
            opts.append(o)
    n2 = _run("o", opts[:24], _ask_opt, OPT_CLASSES, _OMEMO)
    dt = time.time() - t0
    if n1 or n2:
        _STATS["calls"] += 1
        _STATS["seconds"] += dt
        _STATS["lines"] += n1
        _STATS["options"] += n2
    return dt


def lookup(head):
    """(field or None, prob, model class) for a primed line, else None (never asked: the rules decide)."""
    if not enabled():
        return None
    r = _MEMO.get(key(head))
    if r is None:
        return None
    c, p = r
    return FIELD.get(c), p, c


def option_lookup(text):
    """(option key or None, prob, model kind) for a primed option line (check box removed), else None."""
    if not enabled():
        return None
    o, _ = option_text(text)
    r = _OMEMO.get(key(o))
    if r is None:
        return None
    c, p = r
    return OPT_KEY.get(c), p, c


def stats():
    return dict(_STATS)
