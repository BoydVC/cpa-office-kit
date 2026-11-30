"""The desk: a small HTTP server on 127.0.0.1 only (stdlib), serving web/ and a JSON API over runs/<batch>."""
import json
import mimetypes
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__, classreview, engine, export, pipeline, review
from .rules import ROOT

WEB = os.path.join(ROOT, "web")
SAFE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def summary(b):
    t = pipeline.totals(b)
    wmap = {w["id"]: w for w in b["w9s"]}
    vendors = []
    for v in b["vendors"]:
        w = wmap.get(v["w9"]) if v["w9"] else None
        vendors.append({**{k: v[k] for k in ("id", "name", "names", "tin", "address", "citystatezip", "totals", "card_total",
                                             "match", "flags", "decision", "forms", "review", "status", "recipient", "rows",
                                             "type_raw")},
                        "w9": v["w9"], "w9_file": (w or {}).get("file"), "w9_source": (w or {}).get("source"),
                        "w9_fields": (w or {}).get("fields"), "w9_conf": (w or {}).get("conf"),
                        "low": [k for k in engine.KEY_FIELDS if ((w or {}).get("conf") or {}).get(k, 1.0) < engine.CONF_OK]})
    w9s = [{k: w.get(k) for k in ("id", "file", "source", "fields", "conf", "error", "used_by")} for w in b["w9s"]]
    return {"batch": b["batch"], "client": b["client"], "tax_year": b["tax_year"], "created": b["created"],
            "label": b["label"], "due": b["due"], "totals": t, "vendors": vendors, "w9s": w9s,
            "log": review.entries(b["batch"])[-30:], "version": __version__,
            "class_queue": [v["id"] for v in classreview.unread_vendors({"vendors": vendors})],
            "exports": _exports(b["batch"])}


def _exports(batch):
    d = os.path.join(pipeline.RUNS, batch, "export")
    out = []
    for sub in ("", "forms", "letters"):
        p = os.path.join(d, sub)
        if os.path.isdir(p):
            for f in sorted(os.listdir(p)):
                if os.path.isfile(os.path.join(p, f)):
                    out.append(os.path.join(sub, f) if sub else f)
    return out


class H(BaseHTTPRequestHandler):
    server_version = "1099Desk"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path, download=False):
        if not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as f:
            data = f.read()
        extra = {"Content-Disposition": f'attachment; filename="{os.path.basename(path)}"'} if download else None
        self._send(200, data, ctype, extra)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        parts = [urllib.parse.unquote(p) for p in u.path.split("/") if p]
        try:
            if not parts:
                return self._file(os.path.join(WEB, "index.html"))
            if parts[0] == "favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if parts[0] in ("app.js", "style.css"):
                return self._file(os.path.join(WEB, parts[0]))
            if parts[:2] == ["api", "batches"]:
                return self._send(200, {"batches": pipeline.batches(), "version": __version__})
            if parts[:2] == ["api", "batch"] and len(parts) == 3:
                return self._send(200, summary(pipeline.load(parts[2])))
            if parts[:2] == ["api", "w9img"] and len(parts) == 4:
                return self._w9img(parts[2], parts[3])
            if parts[:2] == ["api", "classcrop"] and len(parts) == 4:
                return self._classcrop(parts[2], parts[3])
            if parts[0] == "files" and len(parts) >= 3:
                batch = parts[1]
                if not SAFE.match(batch) or any(not SAFE.match(p) for p in parts[2:]):
                    return self._send(400, {"error": "bad path"})
                return self._file(os.path.join(pipeline.RUNS, batch, "export", *parts[2:]), download=True)
        except KeyError as e:
            return self._send(404, {"error": str(e)})
        return self._send(404, {"error": "not found"})

    def _w9img(self, batch, wid):
        b = pipeline.load(batch)
        w = next((x for x in b["w9s"] if x["id"] == wid), None)
        if not w or not SAFE.match(wid):
            return self._send(404, {"error": "no such W-9"})
        cache = os.path.join(pipeline.RUNS, batch, "previews")
        os.makedirs(cache, exist_ok=True)
        out = os.path.join(cache, f"{wid}.png")
        if not os.path.exists(out):
            from . import ocr
            src = w["path"]
            img = ocr.rasterize(src, 1, 90) if src.lower().endswith(".pdf") else ocr.load_image(src)
            img.thumbnail((1000, 1300))
            img.save(out)
        return self._file(out)

    def _classcrop(self, batch, wid):
        b = pipeline.load(batch)
        w = next((x for x in b["w9s"] if x["id"] == wid), None)
        if not w or not SAFE.match(wid):
            return self._send(404, {"error": "no such W-9"})
        cache = os.path.join(pipeline.RUNS, batch, "previews")
        os.makedirs(cache, exist_ok=True)
        out = os.path.join(cache, f"{wid}-class.png")
        if not os.path.exists(out):
            classreview.class_png(w["path"], out)
        return self._file(out)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1_000_000:
            return self._send(413, {"error": "too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        try:
            if parts[:2] == ["api", "review"] and len(parts) == 3:
                b = pipeline.load(parts[2])
                if body.get("vendor") not in {v["id"] for v in b["vendors"]}:
                    return self._send(404, {"error": "no such vendor"})
                if body.get("action") == "class":
                    classreview.apply_key(parts[2], body["vendor"], body.get("key"), body.get("note", ""))
                else:
                    review.log(parts[2], body["vendor"], body.get("action"), body.get("fix") or {}, body.get("note", ""))
                return self._send(200, summary(pipeline.load(parts[2])))
            if parts[:2] == ["api", "export"] and len(parts) == 3:
                m = export.export(parts[2])
                return self._send(200, {"forms": len(m["forms"]), "letters": len(m["letters"]),
                                        "exports": _exports(parts[2])})
        except (KeyError, ValueError) as e:
            return self._send(400, {"error": str(e)})
        return self._send(404, {"error": "not found"})


def serve(port):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"1099 Desk {__version__} on http://127.0.0.1:{port}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
