"""Generate an invented 1099 office: clients, each with a W-9 inbox and a vendor payment list, plus truth.json.

python3 -m synth.gen --variant p1 --seed 7 --clients 2 --vendors 30 --names 1 --out corpus/dev7

Truth is written from each vendor's scenario with the published 2026 figures typed in here on their own
($2,000 NEC/rents/other/medical, $10 royalties: i1099mec Rev. 12-2026), not read from the desk's rules file."""
import argparse
import csv
import json
import os
import random
import shutil

from . import pools as P
from . import subrender, w9render

NEC_T, ROY_T = 2000.00, 10.00

# scenario -> (weight, W-9 present, expected decision, expected review)
SCEN = {
    "sp_nec":         (10, True, "issue", False),
    "ind_small":      (5, True, "no_form", False),
    "partnership":    (4, True, "issue", False),
    "trust_rent":     (2, True, "issue", False),
    "ind_rent":       (3, True, "issue", False),
    "ccorp_nec":      (4, True, "no_form", False),
    "scorp_nec":      (3, True, "no_form", False),
    "llc_p":          (3, True, "issue", True),
    "llc_cs":         (3, True, "no_form", True),
    "exempt5":        (2, True, "no_form", True),
    "atty_corp":      (2, True, "issue", True),
    "med_corp":       (2, True, "issue", True),
    "royalty":        (2, True, "issue", False),
    "missing":        (4, False, "hold", True),
    "missing_small":  (3, False, "no_form", False),
    "card":           (2, True, "no_form", False),
    "goods":          (2, False, "no_form", False),
    "no_tin":         (2, True, "hold", True),
    "moved":          (2, True, "issue", True),
    "mixed":          (2, True, "issue", False),
    "edge_at":        (1, True, "issue", False),
    "edge_under":     (1, True, "no_form", False),
    "said_on_file":   (1, False, "hold", True),
}
VARIANTS = {
    # pass 1: official fillable W-9s (kept fillable, flattened, or clean scans) and clean payment lists
    "p1": {"w9_kinds": [("fields", 4), ("flat", 3), ("scan_pdf", 2), ("scan_png", 1), ("scan_jpg", 1)],
           "list_tin_share": 0.4, "messy_names": False},
    # pass 2: mostly faxed and phone-photographed W-9s, and vendor names typed the way bookkeepers type them
    "p2": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_pdf", 1), ("fax", 3), ("photo", 3)],
           "list_tin_share": 0.3, "messy_names": True},
    # pass 3: every format mixed, messy names, and several payees sharing a name with another vendor on the ledger
    "p3": {"w9_kinds": [("fields", 2), ("flat", 2), ("scan_pdf", 1), ("scan_png", 1), ("scan_jpg", 1), ("fax", 2),
                        ("photo", 2)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 4},
    # pass 4: unseen variation: substitute (vendor- or requester-made) W-9 layouts, some without the certification,
    # and XLSX ledgers with odd headers, title rows, a summary tab first, split address columns and voided checks
    "p4": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 2, "odd_ledger": True, "sub_no_cert": 0.15},
    # round 3 dev: as p4, with substitutes worded from the dev2 pool (a second wording the pass 4 reader never saw)
    "p5": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev2"},
    # round 5 dev: as p5, with substitutes mostly worded from dev3 (question-style and very short labels)
    "p7": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev3"},
    # round 6 dev: as p7, with substitutes mostly worded from dev4 (fresh, for tuning the label model)
    "p8": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev4"},
    # round 7 dev: as p8, with substitutes mostly worded from dev5 (fresh labels and option wordings)
    "p9": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev5"},
    # round 8 dev: as p9, with substitutes mostly worded from dev6 (ERP captions, abbreviated classification, caption layout)
    "p10": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev6"},
    # round 9 dev: as p10, with substitutes mostly worded from dev7 (procurement questionnaire, grid/two-across)
    "p11": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 1), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 1)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev7"},
    # round 10 dev: substitutes mostly worded from dev8 (onboarding-portal printouts, every layout), more faxes
    "p12": {"w9_kinds": [("fields", 1), ("flat", 1), ("scan_jpg", 1), ("fax", 2), ("photo", 1), ("sub_pdf", 3),
                        ("sub_scan", 2), ("sub_photo", 2), ("sub_fax", 3)],
           "list_tin_share": 0.3, "messy_names": True, "twins": 3, "odd_ledger": True, "sub_no_cert": 0.15,
           "sub_pool": "dev8"},
}

# who can have a namesake on the same ledger, and what the namesake is
TWIN_BASE = ("sp_nec", "ind_rent", "mixed", "royalty", "edge_at", "ind_small", "moved")
TWIN_SCEN = ("sp_nec", "sp_nec", "ind_rent", "ind_small", "missing", "mixed")

ABBR = [("Services", "Svcs"), ("Associates", "Assoc"), ("Company", "Co"), (" and ", " & "), (" & ", " and "),
        ("Corporation", "Corp"), ("Incorporated", "Inc"), ("Engineering", "Eng"), ("Management", "Mgmt")]


def messy(name, w9, rng):
    """How a ledger might carry this payee: abbreviations, last-name-first, a dba line, an account number, odd case,
    stray spaces, or a single typo."""
    r = rng.random()
    if r < 0.18:
        for a, b in rng.sample(ABBR, len(ABBR)):
            if a in name:
                return name.replace(a, b, 1)
    if r < 0.30 and w9 and w9.get("classification") == "individual" and " " in w9["name"] and name == w9["name"]:
        first, last = w9["name"].rsplit(" ", 1)
        return f"{last}, {first}"
    if r < 0.42 and w9 and w9.get("business") and w9.get("classification") == "individual":
        return f"{w9['name']} dba {w9['business']}"
    if r < 0.52:
        return f"{name} #{rng.randint(100, 9999)}"
    if r < 0.62:
        return name.upper()
    if r < 0.70:
        return "  " + name.replace(" ", "  ", 1) + " "
    if r < 0.78 and len(name) > 8:
        i = rng.randint(2, len(name) - 3)
        if name[i].isalpha() and name[i + 1].isalpha():
            return name[:i] + name[i + 1] + name[i] + name[i + 2:]
    return name


class Office:
    def __init__(self, seed, names, towns="auto"):
        self.rng = random.Random(seed)
        self.ns = names
        # sets 1-7 keep the original town list unless asked; set 8 on is invented only
        self.towns = P.TOWNS_INVENTED if (towns == "invented" or (towns == "auto" and names >= 8)) else P.TOWNS
        self.used = set()
        self.tins = set()

    def person(self):
        for _ in range(500):
            f, l = self.rng.choice(P.FIRST[self.ns]), self.rng.choice(P.LAST[self.ns])
            if (f, l) not in self.used:
                self.used.add((f, l))
                mi = self.rng.choice("ABCDEFGHJKLMNPRSTW") + ". " if self.rng.random() < 0.3 else ""
                return f"{f} {mi}{l}", l
        raise RuntimeError("name pool exhausted")

    def ssn(self):
        while True:
            t = f"9{self.rng.randint(0, 99):02d}{self.rng.choice([self.rng.randint(70, 88), self.rng.randint(50, 65)]):02d}{self.rng.randint(1, 9999):04d}"
            if t not in self.tins:
                self.tins.add(t)
                return t

    def ein(self):
        while True:
            t = f"98{self.rng.randint(1000000, 9999999)}"
            if t not in self.tins:
                self.tins.add(t)
                return t

    def addr(self):
        town, z = self.rng.choice(self.towns)
        st = f"{self.rng.randint(12, 9890)} {self.rng.choice(P.STREETS[self.ns])}"
        if self.rng.random() < 0.15:
            st += f" Ste {self.rng.randint(100, 420)}"
        return st, f"{town}, MD {z}"

    def corp_name(self, suffix):
        w = self.rng.choice(P.CORP_WORD[self.ns])
        t = self.rng.choice(P.TRADE[self.ns]) if self.rng.random() < 0.6 else self.rng.choice(["Group", "Partners", "Systems", "Supply", "Services"])
        n = f"{w} {t}".replace(" Co", "")
        while n in self.used:
            n = f"{self.rng.choice(P.CORP_WORD[self.ns])} {self.rng.choice(P.TRADE[self.ns])}".replace(" Co", "")
        self.used.add(n)
        return f"{n}{suffix}"


def _split(rng, total, n):
    """Split a total into n payment rows (cents preserved)."""
    if n == 1:
        return [round(total, 2)]
    cuts = sorted(rng.uniform(0.1, 0.9) for _ in range(n - 1))
    parts, prev = [], 0.0
    for c in cuts + [1.0]:
        parts.append(round(total * (c - prev), 2))
        prev = c
    parts[-1] = round(total - sum(parts[:-1]), 2)
    return parts


def _vendor(o, scen, rng):
    """One vendor: W-9 data (or None), payment rows, and truth."""
    a1, a2 = o.addr()
    w9 = None
    list_name = None
    kinds = []                               # (payment type wording, kind, total, method)
    big = lambda: round(rng.choice([rng.uniform(2050, 9800), rng.uniform(2000, 4000), rng.uniform(9000, 48000)]), 2)
    small = lambda: round(rng.uniform(85, 1890), 2)
    nec_words = ["Contract labor", "Professional services", "Subcontractor", "Consulting", "Repairs & maintenance",
                 "Services", "1099-NEC"]
    if scen in ("sp_nec", "ind_small", "royalty", "card", "no_tin", "moved", "mixed", "edge_at", "edge_under", "ind_rent"):
        name, last = o.person()
        biz = f"{last} {rng.choice(P.TRADE[o.ns])}" if rng.random() < 0.55 and scen not in ("ind_rent", "royalty") else ""
        w9 = {"name": name, "business": biz, "classification": "individual", "tin": o.ssn(), "tin_type": "SSN"}
        if biz and rng.random() < 0.3:
            w9["tin"], w9["tin_type"] = o.ein(), "EIN"     # a sole proprietor may give an EIN
        list_name = biz or name
        if scen == "sp_nec" or scen == "moved" or scen == "no_tin":
            kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
        elif scen == "ind_small":
            kinds.append((rng.choice(nec_words), "nec", small(), "Check"))
        elif scen == "royalty":
            kinds.append(("Royalties", "royalties", round(rng.uniform(25, 900), 2), "ACH"))
        elif scen == "card":
            kinds.append((rng.choice(nec_words), "nec", big(), rng.choice(["Credit card", "PayPal", "Venmo"])))
        elif scen == "mixed":
            kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
            kinds.append(("Equipment rental", "rents", big(), "Check"))
        elif scen == "edge_at":
            kinds.append((rng.choice(nec_words), "nec", NEC_T, "Check"))
        elif scen == "edge_under":
            kinds.append((rng.choice(nec_words), "nec", round(NEC_T - rng.choice([0.01, 0.5, 1.0, 12.0]), 2), "Check"))
        elif scen == "ind_rent":
            kinds.append(("Office rent", "rents", big(), "Check"))
        if scen == "no_tin":
            w9["tin"], w9["tin_type"] = "", ""
    elif scen == "partnership":
        l1, l2 = rng.sample(P.LAST[o.ns], 2)
        name = f"{l1} & {l2} {rng.choice(['Partners', 'Associates', rng.choice(P.TRADE[o.ns])])}"
        w9 = {"name": name, "classification": "partnership", "tin": o.ein(), "tin_type": "EIN"}
        kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
    elif scen == "trust_rent":
        _, last = o.person()
        name = f"{last} Family Trust"
        w9 = {"name": name, "classification": "trust", "tin": o.ein(), "tin_type": "EIN"}
        kinds.append(("Rent", "rents", big(), "Check"))
    elif scen in ("ccorp_nec", "scorp_nec", "exempt5"):
        name = o.corp_name(rng.choice([", Inc.", " Inc", " Corp.", " Corporation"]))
        w9 = {"name": name, "classification": "c_corp" if scen != "scorp_nec" else "s_corp", "tin": o.ein(),
              "tin_type": "EIN"}
        if scen == "exempt5":
            w9["exempt_code"] = "5"
        kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
    elif scen in ("llc_p", "llc_cs"):
        name = o.corp_name(rng.choice([" LLC", ", LLC", " L.L.C."]))
        w9 = {"name": name, "classification": "llc", "llc_code": "P" if scen == "llc_p" else rng.choice("CS"),
              "tin": o.ein(), "tin_type": "EIN"}
        kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
    elif scen == "atty_corp":
        l1, l2 = rng.sample(P.LAST[o.ns], 2)
        name = f"{l1} & {l2}, P.C."
        w9 = {"name": name, "classification": "c_corp", "tin": o.ein(), "tin_type": "EIN"}
        kinds.append((rng.choice(["Legal fees", "Attorney fees", "Legal services"]), "attorney_fees", big(), "Check"))
    elif scen == "med_corp":
        name = o.corp_name(rng.choice([" Physical Therapy, P.C.", " Health Services, Inc.", " Medical Group, P.A."]))
        w9 = {"name": name, "classification": rng.choice(["c_corp", "s_corp"]), "tin": o.ein(), "tin_type": "EIN"}
        kinds.append((rng.choice(["Medical services", "Health care", "Medical"]), "medical", big(), "Check"))
    elif scen in ("missing", "said_on_file"):
        name, last = o.person()
        list_name = f"{last} {rng.choice(P.TRADE[o.ns])}" if rng.random() < 0.5 else name
        kinds.append((rng.choice(nec_words), "nec", big(), "Check"))
    elif scen == "missing_small":
        name, last = o.person()
        list_name = name
        kinds.append((rng.choice(nec_words), "nec", small(), "Check"))
    elif scen == "goods":
        list_name = o.corp_name(rng.choice([" Supply Co", " Wholesale", " Distributors"]))
        kinds.append((rng.choice(["Merchandise", "Inventory", "Freight", "Supplies"]), "goods", big(), "Check"))
    if w9 is not None:
        w9.setdefault("business", "")
        w9["address"], w9["citystatezip"] = a1, a2
        w9.setdefault("llc_code", "")
        w9.setdefault("exempt_code", "")
        list_name = list_name or w9["name"]
    # payment list address: same as the W-9 except for a vendor that moved
    la1, la2 = a1, a2
    if scen == "moved":
        la1, la2 = o.addr()
    rows = []
    for wording, kind, total, method in kinds:
        n = rng.choice([1, 1, 2, 3, 4, 6, 12]) if total > 300 else 1
        for amt in _split(rng, total, n):
            rows.append({"type": wording, "kind": kind, "amount": amt, "method": method})
    # truth
    totals = {}
    for wording, kind, total, method in kinds:
        if method in ("Credit card", "PayPal", "Venmo"):
            continue
        totals[kind] = round(totals.get(kind, 0.0) + total, 2)
    forms = {}
    box = {"nec": ("1099-NEC", "1a"), "attorney_fees": ("1099-NEC", "1a"), "rents": ("1099-MISC", "1"),
           "royalties": ("1099-MISC", "2"), "medical": ("1099-MISC", "6")}
    corp = w9 is not None and (w9["classification"] in ("c_corp", "s_corp") or w9.get("llc_code") in ("C", "S"))
    for kind, amt in totals.items():
        if kind not in box:
            continue
        thr = ROY_T if kind == "royalties" else NEC_T
        if amt + 1e-9 < thr:
            continue
        if corp and kind in ("nec", "rents", "royalties"):
            continue
        f, b = box[kind]
        forms.setdefault(f, {})[b] = round(forms.get(f, {}).get(b, 0.0) + amt, 2)
    _, has_w9, decision, review = SCEN[scen]
    reportable_any = any((amt >= (ROY_T if k == "royalties" else NEC_T)) for k, amt in totals.items() if k in box)
    truth = {"scenario": scen, "decision": decision, "review": review, "forms": forms, "w9": None,
             "missing_w9": (not has_w9) and reportable_any, "has_w9": has_w9}
    return w9, list_name, (la1, la2), rows, truth


def make_client(o, cid, cname, n_vendors, variant, rng, out):
    V = VARIANTS[variant]
    inbox = os.path.join(out, cid, "inbox")
    os.makedirs(inbox, exist_ok=True)
    names, weights = zip(*[(k, v[0]) for k, v in SCEN.items()])
    # every scenario once, then weighted draws
    scen_list = list(names) + rng.choices(names, weights=weights, k=max(0, n_vendors - len(names)))
    rng.shuffle(scen_list)
    vendors, w9_truth, rows = [], {}, []
    kinds, kw = zip(*V["w9_kinds"])
    fileno = 0
    made = []

    def emit(i, scen, twin=None):
        nonlocal fileno
        w9, list_name, (la1, la2), prow, truth = _vendor(o, scen, rng)
        if twin is not None:
            # a second payee trading under the same name: same list name, its own owner, address and TIN
            list_name = twin["list_name"]
            if w9 is not None and twin["w9"] is not None:
                if twin["w9"].get("business"):
                    w9["business"] = twin["w9"]["business"]
                else:
                    w9["name"] = twin["w9"]["name"]
            truth["twin_of"] = twin["id"]
        vid = f"{cid}-v{i:02d}"
        if w9 is not None:
            fileno += 1
            k = rng.choices(kinds, weights=kw)[0]
            stem = rng.choice([f"W9_{list_name.split()[0]}", f"scan_{fileno:04d}", f"w-9 {list_name[:18]}",
                               f"Doc{rng.randint(1000, 9999)}"])
            stem = "".join(ch if ch.isalnum() or ch in "-_ " else "_" for ch in stem).strip()
            base = os.path.join(inbox, f"{stem}_{fileno:02d}")
            sub = None
            if k.startswith("sub_"):
                sub = {"cert": rng.random() >= V.get("sub_no_cert", 0.0)}
                path = _write_sub(w9, k, base, rng, _sub_pool(o, V, rng), sub["cert"])
            else:
                path = w9render.write(w9, k, base, rng)
            fid = os.path.basename(path)
            w9_truth[fid] = {**{k2: w9[k2] for k2 in ("name", "business", "classification", "llc_code", "exempt_code",
                                                      "address", "citystatezip", "tin", "tin_type")}, "kind": k,
                             "vendor": vid}
            truth["w9"] = fid
            if sub is not None:
                w9_truth[fid]["substitute"] = sub
                truth["substitute"] = sub
                if not sub["cert"] and truth["decision"] == "issue":
                    # a substitute without the certifications is not a valid W-9 (iw9, Substitute Form W-9)
                    truth["decision"], truth["review"] = "hold", True
        give_tin = w9 is not None and w9.get("tin") and rng.random() < V["list_tin_share"]
        list_tin = ""
        if give_tin:
            t = w9["tin"]
            list_tin = f"{t[:2]}-{t[2:]}" if w9["tin_type"] == "EIN" else f"{t[:3]}-{t[3:5]}-{t[5:]}"
        shown = list_name
        if twin is not None:
            shown = twin["shown"]
        elif V["messy_names"]:
            shown = messy(shown, w9, rng)
        elif w9 is not None and rng.random() < 0.3:      # clean-list variants that normalise to the same name
            shown = rng.choice([shown.upper(), shown.replace(",", ""), shown.replace(".", ""), shown.rstrip(".")])
        on_file = "Y" if (w9 is not None and rng.random() < 0.7) or truth["scenario"] == "said_on_file" else ""
        for r in prow:
            rows.append({"vendor": shown, "tin": list_tin, "address": la1, "citystatezip": la2, "amount": r["amount"],
                         "type": r["type"], "method": r["method"], "w9": on_file,
                         "date": f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}", "vid": vid})
        truth.update({"id": vid, "list_name": shown, "list_address": la1, "list_csz": la2,
                      "list_tin": list_tin.replace("-", "")})
        vendors.append(truth)
        made.append({"id": vid, "w9": w9, "list_name": list_name, "shown": shown, "scenario": scen})

    for i, scen in enumerate(scen_list, start=1):
        emit(i, scen)
    # same-name pairs: a second payee under an existing vendor's name
    ok = [m for m in made if m["scenario"] in TWIN_BASE]
    rng.shuffle(ok)
    for j, target in enumerate(ok[:V.get("twins", 0)]):
        emit(len(scen_list) + j + 1, rng.choice(TWIN_SCEN), twin=target)
    # a W-9 on file for a vendor not paid this year
    if rng.random() < 0.8:
        name, _ = o.person()
        a1, a2 = o.addr()
        w9 = {"name": name, "business": "", "classification": "individual", "tin": o.ssn(), "tin_type": "SSN",
              "address": a1, "citystatezip": a2, "llc_code": "", "exempt_code": ""}
        fileno += 1
        ok_ = rng.choices(kinds, weights=kw)[0]
        ob = os.path.join(inbox, f"scan_{fileno:04d}_old")
        path = (_write_sub(w9, ok_, ob, rng, _sub_pool(o, V, rng), True) if ok_.startswith("sub_")
                else w9render.write(w9, ok_, ob, rng))
        w9_truth[os.path.basename(path)] = {**{k2: w9[k2] for k2 in w9}, "kind": "orphan", "vendor": None}
    rows.sort(key=lambda r: r["date"])
    fmt = "xlsx" if rng.random() < 0.5 else "csv"
    if V.get("odd_ledger"):
        fmt = "xlsx"
        _write_odd_list(rows, os.path.join(out, cid, "payments.xlsx"), rng, "held" if o.ns >= 5 else "dev")
    else:
        _write_list(rows, os.path.join(out, cid, f"payments.{fmt}"), fmt, rng)
    t1, t2 = o.addr()
    client = {"id": cid, "name": cname, "tin": o.ein(), "address": t1, "citystatezip": t2,
              "phone": f"(410) 555-{rng.randint(100, 199):04d}", "tax_year": 2026}
    with open(os.path.join(out, cid, "client.json"), "w") as f:
        json.dump(client, f, indent=1)
    _write_proof_sources(os.path.join(out, cid), client, vendors, made, rows, rng)
    return {"client": client, "vendors": vendors, "w9": w9_truth, "list": f"payments.{fmt}"}


CARD_METHODS = {"Credit card", "PayPal", "Venmo"}


def _write_proof_sources(folder, client, vendors, made, rows, rng):
    """Write prior_year.json and bank_payments.csv for the proof layer. Prior-year names, TINs and
    addresses come from this year's W-9 identity (the legal file), not from a messy list name.
    About one vendor in six is treated as new this year and is left off the register. Bank lines
    are the non-card payment rows, so totals tie to the ledger by construction. Invented data only.
    """
    by_id = {m["id"]: m for m in made}
    forms = []
    for truth in vendors:
        m = by_id.get(truth["id"]) or {}
        w9 = m.get("w9")
        if not w9 or not w9.get("tin"):
            continue
        if rng.random() < 0.15:
            continue
        addr, csz = w9.get("address") or "", w9.get("citystatezip") or ""
        if truth.get("scenario") == "moved":
            addr, csz = truth.get("list_address") or addr, truth.get("list_csz") or csz
        issued = truth.get("decision") in ("issue", "hold") and truth.get("forms")
        form_name, boxes = "", {}
        if issued:
            # truth["forms"] is {form: {box: amt}}
            if isinstance(truth["forms"], dict) and truth["forms"]:
                form_name = sorted(truth["forms"])[0]
                boxes = truth["forms"][form_name]
            elif isinstance(truth["forms"], list) and truth["forms"]:
                form_name = truth["forms"][0].get("form") or ""
                boxes = truth["forms"][0].get("boxes") or {}
        forms.append({
            "name": w9.get("name") or "", "business": w9.get("business") or "",
            "tin": w9.get("tin") or "", "tin_type": w9.get("tin_type") or "",
            "address": addr, "citystatezip": csz,
            "classification": w9.get("classification") or "", "llc_code": w9.get("llc_code") or "",
            "form": form_name, "boxes": boxes,
            "amount": round(sum(r["amount"] for r in rows if r.get("vid") == truth["id"]
                                and r.get("method") not in CARD_METHODS), 2),
        })
    prior = {"tax_year": int(client.get("tax_year") or 2026) - 1,
             "payer": {"name": client.get("name"), "tin": client.get("tin")},
             "source": "prior-year 1099 register (invented office; not filed)",
             "forms": forms}
    with open(os.path.join(folder, "prior_year.json"), "w") as f:
        json.dump(prior, f, indent=1)
    with open(os.path.join(folder, "bank_payments.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Payee", "Tax ID", "Address", "City State Zip", "Amount", "Code", "Memo"])
        for r in rows:
            if r.get("method") in CARD_METHODS:
                continue
            w.writerow([r["date"], r["vendor"], r.get("tin") or "", r.get("address") or "",
                        r.get("citystatezip") or "", f"{r['amount']:.2f}", r.get("type") or "",
                        "vendor payment"])



HEAD = {"vendor": "Vendor", "tin": "Tax ID", "address": "Address", "citystatezip": "City State Zip", "amount": "Amount",
        "type": "Account", "method": "Paid by", "w9": "W-9 on file", "date": "Date"}


def _write_list(rows, path, fmt, rng):
    cols = ["date", "vendor", "tin", "address", "citystatezip", "type", "method", "amount", "w9"]
    if fmt == "csv":
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow([HEAD[c] for c in cols])
            for r in rows:
                w.writerow([f"{r[c]:,.2f}" if c == "amount" else r[c] for c in cols])
    else:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Vendor payments"
        ws.append(["Vendor payments 2026 (invented demo data)"])
        ws.append([])
        ws.append([HEAD[c] for c in cols])
        for r in rows:
            ws.append([r[c] for c in cols])
        wb.save(path)


def _sub_pool(o, V, rng):
    """Substitute wording: pass 5 (name set 6) only from synth/wording5b.py (written after the round 3 reader was
    sealed; synth/wording5.py was retired, see PREREG-PASS5.md), pass 4 (set 5) from the 'held' pool, dev offices
    from 'dev' or, for variant p5, mostly 'dev2'."""
    if o.ns == 28:
        from . import wording27
        return wording27.pool(rng)
    if o.ns == 27:
        from . import wording26
        return wording26.pool(rng)
    if o.ns == 26:
        from . import wording25
        return wording25.pool(rng)
    if o.ns == 25:
        from . import wording24
        return wording24.pool(rng)
    if o.ns == 24:
        from . import wording23
        return wording23.pool(rng)
    if o.ns == 23:
        from . import wording22
        return wording22.pool(rng)
    if o.ns == 22:
        from . import wording21
        return wording21.pool(rng)
    if o.ns == 21:
        from . import wording20
        return wording20.pool(rng)
    if o.ns == 20:
        from . import wording19
        return wording19.pool(rng)
    if o.ns == 19:
        from . import wording18
        return wording18.pool(rng)
    if o.ns == 18:
        from . import wording17
        return wording17.pool(rng)
    if o.ns == 17:
        from . import wording16
        return wording16.pool(rng)
    if o.ns == 16:
        from . import wording15
        return wording15.pool(rng)
    if o.ns == 15:
        from . import wording14
        return wording14.pool(rng)
    if o.ns == 14:
        from . import wording13
        return wording13.pool(rng)
    if o.ns == 13:
        from . import wording12
        return wording12.pool(rng)
    if o.ns == 12:
        from . import wording11
        return wording11.pool(rng)
    if o.ns == 11:
        from . import wording10
        return wording10.pool(rng)
    if o.ns == 10:
        from . import wording9
        return wording9.pool(rng)
    if o.ns == 9:
        from . import wording8
        return wording8.pool(rng)
    if o.ns == 8:
        from . import wording7
        return wording7.pool(rng)
    if o.ns == 7:
        from . import wording6
        return wording6.pool(rng)
    if o.ns == 6:
        from . import wording5b
        return wording5b.pool(rng)
    if o.ns == 5:
        return "held"
    if V.get("sub_pool") == "dev8" and o.ns <= 4:
        from . import wording_dev6, wording_dev7, wording_dev8
        r = rng.random()
        return wording_dev8.pool(rng) if r < 0.7 else (wording_dev7.pool(rng) if r < 0.9 else wording_dev6.pool(rng))
    if V.get("sub_pool") == "dev7" and o.ns <= 4:
        from . import wording_dev5, wording_dev6, wording_dev7
        r = rng.random()
        return wording_dev7.pool(rng) if r < 0.7 else (wording_dev6.pool(rng) if r < 0.9 else wording_dev5.pool(rng))
    if V.get("sub_pool") == "dev6" and o.ns <= 4:
        from . import wording_dev4, wording_dev5, wording_dev6
        r = rng.random()
        return wording_dev6.pool(rng) if r < 0.7 else (wording_dev5.pool(rng) if r < 0.9 else wording_dev4.pool(rng))
    if V.get("sub_pool") == "dev5" and o.ns <= 4:
        from . import wording_dev3, wording_dev4, wording_dev5
        r = rng.random()
        return wording_dev5.pool(rng) if r < 0.7 else (wording_dev4.pool(rng) if r < 0.9 else wording_dev3.pool(rng))
    if V.get("sub_pool") == "dev4" and o.ns <= 4:
        from . import wording_dev3, wording_dev4
        r = rng.random()
        return wording_dev4.pool(rng) if r < 0.7 else (wording_dev3.pool(rng) if r < 0.85 else "dev2")
    if V.get("sub_pool") == "dev3" and o.ns <= 4:
        from . import wording_dev3
        r = rng.random()
        return wording_dev3.pool(rng) if r < 0.5 else ("dev2" if r < 0.75 else "dev")
    if V.get("sub_pool") == "dev2":
        return "dev2" if rng.random() < 0.7 else "dev"
    return "dev"


def _write_sub(w9, kind, base, rng, pool, cert):
    """A substitute W-9 (synth/subrender.py) as received: the PDF itself, a scan, a phone photo or a fax."""
    pdf = subrender.render(w9, rng, pool=pool, cert=cert)
    if kind == "sub_pdf":
        p = base + ".pdf"
        with open(p, "wb") as f:
            f.write(pdf)
        return p
    how = {"sub_scan": rng.choice(["scan_pdf", "scan_png", "scan_jpg"]), "sub_photo": "photo", "sub_fax": "fax"}[kind]
    return w9render.write(dict(w9, _pdf=pdf), how, base, rng)


# odd ledger headers. 'dev' for name sets 1-4; 'held' only for name set 5 (pass 4).
ODD_HEAD = {
    "dev": {"vendor": ["Payee", "Vendor Name", "Supplier"], "tin": ["Tax ID #", "EIN/SSN", "Federal ID"],
            "address": ["Street", "Address 1", "Remit Address"], "city": ["City"], "state": ["ST", "State"],
            "zip": ["Zip Code", "Postal Code"], "citystatezip": ["City, State Zip", "Address 2"],
            "amount": ["Amt Paid", "Payment Amount"], "debit": ["Debit"], "credit": ["Credit"],
            "type": ["GL Account", "Expense Category"], "method": ["Pay Method", "Paid Via"],
            "w9": ["W-9 Rec'd", "W9?"], "date": ["Check Date", "Txn Date"], "vno": ["Vendor No.", "Vendor ID"],
            "memo": ["Memo", "Description"]},
    "held": {"vendor": ["Remit-To Name", "Pay To", "Vendor / Payee (DBA)", "Beneficiary"],
             "tin": ["TIN (SSN/EIN)", "Taxpayer ID No.", "Fed Tax ID"],
             "address": ["Remit-To Street", "Mailing Addr Line 1", "Addr."], "city": ["Town", "City"],
             "state": ["St.", "State/Prov"], "zip": ["ZIP+4", "Postal"], "citystatezip": ["City/St/Zip",
                                                                                         "Mailing Addr Line 2"],
             "amount": ["Disbursed ($)", "Net Pmt Amt", "Total Spend"], "debit": ["Debit Amt"], "credit": ["Credit Amt"],
             "type": ["Nature of Payment", "COA Acct", "Purpose", "Expense Class"],
             "method": ["Tender Type", "Instrument", "Payment Form"], "w9": ["W-9 on File (Y/N)", "W9 Status"],
             "date": ["Posting Date", "Date Paid"], "vno": ["Vendor #", "Supplier Code"],
             "memo": ["Reference", "Line Memo"]},
}


def _write_odd_list(rows, path, rng, pool):
    """An XLSX export from some other bookkeeping system: odd header names, a summary tab in front, title rows, split
    city/state/zip or an 'address line 2' holding the city line, a vendor number column, and on half of them separate
    debit and credit columns with voided checks (a debit and an equal credit) mixed in."""
    import openpyxl
    H = ODD_HEAD[pool]
    pick = lambda k: rng.choice(H[k])
    split_csz = rng.random() < 0.5
    debit_credit = rng.random() < 0.5
    cols = ["date", "vno", "vendor", "tin", "address"] + (["city", "state", "zip"] if split_csz else ["citystatezip"])
    cols += ["type", "method"] + (["debit", "credit"] if debit_credit else ["amount"]) + ["w9", "memo"]
    tail = cols[4:]
    rng.shuffle(tail)                                       # keep the first columns, shuffle the rest
    cols = cols[:4] + tail
    heads = {c: pick(c) for c in cols}
    vno = {}
    out = []
    for r in rows:
        vno.setdefault(r["vendor"], f"{rng.choice(['V', 'S', 'AP'])}-{100 + len(vno)}")
        city, rest = (r["citystatezip"].split(",", 1) + [""])[:2]
        st, zp = (rest.strip().split(" ", 1) + [""])[:2]
        base = {"date": r["date"], "vno": vno[r["vendor"]], "vendor": r["vendor"], "tin": r["tin"],
                "address": r["address"], "city": city.strip(), "state": st, "zip": zp, "citystatezip": r["citystatezip"],
                "type": r["type"], "method": r["method"], "w9": r["w9"], "memo": ""}
        out.append({**base, "amount": r["amount"], "debit": r["amount"], "credit": None})
        if debit_credit and rng.random() < 0.06:            # a voided check: paid, then reversed in full
            v = round(rng.uniform(150, 2500), 2)
            out.append({**base, "amount": v, "debit": v, "credit": None, "memo": "check later voided"})
            out.append({**base, "amount": -v, "debit": None, "credit": v, "memo": "VOID"})
    wb = openpyxl.Workbook()
    ws0 = wb.active
    ws0.title = rng.choice(["Summary", "Notes", "Read me"])
    ws0.append(["Accounts payable export (invented demo data)"])
    ws0.append(["Total disbursed", round(sum(r["amount"] for r in out), 2)])
    ws = wb.create_sheet(rng.choice(["AP Detail", "Disbursements", "Vendor Payments"]))
    for _ in range(rng.randint(1, 3)):
        ws.append([rng.choice(["Vendor disbursement detail", "Jan-Dec 2026", "Prepared from AP ledger", ""])])
    ws.append([heads[c] for c in cols])
    for r in out:
        ws.append([r[c] for c in cols])
    wb.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="p1", choices=sorted(VARIANTS))
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--clients", type=int, default=2)
    ap.add_argument("--vendors", type=int, default=30)
    ap.add_argument("--names", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--towns", default="auto", choices=["auto", "invented", "legacy"])
    a = ap.parse_args(argv)
    if os.path.exists(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    rng = random.Random(a.seed)
    o = Office(a.seed * 7 + 1, a.names, a.towns)
    biz = ["Harbor Lantern Cafe LLC", "Kettle Pond Veterinary PLLC", "Saltmeadow Marine Repair Inc", "Gristmill Bakery LLC",
           "Wren Hollow Dental Lab LLC", "Chalkstone Print Shop Inc"]
    office = "Marlowe Creek Tax Books (invented)"
    if a.names == 5:      # pass 4 gets its own invented office and payers (sets 1-4 keep the list above)
        office = "Tidewell Ledger Partners (invented)"
        biz = ["Brinehollow Kayak Outfitters LLC", "Quarrystone Framing Gallery Inc", "Fennick Lane Pottery LLC",
               "Saltbox Hearth Bakery Inc", "Larchmere Bicycle Works LLC", "Cobblewick Tea Room LLC"]
    if a.names == 6:      # pass 5: its own invented office and payers
        office = "Hopkiln Row Accounts (invented)"
        biz = ["Dappledown Cider Press LLC", "Coracle Bay Boatyard Inc", "Wattlebrook Weaving Studio LLC",
               "Thimblewick Bookshop Inc", "Flaxmill Lane Florist LLC", "Spindle & Hearth Candles LLC"]
    if a.names == 7:      # pass 6: its own invented office and payers
        office = "Millrace Yard Bookkeeping (invented)"
        biz = ["Sheepwash Lane Creamery LLC", "Lapwing Point Kayaks Inc", "Tithe Barn Antiques LLC",
               "Packhorse Bridge Bakery Inc", "Dovecot Hill Pottery LLC", "Malthouse Row Brewers LLC"]
    if a.names == 8:      # pass 7: its own invented office and payers
        office = "Sawpit Lane Ledgers (invented)"
        biz = ["Haybarn Cheese Dairy LLC", "Tollgate Cycle Hire Inc", "Wharfside Chandlery LLC",
               "Smithy Row Forge Inc", "Kilnhouse Glassworks LLC", "Ropery Yard Sailmakers LLC"]
    if a.names == 10:     # pass 9: its own invented office and payers
        office = "Quillwort Yard Payables (invented)"
        biz = ["Cindergate Pottery Works LLC", "Bellwether Barge Hire Inc", "Saltcote Rope Walk LLC",
               "Thornbury Lantern Shop Inc", "Hayloft Lane Cidery LLC", "Pinfold Corner Bakery LLC"]
    if a.names == 13:     # pass 12: its own invented office and payers
        office = "Merrowgate Yard Accounts (invented)"
        biz = ["Quernstone Malt House LLC", "Fallowmere Cooperage Inc", "Ravelsby Tackle Works LLC",
               "Cinderbrook Lime Kilns Inc", "Shuttlecombe Mill Shop LLC", "Hollinshaw Ferry Stores LLC"]
    if a.names == 14:     # pass 13: its own invented office and payers
        office = "Wainrope Quay Ledgers (invented)"
        biz = ["Haustroil Pound Works LLC", "Pelmwent Culvert Yard Inc", "Ruynesk Keelson Shop LLC",
               "Dwilquern Stop Plank Co Inc", "Cethholt Towpath Stores LLC", "Broamholt Staunch House LLC"]
    if a.names == 15:     # pass 14: its own invented office and payers
        office = "Dewpond Gate Accounts (invented)"
        biz = ["Pitwether Flint Works LLC", "Turfcombe Lynchet Yard Inc", "Pondlinch Dew Shop LLC",
               "Coppicen Shaw Stores Inc", "Stonesar Setting House LLC", "Foldshaw Wether Works Inc"]
    if a.names == 16:     # pass 15: its own invented office and payers
        office = "Saltern Warth Payables (invented)"
        biz = ["Brinefleet Pan Works LLC", "Warthcove Bank Yard Inc", "Gutreef Sluice Shop LLC",
               "Sluicefen Creek Stores Inc", "Wrackmere Tide Gate LLC", "Marshwin Wall House Inc"]
    if a.names == 17:     # pass 16: its own invented office and payers
        office = "Grykecroft Lime Books (invented)"
        biz = ["Grykewall Stone Works LLC", "Clintlime Kiln Yard Inc", "Scarpkiln Scree Shop LLC",
               "Screestack Coping Stores Inc", "Ashlarquarn Setting House LLC", "Throughcope Hearting Works Inc"]
    if a.names == 18:     # pass 17: its own invented office and payers
        office = "Withybed Creel Payables (invented)"
        biz = ["Withyosier Cutting Works LLC", "Creelrod Binding Yard Inc", "Boltskein Winding Shop LLC",
               "Wickerrush Plait Stores Inc", "Splinthoop Bending House LLC", "Twistplait Cane Works Inc"]
    if a.names == 19:     # pass 18: its own invented office and payers
        office = "Copeyard Peal Books (invented)"
        biz = ["Copecrown Casting Works LLC", "Soundbead Filing Yard Inc", "Lipclapper Hanging Shop LLC",
               "Slidersally Guiding Stores Inc", "Tenortreble Tuning House LLC", "Pealchange Ringing Works Inc"]
    if a.names == 20:     # pass 19: its own invented office and payers
        office = "Gallerybank Loom Payables (invented)"
        biz = ["Gallerycornice Coating Works LLC", "Astragalhelix Winding Yard Inc", "Dioptrcatoptr Polishing Shop LLC",
               "Fresnelcharact Timing Stores Inc", "Leadingfairway Mooring House LLC", "Buoyagespar Coating Works Inc"]
    if a.names == 21:     # pass 20: its own invented office and payers
        office = "Composchase Locking Books (invented)"
        biz = ["Composchase Locking Works LLC", "Quoinfurniture Tightening Yard Inc", "Friskettympan Setting Shop LLC",
               "Platenimpress Dressing Stores Inc", "Inkbrayer Timing House LLC", "Galleyreglet Spacing Works Inc"]
    if a.names == 22:     # pass 21: its own invented office and payers
        office = "Yealmligger Reed Payables (invented)"
        biz = ["Yealmligger Drawing Works LLC", "Swayspar Binding Yard Inc", "Ligwattle Weaving Shop LLC",
               "Haelmridge Capping Stores Inc", "Cresteaves Cutting House LLC", "Gableapron Dressing Works Inc"]
    if a.names == 23:     # pass 22: its own invented office and payers
        office = "Crozechime Cooperage Books (invented)"
        biz = ["Crozechime Ring Works LLC", "Bilgehoop Driving Yard Inc", "Stavebung Jointing Shop LLC",
               "Crozecant Cutting Stores Inc", "Chimehead Fitting House LLC", "Doweltruss Tightening Works Inc"]
    if a.names == 24:     # pass 23: its own invented office and payers
        office = "Cringleleech Sail Payables (invented)"
        biz = ["Cringleleech Splicing Works LLC", "Clewtack Binding Yard Inc", "Boltgrommet Stitching Shop LLC",
               "Seizehank Sliding Stores Inc", "Slugthimble Serving House LLC", "Fairleadcleat Fitting Works Inc"]
    if a.names == 25:     # pass 24: its own invented office and payers
        office = "Lucamhurst Mill Payables (invented)"
        biz = ["Lucamhurst Framing Works LLC", "Quanttenter Dressing Yard Inc", "Mealspout Lining Shop LLC",
               "Damselhopper Feeding Stores Inc", "Millrindstone Cutting House LLC", "Sackhoistshoe Facing Works Inc"]
    if a.names == 26:     # pass 25: its own invented office and payers
        office = "Fuseepallet Clock Payables (invented)"
        biz = ["Escapepallet Cutting Works LLC", "Fuseeverge Winding Yard Inc", "Balancearbor Timing Shop LLC",
               "Springbarrel Tempering Stores Inc", "Clickratchet Setting House LLC", "Motioncannon Fitting Works Inc"]
    if a.names == 27:     # pass 26: its own invented office and payers
        office = "Copecrook Foundry Payables (invented)"
        biz = ["Copecrook Casting Works LLC", "Lipwaist Moulding Yard Inc", "Crowncanon Tuning Shop LLC",
               "Clapperstock Fettling Stores Inc", "Gudgeonstay Frame House LLC", "Sallytenor Hanging Works Inc"]
    if a.names == 28:     # pass 27: its own invented office and payers
        office = "Gatherpontil Glasshouse Payables (invented)"
        biz = ["Gatherpontil Blowing Works LLC", "Marverlehr Annealing Yard Inc", "Gloryjack Cane Shop LLC",
               "Culletpunty Cutting Stores Inc", "Yokecrimp Mould House LLC", "Meresprunt Finishing Works Inc"]
    if a.names == 12:     # pass 11: its own invented office and payers
        office = "Lanternfold Square Payables (invented)"
        biz = ["Saddlequern Seed Merchants LLC", "Pebblewick Ironmongery Inc", "Stonechat Lane Printers LLC",
               "Larkspindle Ropeworks Inc", "Wherrywood Boat Stores LLC", "Brackenholm Glaziers LLC"]
    if a.names == 11:     # pass 10: its own invented office and payers
        office = "Gatehouse Mews Remittances (invented)"
        biz = ["Moorgate Sundry Supplies LLC", "Ferrycroft Boatyard Inc", "Larchfield Apiary LLC",
               "Quaystone Signwriters Inc", "Coppice End Joinery LLC", "Swallowtail Market Hall LLC"]
    if a.names == 9:      # pass 8: its own invented office and payers
        office = "Tenterhook Close Tax Desk (invented)"
        biz = ["Fullingmill Felt Works LLC", "Cresset Lane Lamps Inc", "Wheelwright Yard Carts LLC",
               "Tanpit Row Leathers Inc", "Spinning Gate Yarns LLC", "Weighbridge Corner Grocers LLC"]
    rng.shuffle(biz)
    truth = {"office": office, "variant": a.variant, "seed": a.seed, "names": a.names,
             "tax_year": 2026, "clients": {}}
    for c in range(a.clients):
        cid = f"c{c + 1}"
        truth["clients"][cid] = make_client(o, cid, biz[c % len(biz)], a.vendors, a.variant, rng, a.out)
    with open(os.path.join(a.out, "truth.json"), "w") as f:
        json.dump(truth, f, indent=1)
    nv = sum(len(c["vendors"]) for c in truth["clients"].values())
    nw = sum(len(c["w9"]) for c in truth["clients"].values())
    print(f"{a.out}: {a.clients} clients, {nv} vendors, {nw} W-9 files (variant {a.variant}, seed {a.seed})")


if __name__ == "__main__":
    main()
