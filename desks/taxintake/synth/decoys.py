"""Documents that are not tax forms but land in the same folder (pay stubs, cover letters, bills, receipts)."""
from .layouts import _wrap
from .render import Page


def paystub(rng, st, person, employer, year):
    p = Page()
    p.text(36, 36, employer.upper(), 14, st.bold)
    p.text(576, 36, "EARNINGS STATEMENT", 11, st.bold, "right")
    p.text(36, 60, f"Employee: {person['first']} {person['last']}", 9, st.lab)
    p.text(36, 74, f"Pay period: 12/{rng.randint(1, 14):02d}/{year} - 12/{rng.randint(15, 28):02d}/{year}", 9, st.lab)
    p.text(576, 60, f"Check no. {rng.randint(10000, 99999)}", 9, st.lab, "right")
    y = 100
    p.rect(36, y, 576, y + 16, 0, fill=225)
    for x, h, a in [(42, "Description", "left"), (380, "Current", "right"), (570, "Year to date", "right")]:
        p.text(x, y + 4, h, 8, st.bold, a)
    y += 22
    gross = rng.uniform(1500, 6000)
    for name, k in [("Regular earnings", 1.0), ("Federal income tax", 0.12), ("Social security tax", 0.062),
                    ("Medicare tax", 0.0145), ("MD state income tax", 0.047), ("401(k) contribution", 0.05)]:
        p.text(42, y, name, 9, st.lab)
        p.text(380, y, f"{gross * k:,.2f}", 9, st.val, "right")
        p.text(570, y, f"{gross * k * 24:,.2f}", 9, st.val, "right")
        y += 16
    p.text(42, y + 10, f"Net pay: {gross * 0.72:,.2f}", 10, st.bold)
    return [p], "Pay stub"


def cover_letter(rng, st, person, broker, year):
    p = Page()
    p.text(36, 40, broker, 14, st.bold)
    p.text(36, 90, f"{person['first']} {person['last']}", 10, st.body)
    y = 130
    txt = (f"Dear {person['first']}, your {year} tax documents are enclosed. Depending on your account activity this "
           f"package may include Form 1099-DIV, Form 1099-INT and Form 1099-B. Some amounts may be updated if issuers "
           f"reclassify distributions; if so, we will mail a corrected form. Please share this package with your tax "
           f"preparer. This letter is not a tax form and is not furnished to the IRS.")
    for ln in _wrap(txt, 10, st.body, 520):
        p.text(36, y, ln, 10, st.body)
        y += 14
    p.text(36, y + 20, "Sincerely, Client Services", 10, st.body)
    return [p], "Brokerage cover letter"


def property_tax(rng, st, person, hh, year):
    p = Page()
    p.text(36, 40, "COUNTY TREASURY (DEMO)  -  REAL PROPERTY TAX BILL", 13, st.bold)
    p.text(36, 64, f"Fiscal year {year}-{year + 1}", 9, st.lab)
    p.text(36, 90, f"Owner: {person['first']} {person['last']}", 10, st.val)
    p.text(36, 104, f"Property: {hh['addr1']}", 10, st.val)
    y = 136
    for name in ["County property tax", "State property tax", "Solid waste fee", "Stormwater fee"]:
        p.text(42, y, name, 9, st.lab)
        p.text(570, y, f"{rng.uniform(80, 4200):,.2f}", 9, st.val, "right")
        y += 16
    p.text(42, y + 8, f"Total paid {year}: {rng.uniform(2500, 9000):,.2f}", 10, st.bold)
    return [p], "Property tax bill"


def charity(rng, st, person, year):
    p = Page()
    org = rng.choice(["Chesapeake Shoreline Trust", "Arundel Food Pantry Network", "Harbor Youth Rowing Club"])
    p.text(36, 40, org, 14, st.bold)
    y = 100
    amt = rng.randint(50, 2500)
    txt = (f"Dear {person['first']} {person['last']}, thank you for your generous gift of ${amt:,}.00 received on "
           f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{year}. No goods or services were provided in exchange "
           f"for this contribution. Please keep this letter for your tax records.")
    for ln in _wrap(txt, 10, st.body, 520):
        p.text(36, y, ln, 10, st.body)
        y += 14
    return [p], "Charity acknowledgment"


def childcare(rng, st, person, year):
    p = Page()
    p.text(36, 40, rng.choice(["Little Tern Learning Center", "Bayside Sprouts Daycare"]), 14, st.bold)
    p.text(36, 64, f"Annual statement of child care payments - {year}", 10, st.lab)
    p.text(36, 90, f"Parent: {person['first']} {person['last']}", 10, st.val)
    p.text(36, 104, f"Provider tax ID: 00-{rng.randint(1000000, 9999999)}", 10, st.val)
    p.text(36, 130, f"Total paid: {rng.uniform(3000, 15000):,.2f}", 11, st.bold)
    return [p], "Child care statement"


KINDS = ["paystub", "cover", "proptax", "charity", "childcare"]
