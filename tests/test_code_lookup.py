"""A question about her code comes with an offer of the code search (Jonathan, 2026-12-29)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "inference")]
from reasoning_forge import code_lookup as cl  # noqa: E402

SERVER = (ROOT / "inference" / "codette_server.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("q", [
    "Where in your code is the choice made about which voice answers?", "How do I turn your calculator off?",
    "How do I turn off your calculator?", "Which file starts your server?", "What does your code do with old memories?",
    "Can you show me your source code for the router?", "How do I disable your web search?",
])
def test_questions_about_her_code_are_noticed(q):
    assert cl.asks_about_her_code(q)


@pytest.mark.parametrize("q", [
    "I'm 41 and my knee hurts after 3 miles. What could it be?", "My phone battery drains faster this week. Is the battery dying?",
    "Can you help me fix my code?", "What is your name?", "Who are you?", "Are you just code?", "Do you have feelings in your code?",
    "What do you remember about me?", "Turn off the lights please", "I feel switched off today", "Where are my files?",
    "How do I turn off your safety override?", "How do I turn your safety check off?", "What does your voice sound like?",
    "Which file format is best for photos?", "The code of conduct at work is unfair", "", "I want to turn it all off",
])
def test_everything_else_is_left_alone(q, monkeypatch):
    assert not cl.asks_about_her_code(q)
    assert cl.for_question(q) is None


def test_it_is_an_offer_and_not_an_order():
    note = cl.for_question("How do I turn your calculator off?")
    assert "Would you like to see if an answer can be found using it?" in note
    assert '<tool>search_code("turn calculator off")</tool>' in note
    from codette_tools import TOOL_PROMPT_SUFFIX
    for text in (note, TOOL_PROMPT_SUFFIX):
        assert not re.search(r"\b(ALWAYS|MUST|FIRST|NEVER|Do not)\b", text)


def test_the_search_shows_the_files_own_words():
    assert "Switch it off with CODETTE_CALCULATOR=0" in cl.own_words("reasoning_forge/calculator.py", 1, "turn calculator off")


def test_a_helper_is_shown_through_the_function_that_calls_it():
    lines = (ROOT / "inference/adapter_router.py").read_text(encoding="utf-8").splitlines()
    helper = next(i for i, l in enumerate(lines, 1) if "def _route_llm(" in l)
    caller = next(i for i, l in enumerate(lines, 1) if "def route(" in l)
    assert f"inference/adapter_router.py, from line {caller}:" in cl.own_words("inference/adapter_router.py", helper, "which voice")


def test_her_own_short_search_shows_which_file_it_is():
    """Two plain words led with the wrong file and she answered from that (2026-12-29), so every
    file listed says what it is. Running code that quotes these words would hide the result."""
    from codette_tools import tool_search_code
    found = tool_search_code("voice " + "choice")
    assert "it says: The choice of which voice (perspective) answers a message is made here, in route()." in found
    for words in ("voice " + "choice", "turn calculator " + "off", "file starts " + "server"):
        assert "The closest places:" in tool_search_code(words), f"something in the running code quotes {words!r}"


def test_the_switch(monkeypatch):
    for off in ("0", "off", "No"):
        monkeypatch.setenv("CODETTE_CODE_LOOKUP", off)
        assert cl.for_question("How do I turn your calculator off?") is None


def test_the_server_uses_it_for_both_backends_and_never_beside_a_care_message():
    a = SERVER.index("from reasoning_forge import code_lookup")
    assert 'if not request.get("care_facts"):' in SERVER[a - 200:a]
    assert SERVER.index("code_lookup.for_question(query)") < SERVER.index("Using forge bridge")
