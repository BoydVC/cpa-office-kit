"""Build one corpus (variant A = dev, B = held for pass 2, C = held for pass 3, D = held for pass 4): a roster of households with last year's document checklist, and one mixed intake folder
(the way documents really arrive: scans, portal PDFs, phone photos, all in one place).

    python3 -m synth.gen --variant A --seed 52 --households 8 --out corpus/dev
"""
import argparse
import json
import os
import random

from . import content as C
from . import decoys as D
from . import people as P
from . import irs
from . import render as R
from . import vendor as VD
from .layouts import VARIANTS, Style, render

DAMAGE = {
    "A": [("digital", 0.22), ("scan", 0.30), ("skew", 0.15), ("lowdpi", 0.12), ("fax", 0.06), ("phone", 0.15)],
    "B": [("digital", 0.20), ("scan", 0.25), ("skew", 0.17), ("lowdpi", 0.13), ("fax", 0.07), ("phone", 0.18)],
    # C (pass 3): far more faxes, mostly in the new fax-server style (1-bit, header line, streaks, standard/fine)
    "C": [("digital", 0.17), ("scan", 0.20), ("skew", 0.10), ("lowdpi", 0.08), ("fax", 0.10), ("faxc", 0.20),
          ("phone", 0.15)],
    # D (pass 4): e-fax grey photocopy faxes in standard mode, half with a cover sheet in front
    "D": [("digital", 0.15), ("scan", 0.20), ("skew", 0.10), ("lowdpi", 0.07), ("fax", 0.05), ("faxc", 0.07),
          ("faxd", 0.21), ("phone", 0.15)],
    # E (pass 5): fax-server TIFFs from a fading thermal machine (1-bit G4, fine mode), some behind a cover page
    "E": [("digital", 0.14), ("scan", 0.18), ("skew", 0.10), ("lowdpi", 0.06), ("fax", 0.05), ("faxc", 0.05),
          ("faxd", 0.07), ("faxe", 0.18), ("phone", 0.17)],
    # F (pass 6): standard-mode Group 3 fax TIFFs (some pages upside down, cover sheets, transmission reports), and
    # phone scanner app black-and-white PDFs
    "F": [("digital", 0.13), ("scan", 0.13), ("skew", 0.07), ("lowdpi", 0.05), ("fax", 0.05), ("faxc", 0.04),
          ("faxd", 0.04), ("faxe", 0.06), ("faxf", 0.18), ("appscan", 0.12), ("phone", 0.13)],
    # G (pass 7): pages scanned sideways (90 degrees either way) or upside down, phone photos taken sideways,
    # fine-mode Group 4 fax-server TIFFs with a receive header (some pages sideways), plus every older kind
    "G": [("digital", 0.13), ("scan", 0.13), ("skew", 0.06), ("lowdpi", 0.04), ("fax", 0.04), ("faxc", 0.04),
          ("faxe", 0.04), ("faxf", 0.05), ("appscan", 0.08), ("rot", 0.10), ("flip", 0.05), ("faxg", 0.10),
          ("phone", 0.14)],
    # H (pass 8): photocopies of printouts, faded light scans, phone photos taken upside down, e-fax 1-bit PDFs
    # with a 'Received ... Page n of m' footer (some pages upside down), plus every older kind
    "H": [("digital", 0.12), ("scan", 0.10), ("skew", 0.05), ("lowdpi", 0.04), ("fax", 0.03), ("faxc", 0.03),
          ("faxe", 0.03), ("faxf", 0.04), ("faxg", 0.05), ("appscan", 0.06), ("rot", 0.05), ("flip", 0.03),
          ("copy", 0.08), ("dark", 0.06), ("faxh", 0.09), ("phoneflip", 0.04), ("phone", 0.10)],
    # I (pass 9): fax-server PDFs with a white-on-black header bar and lost lines, scans of pages date-stamped
    # 'RECEIVED' across the text, photos of folded and crumpled pages, scans with a transmittal letter in front of the
    # form, plus every older kind
    "I": [("digital", 0.11), ("scan", 0.09), ("skew", 0.04), ("lowdpi", 0.03), ("fax", 0.02), ("faxc", 0.03),
          ("faxe", 0.03), ("faxf", 0.03), ("faxg", 0.03), ("faxh", 0.04), ("appscan", 0.04), ("rot", 0.03),
          ("flip", 0.02), ("copy", 0.04), ("dark", 0.03), ("phoneflip", 0.02), ("faxi", 0.09), ("stamp", 0.06),
          ("crumple", 0.05), ("letterfirst", 0.06), ("phone", 0.11)],
    # R (pass 10): the official IRS fillable PDFs (irs/forms, public domain) filled through their form fields with
    # invented data, then printed to image and scanned, photographed at an angle, or faxed in every fax style with
    # cover sheets; the portal copy is the filled PDF itself, fields flattened
    "R": [("digital", 0.10), ("scan", 0.11), ("skew", 0.06), ("lowdpi", 0.04), ("fax", 0.03), ("faxc", 0.04),
          ("faxd", 0.05), ("faxe", 0.05), ("faxf", 0.06), ("faxg", 0.04), ("faxh", 0.05), ("faxi", 0.05),
          ("appscan", 0.03), ("rot", 0.02), ("flip", 0.02), ("copy", 0.04), ("stamp", 0.03), ("letterfirst", 0.03),
          ("phoneflip", 0.03), ("phone", 0.12)],
    # S (pass 11): the official IRS forms again, with more phone photos, grey e-faxes (faxd), the plain fax and a new
    # plain e-fax style (faxj: standard mode, no photocopy), and more 1095-Cs
    "S": [("digital", 0.07), ("scan", 0.08), ("skew", 0.04), ("lowdpi", 0.03), ("fax", 0.07), ("faxc", 0.03),
          ("faxd", 0.10), ("faxe", 0.03), ("faxf", 0.04), ("faxg", 0.03), ("faxh", 0.03), ("faxi", 0.03),
          ("faxj", 0.10), ("appscan", 0.02), ("rot", 0.02), ("flip", 0.02), ("copy", 0.03), ("stamp", 0.03),
          ("letterfirst", 0.02), ("phoneflip", 0.03), ("phone", 0.15)],
}
DAMAGE_PARAMS = {
    "A": {"skew": 2.0, "lowdpi": 110, "rot": 6.0, "persp": 0.025},
    "B": {"skew": 3.0, "lowdpi": 100, "rot": 9.0, "persp": 0.035},
    "C": {"skew": 2.5, "lowdpi": 120, "rot": 8.0, "persp": 0.03},
    "D": {"skew": 2.5, "lowdpi": 110, "rot": 8.5, "persp": 0.035},
    "E": {"skew": 3.0, "lowdpi": 105, "rot": 9.5, "persp": 0.04},
    "F": {"skew": 2.8, "lowdpi": 100, "rot": 10.0, "persp": 0.04},
    "G": {"skew": 2.6, "lowdpi": 105, "rot": 9.0, "persp": 0.04},
    "H": {"skew": 2.4, "lowdpi": 110, "rot": 8.0, "persp": 0.045},
    "I": {"skew": 2.6, "lowdpi": 105, "rot": 8.5, "persp": 0.04},
    "R": {"skew": 2.6, "lowdpi": 105, "rot": 8.5, "persp": 0.045},
    "S": {"skew": 2.6, "lowdpi": 105, "rot": 8.5, "persp": 0.045},
}
DAMAGE["T"] = DAMAGE["S"]     # T (pass 12) and U (pass 13): vendor layouts (synth/vendor.py), S's damage mix
DAMAGE["U"] = DAMAGE["V"] = DAMAGE["S"]
DAMAGE_PARAMS["T"] = DAMAGE_PARAMS["U"] = DAMAGE_PARAMS["V"] = DAMAGE_PARAMS["S"]
DUPS = {"T": (5, 0.14), "U": (5, 0.14), "V": (5, 0.14), "A": (2, 0.08), "B": (2, 0.08), "C": (4, 0.14), "D": (4, 0.14), "E": (4, 0.14), "F": (4, 0.14), "G": (4, 0.14), "H": (4, 0.14), "I": (4, 0.14), "R": (4, 0.14), "S": (5, 0.14)}
TYPES_WEIGHT = [("W2", 0), ("1099-INT", 0.5), ("1099-DIV", 0.35), ("1099-B", 0.25), ("1098", 0.45), ("1099-NEC", 0.25),
                ("1099-MISC", 0.15), ("K-1", 0.2), ("1095-A", 0.12), ("1095-C", 0.3)]


def pick(rng, table):
    r, acc = rng.random(), 0
    for k, w in table:
        acc += w
        if r < acc:
            return k
    return table[-1][0]


TYPES_WEIGHT_S = [(t, 0.6 if t == "1095-C" else w) for t, w in TYPES_WEIGHT]
OFFICIAL = ("R", "S", "T", "U", "V")      # variants drawn from the official IRS fillable PDFs (T, U: forms with no vendor layout)
VENDOR = ("T", "U", "V")
TYPES_WEIGHT_T = [("W2", 0), ("1099-INT", 0.5), ("1099-DIV", 0.55), ("1099-B", 0.35), ("1098", 0.4), ("1099-NEC", 0.4),
                  ("1099-MISC", 0.3), ("K-1", 0.15), ("1095-A", 0.1), ("1095-C", 0.3)]


def prior_year(rng, hh, weights=TYPES_WEIGHT):
    """Last year's received documents for a household: (type, payer, person index)."""
    items = []
    for i, _ in enumerate(hh["people"]):
        if rng.random() < 0.85:
            items.append(("W2", rng.choice(P.EMPLOYERS), i))
        if rng.random() < 0.25:
            items.append(("W2", rng.choice(P.EMPLOYERS), i))
    for t, w in weights[1:]:
        if rng.random() < w:
            items.append((t, rng.choice(C.PAYER_POOL[t]), rng.randrange(len(hh["people"]))))
    if not items:
        items.append(("1099-INT", rng.choice(P.BANKS), 0))
    # one payer per (type, payer, person)
    return list(dict.fromkeys(items))


def build(variant, seed, n_households, out):
    rng = random.Random(seed)
    V = VARIANTS.get(variant) or VARIANTS["I"]   # R draws its forms from the IRS PDFs; its letters use I's styles
    used = set()
    households, plan = [], []
    for h in range(n_households):
        hh = P.household(rng, used)
        hid = f"C{h + 1:03d}"
        prior = prior_year(rng, hh, TYPES_WEIGHT_S if variant == "S" else TYPES_WEIGHT_T if variant in VENDOR else TYPES_WEIGHT)
        n_missing = 0 if rng.random() < 0.35 else min(len(prior) - 1, rng.choice([1, 1, 2]))
        missing = set(rng.sample(range(len(prior)), max(0, n_missing))) if n_missing > 0 else set()
        received = [it for k, it in enumerate(prior) if k not in missing]
        new = []
        if rng.random() < 0.3:
            t = rng.choice(["1099-NEC", "1099-INT", "K-1", "1099-DIV"])
            new.append((t, rng.choice(C.PAYER_POOL[t]), rng.randrange(len(hh["people"]))))
        households.append({"id": hid, "hh": hh, "prior": prior,
                           "missing": [prior[k] for k in sorted(missing)], "new": new})
        for it in received + new:
            plan.append((hid, hh, it, "new" if it in new else "expected"))
        if rng.random() < 0.5:
            plan.append((hid, hh, ("OTHER", rng.choice(D.KINDS), rng.randrange(len(hh["people"]))), "other"))
    # a stranger's form misfiled into this folder
    stranger = P.household(rng, used)
    plan.append((None, stranger, ("W2", rng.choice(P.EMPLOYERS), 0), "stranger"))
    if n_households > 6:
        plan.append((None, stranger, ("1099-INT", rng.choice(P.BANKS), 0), "stranger"))
    rng.shuffle(plan)
    os.makedirs(os.path.join(out, "inbox"), exist_ok=True)
    docs = []
    dup_done = 0
    for k, (hid, hh, (t, payer, pi), why) in enumerate(plan):
        person = hh["people"][pi]
        if t == "OTHER":
            st = Style(V, rng)
            fn = {"paystub": lambda: D.paystub(rng, st, person, rng.choice(P.EMPLOYERS), C.YEAR),
                  "cover": lambda: D.cover_letter(rng, st, person, rng.choice(P.BROKERS), C.YEAR),
                  "proptax": lambda: D.property_tax(rng, st, person, hh, C.YEAR),
                  "charity": lambda: D.charity(rng, st, person, C.YEAR),
                  "childcare": lambda: D.childcare(rng, st, person, C.YEAR)}[payer]
            pages, label = fn()
            d = {"type": "OTHER", "fields": {}, "note": label}
            meta = {"family": "letter"}
        else:
            d0 = C.MAKERS[t](rng, person, hh, payer)
            fam = VD.choose(variant, t, rng) if variant in VENDOR else None
            parts = []
            if fam == "comp":
                h = next((x for x in households if x["id"] == hid), None)
                have = {(it[0], it[1], it[2]) for it in (h["prior"] + h["new"])} if h else set()
                for pt in VD.part_types(t, rng):
                    if (pt, payer, pi) in have:       # that form arrives on its own: not on this statement
                        continue
                    pd = C.MAKERS[pt](rng, person, hh, payer)
                    pd["payer"], pd["recipient"] = d0["payer"], d0["recipient"]
                    parts.append(pd)
                    if h:      # the statement's other forms are on the client's list (this year's and last year's)
                        (h["new"] if why == "new" else h["prior"]).append((pt, payer, pi))
                pages, meta = VD.COMPOSITE[variant](d0, parts, rng)
            elif fam:
                pages, meta = fam(d0, rng)
            else:
                pages, meta = irs.render(d0, rng) if variant in OFFICIAL else render(d0, V, rng, C.YEAR)
            d = {"type": t, "fields": C.truth_fields(d0), "payer": payer}
            if parts:
                d["parts"] = [{"type": x["type"], "fields": C.truth_fields(x), "payer": payer} for x in parts]
        dmg = pick(rng, DAMAGE[variant])
        copies = [dmg]
        nd, pd = DUPS[variant]
        if t != "OTHER" and dup_done < nd and rng.random() < pd:
            if variant == "R":
                copies.append(rng.choice([m for m in ("phone", "scan", "faxd", "faxe", "faxf", "faxh", "faxi") if m != dmg]))
            elif variant in ("S", "T", "U", "V"):
                copies.append(rng.choice([m for m in ("phone", "scan", "faxd", "faxj", "fax", "faxf", "faxh") if m != dmg]))
            elif variant in ("C", "D", "E", "F", "G", "H", "I"):  # the same form sent again another way: photo, scan or fax
                fx = {"C": "faxc", "D": "faxd", "E": "faxe", "F": "faxf", "G": "faxg", "H": "faxh", "I": "faxi"}[variant]
                copies.append(rng.choice([m for m in ("phone", "scan", fx) if m != dmg]))
            else:
                copies.append("phone" if dmg != "phone" else "scan")
            dup_done += 1
        first_file = None
        for ci, dm in enumerate(copies):
            fname = write(pages, dm, variant, rng, out, len(docs), sender=(d.get("payer") or "") if t != "OTHER" else "",
                          to_name=f"{person['first']} {person['last']}")
            rec = {"file": fname, "client": hid, "person": f"{person['first']} {person['last']}", "why": why,
                   "damage": dm, "pages": len(pages), **meta, **d}
            if ci > 0:
                rec["duplicate_of"] = first_file
            first_file = first_file or fname
            docs.append(rec)
    roster = []
    for h in households:
        ppl = h["hh"]["people"]
        roster.append({
            "id": h["id"], "name": " & ".join(p["first"] for p in ppl) + " " + ppl[0]["last"],
            "people": [{"first": p["first"], "last": p["last"], "ssn_last4": p["ssn"][-4:]} for p in ppl],
            "address": h["hh"]["addr1"] + ", " + h["hh"]["addr2"],
            "prior_year": [{"type": t, "payer": pay, "person": ppl[i]["first"] + " " + ppl[i]["last"]} for t, pay, i in h["prior"]],
        })
    truth = {"variant": variant, "seed": seed, "docs": docs,
             "missing": {h["id"]: [{"type": t, "payer": pay, "person": h["hh"]["people"][i]["first"] + " " + h["hh"]["people"][i]["last"]}
                                   for t, pay, i in h["missing"]] for h in households},
             "new": {h["id"]: [{"type": t, "payer": pay} for t, pay, i in h["new"]] for h in households}}
    with open(os.path.join(out, "clients.json"), "w") as f:
        json.dump({"tax_year": C.YEAR, "firm": "Demo practice", "clients": roster}, f, indent=1)
    with open(os.path.join(out, "truth.json"), "w") as f:
        json.dump(truth, f, indent=1)
    return truth


def _transmittal(rng, sender, to_name):
    """A payer's one-page letter sent with the form ('Enclosed is your tax record ...'); no amounts, no TINs."""
    p = R.Page()
    p.text(36, 40, sender or "Records department", 13, "manrope")
    p.text(36, 62, f"{rng.choice(['January', 'February'])} {rng.randint(2, 27)}, 2026", 9, "franklin")
    p.text(36, 100, f"Dear {to_name},", 10, "franklin")
    body = ["Enclosed is the tax record we are required to send you for last year. Please keep it with your",
            "tax papers and give a copy to the person who prepares your return. If anything on it looks wrong,",
            "call our records line on a weekday and we will send a corrected record.",
            "", "With regards,", "", "Records department"]
    for i, ln in enumerate(body):
        p.text(36, 124 + i * 14, ln, 10, "franklin")
    return p


NAMES = ["scan_{:04d}.pdf", "IMG_{:04d}.jpg", "Document ({}).pdf", "portal_download_{}.pdf", "fax{:05d}.pdf"]


def write(pages, dmg, variant, rng, out, k, sender="", to_name=""):
    prm = DAMAGE_PARAMS[variant]
    n = rng.randint(1000, 9999)
    if dmg == "digital":
        fname = f"portal_download_{n}.pdf"
        R.digital_pdf(pages, os.path.join(out, "inbox", fname))
        return fname
    if dmg == "faxd":
        pp = list(pages)
        if rng.random() < 0.5:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        outimgs = [R.fax_d(im, rng)[0] for im in R.raster(pp, 200)]
        fname = f"eFax_{rng.randint(100000, 999999)}.pdf"
        R.save_aniso_pdf(outimgs, os.path.join(out, "inbox", fname), (204, 98))
        return fname
    if dmg == "faxj":
        pp = list(pages)
        if rng.random() < 0.35:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        outimgs = [R.fax_j(im, rng)[0] for im in R.raster(pp, 200)]
        fname = f"efax-{rng.randint(10000000, 99999999)}.pdf"
        R.save_aniso_pdf(outimgs, os.path.join(out, "inbox", fname), (204, 98))
        return fname
    if dmg == "faxe":
        pp = list(pages)
        if rng.random() < 0.3:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        ims = [R.fax_e(im, rng, sender or "FAX SERVER", i + 1, len(pp)) for i, im in enumerate(R.raster(pp, 200))]
        fname = f"fax_2026{rng.randint(1010, 1128)}_{rng.randint(100000, 999999)}.tif"
        R.save_fax_tiff(ims, os.path.join(out, "inbox", fname))
        return fname
    if dmg == "faxf":
        pp = list(pages)
        cover = rng.random() < 0.4
        if cover:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        if rng.random() < 0.2:
            pp = pp + [R.fax_report(rng, sender or "OFFICE", len(pp))]
        ims = [R.fax_f(im, rng, sender or "OFFICE", i + 1, len(pp)) for i, im in enumerate(R.raster(pp, 200))]
        if rng.random() < 0.25:     # fed into the machine upside down: the form page arrives rotated 180 degrees
            k = 1 if cover else 0
            ims[k] = ims[k].rotate(180)
        fname = f"FAX-2026{rng.randint(1010, 1128)}-{rng.randint(1000, 9999)}.tiff"
        R.save_fax_tiff_std(ims, os.path.join(out, "inbox", fname))
        return fname
    if dmg == "faxg":
        pp = list(pages)
        if rng.random() < 0.3:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        ims = [R.fax_g(im, rng, sender or "FAXSERVER", i + 1, len(pp)) for i, im in enumerate(R.raster(pp, 200))]
        if rng.random() < 0.3:      # a page sent landscape: it arrives turned a quarter turn
            k = len(pp) - len(pages)
            ims[k] = ims[k].rotate(rng.choice([90, 270]), expand=True)
        fname = f"fax-in_{rng.randint(10000000, 99999999)}.tif"
        R.save_fax_tiff(ims, os.path.join(out, "inbox", fname))
        return fname
    if dmg == "faxh":
        pp = list(pages)
        if rng.random() < 0.3:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        ims = [R.fax_h(im, rng, sender or "efax service", i + 1, len(pp)) for i, im in enumerate(R.raster(pp, 200))]
        if rng.random() < 0.2:      # the form page was fed in upside down
            k = len(pp) - len(pages)
            ims[k] = ims[k].rotate(180)
        fname = f"efax_{rng.randint(1000000, 9999999)}.pdf"
        R.save_image_pdf(ims, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "faxi":
        pp = list(pages)
        if rng.random() < 0.3:
            pp = [R.fax_cover(rng, sender or "Tax documents desk", "Tax preparer for " + to_name, len(pages))] + pp
        ims = [R.fax_i(im, rng, sender or "FAX SERVER", i + 1, len(pp)) for i, im in enumerate(R.raster(pp, 200))]
        fname = f"FaxServer_{rng.randint(100000, 999999)}.pdf"
        R.save_image_pdf(ims, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "letterfirst":       # the payer's transmittal letter scanned in front of the form
        imgs = [R.scan(im, rng, skew=0.8)[0] for im in R.raster([_transmittal(rng, sender, to_name)] + list(pages), 200)]
        fname = rng.choice([f"scan_{n:04d}.pdf", f"Document ({n % 40}).pdf", f"Mail_{n}.pdf"])
        while os.path.exists(os.path.join(out, "inbox", fname)):
            fname = f"scan_{rng.randint(10000, 99999)}.pdf"
        R.save_image_pdf(imgs, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    imgs = R.raster(pages, 200)
    if dmg == "stamp":
        fname = rng.choice([f"scan_{n:04d}.pdf", f"Document ({n % 40}).pdf", f"Stamped_{n}.pdf"])
        while os.path.exists(os.path.join(out, "inbox", fname)):
            fname = f"scan_{rng.randint(10000, 99999)}.pdf"
        R.save_image_pdf([R.stamp(im, rng) for im in imgs], os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "crumple":
        fname = f"IMG_{n}.jpg"
        R.save_jpeg(R.crumple(imgs[0], rng), os.path.join(out, "inbox", fname), rng)
        return fname
    if dmg in ("copy", "dark"):
        outimgs = [R.photocopy(im, rng) if dmg == "copy" else R.faded(im, rng) for im in imgs]
        fname = rng.choice([f"copy_{n:04d}.pdf", f"Scan_{n}.pdf", f"Document ({n % 40}).pdf"])
        while os.path.exists(os.path.join(out, "inbox", fname)):
            fname = f"scan_{rng.randint(10000, 99999)}.pdf"
        R.save_image_pdf(outimgs, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "phoneflip":
        fname = f"IMG_{n}.jpg"
        im, _ = R.phone(imgs[0], rng, max_rot=prm["rot"], persp=prm["persp"])
        R.save_jpeg(im.rotate(180), os.path.join(out, "inbox", fname), rng)
        return fname
    if dmg in ("rot", "flip"):      # fed into the scanner sideways or upside down
        outimgs = [R.scan(im, rng, skew=0.8)[0].rotate(180 if dmg == "flip" else rng.choice([90, 270]), expand=True)
                   for im in imgs]
        fname = rng.choice([f"scan_{n:04d}.pdf", f"Document ({n % 40}).pdf", f"Scanned_{n}.pdf"])
        while os.path.exists(os.path.join(out, "inbox", fname)):
            fname = f"scan_{rng.randint(10000, 99999)}.pdf"
        R.save_image_pdf(outimgs, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "appscan":
        ims = [R.appscan(im, rng) for im in imgs]
        fname = f"Scan 2026-{rng.randint(10, 11)}-{rng.randint(10, 28)} {rng.randint(10, 22)}.{rng.randint(10, 59)}.{rng.randint(10, 59)}.pdf"
        while os.path.exists(os.path.join(out, "inbox", fname)):
            fname = fname.replace(".pdf", "-1.pdf")
        R.save_image_pdf(ims, os.path.join(out, "inbox", fname), dpi=200)
        return fname
    if dmg == "phone":
        fname = f"IMG_{n}.jpg"
        im, _ = R.phone(imgs[0], rng, max_rot=prm["rot"], persp=prm["persp"])
        if variant == "G" and rng.random() < 0.25:      # held sideways, no orientation tag
            im = im.rotate(rng.choice([90, 270]), expand=True)
        R.save_jpeg(im, os.path.join(out, "inbox", fname), rng)
        return fname
    outimgs = []
    for pi, im in enumerate(imgs):
        if dmg == "faxc":
            im, _ = R.fax_c(im, rng, sender or "OFFICE FAX", pi + 1, len(imgs))
        elif dmg == "fax":
            im, _ = R.fax(im, rng)
        elif dmg == "lowdpi":
            im, _ = R.scan(im, rng, skew=1.0, dpi_out=prm["lowdpi"])
        elif dmg == "skew":
            im, _ = R.scan(im, rng, skew=prm["skew"])
        else:
            im, _ = R.scan(im, rng, skew=0.6)
        outimgs.append(im)
    fname = (f"fax{n:05d}.pdf" if dmg == "fax" else f"FAX_2026{rng.randint(1010, 1128)}_{n}.pdf" if dmg == "faxc"
             else rng.choice([f"scan_{n:04d}.pdf", f"Document ({n % 40}).pdf"]))
    while os.path.exists(os.path.join(out, "inbox", fname)):
        fname = f"scan_{rng.randint(10000, 99999)}.pdf"
    R.save_image_pdf(outimgs, os.path.join(out, "inbox", fname), dpi=100 if dmg == "fax" else 200)
    return fname


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["A", "B", "C", "D", "E", "F", "G", "H", "I", "R", "S", "T", "U", "V"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--households", type=int, default=8)
    ap.add_argument("--out", required=True)
    ap.add_argument("--names", type=int, default=1, help="name set (synth/people.py NAMESETS)")
    a = ap.parse_args()
    P.use_names(a.names)
    t = build(a.variant, a.seed, a.households, a.out)
    print(f"{len(t['docs'])} documents, {len(t['missing'])} households -> {a.out}")


if __name__ == "__main__":
    main()
