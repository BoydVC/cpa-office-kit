"""The ten tax forms the desk knows, plus OTHER. For each: how to recognize it and which fields to read.

Labels are written the way they appear on the IRS forms and on common payroll and brokerage statements. Matching
ignores case, spaces and punctuation (OCR often drops spaces), and tolerates OCR misspellings (fuzzy match)."""
from dataclasses import dataclass, field


@dataclass
class F:
    id: str
    kind: str                      # money | tin | name | code | text
    labels: list
    box: str = ""
    nots: list = field(default_factory=list)   # a label token containing one of these is not this field's label
    party: str = ""                # payer | recipient (for name/tin)
    title: str = ""

    def __post_init__(self):
        if not self.title:
            t = self.labels[0] if self.labels else self.id.replace("_", " ")
            self.title = t[0].upper() + t[1:]


@dataclass
class T:
    code: str
    name: str
    titles: list                   # phrases that name the form (strong evidence)
    codes: list                    # form codes as printed
    fields: list
    minutes: float = 3.0           # manual handling today: find, key in, check (assumption; config overrides)


PAYER_TIN_NOTS = ["recipient", "employee", "borrower", "partnerstin", "partnersidentifying", "partnersssn", "taxpayerid"]
FED = ["federal income tax withheld", "fed income tax withheld", "federal tax withheld", "fed income tax w h",
       "federal withholding", "fed withholding"]


def _more(labels, extra):
    return list(labels) + [e for e in extra if e not in labels]


def _p(prefix, payer_labels, rcpt_labels, payer_tin, rcpt_tin, payer_title="Payer", rcpt_title="Recipient", ptn=None):
    # statement-style wording that portals and brokerages print on every form
    payer_tin = _more(payer_tin, ["payer federal id", "payer's federal id"])
    rcpt_labels = _more(rcpt_labels, ["account holder"])
    rcpt_tin = _more(rcpt_tin, ["taxpayer id"])
    if payer_title == "Payer":      # the IRS calls a 1099 recipient the payee (W-9, 1099 instructions)
        rcpt_labels = _more(rcpt_labels, ["payee's name", "payee name", "payee"])
        rcpt_tin = _more(rcpt_tin, ["payee's tin", "payee tin", "payee's taxpayer identification number"])
    return [
        F(f"{prefix[0]}_name", "name", payer_labels, party="payer", title=f"{payer_title} name",
          nots=["tin", "identification", "federal id", "id no", "ein"]),
        F(f"{prefix[0]}_{prefix[1]}", "tin", payer_tin, party="payer", title=f"{payer_title} TIN", nots=ptn or PAYER_TIN_NOTS),
        F(f"{prefix[2]}_name", "name", rcpt_labels, party="recipient", title=f"{rcpt_title} name",
          nots=["tin", "ssn", "social security", "identifying number", "taxpayer id", "street address", "mailing address",
                "self service"]),
        F(f"{prefix[2]}_{prefix[3]}", "tin", rcpt_tin, party="recipient", title=f"{rcpt_title} TIN",
          nots=["lender", "payerstin", "employer", "partnership"]),
    ]


P1099 = (["payer's name street address", "payer's name", "payer name", "payer"],
         ["recipient's name", "recipient name", "account holder", "recipient"],
         ["payer's tin", "payer tin", "payer's federal identification number", "payer federal id", "payer's federal id"],
         ["recipient's tin", "recipient tin", "taxpayer id", "recipient's identification number", "recipient ssn"])

TYPES = [
    T("W2", "W-2 Wage and Tax Statement", ["wage and tax statement", "w 2 wage and tax statement"], ["form w-2", "w-2"],
      _p(("employer", "ein", "employee", "ssn"),
         ["employer's name, address, and zip code", "employer name address", "employer name", "employer's name"],
         ["employee's first name and initial last name", "employee's name", "employee name", "recipient"],
         ["employer identification number", "employer id no ein", "employer ein", "payer's tin", "ein", "employer fein",
          "employer federal id"],
         ["employee's social security number", "employee ssn", "social security number", "recipient's tin", "social security no"],
         "Employer", "Employee") + [
          F("wages", "money", ["wages, tips, other compensation", "wages tips other comp", "wages, tips & other comp",
                                  "gross taxable wages", "federal taxable wages", "taxable wages, tips & other comp"], "1"),
          F("fed_withheld", "money", FED + ["federal income tax", "fed tax withheld"], "2", nots=["wages"]),
          F("ss_wages", "money", ["social security wages", "soc sec wages", "ss wages", "fica wages", "social security taxable wages"], "3"),
          F("ss_tax", "money", ["social security tax withheld", "soc sec tax withheld", "ss tax withheld", "fica tax",
                                   "social security tax"], "4", nots=["wages"]),
          F("medicare_wages", "money", ["medicare wages and tips", "medicare wages & tips", "medicare wages", "medicare taxable wages"], "5"),
          F("medicare_tax", "money", ["medicare tax withheld", "medicare tax w h", "medicare tax", "medicare withholding"], "6",
            nots=["wages"]),
          F("state_wages", "money", ["state wages, tips, etc", "state wages", "state taxable wages"], "16"),
          F("state_tax", "money", ["state income tax", "state withholding"], "17", nots=["wages"]),
      ], 4.0),
    T("1099-NEC", "1099-NEC Nonemployee Compensation", ["nonemployee compensation"], ["1099-nec"],
      _p(("payer", "tin", "recipient", "tin"), *P1099) + [
          F("nonemployee_comp", "money", ["nonemployee compensation", "nonemployee comp"], "1",
            nots=["form", "1099"]),
          F("fed_withheld", "money", FED, "4"),
      ], 2.5),
    T("1099-MISC", "1099-MISC Miscellaneous Information", ["miscellaneous information", "misc information"],
      ["1099-misc"],
      _p(("payer", "tin", "recipient", "tin"), *P1099) + [
          F("rents", "money", ["rents", "rents received"], "1"),
          F("other_income", "money", ["other income"], "3"),
          F("fed_withheld", "money", FED, "4"),
      ], 3.0),
    T("1099-INT", "1099-INT Interest Income", ["interest income"], ["1099-int"],
      _p(("payer", "tin", "recipient", "tin"), *P1099) + [
          F("interest", "money", ["interest income"], "1", nots=["form", "1099", "tax exempt", "savings"]),
          F("savings_bond_interest", "money", ["interest on U.S. savings bonds and treasury obligations",
                                                "interest on us savings bonds", "int on u s savings bonds",
                                                "savings bonds and treas"], "3"),
          F("fed_withheld", "money", FED, "4"),
      ], 2.5),
    T("1099-DIV", "1099-DIV Dividends and Distributions", ["dividends and distributions", "dividends & distributions"],
      ["1099-div"],
      _p(("payer", "tin", "recipient", "tin"), *P1099) + [
          F("ordinary_div", "money", ["total ordinary dividends", "ordinary dividends"], "1a"),
          F("qualified_div", "money", ["qualified dividends"], "1b"),
          F("cap_gain_dist", "money", ["total capital gain distr", "total capital gain distributions",
                                       "total cap gain distributions", "capital gain distributions"], "2a"),
          F("fed_withheld", "money", FED, "4"),
      ], 3.0),
    T("1099-B", "1099-B Proceeds From Broker Transactions",
      ["proceeds from broker and barter exchange transactions", "proceeds from broker transactions",
       "proceeds from broker"], ["1099-b"],
      _p(("payer", "tin", "recipient", "tin"), *P1099) + [
          F("proceeds", "money", ["proceeds", "gross proceeds"], "1d", nots=["broker", "barter"]),
          F("cost_basis", "money", ["cost or other basis", "cost basis"], "1e"),
          F("fed_withheld", "money", FED, "4"),
      ], 6.0),
    T("1098", "1098 Mortgage Interest Statement", ["mortgage interest statement"], ["form 1098", "1098"],
      _p(("lender", "tin", "borrower", "tin"),
         ["recipient's/lender's name", "lender's name", "lender name", "lender"],
         ["payer's/borrower's name", "borrower's name", "borrower name", "borrower", "recipient"],
         ["lender's tin", "lender federal id", "lender tin", "payer's tin"],
         ["payer's/borrower's tin", "borrower's tin", "borrower tin", "recipient's tin"], "Lender", "Borrower",
         ptn=["borrower", "recipientstin:", "taxpayerid"]) + [
          F("mortgage_interest", "money", ["mortgage interest received from payer(s)/borrower(s)",
                                            "mortgage interest received"], "1", nots=["statement"]),
          F("outstanding_principal", "money", ["outstanding mortgage principal", "outstanding principal"], "2"),
          F("mortgage_insurance", "money", ["mortgage insurance premiums"], "5"),
          F("points_paid", "money", ["points paid on purchase of principal residence", "points paid on purchase",
                                     "points paid"], "6"),
      ], 3.0),
    T("K-1", "Schedule K-1 (Form 1065)", ["partner's share of income, deductions, credits", "partner's share of income"],
      ["schedule k-1", "k-1 (1065)", "k-1"],
      _p(("partnership", "ein", "partner", "tin"),
         ["partnership's name, address, city, state, and zip code", "partnership's name", "partnership name"],
         ["name, address, city, state, and zip code for partner", "partner's name", "partner name", "recipient"],
         ["partnership's employer identification number", "partnership ein", "partnership's ein", "payer's tin"],
         ["partner's identifying number", "partner's ssn or tin", "partner tin", "partner's tin", "recipient's tin"],
         "Partnership", "Partner") + [
          F("ordinary_income", "money", ["ordinary business income (loss)", "ordinary business income"], "1"),
          F("rental_income", "money", ["net rental real estate income (loss)", "net rental real estate income",
                                       "net rental real estate inc"], "2"),
          F("interest_income", "money", ["interest income"], "5"),
          F("distributions", "money", ["distributions"], "19", nots=["share", "income"]),
      ], 8.0),
    T("1095-A", "1095-A Health Insurance Marketplace Statement", ["health insurance marketplace statement"],
      ["form 1095-a", "1095-a"],
      [F("marketplace_name", "name", ["policy issuer's name", "issuer", "policy issuer"], party="payer",
         title="Policy issuer"),
       F("policy_number", "text", ["marketplace-assigned policy number", "policy number"], title="Policy number"),
       F("recipient_name", "name", ["recipient's name", "recipient"], party="recipient", title="Recipient name",
         nots=["ssn", "tin", "address"]),
       F("recipient_tin", "tin", ["recipient's ssn", "recipient ssn"], party="recipient", title="Recipient SSN"),
       F("annual_premium", "money", ["annual totals"], "33A", title="Annual enrollment premium"),
       F("annual_slcsp", "money", ["annual totals"], "33B", title="Annual SLCSP premium"),
       F("annual_aptc", "money", ["annual totals"], "33C", title="Annual advance PTC")], 4.0),
    T("1095-C", "1095-C Employer-Provided Health Insurance Offer", ["employer-provided health insurance offer"],
      ["form 1095-c", "1095-c"],
      _p(("employer", "ein", "employee", "ssn"),
         ["name of employer", "employer name"], ["name of employee", "employee name", "recipient"],
         ["employer identification number", "employer ein", "payer's tin"],
         ["social security number", "employee ssn", "recipient's tin"],
         "Employer", "Employee") + [
          F("offer_code", "code", ["offer of coverage", "offer code"], "14"),
      ], 1.5),
]
BY_CODE = {t.code: t for t in TYPES}
OTHER = "OTHER"
ALL_CODES = [t.code for t in TYPES] + [OTHER]
