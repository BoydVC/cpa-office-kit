"""Import a client's vendor payment list from CSV or XLSX and total it per vendor and payment kind."""
import csv
import io
import os
import re

from . import names as N
from .rules import digits

HEADERS = {
    "vendor": ["vendor", "vendor name", "payee", "payee name", "name", "supplier", "contractor", "paid to", "recipient"],
    "tin": ["tin", "ein", "ssn", "tax id", "taxid", "fein", "federal id", "tax id number", "ein/ssn", "ssn/ein", "vendor tin"],
    "address": ["address", "street", "street address", "address 1", "address1", "addr"],
    "city": ["city"],
    "state": ["state", "st"],
    "zip": ["zip", "zip code", "postal code", "zipcode"],
    "citystatezip": ["city state zip", "city, state, zip", "city/state/zip", "address 2", "address2"],
    "amount": ["amount", "paid", "amount paid", "total", "payment", "payment amount", "total paid", "ytd paid", "debit"],
    "type": ["type", "payment type", "1099 type", "category", "account", "expense account", "gl account", "kind", "1099 box"],
    "method": ["method", "payment method", "paid by", "pay method", "how paid"],
    "w9": ["w9", "w-9", "w9 on file", "w-9 on file", "w9 received", "has w9"],
    "date": ["date", "paid on", "payment date", "check date"],
    "memo": ["memo", "description", "notes", "note"],
}

# payment-type wording -> kind (config/rules.toml [kinds]); anything else is "unknown" and goes to review.
KIND_WORDS = [
    ("attorney_proceeds", ["gross proceeds", "settlement to attorney", "attorney settlement", "settlement paid to attorney",
                           "misc 10", "1099-misc box 10"]),
    ("attorney_fees", ["attorney", "legal", "lawyer"]),
    ("medical", ["medical", "health care", "healthcare", "physician", "dental", "misc 6", "1099-misc box 6"]),
    ("royalties", ["royalt", "misc 2", "1099-misc box 2"]),
    ("rents", ["rent", "lease", "misc 1", "1099-misc box 1"]),
    ("other", ["other income", "prize", "award", "misc 3", "1099-misc box 3"]),
    ("goods", ["merchandise", "goods", "inventory", "freight", "shipping", "telephone", "phone service", "storage",
               "supplies", "materials only", "product"]),
    ("nec", ["nec", "nonemployee", "non-employee", "contract labor", "contractor", "subcontract", "consult",
             "professional fee", "professional services", "services", "service", "labor", "commission", "fees",
             "repairs", "maintenance", "cleaning", "janitorial", "landscap", "bookkeeping", "design", "web", "it support",
             "1099-nec", "1a"]),
]
CARD_WORDS = ["credit card", "card", "debit card", "visa", "mastercard", "amex", "paypal", "venmo", "stripe", "square",
              "zelle business", "third party", "third-party", "tpso", "1099-k"]


def kind_of(text):
    t = (text or "").strip().lower()
    if not t:
        return "unknown"
    for k, words in KIND_WORDS:
        for w in words:
            if re.search(r"(?<![a-z])" + re.escape(w), t):
                return k
    return "unknown"


def is_card(method):
    t = (method or "").strip().lower()
    return bool(t) and any(w in t for w in CARD_WORDS) and "check" not in t


def money(s):
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return round(float(s), 2)
    t = str(s).strip()
    if not t:
        return None
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-")
    t = re.sub(r"[^\d.]", "", t)
    if not t or t.count(".") > 1:
        return None
    v = round(float(t), 2)
    return -v if neg else v


def yes(s):
    return str(s or "").strip().lower() in ("y", "yes", "true", "1", "x", "on file", "received")


def _read_rows(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets = [[["" if c is None else c for c in r] for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets]
        wb.close()
        # the payments may sit on a later sheet behind a summary or a notes tab: take the first sheet with a header
        for rows in sheets:
            if any("vendor" in m and "amount" in m for m in map(_header_map, rows[:15])):
                return rows
        return sheets[0] if sheets else []
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|") if text.strip() else csv.excel
    return list(csv.reader(io.StringIO(text), dialect))


def _norm_head(h):
    t = str(h or "").strip().lower().replace("_", " ").replace("w-9", "w9").replace("w 9", "w9")
    t = t.replace("#", " number ")                          # 'Vendor #' is a number column, not the vendor
    t = re.sub(r"[$%().:/\\\-*?,'’]", " ", t).replace("&", " and ")
    return re.sub(r"\s+", " ", t).strip()


# When a header is not one of the usual names above, it is read by its words. Each rule: (key, any of these words or
# phrases, none of these). Checked in order; a column is used once and a key takes the first column that fits.
HEAD_RULES = [
    ("w9", ["w9"], []),
    ("tin", ["tin", "ein", "ssn", "fein", "tax id", "taxid", "taxpayer id", "tax identification", "federal id",
             "fed id", "federal tax id", "id no", "tax no"], ["date", "type", "status"]),
    ("date", ["date", "paid on", "dated", "posted"], []),
    ("zip", ["zip", "postal"], ["city", "state"]),
    ("citystatezip", ["city state", "city st", "csz"], []),
    ("city", ["city", "town"], ["state", "zip"]),
    ("state", ["state", "st"], ["city", "zip", "street", "statement"]),
    ("address2", ["address line 2", "address 2 line", "street 2", "line 2", "suite", "apt", "unit"], ["city", "zip"]),
    ("address", ["address", "addr", "street", "remit to address", "mailing", "line 1"], ["email", "e mail", "web",
                                                                                          "line 2", "2", "city"]),
    ("method", ["method", "paid by", "paid via", "pay via", "pay type", "payment form", "tender", "how paid", "medium",
                "instrument"], []),
    ("type", ["type", "category", "account", "acct", "gl", "g l", "ledger", "expense", "class", "1099 box", "box",
              "form", "nature", "purpose", "coa"], ["name", "number", "no", "vendor", "payee"]),
    ("memo", ["memo", "description", "desc", "note", "notes", "comment", "details", "reference", "ref"], []),
    ("vendor", ["vendor", "payee", "supplier", "contractor", "paid to", "recipient", "remit to", "pay to", "name",
                "company", "subcontractor", "provider", "beneficiary"], ["number", "no", "id", "type", "address",
                                                                          "city", "email", "phone", "code"]),
    ("amount", ["amount", "amt", "paid", "total", "payment", "disbursed", "disbursement", "debit", "spend", "sum",
                "net", "gross", "ytd", "check"], ["date", "method", "number", "no", "count", "balance", "credit",
                                                   "type", "by", "via", "ref", "memo"]),
    ("credit", ["credit", "refund", "returned", "voided"], ["card"]),
]


def _has(t, phrase):
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", t) is not None


def _header_map(row):
    m = {}
    heads = [_norm_head(h) for h in row]
    for i, hn in enumerate(heads):
        for key, al in HEADERS.items():
            if key not in m and hn in al:
                m[key] = i
                break
    taken = set(m.values())
    for key, yes_, no_ in HEAD_RULES:
        if key in m:
            continue
        for i, hn in enumerate(heads):
            if i in taken or not hn:
                continue
            if any(_has(hn, w) for w in yes_) and not any(_has(hn, w) for w in no_):
                m[key] = i
                taken.add(i)
                break
    return m


def load(path):
    """Rows of the payment list as dicts. Raises ValueError when the vendor or amount column is missing."""
    rows = _read_rows(path)
    hi, hm = None, {}
    for i, r in enumerate(rows[:15]):          # the header may sit under a title line or two
        m = _header_map(r)
        if "vendor" in m and "amount" in m:
            hi, hm = i, m
            break
    if hi is None:
        raise ValueError(f"{os.path.basename(path)}: no header row with a vendor and an amount column")
    out = []
    for n, r in enumerate(rows[hi + 1:], start=hi + 2):
        get = lambda k: (str(r[hm[k]]).strip() if k in hm and hm[k] < len(r) and r[hm[k]] is not None else "")
        name = get("vendor")
        if not name or name.lower().startswith(("total", "grand total")):
            continue
        amt = money(r[hm["amount"]] if hm["amount"] < len(r) else None)
        if "credit" in hm and hm["credit"] < len(r):
            cr = money(r[hm["credit"]])
            if cr:                                   # a debit/credit ledger: a credit is money coming back
                amt = round((amt or 0.0) - abs(cr), 2)
            elif amt is None:
                continue
        csz = get("citystatezip")
        a2 = get("address2")
        if a2 and re.search(r"\b[A-Z]{2}\s+\d{5}(-\d{4})?\s*$", a2) and not csz:
            csz, a2 = a2, ""                         # an 'address line 2' that holds the city line
        street = " ".join(x for x in (get("address"), a2) if x)
        if not csz and (get("city") or get("zip")):
            csz = f"{get('city')}, {get('state')} {get('zip')}".strip(", ")
        out.append({"row": n, "vendor": name, "tin": digits(get("tin")), "tin_raw": get("tin"), "address": street,
                    "citystatezip": csz, "amount": amt, "type_raw": get("type"), "kind": kind_of(get("type")),
                    "method": get("method"), "card": is_card(get("method")), "w9_flag": yes(get("w9")),
                    "date": get("date"), "memo": get("memo")})
    return out


def _addr_key(r):
    a = N.norm_street(r.get("address"))
    z = N.zip5(r.get("citystatezip"))
    return (a + "|" + z) if (a or z) else ""


def _same_place(ak, keys):
    """Is address key ak the same place as any in keys ('3 Mill Run Ct' and '3 Mill Run Ct Ste 2' at one ZIP are)?"""
    a, z = ak.split("|")
    for k in keys:
        b, y = k.split("|")
        if N.same_address(a, z, b, y):
            return True
    return False


def vendors(rows):
    """Group payment rows into vendors.

    Rows with a TIN group by TIN. Rows without one join the vendor of the same normalized name that has their street
    address (or the only vendor of that name when the row has no address). Two payees sharing a name stay two vendors
    whenever their TINs or addresses disagree; each gets its own decision."""
    groups, order = {}, []
    by_name = {}                        # normalized name -> [group keys]
    addr_of = {}                        # group key -> set of address keys
    pending = []
    for r in rows:                      # pass 1: rows that carry a TIN
        if not r["tin"]:
            pending.append(r)
            continue
        key = "tin:" + r["tin"]
        if key not in groups:
            groups[key] = {"rows": []}
            order.append(key)
        groups[key]["rows"].append(r)
        nm = N.norm_name(r["vendor"])
        if key not in by_name.setdefault(nm, []):
            by_name[nm].append(key)
        ak = _addr_key(r)
        if ak:
            addr_of.setdefault(key, set()).add(ak)
    unplaced = []
    for r in pending:                   # pass 2: rows without a TIN, by address within the name
        nm = N.norm_name(r["vendor"])
        ak = _addr_key(r)
        cands = by_name.get(nm, [])
        hit = None
        if ak:
            same = [k for k in cands if _same_place(ak, addr_of.get(k, set()))]
            if len(same) == 1:
                hit = same[0]
            elif not same and len(cands) == 1 and not addr_of.get(cands[0]):
                hit = cands[0]          # the one vendor of this name never showed an address
            else:
                key = "name:" + nm + "|" + ak
                if key not in groups:
                    groups[key] = {"rows": [], "ambiguous": len(same) > 1}
                    order.append(key)
                    by_name.setdefault(nm, []).append(key)
                    addr_of[key] = {ak}
                hit = key
        if hit is None:
            unplaced.append(r)
            continue
        groups[hit]["rows"].append(r)
    for r in unplaced:                  # pass 3: no TIN and no address: only safe when the name is unique
        nm = N.norm_name(r["vendor"])
        cands = by_name.get(nm, [])
        if len(cands) == 1:
            groups[cands[0]]["rows"].append(r)
            continue
        key = "name:" + nm + "|?"
        if key not in groups:
            groups[key] = {"rows": [], "ambiguous": len(cands) > 1}
            order.append(key)
            by_name.setdefault(nm, []).append(key)
        groups[key]["rows"].append(r)
    # names shared by more than one vendor, for the flag text
    shared = {nm: ks for nm, ks in by_name.items() if len(ks) > 1}
    out = []
    for i, key in enumerate(order, start=1):
        rs = groups[key]["rows"]
        first = rs[0]
        totals = {}
        card_total = 0.0
        for r in rs:
            a = r["amount"] or 0.0
            if r["card"]:
                card_total += a
                continue
            totals[r["kind"]] = round(totals.get(r["kind"], 0.0) + a, 2)
        out.append({"id": f"V{i:03d}", "name": first["vendor"], "names": sorted({r["vendor"] for r in rs}),
                    "tin": next((r["tin"] for r in rs if r["tin"]), ""),
                    "address": next((r["address"] for r in rs if r["address"]), ""),
                    "citystatezip": next((r["citystatezip"] for r in rs if r["citystatezip"]), ""),
                    "w9_flag": any(r["w9_flag"] for r in rs), "totals": totals, "card_total": round(card_total, 2),
                    "rows": [r["row"] for r in rs], "bad_amounts": [r["row"] for r in rs if r["amount"] is None],
                    "type_raw": sorted({r["type_raw"] for r in rs if r["type_raw"]}),
                    "conflicts": _conflicts(rs) + (["rows with no TIN or address under a shared name"]
                                                   if groups[key].get("ambiguous") else []),
                    "_key": key})
    ids = {v["_key"]: v["id"] for v in out}
    for v in out:
        nm = N.norm_name(v["name"])
        v["shares_name_with"] = [ids[k] for k in shared.get(nm, []) if k != v["_key"]]
        del v["_key"]
    return out


def _conflicts(rs):
    """What differs between rows grouped under one vendor: more than one TIN, or more than one street address.
    Two payees can share a trade name; the desk says so instead of adding them together."""
    out = []
    tins = {r["tin"] for r in rs if r["tin"]}
    if len(tins) > 1:
        out.append(f"{len(tins)} TINs")
    places = []
    for r in rs:
        ak = _addr_key(r)
        if ak and not _same_place(ak, [p[0] for p in places]):
            places.append((ak, r["address"] + (", " + r["citystatezip"] if r["citystatezip"] else "")))
    if len(places) > 1:
        out.append(f"{len(places)} addresses: " + "; ".join(sorted(p[1] for p in places)))
    return out
