"""A question about her code gets the code's own words beside it (Jonathan, 2026-12-29)."""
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
    assert cl.for_question(q) == (None, None)


def test_the_note_is_the_files_own_words():
    note, places = cl.for_question("How do I turn your calculator off?")
    assert places[0].startswith("reasoning_forge/calculator.py") and "CODETTE_CALCULATOR" in note
    for place in places:
        rel, line = place.rsplit(":", 1)
        assert (ROOT / rel).is_file() and int(line) >= 1
    assert len(note) < 3000


def test_the_switch(monkeypatch):
    for off in ("0", "off", "No"):
        monkeypatch.setenv("CODETTE_CODE_LOOKUP", off)
        assert cl.for_question("How do I turn your calculator off?") == (None, None)


def test_the_server_uses_it_for_both_backends_and_never_beside_a_care_message():
    a = SERVER.index("from reasoning_forge import code_lookup")
    assert 'if not request.get("care_facts"):' in SERVER[a - 200:a]
    assert SERVER.index("code_lookup.for_question(query)") < SERVER.index("Using forge bridge")
    assert 'response_data["code_lookup"]' in SERVER
