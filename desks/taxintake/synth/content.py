"""What is on each tax document: parties, box values and the truth record. Layout is separate (layouts.py)."""
from . import people as P

YEAR = 2025


def money(v):
    return f"{v:.2f}"


def fmt_money(v, style="comma", neg="minus"):
    s = f"{abs(v):,.2f}" if style == "comma" else f"{abs(v):.2f}"
    if v < 0:
        return f"({s})" if neg == "paren" else f"-{s}"
    return s


def _party(name, tin, addr1, addr2):
    return {"name": name, "tin": tin, "addr1": addr1, "addr2": addr2}


def _biz_addr(rng):
    return P.address(rng)


def w2(rng, person, hh, employer):
    wages = round(rng.uniform(28000, 165000), 2)
    pretax = round(wages * rng.uniform(0.0, 0.08), 2)
    ss_w = round(min(wages + pretax, 176100.0), 2)
    med_w = round(wages + pretax, 2)
    fed = round(wages * rng.uniform(0.07, 0.18), 2)
    st_tax = round(wages * rng.uniform(0.035, 0.055), 2)
    boxes = [
        ("wages", "1", money(wages)), ("fed_withheld", "2", money(fed)),
        ("ss_wages", "3", money(ss_w)), ("ss_tax", "4", money(round(ss_w * 0.062, 2))),
        ("medicare_wages", "5", money(med_w)), ("medicare_tax", "6", money(round(med_w * 0.0145, 2))),
        ("state_wages", "16", money(wages)), ("state_tax", "17", money(st_tax)),
    ]
    extra = [("7", "social_security_tips", ""), ("8", "allocated_tips", ""), ("10", "dependent_care", ""),
             ("12a", "codes", f"DD {rng.randint(3000, 14000):,}.00"), ("15", "state", "MD")]
    e1, e2 = _biz_addr(rng)
    name = f"{person['first']} {person['last']}"
    return {"type": "W2", "payer": _party(employer, P.ein(rng), e1, e2),
            "recipient": _party(name, person["ssn"], hh["addr1"], hh["addr2"]), "boxes": boxes, "extra": extra,
            "party_fields": ("employer_name", "employer_ein", "employee_name", "employee_ssn")}


def nec(rng, person, hh, payer):
    comp = round(rng.uniform(1200, 68000), 2)
    fed = round(comp * 0.24, 2) if rng.random() < 0.15 else 0.0
    boxes = [("nonemployee_comp", "1", money(comp)), ("fed_withheld", "4", money(fed) if fed else "")]
    extra = [("2", "direct_sales", ""), ("5", "state_withheld", ""), ("7", "state_income", "")]
    return _info("1099-NEC", rng, person, hh, payer, boxes, extra)


def misc(rng, person, hh, payer):
    rents = round(rng.uniform(6000, 36000), 2) if rng.random() < 0.7 else 0.0
    other = round(rng.uniform(300, 9000), 2) if (rng.random() < 0.5 or not rents) else 0.0
    boxes = [("rents", "1", money(rents) if rents else ""), ("other_income", "3", money(other) if other else ""),
             ("fed_withheld", "4", "")]
    extra = [("2", "royalties", ""), ("6", "medical", ""), ("10", "attorney", "")]
    return _info("1099-MISC", rng, person, hh, payer, boxes, extra)


def int_(rng, person, hh, payer):
    i = round(rng.uniform(12, 4800), 2)
    sb = round(rng.uniform(20, 900), 2) if rng.random() < 0.2 else 0.0
    boxes = [("interest", "1", money(i)), ("savings_bond_interest", "3", money(sb) if sb else ""),
             ("fed_withheld", "4", "")]
    extra = [("2", "early_withdrawal", ""), ("8", "tax_exempt", "")]
    return _info("1099-INT", rng, person, hh, payer, boxes, extra)


def div(rng, person, hh, payer):
    o = round(rng.uniform(40, 14000), 2)
    q = round(o * rng.uniform(0.5, 1.0), 2)
    cg = round(rng.uniform(0, 3000), 2) if rng.random() < 0.6 else 0.0
    boxes = [("ordinary_div", "1a", money(o)), ("qualified_div", "1b", money(q)),
             ("cap_gain_dist", "2a", money(cg) if cg else ""), ("fed_withheld", "4", "")]
    extra = [("3", "nondividend", ""), ("5", "sec199a", ""), ("7", "foreign_tax", "")]
    return _info("1099-DIV", rng, person, hh, payer, boxes, extra)


def b(rng, person, hh, payer):
    proceeds = round(rng.uniform(2000, 160000), 2)
    basis = round(proceeds * rng.uniform(0.6, 1.25), 2)
    boxes = [("proceeds", "1d", money(proceeds)), ("cost_basis", "1e", money(basis)), ("fed_withheld", "4", "")]
    extra = [("1a", "description", f"{rng.randint(3, 40)} VARIOUS SECURITIES"), ("1c", "date_sold", "VARIOUS"),
             ("2", "term", "Short-term" if rng.random() < 0.5 else "Long-term")]
    d = _info("1099-B", rng, person, hh, payer, boxes, extra)
    d["gain"] = round(proceeds - basis, 2)
    return d


def f1098(rng, person, hh, lender):
    principal = round(rng.uniform(90000, 640000), 2)
    interest = round(principal * rng.uniform(0.028, 0.068), 2)
    points = round(rng.uniform(500, 4000), 2) if rng.random() < 0.15 else 0.0
    mip = round(rng.uniform(300, 2400), 2) if rng.random() < 0.3 else 0.0
    boxes = [("mortgage_interest", "1", money(interest)), ("outstanding_principal", "2", money(principal)),
             ("mortgage_insurance", "5", money(mip) if mip else ""), ("points_paid", "6", money(points) if points else "")]
    extra = [("3", "origination_date", f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(2012, 2024)}"),
             ("4", "refund", ""), ("8", "property_address", hh["addr1"])]
    d = _info("1098", rng, person, hh, lender, boxes, extra)
    d["party_fields"] = ("lender_name", "lender_tin", "borrower_name", "borrower_tin")
    return d


def k1(rng, person, hh, partnership):
    ordinary = round(rng.uniform(-18000, 42000), 2)
    rental = round(rng.uniform(-9000, 16000), 2) if rng.random() < 0.6 else 0.0
    interest = round(rng.uniform(5, 900), 2) if rng.random() < 0.7 else 0.0
    dist = round(abs(rng.uniform(0, 30000)), 2) if rng.random() < 0.7 else 0.0
    boxes = [("ordinary_income", "1", money(ordinary)), ("rental_income", "2", money(rental) if rental else ""),
             ("interest_income", "5", money(interest) if interest else ""),
             ("distributions", "19", money(dist) if dist else "")]
    extra = [("4a", "guaranteed", ""), ("13", "deductions", ""), ("20", "other", "Z *STMT")]
    d = _info("K-1", rng, person, hh, partnership, boxes, extra, mask=False)
    d["party_fields"] = ("partnership_name", "partnership_ein", "partner_name", "partner_tin")
    return d


def f1095a(rng, person, hh, marketplace):
    months = rng.randint(6, 12)
    prem = round(rng.uniform(380, 1400), 2)
    slcsp = round(prem * rng.uniform(0.85, 1.15), 2)
    aptc = round(min(slcsp, prem) * rng.uniform(0.3, 0.95), 2)
    rows = [(m, prem, slcsp, aptc) if m <= months else (m, 0, 0, 0) for m in range(1, 13)]
    boxes = [("annual_premium", "33A", money(round(prem * months, 2))), ("annual_slcsp", "33B", money(round(slcsp * months, 2))),
             ("annual_aptc", "33C", money(round(aptc * months, 2)))]
    name = f"{person['first']} {person['last']}"
    pol = f"MD-{rng.randint(10000000, 99999999)}"
    d = {"type": "1095-A", "payer": _party(marketplace, "", "", ""), "recipient": _party(name, person["ssn"], hh["addr1"], hh["addr2"]),
         "boxes": boxes, "extra": [], "rows": rows, "policy": pol,
         "party_fields": ("marketplace_name", None, "recipient_name", "recipient_tin")}
    return d


def f1095c(rng, person, hh, employer):
    code = rng.choice(["1E", "1A", "1H"])
    name = f"{person['first']} {person['last']}"
    e1, e2 = _biz_addr(rng)
    return {"type": "1095-C", "payer": _party(employer, P.ein(rng), e1, e2),
            "recipient": _party(name, person["ssn"], hh["addr1"], hh["addr2"]),
            "boxes": [("offer_code", "14", code)], "extra": [("15", "lowest_cost", f"{rng.randint(40, 180)}.00"), ("16", "safe_harbor", "2C")],
            "party_fields": ("employer_name", "employer_ein", "employee_name", "employee_ssn")}


def _info(t, rng, person, hh, payer, boxes, extra, mask=True):
    name = f"{person['first']} {person['last']}"
    style = rng.choice(["stars", "x", "full", "full"]) if mask else "full"
    a1, a2 = _biz_addr(rng)
    return {"type": t, "payer": _party(payer, P.ein(rng), a1, a2),
            "recipient": _party(name, P.masked(person["ssn"], style), hh["addr1"], hh["addr2"]),
            "boxes": boxes, "extra": extra, "party_fields": ("payer_name", "payer_tin", "recipient_name", "recipient_tin")}


def truth_fields(d):
    pf = d["party_fields"]
    out = {}
    if pf[0]:
        out[pf[0]] = d["payer"]["name"]
    if pf[1]:
        out[pf[1]] = d["payer"]["tin"]
    out[pf[2]] = d["recipient"]["name"]
    out[pf[3]] = d["recipient"]["tin"]
    for f, _, v in d["boxes"]:
        out[f] = v
    if d["type"] == "1095-A":
        out["policy_number"] = d["policy"]
    return out


MAKERS = {"W2": w2, "1099-NEC": nec, "1099-MISC": misc, "1099-INT": int_, "1099-DIV": div, "1099-B": b,
          "1098": f1098, "K-1": k1, "1095-A": f1095a, "1095-C": f1095c}
PAYER_POOL = {"W2": P.EMPLOYERS, "1099-NEC": P.CLIENTS_1099, "1099-MISC": P.LANDLORD_PAYERS, "1099-INT": P.BANKS,
              "1099-DIV": P.BROKERS, "1099-B": P.BROKERS, "1098": P.LENDERS, "K-1": P.PARTNERSHIPS,
              "1095-A": P.INSURERS, "1095-C": P.EMPLOYERS}
