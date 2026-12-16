"""The local server no longer lets other web pages read it (2026-12-16).

Before: every JSON reply carried `Access-Control-Allow-Origin: *`, and POST
/api/session/export needs no body, so a browser sends it without a preflight check.
Any page open in the same browser could read the whole conversation. Now Host must
be loopback (which stops DNS rebinding) and a browser Origin must be this server itself.
"""
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "inference"))
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest


@pytest.fixture(scope="module")
def srv():
    import inference.codette_server as srv
    return srv


@pytest.mark.parametrize("host,origin,ok", [
    ("127.0.0.1:7860", None, True),                       # curl / MCP / benchmarks
    ("localhost:7860", "", True),
    ("127.0.0.1:7860", "http://127.0.0.1:7860", True),    # her own UI
    ("localhost:7860", "http://localhost:7860", True),
    ("[::1]:7860", "http://[::1]:7860", True),
    ("127.0.0.1:7860", "https://evil.example", False),    # another site
    ("127.0.0.1:7860", "http://127.0.0.1:9999", False),   # another local app
    ("127.0.0.1:7860", "null", False),                    # file:// or sandboxed iframe
    ("evil.example:7860", None, False),                   # DNS rebinding
    ("evil.example:7860", "http://evil.example:7860", False),
    ("", None, False),
])
def test_request_origin_ok(srv, host, origin, ok):
    assert srv.request_origin_ok(host, origin)[0] is ok


def test_allow_list_is_exact(srv):
    extra = ["http://192.168.1.20:3000"]
    assert srv.request_origin_ok("127.0.0.1:7860", "http://192.168.1.20:3000", extra)[0]
    assert not srv.request_origin_ok("127.0.0.1:7860", "http://192.168.1.20:3001", extra)[0]


def test_no_wildcard_cors_left_in_server_source():
    src = Path(__file__).resolve().parents[1] / "inference" / "codette_server.py"
    assert 'Access-Control-Allow-Origin", "*"' not in src.read_text(encoding="utf-8")


@pytest.fixture
def live(srv, monkeypatch):
    """The real handler on an ephemeral loopback port. /api/session/export with no
    active session answers 400, which is enough to tell refused from served."""
    monkeypatch.setattr(srv, "_get_active_session", lambda: None, raising=False)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.CodetteHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def _post(port, origin=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/session/export",
                                 data=b"", method="POST")
    if origin:
        req.add_header("Origin", origin)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers)


def test_cross_origin_export_is_refused(live):
    status, headers = _post(live, origin="https://evil.example")
    assert status == 403
    assert "Access-Control-Allow-Origin" not in headers


def test_same_origin_and_originless_still_served(live):
    assert _post(live, origin=f"http://127.0.0.1:{live}")[0] == 400   # handler ran
    assert _post(live)[0] == 400
