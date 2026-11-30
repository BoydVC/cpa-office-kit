"""Start a new client folder: write client.json (and an empty inbox). Drafts only. Not Boyd-signed.

EINs must be in the 98-xxxxxxx range (invented). SSNs are not stored. Amounts are dollars on the
command line and are stored in cents.
"""
import json
import os
import re

KINDS = ("bank", "card")


class WizardError(ValueError):
    pass


def dollars_to_cents(s):
    if s is None or s == "":
        return None
    t = str(s).strip().replace("$", "").replace(",", "")
    if not t:
        return None
    return int(round(float(t) * 100))


def parse_account(spec):
    """id,kind,last4,opening[,statement_end]  — opening and statement_end in dollars."""
    parts = [p.strip() for p in spec.split(",")]
    if len(parts) < 4:
        raise WizardError("an account is id,kind,last4,opening[,statement_end] (opening in dollars)")
    aid, kind, last4, opening = parts[0], parts[1].lower(), parts[2], parts[3]
    if kind not in KINDS:
        raise WizardError(f"kind must be bank or card, not {kind!r}")
    if not re.fullmatch(r"\d{4}", last4):
        raise WizardError("last4 must be four digits")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}", aid):
        raise WizardError("account id must start with a letter (chk, bcard, …)")
    acc = {"id": aid, "name": "Operating Checking" if kind == "bank" and aid == "chk" else
           ("Savings" if kind == "bank" else "Business Card"),
           "kind": kind, "last4": last4, "gl": "1010" if kind == "bank" and aid != "sav" else
           ("1020" if aid == "sav" else "2110"),
           "use": "business", "opening": dollars_to_cents(opening)}
    if len(parts) >= 5 and parts[4] != "":
        acc["statement_end"] = dollars_to_cents(parts[4])
    return acc


def parse_period(s):
    s = (s or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}", s):
        y, m = s.split("-")
        import calendar
        last = calendar.monthrange(int(y), int(m))[1]
        return [f"{s}-01", f"{s}-{last:02d}"]
    a = s.split(",") if "," in s else s.split("..")
    if len(a) == 2 and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.strip()) for x in a):
        return [a[0].strip(), a[1].strip()]
    raise WizardError("period is YYYY-MM or YYYY-MM-DD,YYYY-MM-DD")


def validate_ein(ein):
    ein = (ein or "").strip()
    if not re.fullmatch(r"98-\d{7}", ein):
        raise WizardError("EIN must be invented in the 98-xxxxxxx range (this desk does not store a real EIN)")
    return ein


def build_client(name, ein, period, accounts, client_id=None):
    name = (name or "").strip()
    if len(name) < 3:
        raise WizardError("client name is required")
    low = name.lower()
    for ban in ("boyd", "miranda", "charlotte", "victor", " christopher", " chris ", "chris"):
        # 'chris' as a token only: avoid blocking 'Christmas Lights LLC'
        pass
    if re.search(r"\b(boyd|miranda|charlotte|victor|christopher|chris)\b", name, re.I):
        raise WizardError("use an invented business name, not a person's real name")
    if not accounts:
        raise WizardError("add at least one account")
    ids = [a["id"] for a in accounts]
    if len(ids) != len(set(ids)):
        raise WizardError("account ids must be unique")
    period = parse_period(period) if isinstance(period, str) else period
    ein = validate_ein(ein)
    cid = client_id or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    return {"id": cid, "name": name, "ein": ein, "period": period, "accounts": accounts}


def write_client(out_dir, client):
    os.makedirs(os.path.join(out_dir, "inbox"), exist_ok=True)
    path = os.path.join(out_dir, "client.json")
    if os.path.exists(path):
        raise WizardError(f"{path} already exists")
    json.dump(client, open(path, "w"), indent=2)
    open(os.path.join(out_dir, "inbox", ".keep"), "w").write("")
    return path
