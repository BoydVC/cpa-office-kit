"""The kit server refuses hosts other than 127.0.0.1."""

import json
from http.server import ThreadingHTTPServer
from threading import Thread

import pytest

from cpaoffice import paths
from cpaoffice.server import H


class _Srv(ThreadingHTTPServer):
    allow_reuse_address = True


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setenv("CPA_OFFICE", str(tmp_path / "office"))
    httpd = _Srv(("127.0.0.1", 0), H)
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def test_local_host_is_allowed_and_foreign_host_is_not(srv):
    import urllib.error
    import urllib.request
    port = srv.server_address[1]
    url = f"http://127.0.0.1:{port}/api/office"
    with urllib.request.urlopen(url, timeout=2) as r:
        data = json.loads(r.read())
    assert data["not_boyd_signed"] is True
    req = urllib.request.Request(url, headers={"Host": "example.com"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=2)
    assert e.value.code == 403
