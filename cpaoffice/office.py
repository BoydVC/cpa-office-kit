"""One shared client list and one folder layout used by every wrapped desk."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import paths

BANNED_NAME_WORDS = {
    "boyd", "miranda", "charlotte", "victor", "chris", "christopher",
}
SSN_RE = re.compile(r"^9\d{2}-?\d{2}-?\d{4}$")
# 98-xxxxxxx or 98xxxxxxx (nine digits starting 98)
EIN_RE = re.compile(r"^98-?\d{7}$")

LAYOUT_DIRS = (
    "tax/inbox",
    "1099/inbox",
    "bank/inbox",
    "packets/tax",
    "packets/1099",
    "packets/bank",
    "packets/combined",
)


def _load(path: Path, default):
    if not path.is_file():
        return default
    return json.loads(path.read_text())


def _dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def digits_only(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def format_ssn(value: str) -> str:
    d = digits_only(value)
    if len(d) != 9:
        raise ValueError(f"SSN must be 9 digits in the 9XX range, not {value!r}")
    return f"{d[:3]}-{d[3:5]}-{d[5:]}"


def format_ein(value: str) -> str:
    d = digits_only(value)
    if len(d) != 9:
        raise ValueError(f"EIN must be 9 digits starting with 98, not {value!r}")
    return f"{d[:2]}-{d[2:]}"


def name_ok(text: str) -> bool:
    words = re.findall(r"[A-Za-z]+", text or "")
    return not any(w.lower() in BANNED_NAME_WORDS for w in words)


def check_ssn(value: str) -> str:
    s = format_ssn(value)
    if not SSN_RE.match(s):
        raise ValueError(f"SSN must be in the 9XX range: {value!r}")
    return s


def check_ein(value: str) -> str:
    e = format_ein(value)
    if not EIN_RE.match(e):
        raise ValueError(f"EIN must start with 98-: {value!r}")
    return e


def check_names(*parts: str) -> None:
    for p in parts:
        if p and not name_ok(p):
            raise ValueError("client names must be invented; that name is not allowed")


def client_dir(office: Path, client_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", client_id):
        raise ValueError(f"bad client id: {client_id!r}")
    return office / "clients" / client_id


def load_office(office: Path) -> dict:
    data = _load(office / "office.json", {})
    if not data:
        data = {
            "name": "Invented CPA office",
            "tax_year": 2026,
            "period": ["2026-09-01", "2026-09-30"],
            "not_boyd_signed": True,
        }
    return data


def save_office(office: Path, data: dict) -> None:
    check_names(data.get("name", ""))
    _dump(office / "office.json", data)


def load_clients(office: Path) -> list[dict]:
    data = _load(office / "clients.json", {"clients": []})
    if isinstance(data, list):
        return data
    return list(data.get("clients") or [])


def save_clients(office: Path, clients: list[dict]) -> None:
    _dump(office / "clients.json", {"clients": clients})


def load_client(office: Path, client_id: str) -> dict:
    path = client_dir(office, client_id) / "client.json"
    if path.is_file():
        return json.loads(path.read_text())
    for c in load_clients(office):
        if c.get("id") == client_id:
            return c
    raise FileNotFoundError(f"no client {client_id}")


def normalize_client(raw: dict) -> dict:
    cid = str(raw.get("id") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
        raise ValueError(f"bad client id: {cid!r}")
    name = (raw.get("name") or "").strip()
    if not name:
        raise ValueError("client name is required")
    check_names(name, raw.get("address") or "", raw.get("citystatezip") or "")
    ein = check_ein(raw["ein"]) if raw.get("ein") else ""
    people = []
    for p in raw.get("people") or []:
        first = (p.get("first") or "").strip()
        last = (p.get("last") or "").strip()
        check_names(first, last)
        rec = {"first": first, "last": last}
        if p.get("ssn"):
            rec["ssn"] = check_ssn(p["ssn"])
            rec["ssn_last4"] = rec["ssn"][-4:]
        elif p.get("ssn_last4"):
            rec["ssn_last4"] = str(p["ssn_last4"])[-4:]
        people.append(rec)
    accounts = []
    for a in raw.get("accounts") or []:
        accounts.append({
            "id": a["id"],
            "name": a.get("name") or a["id"],
            "kind": a.get("kind") or "bank",
            "last4": str(a.get("last4") or "0000")[-4:],
            "gl": a.get("gl") or "",
            "use": a.get("use") or "business",
            "opening": int(a.get("opening") or 0),
        })
        check_names(accounts[-1]["name"])
    client = {
        "id": cid,
        "name": name,
        "kind": raw.get("kind") or "business",
        "ein": ein,
        "tin": digits_only(ein) if ein else "",
        "address": raw.get("address") or "",
        "citystatezip": raw.get("citystatezip") or "",
        "phone": raw.get("phone") or "",
        "tax_year": int(raw.get("tax_year") or 2026),
        "period": raw.get("period") or ["2026-09-01", "2026-09-30"],
        "people": people,
        "accounts": accounts,
        "prior_year": raw.get("prior_year") or [],
    }
    return client


def ensure_layout(office: Path, client_id: str) -> Path:
    root = client_dir(office, client_id)
    for rel in LAYOUT_DIRS:
        (root / rel).mkdir(parents=True, exist_ok=True)
    return root


def write_desk_views(office: Path, client: dict) -> None:
    """Write the per-desk client files the wrapped CLIs expect. One record, three views."""
    root = ensure_layout(office, client["id"])
    _dump(root / "client.json", client)
    period = client.get("period") or ["2026-09-01", "2026-09-30"]
    bank = {
        "id": client["id"],
        "name": client["name"],
        "ein": client.get("ein") or "",
        "period": period,
        "prior_gl": "prior_gl.csv",
        "accounts": client.get("accounts") or [],
        "chart": str((root / "bank" / "chart.json").resolve()),
    }
    _dump(root / "bank" / "client.json", bank)
    chart = {
        "name": f"{client['name']} chart",
        "accounts": [
            {"code": "10100", "name": "Operating Checking", "type": "asset", "role": "bank"},
            {"code": "10200", "name": "Reserve Savings", "type": "asset", "role": "bank"},
            {"code": "21100", "name": "Business Card", "type": "liability", "role": "card"},
            {"code": "40000", "name": "Revenue", "type": "income", "role": "revenue"},
            {"code": "50000", "name": "Expenses", "type": "expense", "role": "expense"},
            {"code": "39999", "name": "Ask My Accountant", "type": "expense", "role": "ask"},
        ],
    }
    chart_path = root / "bank" / "chart.json"
    _dump(chart_path, chart)
    gl = root / "bank" / "prior_gl.csv"
    if not gl.is_file():
        gl.write_text("date,account,payee,amount,code,memo\n")
    n9 = {
        "id": client["id"],
        "name": client["name"],
        "tin": client.get("tin") or digits_only(client.get("ein") or ""),
        "address": client.get("address") or "",
        "citystatezip": client.get("citystatezip") or "",
        "phone": client.get("phone") or "",
        "tax_year": client.get("tax_year") or 2026,
    }
    _dump(root / "1099" / "client.json", n9)


def upsert_client(office: Path, raw: dict) -> dict:
    office.mkdir(parents=True, exist_ok=True)
    if not (office / "office.json").is_file():
        save_office(office, load_office(office))
    client = normalize_client(raw)
    write_desk_views(office, client)
    clients = [c for c in load_clients(office) if c.get("id") != client["id"]]
    clients.append({k: client[k] for k in ("id", "name", "kind", "ein", "address", "citystatezip")})
    clients.sort(key=lambda c: c["id"])
    save_clients(office, clients)
    write_tax_roster(office)
    return client


def tax_roster(office: Path) -> dict:
    firm = load_office(office)
    clients = []
    for row in load_clients(office):
        c = load_client(office, row["id"])
        people = []
        for p in c.get("people") or []:
            rec = {"first": p.get("first") or "", "last": p.get("last") or ""}
            if p.get("ssn_last4"):
                rec["ssn_last4"] = p["ssn_last4"]
            elif p.get("ssn"):
                rec["ssn_last4"] = p["ssn"][-4:]
            people.append(rec)
        clients.append({
            "id": c["id"],
            "name": c["name"] if not people else " & ".join(
                f"{p.get('first','')} {p.get('last','')}".strip() for p in people
            ) or c["name"],
            "people": people,
            "address": ", ".join(x for x in (c.get("address"), c.get("citystatezip")) if x),
            "prior_year": c.get("prior_year") or [],
        })
    return {
        "tax_year": firm.get("tax_year") or 2026,
        "firm": firm.get("name") or "Invented CPA office",
        "clients": clients,
    }


def write_tax_roster(office: Path) -> Path:
    path = office / "tax-clients.json"
    _dump(path, tax_roster(office))
    return path


def resolve_office(explicit: str | None = None) -> Path:
    return Path(explicit).expanduser().resolve() if explicit else paths.default_office()
