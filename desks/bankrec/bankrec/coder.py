"""Suggest a code for each transaction and decide whether it may stand without review.

Order: matched transfer, the bank's own fee/interest wording, payee memory, check-amount memory, descriptor words,
then the sign of the amount. Anything doubtful goes to the review queue with the reason shown. A charge that looks
personal, a possible duplicate, an out-of-range amount, a large amount or an owner's mixed-use card never codes
itself as a business expense.
"""
from bankrec import model, payee
from bankrec.match import out_of_range
from bankrec.memory import top_code


def lexicon_role(text, R, full_len=None):
    for _, phrase, role in R["_phrases"]:
        if payee.has_phrase(text, phrase):
            return role, phrase
    # the bank may cut the last word short ('AUTO PART', 'SOFT'): accept a cut-off phrase at the very end
    words = text.split()
    if (full_len or len(" ".join(words))) >= 24 and words and len(words[-1]) >= 4:
        hits = {}
        for _, phrase, role in R["_phrases"]:
            pw = phrase.split()
            if len(pw) <= len(words) and pw[-1].startswith(words[-1]) and pw[-1] != words[-1] \
                    and words[len(words) - len(pw):-1] == pw[:-1]:
                hits.setdefault(role, phrase)
        if len(hits) == 1:  # 'HARD' could be HARDWARE or HARDWOOD: no guess when the cut word fits two roles
            (role, phrase), = hits.items()
            return role, phrase
    return None, None


def strip_places(text, places):
    """Drop learned town names so 'SEVERNA PARK' does not read as the word PARK."""
    for p in sorted(places, key=len, reverse=True):
        text = text.replace(" " + p + " ", " ")
    return text


def personal_word(text, R):
    for w in R["personal"]["words"]:
        if payee.has_phrase(text, w):
            return w
    # a personal word with a one-letter slip (PHARAMCY, FLLORIST) still raises the flag: this only sends a line to
    # review, so it is checked more loosely than a suggestion
    singles = R.get("_personal_single")
    if singles is None:
        singles = R["_personal_single"] = {w.upper() for w in R["personal"]["words"] if " " not in w and len(w) >= 6}
    for tok in text.split():
        if len(tok) >= 6 and tok.isalpha() and tok not in R["_typo_block"] and tok not in R["_vocab"]:
            hit = next((w for w in singles if payee.osa1(tok, w)), None)
            if hit:
                return f"{tok}' (read as '{hit}"
    return None


def _stem_role(text, R):
    toks = [payee.stem(x) for x in text.split()]
    for sp, r, phrase in R["_stemmed"]:
        n = len(sp)
        if any(tuple(toks[i:i + n]) == sp for i in range(len(toks) - n + 1)):
            return r, phrase
    return None, None


def abbrev_role(text, R):
    """Read processor-shortened words (SPLY, LMBR, KTCHN, AUTOPRTS) and one-letter slips (SUPPY, RESTARANT) as lexicon
    words. Every reading of the
    shortened tokens is tried; a role is suggested only when all readings that hit the lexicon agree on it.
    A suggestion only: the words source never codes on its own."""
    import itertools
    toks = text.split()
    opts, changed, weak = [], [], set()
    V, I, B = R["_vocab"], R["_del_index"], R["_typo_block"]
    for i, tok in enumerate(toks):
        c = payee.abbrev_candidates(tok, V, R["_by_skel"])
        c = sorted(c) or payee.split_joined(tok, V, R["_by_skel"]) or sorted(payee.typo_candidates(tok, V, I, B))
        if not c and len(tok) == payee.TYPO_MIN - 1:
            # a 4-letter slip (AURO) counts only inside a two-word lexicon phrase it completes (AUTO PARTS)
            c = sorted(payee.typo_candidates(tok, V, I, B, min_len=payee.TYPO_MIN - 1))
            if c:
                weak.add(i)
        if c:
            changed.append(tok)
            opts.append(c[:6])
        else:
            opts.append([tok])
    if not changed:
        return None, None
    roles = {}
    for combo in itertools.islice(itertools.product(*opts), 64):
        variant = " " + " ".join(combo) + " "  # padded, so a phrase at either end is still a whole-word match
        role, ph = lexicon_role(variant, R)
        if not role:
            role, ph = _stem_role(variant, R)
        if role and weak and not all(len(ph.split()) >= 2 and combo[i] in ph.split() for i in weak if combo[i] != toks[i]):
            continue
        if role and len(ph.split()) > len(roles.get(role, "").split()):
            roles[role] = ph
    if len(roles) > 1:  # 'INSU AGNCY': INSURANCE AGENCY reads two words, INSULATION one; take the fuller reading
        size = sorted((len(ph.split()), r) for r, ph in roles.items())
        if size[-1][0] > size[-2][0]:
            roles = {size[-1][1]: roles[size[-1][1]]}
    if len(roles) != 1:
        return None, None
    (role, ph), = roles.items()
    return role, f"{' '.join(changed)}', read as '{ph}"


def lexnet_role(text, R):
    """English nouns the lexicon lacks, read through WordNet: 'PIZZA PARLOR' is a kind of PIZZERIA (config/lexnet.json,
    built by scripts/build_lexnet.py). Longest word run first; a role only when every hit agrees. Suggestion only."""
    table = R.get("_lexnet") or {}
    toks = text.split()
    hits, used = {}, set()
    for n in (3, 2, 1):
        for i in range(len(toks) - n + 1):
            if any(j in used for j in range(i, i + n)):
                continue
            run = " ".join(toks[i:i + n])
            got = table.get(run) or (table.get(run[:-1]) if run.endswith("S") and len(run) > 4 else None)
            if got:
                hits.setdefault(got[0], f"{run}', a kind of '{got[1]}")
                used.update(range(i, i + n))
    if len(hits) != 1:
        return None, None
    return next(iter(hits.items()))


def words_role(t, mem, R):
    """Descriptor words read from the line without the bank's wrapping (so 'MOBILE PURCHASE' is not a phone bill).
    The wrapping itself may still say deposit or refund."""
    memo = t["memo"] if t["memo"] and payee.clean(t["memo"]) != payee.clean(t["desc"]) else ""
    inner = strip_places(payee.words_text(payee.unwrap(t["desc"], mem.wrappers),
                                          payee.unwrap(memo, mem.wrappers)), mem.places)
    role, ph = lexicon_role(inner, R, len(" ".join(f"{t['desc']} {memo}".split())))
    if not role:
        toks = [payee.stem(x) for x in inner.split()]
        for sp, r, phrase in R["_stemmed"]:
            n = len(sp)
            if any(tuple(toks[i:i + n]) == sp for i in range(len(toks) - n + 1)):
                role, ph = r, phrase
                break
    if not role:
        role, ph = abbrev_role(inner, R)
    if not role:
        role, ph = lexnet_role(inner, R)
    if not role:
        role, ph = lexicon_role(strip_places(payee.words_text(t["desc"], t["memo"]), mem.places), R)
        if role not in ("revenue", "refunds"):
            role, ph = None, None
    return role, ph


def expected_direction(code, chart):
    """+1 money in, -1 money out, None when either is normal (balance-sheet accounts)."""
    kind, role = chart.kind(code), chart.role(code)
    if role == "owner_draw" or kind in ("expense", "cogs"):
        return -1
    if kind == "income":
        return 1
    return None


def direction_agrees(t, sugg, entry, chart, flags):
    """An automatic posting needs every sign witness to agree: the account's normal direction, the payee's history,
    and a sign the statement itself proved. Any disagreement, or a guessed sign with no second witness, goes to review."""
    d = 1 if t["amount"] > 0 else -1
    if sugg["source"] == "transfer":
        return True  # a pair is opposite amounts on two accounts: the two statements witness each other
    exp = expected_direction(sugg["code"], chart)
    if exp is not None and exp != d:
        flags["direction"] = f"money {'in' if d > 0 else 'out'}, but {chart.label(sugg['code'])} normally runs the other way"
        return False
    hist = [a for a in (entry or {}).get("amounts", [])]
    if hist and any((a > 0) != (d > 0) for a in hist):
        flags["direction"] = "this payee's earlier lines ran the other way"
        return False
    if not t.get("sign_verified", True):
        if exp is None or len(hist) < 2:
            flags["sign_unverified"] = "the statement gives no balances to prove which way this line runs"
            return False
    return True



def cut_shaped_amount(observed, remembered):
    """True when the observed amount looks like a remembered amount whose printed form
    was cut short (577.22 ending up as 57). Equal amounts, or a larger observed figure,
    are not a cut. Not Boyd-signed."""
    if observed is None or not remembered:
        return False
    def forms(cents):
        a = abs(cents) / 100
        out = {f"{a:.2f}", f"{a:,.2f}"}
        if abs(a - int(a)) < 1e-9:
            out.add(str(int(a)))
            out.add(f"{int(a):,}")
        s = f"{a:.2f}".rstrip("0").rstrip(".")
        out.add(s)
        return out
    obs = abs(observed)
    for rem in remembered:
        if rem is None or abs(rem) == obs or abs(rem) < obs:
            continue
        for L in forms(rem):
            for S in forms(observed):
                if L.startswith(S) and L != S and S and S[-1] != ",":
                    digits = "".join(ch for ch in S if ch.isdigit())
                    if len(digits) >= 2:
                        return True
    return False


def code_one(t, ctx):
    """Fill t['sugg'], t['status'], t['flags'] (dict of flag -> reason). ctx has chart, mem, R, accounts, pairs."""
    chart, mem, R, acc = ctx["chart"], ctx["mem"], ctx["R"], ctx["accounts"][t["account"]]
    text = strip_places(payee.words_text(t["desc"], t["memo"]), mem.places)
    flags = t.setdefault("flags", {})
    sugg, auto_ok = None, False

    pr = ctx["pair_of"].get(t["id"])
    if pr:
        other = ctx["by_id"][pr["in"] if pr["out"] == t["id"] else pr["out"]]
        oacc = ctx["accounts"][other["account"]]
        sugg = {"code": oacc["gl"], "source": "transfer",
                "why": f"transfer {'to' if t['amount'] < 0 else 'from'} {oacc['name']} ({other['date']}, {other['id']})"}
        auto_ok = pr["auto"]
        if not pr["auto"]:
            flags["transfer_check"] = "amounts and dates match another account, but only one side says transfer"
    entry, mkind = mem.lookup(t["desc"])
    if not sugg and not (entry and mkind == "exact") and \
            any(payee.has_phrase(text, w) for w in R["transfers"]["words"] + R["transfers"]["card_payment_words"]):
        flags["unmatched_transfer"] = "says transfer or card payment, but no matching line on the client's other accounts"
        sugg = {"code": chart.code_for("ask"), "source": "transfer",
                "why": "transfer wording with no other side: owner account, loan, or a statement not loaded yet?"}

    clean = payee.clean(t["desc"])
    if not sugg:
        for role in ("bank_fees", "interest_income", "interest_expense"):
            for ph in R["auto"][role]:
                if clean == ph or clean.startswith(ph + " ") and len(clean) <= len(ph) + 12:
                    sugg = {"code": chart.code_for(role), "source": "bank", "why": f"the bank's own wording '{ph}'"}
                    auto_ok = (t["amount"] > 0) == (role == "interest_income")
                    if not auto_ok:  # a fee that comes in, or interest earned that goes out: a reversal or a sign problem
                        flags["sign"] = f"'{ph}' should be money {'in' if role == 'interest_income' else 'out'} here"
                    break
            if sugg:
                break

    if not sugg and entry:
        code, n, share = top_code(entry)
        sugg = {"code": code, "source": "memory",
                "why": f"payee memory ({mkind}): {n} of {sum(entry['codes'].values())} prior uses -> {chart.label(code)}"}
        lex, ph = words_role(t, mem, R)
        auto_ok = (mkind in ("exact", "prefix", "embedded") and n >= 2 and share >= 0.9)
        if mkind == "exact" and n >= 1 and share >= 0.9:
            # a named payee seen even once, every prior use the same code. no_payee / cut_name / mixed / personal
            # still hold the line. Bank wording without a payee is not a named payee.
            auto_ok = True
        if mkind == "near":
            # close name, unanimous history (three or more uses, one code): enough even when this amount is new
            auto_ok = n >= 3 and share == 1.0
        if mkind == "typo":
            # a one-slip match on a remembered name never posts on the name alone: only when every earlier use agrees
            # (three or more) and this exact amount was paid to that payee before
            sugg["why"] += f" - the name read with one slip ({entry['typo']})"
            auto_ok = n >= 3 and share == 1.0 and t["amount"] in entry["amounts"]
            if not auto_ok:
                flags["typo_name"] = (f"the name matches '{entry['example']}' only with one letter changed "
                                      f"({entry['typo']})")
        if mkind == "exact" and lex and chart.role(code) != lex and chart.code_for(lex) and auto_ok:
            # same payee key, but this line's own words point elsewhere: let a person look
            auto_ok = False
            flags["memory_conflict"] = f"remembered as {chart.label(code)}, but the word '{ph}' suggests {lex}"
        if mkind != "exact" and lex and chart.role(code) != lex and chart.code_for(lex):
            auto_ok = False
            if mkind == "near" or len(mem.key(entry["example"]).split()) < len(mem.key(t["desc"]).split()):
                # only the first words agree, or memory knows just the stem: the descriptor word is the better clue
                sugg = {"code": chart.code_for(lex), "source": "words",
                        "why": f"the word '{ph}' suggests {chart.label(chart.code_for(lex))} (a payee starting the same way was {chart.label(code)})"}
            else:
                flags["memory_conflict"] = f"payee resembles '{entry['example']}' but the word '{ph}' suggests {lex}"
        if auto_ok and mkind == "prefix" and entry.get("longer") and t.get("cut"):
            # the bank cut this line at its field length right after the words memory knows: the rest is unseen
            auto_ok = False
            flags["cut_name"] = (f"the bank cut this name at {len(t['desc'])} characters; it starts like "
                                 f"'{entry['example']}' but could be another business")
        if auto_ok and (payee.names_no_payee(mem.key(t["desc"])) or payee.names_no_payee(mem.key(entry["example"]))):
            # 'CHECK 1077' meets remembered 'CHECK 1001'..'CHECK 1004': that is the bank's wording, not the payee
            auto_ok = False
            flags["no_payee"] = f"the line names no payee ('{mem.key(t['desc'])}'); memory of the bank's wording cannot code it"
        if entry["amounts"] and all(a < 0 for a in entry["amounts"]) and t["amount"] > 0:
            auto_ok = False
            flags["sign"] = "this payee was always money out before; this is money in (refund or reversal?)"
        rng = out_of_range(t, entry, R)
        if rng:
            flags["out_of_range"] = rng
        if auto_ok and cut_shaped_amount(t.get("amount"), entry.get("amounts") or []):
            auto_ok = False
            flags["cut_shaped_amount"] = (
                "payee memory knows a larger amount for this vendor that this figure may have been cut short from")
        if entry.get("personal"):
            t["_mem_personal"] = entry["personal"]

    if not sugg and t["checknum"] or not sugg and clean.startswith(("CHECK", "CHK")):
        ck = mem.checks.get(f"{t['account']}|{abs(t['amount'])}")
        if ck:
            code = max(ck, key=ck.get)
            sugg = {"code": code, "source": "amount", "why": f"check for the same amount was coded {chart.label(code)} before"}
        else:
            sugg = {"code": chart.code_for("ask"), "source": "none", "why": "check with no payee; ask the client"}
            flags["unmatched"] = "check with no payee and no earlier check of this amount"

    if not sugg:
        role, ph = words_role(t, mem, R)
        if role and not (role == "revenue" and t["amount"] < 0) and not (role == "refunds" and t["amount"] < 0):
            sugg = {"code": chart.code_for(role), "source": "words", "why": f"the word '{ph}' suggests {chart.label(chart.code_for(role))}"}

    if not sugg and t["amount"] < 0:
        k = mem.key(t["desc"]).split()
        hits = [(mem.words[payee.stem(w)], w) for w in k[1:] if payee.stem(w) in mem.words]
        if hits:
            (code, n), w = max(hits, key=lambda h: h[0][1])
            sugg = {"code": code, "source": "words",
                    "why": f"the word '{w}' was {chart.label(code)} on {n} of this client's other payees"}

    if not sugg and t["amount"] < 0 and model.enabled():
        inner = strip_places(payee.words_text(payee.unwrap(t["desc"], mem.wrappers), ""), mem.places)
        role = model.suggest_role(inner, chart)
        if role:
            sugg = {"code": chart.code_for(role), "source": "model",
                    "why": f"the local model reads '{inner.strip()}' as {chart.label(chart.code_for(role))}; check it"}
            flags["unmatched"] = "new payee placed only by the local model"

    if not sugg:
        if t["amount"] > 0 and acc["kind"] == "bank":
            sugg = {"code": chart.code_for("revenue"), "source": "sign", "why": "money in with no other clue: a deposit?"}
        elif t["amount"] > 0:
            sugg = {"code": chart.code_for("refunds"), "source": "sign", "why": "a credit on the card with no other clue"}
        else:
            sugg = {"code": chart.code_for("ask"), "source": "none", "why": "unknown payee; no memory, no clue in the words"}
            flags["unmatched"] = "new payee the desk cannot place"

    pw = personal_word(text, R)
    is_owner = chart.role(sugg["code"]) == "owner_draw"
    if pw and not is_owner:
        flags["possible_personal"] = f"the word '{pw}' often means a personal purchase"
        auto_ok = False
    if acc.get("use") == "mixed" and sugg["source"] not in ("transfer", "bank"):
        strong = entry and mkind == "exact" and top_code(entry)[1] >= R["personal"]["mixed_card_min_memory"] \
            and top_code(entry)[2] >= 0.999
        if not strong and not is_owner:
            flags["mixed_account"] = f"{acc['name']} is used for business and personal; confirm business purpose"
            auto_ok = False
    if t.get("dup_of"):
        auto_ok = False
    if abs(t["amount"]) >= R["ranges"]["review_at"] * 100 and sugg["source"] != "transfer":
        flags["large"] = f"${abs(t['amount']) / 100:,.2f} is at or above the ${R['ranges']['review_at']:,} review line"
        auto_ok = False
    if flags.get("out_of_range"):
        auto_ok = False
    if auto_ok and not direction_agrees(t, sugg, entry if sugg["source"] == "memory" else None, chart, flags):
        auto_ok = False
    if t["amount"] == 0:
        flags["zero"] = "a line for $0.00: a hold, an authorisation or a misread amount"
        auto_ok = False
    t["sugg"] = sugg
    if sugg["source"] in ("model", "words", "sign", "none"):
        auto_ok = False  # a guess from words or the local model is never posted without a person
    t["status"] = "auto" if auto_ok else "review"
    return t
