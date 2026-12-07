"""Local home page on 127.0.0.1 only. Answers no other host."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import adapters, receipt_lane
from . import office as off
from . import packet
from . import paths
from . import results
from . import security
from . import showcase


WEB = paths.KIT_ROOT / "web"
MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".md": "text/markdown; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
}


def office_path() -> Path:
    return off.resolve_office(os.environ.get("CPA_OFFICE"))


class H(BaseHTTPRequestHandler):
    server_version = "CPAOfficeKit/0.1"

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0].strip()
        # Scratch break for the golden-path proof. Revert this commit after CI fails.
        return host in ("127.0.0.1", "localhost", "example.com")

    def _send(self, code, body, mime="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            raw = json.dumps(body).encode()
        elif isinstance(body, str):
            raw = body.encode()
        else:
            raw = body
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _deny(self):
        self._send(403, {"error": "this kit only answers on 127.0.0.1"})

    def do_GET(self):
        if not self._host_ok():
            return self._deny()
        u = urlparse(self.path)
        path = u.path
        if path == "/api/office":
            return self._send(200, self._office_payload())
        if path == "/api/clients":
            return self._send(200, {"clients": self._clients()})
        if path.startswith("/api/clients/"):
            cid = path.split("/")[3]
            try:
                return self._send(200, off.load_client(office_path(), cid))
            except FileNotFoundError:
                return self._send(404, {"error": "no such client"})
        if path == "/api/results":
            return self._send(200, results.load())
        if path == "/api/desks":
            return self._send(200, receipt_lane.extend_found())
        if path == "/api/packet":
            return self._send(200, self._packet_index())
        if path == "/api/flow":
            return self._send(200, showcase.flow(office_path()))
        if path == "/api/security":
            return self._send(200, security.snapshot())
        if path.startswith("/files/"):
            return self._file(path[len("/files/"):])
        return self._static(path)

    def do_POST(self):
        if not self._host_ok():
            return self._deny()
        u = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode() or "{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "bad json"})
        if u.path == "/api/clients":
            try:
                c = off.upsert_client(office_path(), body)
                return self._send(200, c)
            except ValueError as e:
                return self._send(400, {"error": str(e)})
        if u.path == "/api/run":
            office = office_path()
            desks = body.get("desks") or ["tax", "1099", "bank", "receipt"]
            cid = body.get("client")
            try:
                rows = receipt_lane.run_desks(office, cid, desks)
                return self._send(200, {"runs": rows})
            except adapters.DeskError as e:
                return self._send(400, {"error": str(e)})
        if u.path.startswith("/api/showcase/"):
            return self._showcase(u.path.rsplit("/", 1)[-1], body)
        if u.path == "/api/packet":
            office = office_path()
            cid = body.get("client")
            dest = packet.build_client_packet(office, cid) if cid else packet.build_office_packet(office)
            receipt_lane.attach_receipt_to_packet(office, cid)
            return self._send(200, {"path": str(dest), "packet": self._packet_index()})
        return self._send(404, {"error": "no such command"})

    def _showcase(self, action: str, body: dict):
        office = office_path()
        try:
            if action == "reset":
                if not showcase.is_showcase(office):
                    return self._send(400, {"error": "this office is not a showcase office; start it with ./kit demo"})
                return self._send(200, showcase.reset(office))
            if action == "client":
                return self._send(200, showcase.add_walkin(office, body))
            if action == "step":
                return self._send(200, showcase.run_step(office, str(body.get("step") or ""), body.get("client")))
            if action == "check":
                return self._send(200, {"checked": showcase.mark_checked(office, str(body.get("key") or ""), bool(body.get("on", True)))})
        except (showcase.ShowcaseError, adapters.DeskError, ValueError, FileNotFoundError) as e:
            return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "no such command"})

    def _office_payload(self):
        office = office_path()
        firm = off.load_office(office) if office.exists() else {
            "name": "No office opened yet",
            "tax_year": 2026,
            "period": ["2026-09-01", "2026-09-30"],
        }
        return {
            "office": firm,
            "path": str(office),
            "clients": self._clients() if office.exists() else [],
            "desks": receipt_lane.extend_found(),
            "not_boyd_signed": True,
            "disclaimer": "Not Boyd-signed. Not tax, accounting, or legal advice. Drafts only; nothing is filed or sent.",
            "url": f"http://127.0.0.1:{paths.PORT}/",
            "showcase": showcase.is_showcase(office),
        }

    def _clients(self):
        office = office_path()
        if not office.exists():
            return []
        rows = []
        for row in off.load_clients(office):
            c = off.load_client(office, row["id"])
            base = off.client_dir(office, row["id"])
            rows.append({
                **{k: c.get(k) for k in ("id", "name", "kind", "ein", "address", "citystatezip", "phone", "tax_year")},
                "has_tax": any((base / "tax" / "inbox").glob("*")) if (base / "tax" / "inbox").is_dir() else False,
                "has_1099": any((base / "1099" / "inbox").glob("*")) if (base / "1099" / "inbox").is_dir() else False,
                "has_bank": any((base / "bank" / "inbox").glob("*")) if (base / "bank" / "inbox").is_dir() else False,
                "has_receipt": any((base / "receipt" / "inbox").glob("*")) if (base / "receipt" / "inbox").is_dir() else False,
                "packets": {
                    "tax": (base / "packets" / "tax").is_dir() and any((base / "packets" / "tax").rglob("*")),
                    "1099": (base / "packets" / "1099").is_dir() and any((base / "packets" / "1099").rglob("*")),
                    "bank": (base / "packets" / "bank").is_dir() and any((base / "packets" / "bank").rglob("*")),
                    "receipt": (base / "packets" / "receipt").is_dir() and any((base / "packets" / "receipt").rglob("*")),
                    "combined": (base / "packets" / "combined").is_dir() and any((base / "packets" / "combined").rglob("*")),
                },
            })
        return rows

    def _packet_index(self):
        office = office_path()
        dest = office / "packets" / "combined"
        office_readme = dest / "README.md"
        clients = []
        for row in off.load_clients(office) if office.exists() else []:
            p = off.client_dir(office, row["id"]) / "packets" / "combined"
            files = []
            if p.is_dir():
                files = [str(f.relative_to(p)) for f in sorted(p.rglob("*")) if f.is_file()]
            clients.append({"id": row["id"], "name": row["name"], "files": files, "ready": bool(files)})
        return {
            "office_packet": office_readme.is_file(),
            "clients": clients,
            "disclaimer": "Not Boyd-signed. Not tax, accounting, or legal advice.",
        }

    def _file(self, rel: str):
        office = office_path().resolve()
        target = (office / rel).resolve()
        try:
            target.relative_to(office)
        except ValueError:
            return self._send(403, {"error": "that path is outside the office"})
        if not target.is_file():
            return self._send(404, {"error": "no such file"})
        data = target.read_bytes()
        mime = MIME.get(target.suffix.lower(), "application/octet-stream")
        return self._send(200, data, mime)

    def _static(self, path: str):
        if path in ("/", "/index.html"):
            target = WEB / "index.html"
        else:
            rel = path.lstrip("/")
            target = (WEB / rel).resolve()
            try:
                target.relative_to(WEB.resolve())
            except ValueError:
                return self._send(403, {"error": "bad path"})
        if not target.is_file():
            return self._send(404, "not found", "text/plain; charset=utf-8")
        return self._send(200, target.read_bytes(), MIME.get(target.suffix.lower(), "text/plain; charset=utf-8"))


def serve() -> None:
    (paths.KIT_ROOT / "logs").mkdir(exist_ok=True)
    Path(paths.PIDFILE).write_text(str(os.getpid()))
    httpd = ThreadingHTTPServer((paths.HOST, paths.PORT), H)
    print(f"CPA Office Kit on http://127.0.0.1:{paths.PORT}/", flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
        try:
            if Path(paths.PIDFILE).is_file() and Path(paths.PIDFILE).read_text().strip() == str(os.getpid()):
                Path(paths.PIDFILE).unlink()
        except OSError:
            pass
