"""'use web' as an explicit phrase, and her way to ask (2026-12-16).

Jonathan: "use the phrase use web explicitly with an option for codette to ask
if she can check the web as she needs it". All state here is in-process; no
network call is made and nothing is written to disk.
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from inference.web_search import query_requests_web_research  # noqa: E402
from reasoning_forge import web_permission as wp  # noqa: E402


@pytest.fixture(autouse=True)
def _clean():
    wp._reset_for_tests()
    yield
    wp._reset_for_tests()


@pytest.mark.parametrize("q", [
    "use web to find the current OpenVINO release",
    "Use the web for this one",
    "please use web",
    "can you use the web and check the price",
])
def test_use_web_phrase_requests_research(q):
    assert query_requests_web_research(q)


@pytest.mark.parametrize("q", [
    "should I use web sockets here",
    "we use web components in the UI",
    "use the web API to fetch it",
    "use web workers for the parser",
    "users web of beliefs",
])
def test_software_senses_of_use_web_do_not_trigger(q):
    assert not query_requests_web_research(q)


@pytest.mark.parametrize("reply", [
    "yes", "Yes.", "sure", "ok", "go ahead", "yes, use web", "use web",
    "yes please", "Yes, go ahead!", "use the web",
])
def test_short_yes_is_affirmative(reply):
    assert wp.is_affirmative(reply)


@pytest.mark.parametrize("reply", [
    "", "no", "not now", "yes but don't use the web", "don't",
    "ok so what about the other question I asked you earlier today",
    "what is the capital of France", "yesterday",
])
def test_other_replies_are_not_affirmative(reply):
    assert not wp.is_affirmative(reply)


def test_request_is_granted_by_a_yes_and_consumed():
    wp.request("s1", "OpenVINO release notes", "mine are from August")
    got = wp.resolve_turn("s1", "yes")
    assert got["what"] == "OpenVINO release notes" and got["why"] == "mine are from August"
    assert wp.pending("s1") is None
    assert wp.resolve_turn("s1", "yes") is None   # only once


def test_request_lapses_on_any_other_reply():
    wp.request("s1", "something")
    assert wp.resolve_turn("s1", "tell me about tides instead") is None
    assert wp.pending("s1") is None


def test_requests_are_per_session_and_replaced():
    wp.request("a", "first")
    wp.request("a", "second")
    wp.request("b", "other")
    assert wp.pending("a")["what"] == "second"
    assert wp.resolve_turn("b", "sure")["what"] == "other"
    assert wp.pending("a")["what"] == "second"


def test_empty_request_refused_and_text_bounded():
    with pytest.raises(ValueError):
        wp.request("s", "   ")
    e = wp.request("s", "x" * 5000, "y" * 5000)
    assert len(e["what"]) == wp.MAX_WHAT and len(e["why"]) == wp.MAX_WHY


def test_old_request_expires(monkeypatch):
    wp.request("s", "thing")
    real = time.time
    monkeypatch.setattr(wp.time, "time", lambda: real() + wp.TTL_SECONDS + 1)
    assert wp.pending("s") is None
    assert wp.resolve_turn("s", "yes") is None


def test_ask_web_tool_is_registered_visible_free_and_records(monkeypatch):
    import codette_tools as T
    monkeypatch.setenv("CODETTE_ACTIVE_SESSION", "sess-x")
    spec = T.ToolRegistry().tools["ask_web"]
    assert "Not private" in spec["description"]
    assert "ask_web" in T.FREE_ROUND_TOOLS
    assert T.tool_ask_web("tide tables for Saturday", "I do not have them").startswith("Asked")
    assert wp.pending("sess-x")["what"] == "tide tables for Saturday"
    assert T.tool_ask_web("").startswith("Not asked")


def test_ask_web_does_not_touch_her_web_search_tool():
    # web_search was made hers on 2026-08-14 (cc96cb8); ask_web adds, never gates.
    import codette_tools as T
    assert "web_search" in T.ToolRegistry().tools


def test_server_grants_her_request_on_yes(monkeypatch):
    import inference.codette_server as srv
    monkeypatch.setattr(srv, "_get_active_session",
                        lambda: SimpleNamespace(session_id="s9"), raising=False)
    wp.request("s9", "current Kuramoto references")
    allow, trig, q, granted = srv._settle_web_permission("yes, use web", False, "")
    assert (allow, trig, q) == (True, "granted", "current Kuramoto references")
    assert granted["what"] == q


def test_server_leaves_toggle_alone_without_a_request(monkeypatch):
    import inference.codette_server as srv
    monkeypatch.setattr(srv, "_get_active_session",
                        lambda: SimpleNamespace(session_id="s9"), raising=False)
    assert srv._settle_web_permission("yes", False, "") == (False, "", "", None)
    assert srv._settle_web_permission("latest news", True, "toggle") == (True, "toggle", "", None)
