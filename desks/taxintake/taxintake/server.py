"""The intake desk: a small HTTP server on 127.0.0.1 (stdlib only) serving web/ and a JSON API over runs/<batch>."""
import json
import mimetypes
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, firm, hours, pipeline, review
from . import doctypes as DT
from .cli import ROOT, RUNS
from .extract import value_of

WEB = os.path.join(ROOT, "web")
SAFE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def _bdir(b):
    if not SAFE.match(b or ""):
        raise KeyError("bad batch name")
    p = os.path.join(RUNS, b)
    if not os.path.exists(os.path.join(p, "batch.json")):
        raise KeyError(f"no batch {b}")
    return p


def _fields_meta(code):
    if code in DT.BY_CODE:
        return [{"id": f.id, "title": f.title, "kind": f.kind, "box": f.box} for f in DT.BY_CODE[code].fields]
    return []


def _payer(d):
    if d.get("type") in DT.BY_CODE:
        pn = pipeline._party_fields(d["type"])[2]
        return (d["fields"].get(pn) or {}).get("value", "") if pn else ""
    return ""


def summary(b, out):
    cfg = firm.load()
    q = pipeline.queue(b)
    qdocs = {}
    for it in q:
        qdocs[it["doc"]] = qdocs.get(it["doc"], 0) + 1
    docs = []
    for d in b["docs"]:
        docs.append({"id": d["id"], "file": d["file"], "type": d.get("type"), "type_conf": d.get("type_conf"),
                     "client": d.get("client"), "person": d.get("person"), "duplicate_of": d.get("duplicate_of"),
                     "review": qdocs.get(d["id"], 0), "payer": _payer(d), "amount": pipeline.key_amount(d) if d.get("type") in DT.BY_CODE else "",
                     "source": (d.get("pages") or [{}])[0].get("source"), "pages": len(d.get("pages") or []),
                     "error": d.get("error")})
    clients = []
    for c in b["clients"]:
        cl = c["checklist"]
        clients.append({"id": c["id"], "name": c["name"], "address": c.get("address"), "docs": c["docs"],
                        "received": sum(1 for i in cl if i["status"] in ("received", "unreadable")),
                        "unreadable": sum(1 for i in cl if i["status"] == "unreadable"),
                        "expected": sum(1 for i in cl if i["status"] != "new"),
                        "missing": sum(1 for i in cl if i["status"] == "missing"),
                        "new": sum(1 for i in cl if i["status"] == "new"),
                        "review": sum(qdocs.get(x, 0) for x in c["docs"]), "checklist": cl})
    est = hours.estimate(b, cfg)
    return {"id": b["id"], "created": b["created"], "tax_year": b.get("tax_year"), "firm": cfg.get("firm", {}).get("name"),
            "auto_threshold": b.get("auto_threshold"), "docs": docs, "clients": clients, "queue": len(q),
            "unmatched": b.get("unmatched", []), "skipped": b.get("skipped", []), "hours": est,
            "measured": hours.measured(out), "version": __version__,
            "scope": firm.screen(cfg)}


def candidates(out, d, fid):
    """Other values of the right kind on the field's page: one keypress each in the review desk."""
    kind = next((f["kind"] for f in _fields_meta(d["type"]) if f["id"] == fid), None)
    f = d["fields"].get(fid) or {}
    page = f.get("page") or 0
    cache = review._page_cache(out, d)
    if not cache or kind not in ("money", "tin", "code", "text"):
        return []
    seen, outl = set(), []
    for t in cache[page]["tokens"]:
        v = value_of(t["t"], kind)
        if v and v[0] not in seen and v[0] != f.get("value"):
            seen.add(v[0])
            outl.append({"value": v[0], "box": [round(t[k]) for k in ("x0", "y0", "x1", "y1")]})
    # nearest to the label first
    lb = f.get("label") or f.get("box")
    if lb:
        outl.sort(key=lambda c: abs(c["box"][1] - lb[1]) + 0.5 * abs(c["box"][0] - lb[0]))
    return outl[:9]


def queue_full(b, out):
    docs = {d["id"]: d for d in b["docs"]}
    cl = {c["id"]: c["name"] for c in b["clients"]}
    items = []
    for it in pipeline.queue(b):
        d = docs[it["doc"]]
        e = dict(it)
        e.update(type=d.get("type"), file=d["file"], client=d.get("client"), client_name=cl.get(d.get("client")),
                 person=d.get("person"), pages=d.get("pages"))
        if it["kind"] == "field":
            f = d["fields"][it["field"]]
            meta = next((m for m in _fields_meta(d["type"]) if m["id"] == it["field"]), {})
            e.update(value=f.get("value", ""), conf=f.get("conf"), box=f.get("box"), label=f.get("label"),
                     page=f.get("page") or 0, title=meta.get("title"), fkind=meta.get("kind"), ocr=f.get("ocr"),
                     candidates=candidates(out, d, it["field"]))
        elif it["field"] == "type":
            e.update(value=d.get("type"), options=DT.ALL_CODES, page=0, title="Form type")
        elif it["field"] == "client":
            e.update(value=d.get("client") or "", options=[{"id": c["id"], "name": c["name"]} for c in b["clients"]],
                     page=0, title="Client", rn=(d["fields"].get(pipeline._party_fields(d["type"])[0]) or {}).get("value")
                     if d.get("type") in DT.BY_CODE else "")
        items.append(e)
    return items


class H(BaseHTTPRequestHandler):
    server_version = "taxintake"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, download=None):
        if not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        parts = [urllib.parse.unquote(p) for p in u.path.strip("/").split("/") if p]
        try:
            if not parts or parts == ["index.html"]:
                return self._file(os.path.join(WEB, "index.html"))
            if parts[0] == "static" and len(parts) == 2 and SAFE.match(parts[1]):
                return self._file(os.path.join(WEB, parts[1]))
            if parts[0] == "api":
                return self._api_get(parts[1:], urllib.parse.parse_qs(u.query))
            if parts[0] == "pages" and len(parts) == 3 and SAFE.match(parts[2]):
                return self._file(os.path.join(_bdir(parts[1]), "pages", parts[2]))
            if parts[0] == "files" and len(parts) == 3 and SAFE.match(parts[2]):
                return self._file(os.path.join(_bdir(parts[1]), "exports", parts[2]), download=parts[2])
            return self._send(404, {"error": "not found"})
        except KeyError as e:
            return self._send(404, {"error": str(e)})

    def _api_get(self, p, qs):
        if p == ["health"]:
            return self._send(200, {"ok": True, "version": __version__})
        if p == ["batches"]:
            out = []
            if os.path.isdir(RUNS):
                for n in sorted(os.listdir(RUNS)):
                    bp = os.path.join(RUNS, n, "batch.json")
                    if os.path.exists(bp) and SAFE.match(n):
                        b = pipeline.load(os.path.join(RUNS, n))
                        out.append({"id": n, "docs": len(b["docs"]), "clients": len(b["clients"]), "created": b["created"]})
            return self._send(200, out)
        if len(p) == 2 and p[0] == "batch":
            out = _bdir(p[1])
            return self._send(200, summary(pipeline.load(out), out))
        if len(p) == 3 and p[0] == "doc":
            out = _bdir(p[1])
            b = pipeline.load(out)
            d = next((x for x in b["docs"] if x["id"] == p[2]), None)
            if not d:
                return self._send(404, {"error": "no such document"})
            return self._send(200, {"doc": d, "fields": _fields_meta(d.get("type"))})
        if len(p) == 2 and p[0] == "queue":
            out = _bdir(p[1])
            return self._send(200, queue_full(pipeline.load(out), out))
        if len(p) == 3 and p[0] == "letter":
            out = _bdir(p[1])
            b = pipeline.load(out)
            c = next((x for x in b["clients"] if x["id"] == p[2]), None)
            if not c:
                return self._send(404, {"error": "no such client"})
            from .export import letter
            return self._send(200, {"text": letter(b, c, firm.load()), "missing": sum(1 for i in c["checklist"] if i["status"] == "missing")})
        return self._send(404, {"error": "unknown endpoint"})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        parts = [urllib.parse.unquote(p) for p in u.path.strip("/").split("/") if p]
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000:
            return self._send(413, {"error": "too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        try:
            if len(parts) == 3 and parts[:2] == ["api", "act"]:
                out = _bdir(parts[2])
                d = review.apply(out, {k: body.get(k) for k in ("op", "doc", "field", "value") if k in body},
                                 who=str(body.get("who") or "reviewer")[:40])
                return self._send(200, {"ok": True, "doc": d["id"]})
            if len(parts) == 4 and parts[:2] == ["api", "export"]:
                out = _bdir(parts[2])
                b = pipeline.load(out)
                cfg = firm.load()
                from .export import export_client
                est = hours.estimate(b, cfg)
                targets = b["clients"] if parts[3] == "all" else [c for c in b["clients"] if c["id"] == parts[3]]
                if not targets:
                    return self._send(404, {"error": "no such client"})
                res = {}
                for c in targets:
                    paths = export_client(b, c, os.path.join(out, "exports"), cfg, est)
                    res[c["id"]] = {k: os.path.basename(v) for k, v in paths.items()}
                return self._send(200, {"ok": True, "files": res})
        except (KeyError, ValueError) as e:
            return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "unknown endpoint"})


def serve(port):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Tax Intake desk on http://127.0.0.1:{port}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
