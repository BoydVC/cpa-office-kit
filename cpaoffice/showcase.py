"""Guided demo ("showcase") for the CPA Office Kit.

A showcase office is an invented office built from demo/showcase-seed.json:
four clients already set up, plus one walk-in client whose documents wait in a
front-desk pile. The tour then enters that client once, sorts the pile into the
client's folder, runs the three desks, shows one review queue, and builds the
drafts packet.

This module only calls the sealed kit pieces (office, adapters, packet). It
does not change how any desk reads, decides, or scores. The sealed
demo/office-seed.json is not used or changed here.

Not Boyd-signed. Not tax, accounting, or legal advice. Invented names only.
"""

from __future__ import annotations

import csv
import json
import random
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from . import adapters
from . import demo as demo_mod
from . import office as off
from . import packet
from . import paths

SEED_PATH = paths.KIT_ROOT / "demo" / "showcase-seed.json"
TIME_MODEL_PATH = paths.KIT_ROOT / "config" / "time-model.json"
MARK = "showcase.json"
PILE = "front-desk"
DISCLAIMER = "Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent."
SSN_DASHED = re.compile(r"(?<![\d-])(\d{3})-(\d{2})-(\d{4})(?![\d-])")


class ShowcaseError(RuntimeError):
    pass


# ---------------------------------------------------------------- helpers

def seed() -> dict:
    return json.loads(SEED_PATH.read_text())


def default_office() -> Path:
    return paths.KIT_ROOT / "showcase-office"


def is_showcase(office: Path) -> bool:
    return (office / MARK).is_file()


def mask_ssn(text) -> str:
    """Show only the last four digits of anything written like an SSN (123-45-6789)."""
    if text is None:
        return ""
    return SSN_DASHED.sub(lambda m: f"•••-••-{m.group(3)}", str(text))


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _load_mark(office: Path) -> dict:
    p = office / MARK
    return json.loads(p.read_text()) if p.is_file() else {}


def _save_mark(office: Path, data: dict) -> None:
    (office / MARK).write_text(json.dumps(data, indent=2) + "\n")


def safe_to_wipe(office: Path) -> bool:
    """Only wipe a folder this kit made: inside the kit or /tmp, and empty or marked."""
    office = office.resolve()
    roots = [paths.KIT_ROOT.resolve(), Path("/tmp").resolve()]
    inside = any(office != r and str(office).startswith(str(r) + "/") for r in roots)
    if not inside:
        return False
    if not office.exists():
        return True
    if not office.is_dir():
        return False
    if not any(office.iterdir()):
        return True
    return (office / MARK).is_file() or (office / "office.json").is_file()


# ---------------------------------------------------------------- build

def _prior_gl(path: Path, raw: dict) -> None:
    """Two prior months of coded lines for the payees this client sees every month.

    The first vendor's card purchase and the third vendor are left out on purpose,
    so Bank Rec Desk still has new payees to ask about."""
    v = raw["vendors"]
    rows = []
    for month in ("07", "08"):
        rows += [
            (f"2026-{month}-02", "chk", "ACH CREDIT BRIGHTWATER MARKET", "2950.00", "40000 Revenue"),
            (f"2026-{month}-05", "chk", "ACH TALLYWORK HR", "-3010.00", "50000 Expenses"),
            (f"2026-{month}-18", "chk", f"ACH {v[1]['name'][:22].upper()}", "-512.40", "50000 Expenses"),
            (f"2026-{month}-20", "chk", "ACH CREDIT HOLLOWAY GROCERS", "880.00", "40000 Revenue"),
            (f"2026-{month}-28", "chk", "SERVICE FEE", "-12.50", "50000 Expenses"),
            (f"2026-{month}-09", "bcard", "PURCHASE HARBORLINE SUPPLY", "-61.20", "50000 Expenses"),
            (f"2026-{month}-19", "bcard", "PURCHASE LANTERNFISH SOFTWARE", "-49.00", "50000 Expenses"),
            (f"2026-{month}-27", "bcard", "INTEREST CHARGE", "-14.10", "50000 Expenses"),
        ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Bank Account", "Description", "Amount", "Account"])
        w.writerows(rows)


def _finish_client(office: Path, raw: dict) -> None:
    data = off.load_client(office, raw["id"])
    data["vendors"] = raw["vendors"]
    ends = {a["id"]: a.get("statement_end") for a in raw["accounts"] if a.get("statement_end") is not None}
    for a in data.get("accounts") or []:
        if a["id"] in ends:
            a["statement_end"] = ends[a["id"]]
    (off.client_dir(office, raw["id"]) / "client.json").write_text(json.dumps(data, indent=2) + "\n")
    off.write_desk_views(office, data)
    _prior_gl(off.client_dir(office, raw["id"]) / "bank" / "prior_gl.csv", raw)


def _month_plan(acct: dict, raw: dict, rng: random.Random, transfer: int) -> list[tuple[int, str, int]]:
    """A typical month: mostly payees seen before, plus a few new ones worth a question.
    The checking transfer and the card payment carry the same amount, as they would."""
    v = raw["vendors"]
    if acct["kind"] == "bank":
        return [
            (2, "ACH CREDIT BRIGHTWATER MARKET", rng.randint(180000, 420000)),
            (5, "ACH TALLYWORK HR", -rng.randint(220000, 380000)),
            (8, f"PURCHASE {v[0]['name'][:22].upper()}", -rng.randint(12000, 48000)),
            (12, "ONLINE TRANSFER TO CARD", -transfer),
            (18, f"ACH {v[1]['name'][:22].upper()}", -rng.randint(15000, 90000)),
            (20, "ACH CREDIT HOLLOWAY GROCERS", rng.randint(60000, 140000)),
            (24, "MOBILE DEPOSIT", rng.randint(90000, 250000)),
            (28, "SERVICE FEE", -1250),
        ]
    return [
        (3, f"PURCHASE {v[0]['name'][:22].upper()}", -rng.randint(4000, 18000)),
        (9, "PURCHASE HARBORLINE SUPPLY", -rng.randint(2500, 9000)),
        (15, "ONLINE PAYMENT THANK YOU", transfer),
        (19, "PURCHASE LANTERNFISH SOFTWARE", -4900),
        (21, f"PURCHASE {v[2]['name'][:22].upper()}", -rng.randint(3000, 12000)),
        (27, "INTEREST CHARGE", -rng.randint(800, 2400)),
    ]


def _write_statements(office: Path, raw: dict) -> None:
    inbox = off.client_dir(office, raw["id"]) / "bank" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    rng = random.Random(56_300 + int(raw["id"][-1]))
    transfer = rng.randint(20000, 60000)
    for acct in raw["accounts"]:
        opening = int(acct["opening"])
        lines = ["Date,Description,Amount,Balance"]
        activity = 0
        for day, desc, cents in _month_plan(acct, raw, rng, transfer):
            activity += cents
            run = opening + activity if acct["kind"] == "bank" else opening - activity
            lines.append(f"09/{day:02d}/2026,{desc},{cents / 100:.2f},{run / 100:.2f}")
        kind = "chk" if acct["kind"] == "bank" else acct["id"]
        (inbox / f"{kind}_{acct['last4']}_2026-09.csv").write_text("\n".join(lines) + "\n")
        acct["statement_end"] = opening + activity if acct["kind"] == "bank" else opening - activity


def _build_client(office: Path, raw: dict) -> None:
    off.upsert_client(office, raw)
    demo_mod._write_payments(office, raw)
    _write_statements(office, raw)
    demo_mod._write_w9s(office, raw)
    demo_mod._write_tax_docs(office, raw)
    _finish_client(office, raw)


def _stage_walkin(office: Path, raw: dict) -> list[dict]:
    """Make the walk-in client's documents, then leave them as one loose pile."""
    scratch = office / "_staging"
    if scratch.exists():
        shutil.rmtree(scratch)
    demo_mod._write_payments(scratch, raw)
    _write_statements(scratch, raw)
    demo_mod._write_w9s(scratch, raw)
    demo_mod._write_tax_docs(scratch, raw)
    pile = office / PILE
    pile.mkdir(parents=True, exist_ok=True)
    base = off.client_dir(scratch, raw["id"])
    n = 0
    items = []
    # PDFs arrive as anonymous scans; exports keep the name the bank or ledger gave them.
    for f in sorted(base.rglob("*")):
        if not f.is_file():
            continue
        if f.suffix.lower() == ".pdf":
            n += 1
            name = f"scan-{1040 + n * 7:04d}.pdf"
        elif f.suffix.lower() == ".xlsx":
            name = "vendor-payments-2026.xlsx"
        else:
            name = f.name
        shutil.copy2(f, pile / name)
        items.append({"file": name})
    shutil.rmtree(scratch)
    return items


def reset(office: Path | None = None) -> dict:
    office = (office or default_office()).resolve()
    if not safe_to_wipe(office):
        raise ShowcaseError(f"refusing to wipe {office}: not a kit-made office folder")
    t0 = time.time()
    if office.exists():
        shutil.rmtree(office)
    s = seed()
    office.mkdir(parents=True)
    off.save_office(office, dict(s["firm"]))
    for raw in s["clients"]:
        _build_client(office, raw)
    off.write_tax_roster(office)
    walk = dict(s["walkin"])
    pile = _stage_walkin(office, walk)
    # statement_end was filled in on the walk-in raw dict while its statements were written
    mark = {
        "kind": "showcase",
        "reset_at": _now(),
        "reset_seconds": round(time.time() - t0, 2),
        "walkin": walk["id"],
        "walkin_statement_end": {a["id"]: a.get("statement_end") for a in walk["accounts"]},
        "pile_count": len(pile),
        "steps": [],
        "checked": [],
        "not_boyd_signed": True,
    }
    _save_mark(office, mark)
    return mark


# ---------------------------------------------------------------- the pile

def sniff(path: Path) -> tuple[str, str]:
    """Which desk a loose file belongs to, and why. Reads the file, not just its name."""
    suf = path.suffix.lower()
    if suf == ".csv":
        head = path.read_text(errors="ignore")[:400].lower()
        if "date" in head and ("amount" in head or "debit" in head):
            return "bank", "bank or card statement export (dated amounts)"
        return "unsorted", "CSV without dated amounts"
    if suf in (".xlsx", ".xls"):
        try:
            from openpyxl import load_workbook
            ws = load_workbook(path, read_only=True).active
            first = [str(c.value or "").lower() for c in next(ws.iter_rows(max_row=1))]
        except Exception:
            first = []
        if any("vendor" in h for h in first) and any("amount" in h for h in first):
            return "1099", "vendor payment list (vendor, TIN, amount)"
        return "unsorted", "spreadsheet without a vendor payment header"
    if suf == ".pdf":
        text = _pdf_text(path).lower()
        if "w-9" in text or "taxpayer identification number and certification" in text:
            return "1099", "vendor W-9 (says Form W-9 on the page)"
        if text.strip():
            return "tax", "tax form for the owner's return (Tax Intake reads the type)"
        return "tax", "scanned page; Tax Intake reads the type"
    return "unsorted", "unknown file type"


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages[:1])
    except Exception:
        pass
    exe = shutil.which("pdftotext")
    if exe:
        try:
            return subprocess.run([exe, "-l", "1", str(path), "-"], capture_output=True, text=True, timeout=20).stdout
        except Exception:
            return ""
    return ""


def pile(office: Path) -> list[dict]:
    folder = office / PILE
    if not folder.is_dir():
        return []
    out = []
    for f in sorted(folder.iterdir()):
        if f.is_file():
            desk, why = sniff(f)
            out.append({"file": f.name, "desk": desk, "why": why, "kb": max(1, round(f.stat().st_size / 1024))})
    return out


def add_walkin(office: Path, form: dict | None = None) -> dict:
    """Enter the walk-in client once, then sort the pile into that client's folder."""
    mark = _load_mark(office)
    if not mark:
        raise ShowcaseError("not a showcase office; run ./kit demo first")
    s = seed()
    raw = json.loads(json.dumps(s["walkin"]))
    form = form or {}
    for k in ("name", "ein", "address", "citystatezip", "phone"):
        if form.get(k):
            raw[k] = str(form[k]).strip()
    p = raw["people"][0]
    p["first"] = (form.get("first") or p["first"]).strip()
    p["last"] = (form.get("last") or p["last"]).strip()
    typed = str(form.get("ssn") or "").strip()
    # the page only ever shows the masked seed number; a masked value means "keep the seed's"
    if typed and "•" not in typed:
        p["ssn"] = typed
    for a in raw["accounts"]:
        end = (mark.get("walkin_statement_end") or {}).get(a["id"])
        if end is not None:
            a["statement_end"] = end
    t0 = time.time()
    client = off.upsert_client(office, raw)  # validates names, 9XX SSN, 98- EIN
    base = off.client_dir(office, client["id"])
    moves = []
    for item in pile(office):
        src = office / PILE / item["file"]
        if item["desk"] == "bank":
            dest = base / "bank" / "inbox" / item["file"]
        elif item["desk"] == "1099" and src.suffix.lower() == ".xlsx":
            dest = base / "1099" / "payments.xlsx"
        elif item["desk"] == "1099":
            dest = base / "1099" / "inbox" / item["file"]
        elif item["desk"] == "tax":
            dest = base / "tax" / "inbox" / item["file"]
        else:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        moves.append({**item, "to": str(dest.relative_to(office))})
    _finish_client(office, raw)
    off.write_tax_roster(office)
    written = [
        str(p.relative_to(office)) for p in (
            office / "clients.json",
            office / "tax-clients.json",
            base / "client.json",
            base / "1099" / "client.json",
            base / "bank" / "client.json",
        ) if p.is_file()
    ]
    with _MARK_LOCK:
        mark = _load_mark(office)
        mark["walkin_added"] = _now()
        mark.setdefault("steps", []).append({"step": "client", "client": client["id"], "seconds": round(time.time() - t0, 2), "at": _now()})
        _save_mark(office, mark)
    return {
        "client": {k: client.get(k) for k in ("id", "name", "ein", "address", "citystatezip")},
        "owner": mask_ssn(f"{client['people'][0]['first']} {client['people'][0]['last']} {client['people'][0].get('ssn','')}"),
        "written": written,
        "moves": moves,
    }


# ---------------------------------------------------------------- steps

STEPS = ("tax", "1099", "bank", "packet")


# Desk runs for one client rewrite that client's view files; Tax Intake reads every
# client's file once when it starts. This lock keeps those two from overlapping, so
# the tour can run Tax Intake alongside the 1099 and Bank Rec runs.
_VIEWS = threading.Lock()
_MARK_LOCK = threading.Lock()


def _record(office: Path, entry: dict) -> None:
    with _MARK_LOCK:
        mark = _load_mark(office)
        if mark:
            mark.setdefault("steps", []).append(entry)
            _save_mark(office, mark)


def _run_tax_parallel_safe(office: Path) -> dict:
    inbox = office / "runs" / "tax-inbox"
    box: dict = {}

    def work():
        try:
            box["res"] = adapters.run_tax(office, None)
        except Exception as e:  # handed back to the caller below
            box["err"] = e

    with _VIEWS:
        if inbox.exists():
            shutil.rmtree(inbox)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        # Tax Intake has read the client files once its office inbox is filled.
        deadline = time.time() + 30
        while time.time() < deadline and t.is_alive():
            if inbox.is_dir() and any(inbox.iterdir()):
                time.sleep(0.05)
                break
            time.sleep(0.02)
    t.join()
    if "err" in box:
        raise box["err"]
    return box["res"]


def run_step(office: Path, step: str, client: str | None = None) -> dict:
    if step not in STEPS:
        raise ShowcaseError(f"unknown step {step!r}")
    t0 = time.time()
    if step == "tax":
        res = _run_tax_parallel_safe(office)
    elif step == "1099":
        if not client:
            raise ShowcaseError("1099 step needs a client")
        with _VIEWS:
            res = adapters.run_1099(office, client)
    elif step == "bank":
        if not client:
            raise ShowcaseError("bank step needs a client")
        with _VIEWS:
            res = adapters.run_bank(office, client)
    else:
        with _VIEWS:
            res = {"path": str(packet.build_office_packet(office)), "ok": True}
    secs = round(time.time() - t0, 2)
    _record(office, {"step": step, "client": client, "seconds": secs, "at": _now(), "started": round(t0, 2)})
    return {"step": step, "client": client, "seconds": secs, "ok": bool(res.get("ok", True))}


def run_all(office: Path, add_client: bool = True, parallel: bool = True) -> list[dict]:
    """The whole tour without a browser (used by media, timing runs and the air-gap check)."""
    out = []
    if add_client and pile(office):
        t0 = time.time()
        add_walkin(office)
        out.append({"step": "client", "seconds": round(time.time() - t0, 2), "ok": True})
    ids = [c["id"] for c in off.load_clients(office)]
    chain = [("1099", c) for c in ids] + [("bank", c) for c in ids]
    if parallel:
        box: dict = {}

        def tax():
            try:
                box["tax"] = run_step(office, "tax")
            except Exception as e:
                box["err"] = e

        t = threading.Thread(target=tax, daemon=True)
        t.start()
        rows = [run_step(office, d, c) for d, c in chain]
        t.join()
        if "err" in box:
            raise box["err"]
        out.append(box["tax"])
        out.extend(rows)
    else:
        out.append(run_step(office, "tax"))
        out.extend(run_step(office, d, c) for d, c in chain)
    out.append(run_step(office, "packet"))
    return out


def mark_checked(office: Path, key: str, on: bool = True) -> list[str]:
    """A note in this kit's own file that a person looked at a review item.
    It does not change any desk's decision or export."""
    with _MARK_LOCK:
        mark = _load_mark(office)
        if not mark:
            raise ShowcaseError("not a showcase office")
        done = set(mark.get("checked") or [])
        (done.add if on else done.discard)(key)
        mark["checked"] = sorted(done)
        _save_mark(office, mark)
    return mark["checked"]


# ---------------------------------------------------------------- what the desks produced

TAX_LABELS = {
    "employer_name": "Employer name", "employer_ein": "Employer EIN", "employee_name": "Employee name",
    "employee_ssn": "Employee SSN", "wages": "Box 1 wages", "fed_withheld": "Box 2 federal tax withheld",
    "ss_wages": "Box 3 social security wages", "ss_tax": "Box 4 social security tax",
    "medicare_wages": "Box 5 Medicare wages", "medicare_tax": "Box 6 Medicare tax",
    "state_wages": "Box 16 state wages", "state_tax": "Box 17 state income tax",
    "payer_name": "Payer name", "payer_tin": "Payer TIN", "recipient_name": "Recipient name",
    "recipient_tin": "Recipient TIN", "interest": "Box 1 interest income",
    "savings_bond_interest": "Box 3 savings bond interest",
}


def time_model() -> dict:
    return json.loads(TIME_MODEL_PATH.read_text())


def _client_names(office: Path) -> dict:
    return {c["id"]: c["name"] for c in off.load_clients(office)}


def _tax(office: Path, names: dict, queue: list) -> dict:
    batch_dir = office / "runs" / "tax" / f"{adapters.BATCH_PREFIX}-tax-office"
    bj = batch_dir / "batch.json"
    out = {"ran": bj.is_file(), "docs": 0, "fields_auto": 0, "fields_review": 0, "by_type": {}, "missing": 0}
    if not bj.is_file():
        return out
    b = json.loads(bj.read_text())
    for d in b.get("docs") or []:
        out["docs"] += 1
        out["by_type"][d.get("type") or "?"] = out["by_type"].get(d.get("type") or "?", 0) + 1
        page = (d.get("pages") or [{}])[0]
        boxes = [
            {"label": TAX_LABELS.get(k, k), "box": f.get("box"), "status": f.get("status"),
             "value": mask_ssn(f.get("value"))}
            for k, f in (d.get("fields") or {}).items() if f.get("box")
        ]
        for key, f in (d.get("fields") or {}).items():
            if f.get("status") == "auto":
                out["fields_auto"] += 1
            else:
                out["fields_review"] += 1
                queue.append({
                    "key": f"tax:{d.get('id')}:{key}",
                    "desk": "tax", "client": d.get("client"), "client_name": names.get(d.get("client"), d.get("client")),
                    "title": f"{d.get('type')} · {TAX_LABELS.get(key, key)}",
                    "value": mask_ssn(f.get("value")) or "(not read)",
                    "why": "; ".join(f.get("why") or []) or "held for a person to confirm",
                    "image": f"/files/runs/tax/{adapters.BATCH_PREFIX}-tax-office/pages/{page.get('image')}" if page.get("image") else None,
                    "w": page.get("w"), "h": page.get("h"), "box": f.get("box"), "boxes": boxes,
                    "read": f"{sum(1 for b in boxes if b['status'] == 'auto')} other boxes on this page were read and checked",
                })
    for c in b.get("clients") or []:
        for item in c.get("checklist") or []:
            if item.get("status") == "missing":
                out["missing"] += 1
                queue.append({
                    "key": f"tax:missing:{c.get('id')}:{item.get('type')}:{item.get('payer')}",
                    "desk": "tax", "client": c.get("id"), "client_name": names.get(c.get("id"), c.get("id")),
                    "title": f"Missing {item.get('type')} from {item.get('payer')}",
                    "value": "expected from last year's return", "why": "on last year's list, not in this year's pile",
                })
    out["read_seconds"] = b.get("read_seconds")
    return out


def _n9(office: Path, names: dict, queue: list) -> dict:
    out = {"ran": False, "vendors": 0, "auto": 0, "review": 0, "forms": 0, "no_form": 0, "letters": 0, "form_files": []}
    for cid in names:
        bj = off.client_dir(office, cid) / "packets" / "1099" / "batch.json"
        if not bj.is_file():
            continue
        out["ran"] = True
        b = json.loads(bj.read_text())
        exp = bj.parent / "export"
        forms = sorted((exp / "forms").glob("*.pdf")) if (exp / "forms").is_dir() else []
        out["forms"] += len(forms)
        out["form_files"] += [str(p.relative_to(office)) for p in forms]
        out["letters"] += len(list((exp / "letters").glob("*"))) if (exp / "letters").is_dir() else 0
        for v in b.get("vendors") or []:
            out["vendors"] += 1
            if v.get("decision") == "no_form":
                out["no_form"] += 1
            if v.get("review"):
                out["review"] += 1
                flags = [f for f in v.get("flags") or [] if f.get("level") == "review"] or (v.get("flags") or [])[:1]
                total = sum(float(x) for x in (v.get("totals") or {}).values())
                queue.append({
                    "key": f"1099:{cid}:{v.get('id')}",
                    "desk": "1099", "client": cid, "client_name": names[cid],
                    "title": f"{v.get('name')} · ${total:,.2f} paid",
                    "value": {"no_form": "no form drafted yet", "form": "form drafted", "issue": "draft held"}.get(v.get("decision"), v.get("decision") or ""),
                    "why": " ".join(f.get("text", "") for f in flags)[:420],
                })
            else:
                out["auto"] += 1
    return out


def _bank(office: Path, names: dict, queue: list) -> dict:
    out = {"ran": False, "txns": 0, "auto": 0, "review": 0, "statements": 0, "ask": 0}
    for cid in names:
        sj = off.client_dir(office, cid) / "packets" / "bank" / "state.json"
        if not sj.is_file():
            continue
        out["ran"] = True
        s = json.loads(sj.read_text())
        out["statements"] += len(s.get("statements") or [])
        out["ask"] += int((s.get("exported") or {}).get("ask_n") or 0)
        accts = {a["id"]: a.get("name") for a in (s.get("client") or {}).get("accounts") or []}
        chart = {c["code"]: c["name"] for c in s.get("chart") or [] if isinstance(c, dict)}
        for t in s.get("txns") or []:
            out["txns"] += 1
            if t.get("status") == "auto":
                out["auto"] += 1
            else:
                out["review"] += 1
                queue.append({
                    "key": f"bank:{cid}:{t.get('id')}",
                    "desk": "bank", "client": cid, "client_name": names[cid],
                    "title": f"{t.get('date')} · {t.get('desc')} · {money(t.get('amount', 0))}",
                    "value": _bank_value(accts.get(t.get("account"), t.get("account")), t.get("sugg") or {}, chart),
                    "why": t.get("why_held") or "held for a person to confirm",
                })
    return out


def money(cents) -> str:
    v = (cents or 0) / 100
    return f"−${abs(v):,.2f}" if v < 0 else f"${v:,.2f}"


def _bank_value(account, sugg: dict, chart: dict) -> str:
    code = sugg.get("code")
    if not code:
        return f"{account}; no suggestion"
    return f"{account}; best guess {code} {chart.get(code, '')}".strip()


def _drafts(office: Path, names: dict) -> list[dict]:
    rows = []
    for cid, name in names.items():
        root = off.client_dir(office, cid) / "packets" / "combined"
        files = []
        if root.is_dir():
            for f in sorted(root.rglob("*")):
                if f.is_file() and f.suffix.lower() in (".pdf", ".xlsx", ".csv", ".md"):
                    rel = f.relative_to(root).as_posix()
                    files.append({"name": rel, "url": "/files/" + f.relative_to(office).as_posix(), "kind": f.suffix.lower()[1:]})
        rows.append({"id": cid, "name": name, "files": files})
    return rows


def flow(office: Path) -> dict:
    mark = _load_mark(office)
    names = _client_names(office) if (office / "clients.json").is_file() else {}
    queue: list[dict] = []
    tax = _tax(office, names, queue)
    n9 = _n9(office, names, queue)
    bank = _bank(office, names, queue)
    # interleave the desks so the first few items show all three kinds of judgment
    by = {d: [q for q in queue if q["desk"] == d] for d in ("tax", "1099", "bank")}
    queue = [q for group in __import__("itertools").zip_longest(by["1099"], by["tax"], by["bank"]) for q in group if q]
    checked = set(mark.get("checked") or [])
    for q in queue:
        q["checked"] = q["key"] in checked
    tm = time_model()
    m = tm["minutes"]
    manual = (
        tax["docs"] * m["tax_document_keyed"]
        + n9["vendors"] * m["vendor_w9_checked"]
        + n9["forms"] * m["form_1099_drafted"]
        + bank["txns"] * m["bank_line_coded"]
        + bank["statements"] * m["statement_tied_out"]
    )
    review_min = len(queue) * m["review_item_confirmed"]
    steps = mark.get("steps") or []
    desk_steps = [s for s in steps if s.get("step") in ("tax", "1099", "bank") and s.get("started")]
    machine = (max(s["started"] + s["seconds"] for s in desk_steps) - min(s["started"] for s in desk_steps)) if desk_steps else 0.0
    machine += sum(s.get("seconds") or 0 for s in steps if s.get("step") == "packet")
    packet_ready = (office / "packets" / "combined" / "README.md").is_file()
    drafts = _drafts(office, names)
    loose_before = int(mark.get("pile_count") or 0) + sum(
        len([p for p in (off.client_dir(office, cid) / d / "inbox").glob("*") if p.is_file()])
        for cid in names if cid != mark.get("walkin") for d in ("tax", "1099", "bank")
    ) + sum(1 for cid in names if cid != mark.get("walkin") and (off.client_dir(office, cid) / "1099" / "payments.xlsx").is_file())
    inbox = {d: 0 for d in ("tax", "1099", "bank")}
    for cid in names:
        for d in inbox:
            folder = off.client_dir(office, cid) / d / "inbox"
            inbox[d] += len([p for p in folder.glob("*") if p.is_file()]) if folder.is_dir() else 0
    return {
        "showcase": bool(mark),
        "inbox": inbox,
        "office": off.load_office(office).get("name") if office.exists() else None,
        "walkin": mark.get("walkin"),
        "walkin_added": bool(mark.get("walkin_added")),
        "pile": pile(office),
        "walkin_seed": _walkin_form(),
        "clients": [{"id": k, "name": v} for k, v in names.items()],
        "tax": tax, "n9": n9, "bank": bank,
        "queue": queue,
        "drafts": drafts,
        "packet_ready": packet_ready,
        "steps": steps,
        "loose_files": loose_before,
        "time": {
            "manual_minutes": round(manual, 1),
            "review_minutes": round(review_min, 1),
            "machine_seconds": round(machine, 1),
            "saved_minutes": round(max(0.0, manual - review_min - machine / 60.0), 1),
            "model": tm,
        },
        "disclaimer": DISCLAIMER,
    }


def _walkin_form() -> dict:
    w = seed()["walkin"]
    p = w["people"][0]
    return {
        "name": w["name"], "ein": w["ein"], "address": w["address"], "citystatezip": w["citystatezip"],
        "phone": w["phone"], "first": p["first"], "last": p["last"], "ssn": mask_ssn(p["ssn"]),
    }
