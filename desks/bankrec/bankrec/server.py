"""Local web desk on 127.0.0.1 only. Serves web/ and a small JSON API over runs/<batch>/state.json."""
import argparse
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from bankrec import desk, export, review, reasons, wizard

WEB = os.path.join(desk.HERE, "web")
LOCK = threading.Lock()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".png": "image/png", ".svg": "image/svg+xml",
         ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".pdf": "application/pdf",
         ".csv": "text/csv; charset=utf-8"}


def view(st):
    for t in st.get("txns") or []:
        if t.get("status") != "auto" and not t.get("why_held"):
            t["why_held"] = reasons.sentence(t)
    ts = export.time_saved(st)
    done = sum(1 for t in st["txns"] if t["status"] == "done")
    return {"batch": st["batch"], "client": {k: st["client"].get(k) for k in ("id", "name", "period", "accounts")},
            "chart": st["chart"], "chart_name": st.get("chart_name"), "statements": st["statements"],
            "problems": st["problems"], "txns": st["txns"], "pairs": st.get("pairs", []), "time": ts,
            "progress": {"done": done, "review_left": sum(1 for t in st["txns"] if t["status"] == "review")},
            "exported": {k: (os.path.basename(v) if isinstance(v, str) else v) for k, v in (st.get("exported") or {}).items()},
            "undo": len(st["log"]), "draft_label": st.get("draft_label")}


class H(BaseHTTPRequestHandler):
    server_version = "BankRecDesk/0.1"

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "this desk only answers on 127.0.0.1"})
        p = unquote(urlparse(self.path).path)
        if p == "/api/batches":
            out = []
            for b in desk.batches():
                try:
                    st = desk.load(b)
                except (OSError, ValueError):
                    continue
                out.append({"batch": b, "client": st["client"]["name"], "txns": len(st["txns"]),
                            "review_left": sum(1 for t in st["txns"] if t["status"] == "review")})
            return self._send(200, out)
        m = re.match(r"^/api/batch/([\w.-]+)$", p)
        if m:
            try:
                return self._send(200, view(desk.load(m.group(1))))
            except FileNotFoundError:
                return self._send(404, {"error": "no such batch"})
        m = re.match(r"^/api/batch/([\w.-]+)/file/([\w.&-]+)$", p)
        if m:
            f = os.path.join(desk.batch_dir(m.group(1)), "packet", m.group(2))
            if os.path.isfile(f):
                return self._send(200, open(f, "rb").read(), TYPES.get(os.path.splitext(f)[1], "application/octet-stream"))
            return self._send(404, {"error": "no such file"})
        if p == "/":
            p = "/index.html"
        f = os.path.normpath(os.path.join(WEB, p.lstrip("/")))
        if f.startswith(WEB) and os.path.isfile(f):
            return self._send(200, open(f, "rb").read(), TYPES.get(os.path.splitext(f)[1], "application/octet-stream"))
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "this desk only answers on 127.0.0.1"})
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        if p == "/api/new-client":
            try:
                accounts = []
                for a in body.get("accounts") or []:
                    if isinstance(a, str):
                        accounts.append(wizard.parse_account(a))
                    else:
                        accounts.append(wizard.parse_account(
                            f"{a['id']},{a['kind']},{a['last4']},{a['opening']}"
                            + (f",{a['statement_end']}" if a.get("statement_end") not in (None, "") else "")))
                client = wizard.build_client(body.get("name"), body.get("ein"), body.get("period"),
                                             accounts, client_id=body.get("id"))
                dest = body.get("out") or os.path.join(desk.CLIENTS, client["id"])
                path = wizard.write_client(dest, client)
                return self._send(200, {"ok": True, "path": path, "client": client,
                                        "inbox": os.path.join(dest, "inbox")})
            except wizard.WizardError as e:
                return self._send(400, {"error": str(e)})
        m = re.match(r"^/api/batch/([\w.-]+)/(act|undo|export)$", p)
        if not m:
            return self._send(404, {"error": "not found"})
        b, what = m.groups()
        with LOCK:
            try:
                st = desk.load(b)
            except FileNotFoundError:
                return self._send(404, {"error": "no such batch"})
            try:
                if what == "act":
                    ids = [body["txn"]] + (review.similar_open(st, body["txn"]) if body.get("similar") else [])
                    for tid in ids:
                        review.act(st, tid, body["action"], code=body.get("code"), splits=body.get("splits"),
                                   note=body.get("note", ""))
                    desk.save(st)
                    return self._send(200, {"ok": True, "applied": ids, "state": view(st)})
                if what == "undo":
                    t = review.undo(st)
                    desk.save(st)
                    return self._send(200, {"ok": True, "txn": t["id"], "state": view(st)})
                ex = export.export(st)
                return self._send(200, {"ok": True, "state": view(desk.load(b)),
                                        "files": [os.path.basename(ex[k]) for k in ("xlsx", "pdf", "gl", "ask") if ex.get(k)]})
            except review.ReviewError as e:
                return self._send(400, {"error": str(e)})
            except Exception as e:  # report, never crash the desk
                return self._send(500, {"error": f"{type(e).__name__}: {e}"})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4455)
    a = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Bank Rec Desk on http://127.0.0.1:{a.port}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
