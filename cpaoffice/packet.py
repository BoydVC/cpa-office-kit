"""Build one combined month-end / tax-season packet from the three desks' own exports."""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from . import office as off

DISCLAIMER = (
    "Not Boyd-signed. Not tax, accounting, or legal advice. "
    "These are drafts from the local desks. Nothing is filed or sent."
)


def _files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    skip = {".json", ".pyc"}
    out = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix.lower() in skip and p.name not in ("batch.json", "state.json", "export.json"):
            # keep small json summaries, skip huge state if needed later
            if p.stat().st_size > 2_000_000:
                continue
        if p.name.endswith(".pyc") or "__pycache__" in p.parts:
            continue
        out.append(p)
    return out


def _copy_named(src_dir: Path, dest: Path, prefix: str) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    for f in _files(src_dir):
        # flatten with a short relative prefix so names stay unique
        rel = f.relative_to(src_dir)
        target = dest / f"{prefix}-{rel.as_posix().replace('/', '__')}"
        target.parent.mkdir(parents=True, exist_ok=True)
        if f.stat().st_size > 8_000_000:
            continue
        shutil.copy2(f, target)
        names.append(target.name)
    return names


def build_client_packet(office: Path, client_id: str) -> Path:
    firm = off.load_office(office)
    client = off.load_client(office, client_id)
    root = off.client_dir(office, client_id) / "packets" / "combined"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    period = client.get("period") or firm.get("period") or ["2026-09-01", "2026-09-30"]
    year = client.get("tax_year") or firm.get("tax_year") or 2026

    index = {
        "client": client["name"],
        "id": client_id,
        "ein": client.get("ein") or "",
        "period": period,
        "tax_year": year,
        "built": date.today().isoformat(),
        "not_boyd_signed": True,
        "disclaimer": DISCLAIMER,
        "desks": {},
    }
    for desk, prefix in (("tax", "tax"), ("1099", "1099"), ("bank", "bank")):
        files = _copy_named(off.client_dir(office, client_id) / "packets" / desk, root / desk, prefix)
        index["desks"][desk] = {"files": files, "present": bool(files)}

    _write_cover(root / "COVER.pdf", firm, client, period, year, index)
    _write_index_xlsx(root / "PACKET.xlsx", firm, client, period, year, index)
    (root / "INDEX.md").write_text(_index_md(firm, client, period, year, index))
    (root / "packet.json").write_text(json.dumps(index, indent=2) + "\n")
    return root


def build_office_packet(office: Path) -> Path:
    firm = off.load_office(office)
    dest = office / "packets" / "combined"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    clients = []
    for row in off.load_clients(office):
        p = build_client_packet(office, row["id"])
        folder = dest / row["id"]
        if folder.exists():
            shutil.rmtree(folder)
        shutil.copytree(p, folder)
        clients.append({"id": row["id"], "name": row["name"], "path": row["id"]})
    period = firm.get("period") or ["2026-09-01", "2026-09-30"]
    year = firm.get("tax_year") or 2026
    summary = {
        "office": firm.get("name"),
        "period": period,
        "tax_year": year,
        "clients": clients,
        "not_boyd_signed": True,
        "disclaimer": DISCLAIMER,
        "built": date.today().isoformat(),
    }
    (dest / "OFFICE.json").write_text(json.dumps(summary, indent=2) + "\n")
    (dest / "README.md").write_text(
        f"# Combined month-end and tax-season packet\n\n{DISCLAIMER}\n\n"
        f"Office: {firm.get('name')}\nTax year: {year}\nPeriod: {period[0]} to {period[1]}\n\n"
        + "\n".join(f"- {c['id']}: {c['name']} — `{c['path']}/`" for c in clients)
        + "\n"
    )
    return dest


def _index_md(firm, client, period, year, index) -> str:
    lines = [
        f"# Packet for {client['name']}",
        "",
        DISCLAIMER,
        "",
        f"- Office: {firm.get('name')}",
        f"- Period (month-end): {period[0]} to {period[1]}",
        f"- Tax year: {year}",
        f"- EIN: {client.get('ein') or '—'}",
        "",
        "## What is in here",
        "",
        "- `tax/`: Tax Intake organizer, workbook, and letter drafts, if that desk has been run.",
        "- `1099/`: 1099 Desk draft NEC/MISC forms, workbook, and W-9 request letters (rules-only default).",
        "- `bank/`: Bank Rec Desk workbook, PDF summary, GL CSV, and Ask-My-Accountant list.",
        "",
    ]
    for desk, label in (("tax", "Tax Intake"), ("1099", "1099 Desk"), ("bank", "Bank Rec Desk")):
        files = index["desks"].get(desk, {}).get("files") or []
        lines.append(f"### {label}")
        if not files:
            lines.append("Not run yet, or no export was copied out.")
        else:
            lines.extend(f"- `{desk}/{name}`" for name in files)
        lines.append("")
    return "\n".join(lines) + "\n"


def _write_cover(path: Path, firm, client, period, year, index) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    w, h = letter
    y = h - inch
    c.setFont("Times-Bold", 16)
    c.drawString(inch, y, "CPA Office Kit — combined packet")
    y -= 22
    c.setFont("Times-Roman", 10)
    for line in (
        DISCLAIMER,
        "",
        f"Office: {firm.get('name')}",
        f"Client: {client['name']}  ({client['id']})",
        f"EIN: {client.get('ein') or '—'}",
        f"Month-end period: {period[0]} to {period[1]}",
        f"Tax year: {year}",
        f"Built: {index['built']}",
        "",
        "Tax Intake, 1099 Desk (rules-only default), and Bank Rec Desk each wrote their own drafts.",
        "This cover only gathers those drafts. It does not change them.",
        "Renewal Desk is a sibling tool for insurance agencies and is not part of this packet.",
    ):
        c.drawString(inch, y, line[:110])
        y -= 14
    y -= 8
    c.setFont("Times-Bold", 11)
    c.drawString(inch, y, "Desks in this packet")
    y -= 16
    c.setFont("Times-Roman", 10)
    for desk, label in (("tax", "Tax Intake"), ("1099", "1099 Desk"), ("bank", "Bank Rec Desk")):
        present = "yes" if index["desks"].get(desk, {}).get("present") else "not yet"
        n = len(index["desks"].get(desk, {}).get("files") or [])
        c.drawString(inch, y, f"{label}: {present}  ({n} files copied)")
        y -= 14
    c.showPage()
    c.save()


def _write_index_xlsx(path: Path, firm, client, period, year, index) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Packet"
    rows = [
        ["CPA Office Kit combined packet"],
        [DISCLAIMER],
        [],
        ["Office", firm.get("name")],
        ["Client", client["name"]],
        ["Id", client["id"]],
        ["EIN", client.get("ein") or ""],
        ["Period", f"{period[0]} to {period[1]}"],
        ["Tax year", year],
        ["Built", index["built"]],
        [],
        ["Desk", "Present", "Files"],
    ]
    for desk, label in (("tax", "Tax Intake"), ("1099", "1099 Desk"), ("bank", "Bank Rec Desk")):
        files = index["desks"].get(desk, {}).get("files") or []
        rows.append([label, "yes" if files else "no", ", ".join(files[:12])])
    for r in rows:
        ws.append(r)
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 80
    wb.save(path)
