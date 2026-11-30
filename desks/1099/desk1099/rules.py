"""Published IRS rules from config/rules.toml: thresholds, payment kinds, TIN structure, due dates."""
import datetime as dt
import os
import re
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_R = None


def load():
    global _R
    if _R is None:
        with open(os.path.join(ROOT, "config", "rules.toml"), "rb") as f:
            _R = tomllib.load(f)
    return _R


def threshold(year, key):
    """Dollar threshold for a payment kind in a calendar year, or None when the year is not encoded."""
    t = load()["thresholds"].get(str(year))
    return None if t is None else float(t[key])


def kind(k):
    return load()["kinds"].get(k)


def digits(s):
    return re.sub(r"\D", "", s or "")


def tin_check(ssn="", ein=""):
    """Structural check of the W-9 Part I entries. Returns (tin, tin_type, problems list)."""
    r = load()["tin"]
    s, e = digits(ssn), digits(ein)
    probs = []
    if s and e:
        probs.append("both SSN and EIN boxes filled")
    if not s and not e:
        return "", "", ["no TIN on the W-9"]
    if s:
        t, typ = s, "SSN"
        if len(s) != 9:
            probs.append(f"SSN has {len(s)} digits, not 9")
        else:
            area, grp, ser = int(s[:3]), int(s[3:5]), int(s[5:])
            if area == 0 or area == 666 or grp == 0 or ser == 0:
                probs.append("SSN has an all-zero group or a 000/666 area")
            if area >= 900:
                typ = "ITIN"
                if not any(a <= grp <= b for a, b in r["itin_groups"]):
                    probs.append("9XX number whose middle digits are outside the ITIN ranges")
        if len(set(s)) == 1:
            probs.append("SSN is one repeated digit")
    else:
        t, typ = e, "EIN"
        if len(e) != 9:
            probs.append(f"EIN has {len(e)} digits, not 9")
        elif int(e[:2]) not in r["ein_prefixes"]:
            probs.append(f"EIN prefix {e[:2]} is not an assigned IRS prefix")
    return t, typ, probs


def fmt_tin(t, typ):
    t = digits(t)
    if len(t) != 9:
        return t
    return f"{t[:2]}-{t[2:]}" if typ == "EIN" else f"{t[:3]}-{t[3:5]}-{t[5:]}"


def _nth_weekday(y, m, wd, n):
    """n-th weekday wd (0=Mon) of month m; n=-1 for the last one."""
    if n > 0:
        d = dt.date(y, m, 1)
        d += dt.timedelta(days=(wd - d.weekday()) % 7)
        return d + dt.timedelta(weeks=n - 1)
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - wd) % 7)


def legal_holidays(y):
    """Legal holidays in the District of Columbia for year y, {date: name}. IRC 7503 moves a deadline that falls on
    one. Federal holidays (5 U.S.C. 6103) with their observed days (Saturday -> Friday, Sunday -> Monday), Inauguration
    Day (5 U.S.C. 6103(c), every fourth January 20 from 1965), and DC Emancipation Day, April 16 (D.C. Code 1-612.02)."""
    fixed = {(1, 1): "New Year's Day", (6, 19): "Juneteenth", (7, 4): "Independence Day", (11, 11): "Veterans Day",
             (12, 25): "Christmas Day", (4, 16): "DC Emancipation Day"}
    out = {}
    for yy in (y - 1, y, y + 1):           # a Jan 1 on Saturday is observed on Dec 31 of the year before
        for (m, d), name in fixed.items():
            day = dt.date(yy, m, d)
            out[day] = name
            if day.weekday() == 5:
                out.setdefault(day - dt.timedelta(days=1), name + " (observed)")
            elif day.weekday() == 6:
                out.setdefault(day + dt.timedelta(days=1), name + " (observed)")
        out[_nth_weekday(yy, 1, 0, 3)] = "Birthday of Martin Luther King, Jr."
        out[_nth_weekday(yy, 2, 0, 3)] = "Washington's Birthday"
        out[_nth_weekday(yy, 5, 0, -1)] = "Memorial Day"
        out[_nth_weekday(yy, 9, 0, 1)] = "Labor Day"
        out[_nth_weekday(yy, 10, 0, 2)] = "Columbus Day"
        out[_nth_weekday(yy, 11, 3, 4)] = "Thanksgiving Day"
        if (yy - 1965) % 4 == 0:
            inaug = dt.date(yy, 1, 20)
            out[inaug if inaug.weekday() != 6 else inaug + dt.timedelta(days=1)] = "Inauguration Day"
    return {k: v for k, v in out.items() if k.year == y}


def next_business_day(d):
    """The date itself, or the next day that is not a Saturday, Sunday or legal holiday (IRC 7503)."""
    return roll(d)[0]


def roll(d):
    """(business day, [reasons]) for a printed due date."""
    why = []
    while True:
        hol = legal_holidays(d.year).get(d)
        if d.weekday() >= 5:
            why.append(f"{d.isoformat()} is a {'Saturday' if d.weekday() == 5 else 'Sunday'}")
        elif hol:
            why.append(f"{d.isoformat()} is {hol}")
        else:
            return d, why
        d += dt.timedelta(days=1)


def due_dates(tax_year):
    """Calendar facts for the season after tax_year (I 'Filing dates', 'Statements to Recipients')."""
    y = int(tax_year) + 1
    out = []
    for key, label in (("recipient_copy", "Recipient copies of 1099-NEC and 1099-MISC"),
                       ("nec_irs", "1099-NEC to the IRS (paper or electronic)"),
                       ("misc_irs_paper", "1099-MISC to the IRS on paper"),
                       ("misc_irs_efile", "1099-MISC to the IRS electronically")):
        m, d = (int(x) for x in load()["dates"][key].split("-"))
        base = dt.date(y, m, d)
        nb, why = roll(base)
        out.append({"key": key, "label": label, "date": nb.isoformat(), "printed": base.isoformat(),
                    "moved": nb != base, "why": "; ".join(why)})
    return out
