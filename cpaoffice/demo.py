"""Build an invented 4-client office and, when the desks are present, fill their inboxes."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from openpyxl import Workbook

from . import office as off
from . import paths


def _seed():
    path = Path(__file__).resolve().parent.parent / "demo" / "office-seed.json"
    return json.loads(path.read_text())


FIRM = _seed()["firm"]
CLIENTS = _seed()["clients"]


def _clear_synth():
    for k in list(sys.modules):
        if k == "synth" or k.startswith("synth."):
            del sys.modules[k]


def _with_desk(kind: str, fn):
    root = paths.desk_root(kind)
    if not root:
        raise RuntimeError(f"{kind} desk not found")
    _clear_synth()
    sys.path.insert(0, str(root))
    try:
        return fn(root)
    finally:
        if str(root) in sys.path:
            sys.path.remove(str(root))
        _clear_synth()


def build_office(dest: Path, with_documents: bool = True) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    off.save_office(dest, dict(FIRM))
    for raw in CLIENTS:
        client = off.upsert_client(dest, raw)
        _write_payments(dest, raw)
        _write_bank_statements(dest, raw)
        if with_documents:
            _write_w9s(dest, raw)
            _write_tax_docs(dest, raw)
        data = off.load_client(dest, client["id"])
        data["vendors"] = raw["vendors"]
        ends = {a["id"]: a.get("statement_end") for a in raw["accounts"] if a.get("statement_end") is not None}
        for a in data.get("accounts") or []:
            if a["id"] in ends:
                a["statement_end"] = ends[a["id"]]
        (off.client_dir(dest, client["id"]) / "client.json").write_text(
            json.dumps(data, indent=2) + "\n"
        )
        off.write_desk_views(dest, data)
        _write_receipts(dest, raw)
    off.write_tax_roster(dest)
    return dest


def _write_payments(office: Path, raw: dict) -> None:
    path = off.client_dir(office, raw["id"]) / "1099" / "payments.xlsx"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Payments"
    ws.append(["Date", "Vendor", "TIN", "Type", "Amount"])
    # a few payments through the year so totals clear the $600 line
    dates = ["2026-02-14", "2026-05-20", "2026-08-03", "2026-09-18"]
    for i, v in enumerate(raw["vendors"]):
        # one lump date is enough; split the last vendor into two rows
        if i == len(raw["vendors"]) - 1 and v["amount"] > 700:
            ws.append([dates[0], v["name"], _display_tin(v), v["kind"].upper(), round(v["amount"] * 0.4, 2)])
            ws.append([dates[2], v["name"], _display_tin(v), v["kind"].upper(), round(v["amount"] * 0.6, 2)])
        else:
            ws.append([dates[i % len(dates)], v["name"], _display_tin(v), v["kind"].upper(), v["amount"]])
    wb.save(path)


def _display_tin(v: dict) -> str:
    t = "".join(ch for ch in str(v["tin"]) if ch.isdigit())
    if v.get("tin_type") == "EIN":
        return f"{t[:2]}-{t[2:]}"
    return f"{t[:3]}-{t[3:5]}-{t[5:]}"


def _write_w9s(office: Path, raw: dict) -> None:
    inbox = off.client_dir(office, raw["id"]) / "1099" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)

    def inner(_root):
        from synth import subrender
        rng = random.Random(56_000 + int(raw["id"][-1]))
        for i, v in enumerate(raw["vendors"], start=1):
            w = {
                "name": v.get("person") or v["name"],
                "business": v["name"] if v.get("person") else v.get("business", ""),
                "classification": v.get("classification") or "llc",
                "llc_code": v.get("llc_code") or "",
                "address": v["address"],
                "citystatezip": v["citystatezip"],
                "tin": "".join(ch for ch in str(v["tin"]) if ch.isdigit()),
                "tin_type": v.get("tin_type") or "EIN",
            }
            style = ["table", "inline", "stacked", "letter"][i % 4]
            pdf = subrender.render(w, rng, style=style, cert=True)
            (inbox / f"W9_{i}_{w['name'].split()[-1]}.pdf").write_bytes(pdf)

    _with_desk("1099", inner)


def _write_tax_docs(office: Path, raw: dict) -> None:
    inbox = off.client_dir(office, raw["id"]) / "tax" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    person = raw["people"][0]
    hh = {
        "people": [person],
        "addr1": raw["address"],
        "addr2": raw["citystatezip"],
    }

    def inner(_root):
        from synth import content as C
        from synth import irs
        from synth import render as R
        rng = random.Random(56_100 + int(raw["id"][-1]))
        d = C.w2(rng, person, hh, raw["name"])
        # keep the employer's TIN as this client's 98- EIN, not the generator's 00- prefix
        if "payer" in d and isinstance(d["payer"], dict):
            d["payer"]["tin"] = raw["ein"]
        pages, _meta = irs.render(d, rng)
        R.digital_pdf(pages, str(inbox / f"{raw['id']}_W2.pdf"))
        # a bank interest form helps the organizer look like a small packet
        if "1099-INT" in C.MAKERS:
            bank = C.MAKERS["1099-INT"](rng, person, hh, "Chesapeake Lantern Bank")
            pages, _meta = irs.render(bank, rng)
            R.digital_pdf(pages, str(inbox / f"{raw['id']}_1099INT.pdf"))

    _with_desk("tax", inner)


def _write_bank_statements(office: Path, raw: dict) -> None:
    inbox = off.client_dir(office, raw["id"]) / "bank" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    rng = random.Random(56_200 + int(raw["id"][-1]))
    period = raw["period"]
    year, month = 2026, 9
    for acct in raw["accounts"]:
        opening = int(acct["opening"])  # cents
        rows = []
        activity = 0
        plan = _month_plan(acct, raw, rng)
        for day, desc, cents in plan:
            activity += cents
            if acct["kind"] == "bank":
                run = opening + activity
            else:
                # card: owed_end = owed_begin - activity
                run = opening - activity
            rows.append((f"{month:02d}/{day:02d}/{year}", desc, cents / 100.0, run / 100.0))
        ending = opening + activity if acct["kind"] == "bank" else opening - activity
        last4 = acct["last4"]
        kind = "chk" if acct["kind"] == "bank" else acct["id"]
        name = f"{kind}_{last4}_{year}-{month:02d}.csv"
        lines = ["Date,Description,Amount,Balance"]
        for dt, desc, amt, balance in rows:
            lines.append(f"{dt},{desc},{amt:.2f},{balance:.2f}")
        (inbox / name).write_text("\n".join(lines) + "\n")
        acct["statement_end"] = ending


def _month_plan(acct: dict, raw: dict, rng: random.Random) -> list[tuple[int, str, int]]:
    """Return (day, description, signed cents). Totals do not need to be fancy; the file must tie."""
    out: list[tuple[int, str, int]] = []
    if acct["kind"] == "bank":
        out.append((2, f"COUNTER DEPOSIT {rng.randint(1000, 9999)}", rng.randint(180000, 420000)))
        out.append((5, "ACH PAYROLL", -rng.randint(220000, 380000)))
        out.append((8, f"PURCHASE {raw['vendors'][0]['name'][:22].upper()}", -rng.randint(12000, 48000)))
        out.append((12, "ONLINE TRANSFER TO CARD", -rng.randint(20000, 80000)))
        out.append((18, f"ACH {raw['vendors'][1]['name'][:22].upper()}", -rng.randint(15000, 90000)))
        out.append((24, "MOBILE DEPOSIT", rng.randint(90000, 250000)))
        out.append((28, "SERVICE FEE", -1250))
    else:
        # card: purchases negative from the client's side (activity reduces the amount owed when payments post)
        out.append((3, f"PURCHASE {raw['vendors'][0]['name'][:22].upper()}", -rng.randint(4000, 18000)))
        out.append((9, "PURCHASE HARBORLINE SUPPLY", -rng.randint(2500, 9000)))
        out.append((15, "ONLINE PAYMENT THANK YOU", rng.randint(20000, 80000)))
        out.append((21, f"PURCHASE {raw['vendors'][2]['name'][:22].upper()}", -rng.randint(3000, 12000)))
        out.append((27, "INTEREST CHARGE", -rng.randint(800, 2400)))
    return out


def _write_receipts(office: Path, raw: dict) -> None:
    """Invented receipt inbox + handoff for the Receipt Desk lane. Does not edit the sealed office seed."""
    import json
    base = off.client_dir(office, raw["id"]) / "receipt"
    inbox = base / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    vendor = (raw.get("vendors") or [{"name": "Nettlequay Signworks LLC"}])[0]["name"]
    # A short, predictable invented month for the fourth lane (not a copy of an official held office).
    (inbox / "supply.txt").write_text(
        f"{vendor}\nPebblefen MD\n09/04/2026\nTax 1.20\nTOTAL SALE 21.20\nVisa **** 4412\n"
    )
    (inbox / "meal.txt").write_text(
        "Ryehollow Oven\nCinderford Quay\n09/06/2026\nGUEST TOTAL 18.40\nTAB VISA 4412\n"
    )
    (base / "handoff.json").write_text(json.dumps({"lines": [
        {"id": "L1", "vendor": f"POS DEBIT {vendor.upper()[:18]}", "date": "2026-09-04", "amount": 21.20, "account": "card-4412"},
        {"id": "L2", "vendor": "DC PURCH RYEHOLLOW OVEN", "date": "2026-09-06", "amount": 18.40, "account": "card-4412"},
        {"id": "L3", "vendor": "SEE STMT WINDEROW HARDWARE", "date": "2026-09-08", "amount": 40.00, "account": "card-4412"},
    ]}, indent=2) + "\n")
    (base / "payees.json").write_text(json.dumps({"business_payees": [vendor, "Ryehollow Oven"], "label": "invented"}) + "\n")
