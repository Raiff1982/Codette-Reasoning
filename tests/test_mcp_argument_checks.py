"""MCP bridge and chat endpoint argument checks (2026-12-16).

Before: bool("false") is True, so a tool call with "allow_web_search": "false"
switched web search ON. A negative max_adapters was forwarded, and a
"jsonrpc": "1.0" request was served. The transport is mocked; nothing is launched.
"""
import importlib.util
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))


@pytest.fixture(scope="module")
def mcp():
    spec = importlib.util.spec_from_file_location("codette_mcp_under_test", ROOT / "mcp" / "codette_mcp.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _call(mcp, args, jsonrpc="2.0"):
    with patch.object(mcp, "ensure_server") as boot, \
         patch.object(mcp, "_http_post", return_value={"response": "ok"}) as http:
        resp = mcp.handle_message({"jsonrpc": jsonrpc, "id": 1, "method": "tools/call",
                                   "params": {"name": "codette_reason", "arguments": args}})
    return resp, http, boot


def test_string_false_is_refused_not_read_as_true(mcp):
    resp, http, boot = _call(mcp, {"query": "q", "allow_web_search": "false", "full_synthesis": "false"})
    assert resp["result"]["isError"] is True
    http.assert_not_called()
    boot.assert_not_called()          # rejected before anything launches


def test_real_booleans_pass_through(mcp):
    resp, http, _ = _call(mcp, {"query": "q", "allow_web_search": False, "full_synthesis": True})
    assert "isError" not in resp["result"]
    sent = http.call_args.args[1]
    assert sent["allow_web_search"] is False and sent["full_synthesis"] is True


@pytest.mark.parametrize("bad", [-1, 0, 17, "2", 2.5, True])
def test_max_adapters_must_be_int_in_range(mcp, bad):
    resp, http, _ = _call(mcp, {"query": "q", "max_adapters": bad})
    assert resp["result"]["isError"] is True
    http.assert_not_called()


def test_defaults_unchanged(mcp):
    resp, http, _ = _call(mcp, {"query": "  q  "})
    assert http.call_args.args[1] == {"query": "q", "adapter": None, "max_adapters": 2,
                                      "allow_web_search": False, "full_synthesis": False}


@pytest.mark.parametrize("adapter", ["../etc", "Newton!", 5, ""])
def test_adapter_name_checked(mcp, adapter):
    resp, http, _ = _call(mcp, {"query": "q", "adapter": adapter})
    assert resp["result"]["isError"] is True


def test_wrong_jsonrpc_version_refused(mcp):
    resp, http, _ = _call(mcp, {"query": "q"}, jsonrpc="1.0")
    assert resp["error"]["code"] == -32600
    http.assert_not_called()


def test_non_object_arguments_refused(mcp):
    with patch.object(mcp, "ensure_server"):
        resp = mcp.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                   "params": {"name": "codette_reason", "arguments": ["q"]}})
    assert resp["error"]["code"] == -32602


def test_tools_list_and_ping_still_work(mcp):
    assert "tools" in mcp.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})["result"]
    assert mcp.handle_message({"jsonrpc": "2.0", "id": 4, "method": "ping"})["result"] == {}


# ── the same rule on the server's JSON chat path ──────────────────────────────

@pytest.mark.parametrize("v,expected", [
    (True, True), (False, False), ("false", False), ("0", False), ("no", False),
    ("true", True), ("1", True), ("ON", True), (1, True), (0, False), (None, False), ([], False),
])
def test_server_flag_value(v, expected):
    import inference.codette_server as srv
    assert srv._flag_value(v) is expected


@pytest.fixture
def live():
    import inference.codette_server as srv
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.CodetteHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


@pytest.mark.parametrize("bad", [-1, 0, "2", True])
def test_server_rejects_bad_max_adapters_before_queueing(live, bad):
    body = json.dumps({"query": "q", "max_adapters": bad}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{live}/api/chat", data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=5)
    assert e.value.code == 400
