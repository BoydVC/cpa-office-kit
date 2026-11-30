"""Cross-field checks a preparer would do by eye. A failed check sends every field in it to review, in plain words."""
import re


def _f(fields, k):
    v = (fields.get(k) or {}).get("value", "")
    if v in ("", None):
        return 0.0
    try:
        return float(v)
    except ValueError:
        return None


RULES = {
    "W2": [
        ("ss_tax", "ss_wages", "Social security tax should be 6.2% of social security wages",
         lambda f: abs(_f(f, "ss_tax") - round(_f(f, "ss_wages") * 0.062, 2)) <= 1.0),
        ("medicare_tax", "medicare_wages", "Medicare tax should be 1.45% of Medicare wages (plus 0.9% over $200,000)",
         lambda f: abs(_f(f, "medicare_tax") - round(_f(f, "medicare_wages") * 0.0145, 2)) <= 1.0
         or (_f(f, "medicare_wages") > 200000 and abs(_f(f, "medicare_tax") - (_f(f, "medicare_wages") * 0.0145 + (_f(f, "medicare_wages") - 200000) * 0.009)) <= 2)),
        ("ss_wages", None, "Social security wages are above the 2025 wage base ($176,100)",
         lambda f: _f(f, "ss_wages") <= 176100.0),
        ("fed_withheld", "wages", "Federal withholding is more than wages", lambda f: _f(f, "fed_withheld") <= _f(f, "wages") or not _f(f, "wages")),
        ("wages", None, "Wages are blank", lambda f: _f(f, "wages") > 0),
        # plausibility: box 5 is box 1 plus pre-tax deferrals (401(k)/403(b): at most $34,750 in 2025 with catch-up);
        # withholding above half the wages does not happen on a W-2
        ("wages", "medicare_wages", "Wages are far below Medicare wages (more than any pre-tax deferral explains)",
         lambda f: not _f(f, "medicare_wages") or not _f(f, "wages")
         or (_f(f, "medicare_wages") - 35000 <= _f(f, "wages") <= _f(f, "medicare_wages") * 1.25 + 1000)),
        ("fed_withheld", "wages", "Federal withholding is more than half the wages",
         lambda f: not _f(f, "wages") or _f(f, "fed_withheld") <= 0.5 * _f(f, "wages")),
    ],
    "1099-DIV": [
        ("qualified_div", "ordinary_div", "Qualified dividends are more than total ordinary dividends",
         lambda f: _f(f, "qualified_div") <= _f(f, "ordinary_div") + 0.005),
        ("ordinary_div", None, "Total ordinary dividends are blank", lambda f: _f(f, "ordinary_div") > 0 or _f(f, "cap_gain_dist") > 0),
    ],
    "1098": [
        ("mortgage_interest", "outstanding_principal", "Mortgage interest is more than the principal",
         lambda f: _f(f, "mortgage_interest") < _f(f, "outstanding_principal") or not _f(f, "outstanding_principal")),
        ("mortgage_interest", None, "Mortgage interest is blank", lambda f: _f(f, "mortgage_interest") > 0),
    ],
    "1099-INT": [("interest", None, "Interest is blank", lambda f: _f(f, "interest") > 0 or _f(f, "savings_bond_interest") > 0)],
    "1099-NEC": [("nonemployee_comp", None, "Nonemployee compensation is blank", lambda f: _f(f, "nonemployee_comp") > 0)],
    "1099-B": [("proceeds", None, "Proceeds are blank", lambda f: _f(f, "proceeds") > 0)],
    "1095-A": [("annual_aptc", "annual_premium", "Advance credit is more than the premium",
                lambda f: _f(f, "annual_aptc") <= _f(f, "annual_premium") + 0.01)],
}

TIN_RX = {"ein": re.compile(r"^\d{2}-\d{7}$"), "ssn": re.compile(r"^(\d{3}-\d{2}-\d{4}|XXX-XX-\d{4})$")}


def check(code, fields):
    """Lowers confidence in place and returns [(rule text, [field ids])] for the rules that failed."""
    failed = []
    for a, b, text, fn in RULES.get(code, []):
        try:
            if any(_f(fields, k) is None for k in (a, b) if k):
                ok = False
            else:
                ok = fn(fields)
        except (TypeError, ZeroDivisionError):
            ok = False
        if not ok:
            ids = [k for k in (a, b) if k and k in fields]
            failed.append((text, ids))
            for k in ids:
                fields[k]["conf"] = min(fields[k]["conf"], 0.45)
                fields[k].setdefault("why", []).append("check failed: " + text)
    seen = {}
    for k, r in fields.items():      # one printed amount read for two boxes: neither can be trusted unseen
        b, v = r.get("box"), r.get("value")
        if b and v and _f(fields, k):
            seen.setdefault((tuple(b), v), []).append(k)
    for (_, v), ks in seen.items():
        if len(ks) > 1:
            failed.append(("The same printed amount was read for two boxes", ks))
            for k in ks:
                fields[k]["conf"] = min(fields[k]["conf"], 0.45)
                fields[k].setdefault("why", []).append("check failed: the same printed amount was read for two boxes")
    for k, r in fields.items():
        v = r.get("value") or ""
        if k.endswith("_ein") or (k.endswith("_tin") and k.split("_")[0] in ("payer", "lender", "partnership")):
            if v and not (TIN_RX["ein"].match(v) or TIN_RX["ssn"].match(v)):
                r["conf"] = min(r["conf"], 0.4)
                r.setdefault("why", []).append("not a valid TIN format")
        if k.endswith(("_tin", "_ein", "_ssn")) and not v and r.get("conf", 0) > 0.5:
            r["conf"] = 0.5          # every one of these forms prints both TINs: a blank one was not read
            r.setdefault("why", []).append("a TIN is never blank on this form: not read")
        if v.startswith("XXX-XX-"):
            r.setdefault("notes", []).append("masked on the form (last 4 only)")
    return failed
