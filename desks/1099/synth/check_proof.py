"""Generator self-check for the proof sidecars (prior_year.json and bank_payments.csv).

Run against a freshly generated office before any reader sees it:
  python3 -m synth.check_proof DIR

The office is then deleted by the caller. The desk never reads a self-check office.
Not Boyd-signed.
"""
import csv
import json
import os
import re
import sys

BANNED = {"boyd", "miranda", "charlotte", "victor", "chris", "christopher"}


def tin9(v):
    return re.sub(r"\D", "", v or "")


def walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from walk_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from walk_strings(v)


def tin_ok(t, typ=""):
    d = tin9(t)
    if len(d) != 9:
        return False
    if typ == "EIN" or (typ != "SSN" and d.startswith("98")):
        return d.startswith("98")
    if typ == "SSN" or d[0] == "9":
        return d[0] == "9"
    return d.startswith("98") or d[0] == "9"


def check_client(folder, ct):
    errs = []
    prior_path = os.path.join(folder, "prior_year.json")
    bank_path = os.path.join(folder, "bank_payments.csv")
    if not os.path.isfile(prior_path):
        errs.append(f"{folder}: missing prior_year.json")
        return errs
    if not os.path.isfile(bank_path):
        errs.append(f"{folder}: missing bank_payments.csv")
        return errs
    with open(prior_path) as f:
        prior = json.load(f)
    forms = prior.get("forms") or []
    w9s = ct.get("w9") or {}
    vendors = ct.get("vendors") or []
    by_tin = {}
    for fn, w in w9s.items():
        t = tin9(w.get("tin"))
        if t:
            by_tin.setdefault(t, []).append((fn, w))
    for row in forms:
        t = tin9(row.get("tin"))
        typ = row.get("tin_type") or ""
        if not tin_ok(row.get("tin"), typ):
            errs.append(f"{folder}: prior-year TIN not a 9XX SSN or 98- EIN: {row.get('tin')}")
        hits = by_tin.get(t) or []
        if not hits:
            # allowed: a prior-year payee need not still have a W-9 in this inbox, but
            # the generator currently only emits priors for current W-9 identities
            errs.append(f"{folder}: prior-year TIN {t} has no matching W-9 identity")
            continue
        w = hits[0][1]
        if (row.get("name") or "") != (w.get("name") or "") or (row.get("business") or "") != (w.get("business") or ""):
            # moved vendors may keep last year's address; the legal name must still match
            errs.append(f"{folder}: prior-year name/business does not match the W-9 for TIN {t}")
        if (row.get("classification") or "") != (w.get("classification") or ""):
            errs.append(f"{folder}: prior-year class does not match the W-9 for TIN {t}")
    # no two prior rows share a TIN
    tins = [tin9(r.get("tin")) for r in forms if tin9(r.get("tin"))]
    if len(tins) != len(set(tins)):
        errs.append(f"{folder}: prior-year register has a repeated TIN")
    with open(bank_path, newline="") as f:
        bank = list(csv.DictReader(f))
    # bank totals by Tax ID or Payee should match ledger non-card totals when a TIN is present
    # truth list amounts are on vendors only as forms; re-read payments if present
    # Instead: every bank Tax ID that has 9 digits must be a 9XX/98- invented TIN
    for r in bank:
        t = r.get("Tax ID") or r.get("tin") or ""
        if t and not tin_ok(t):
            errs.append(f"{folder}: bank TIN not invented 9XX/98-: {t}")
    text = " ".join(walk_strings(prior)) + " " + " ".join(walk_strings(bank))
    low = re.findall(r"[A-Za-z]+", text.lower())
    hit = sorted({w for w in low if w in BANNED})
    if hit:
        errs.append(f"{folder}: banned name word(s) in proof sidecars: {', '.join(hit)}")
    return errs


def check(corpus):
    errs = []
    with open(os.path.join(corpus, "truth.json")) as f:
        truth = json.load(f)
    for cid, ct in truth["clients"].items():
        errs.extend(check_client(os.path.join(corpus, cid), ct))
    return errs


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage: python3 -m synth.check_proof DIR")
        return 2
    errs = check(argv[0])
    if errs:
        for e in errs:
            print(e)
        print(f"{len(errs)} problem(s)")
        return 1
    print(f"{argv[0]}: proof sidecars ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
