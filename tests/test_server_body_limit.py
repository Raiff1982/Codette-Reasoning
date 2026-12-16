"""POST bodies are bounded before any handler reads them (2026-12-16, item 13).

Before: _read_json_body and the multipart parser read Content-Length bytes into
memory with no limit, and a negative or non-numeric length raised inside the
handler. Uses the live-handler fixture from the origin-guard tests.
"""
import http.client

import pytest

from tests.test_server_origin_guard import live, srv  # noqa: F401  (fixtures)


def _send(port, length_header):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.putrequest("POST", "/api/session/export")
    c.putheader("Content-Length", length_header)
    c.endheaders()                      # no body is sent
    r = c.getresponse()
    out = r.status, r.read()
    c.close()
    return out


def test_oversize_is_refused_without_reading(live):
    status, body = _send(live, str(10 * 1024 ** 3))   # claims 10 GiB
    assert status == 413 and b"too large" in body


@pytest.mark.parametrize("bad", ["-5", "abc", "1e3"])
def test_invalid_length_is_400(live, bad):
    assert _send(live, bad)[0] == 400


def test_normal_request_still_served(live):
    status, body = _send(live, "0")
    assert b"too large" not in body and b"Invalid Content-Length" not in body


def test_cap_from_environment(srv, monkeypatch):
    monkeypatch.setenv("CODETTE_MAX_BODY_BYTES", "1024")
    assert srv.max_body_bytes() == 1024
    for bad in ("0", "-1", "x", ""):
        monkeypatch.setenv("CODETTE_MAX_BODY_BYTES", bad)
        assert srv.max_body_bytes() == srv.DEFAULT_MAX_BODY_BYTES


def test_env_cap_applies_live(live, monkeypatch):
    monkeypatch.setenv("CODETTE_MAX_BODY_BYTES", "100")
    assert _send(live, "101")[0] == 413
