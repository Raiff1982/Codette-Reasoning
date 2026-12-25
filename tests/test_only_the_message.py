"""What the server puts in front of a message is not the message (2026-12-25).

Earlier questions are quoted there, and the session's rules are listed there. An uploaded
file goes there too: see test_attached_files.py.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from inference.codette_session import CodetteSession

SHORT = ("Describe the history of blues guitar in 5 words or less.",
         "Delta porches, Chicago amps, worldwide stages, still bending strings today.")
NOW = "Describe the history of blues guitar."
SECTIONS = f"\n\n---\n# YOUR PAST REASONING (relevant memories)\n- Q: {SHORT[0]}\n  A: {SHORT[1]}\n---"

def _session(*exchanges):
    s = CodetteSession()
    for question, reply in exchanges:
        s.add_message("user", question)
        s.add_message("assistant", reply)
        s.record_coherence_turn(question, reply)
    return s


def test_a_limit_in_an_earlier_question_does_not_bind_this_reply():
    """It was quoted in the block, read as an instruction, and her reply cut to five words."""
    from inference.codette_shared import extract_constraints, extract_primary_user_query

    def limits(front, message=NOW):
        return extract_constraints(extract_primary_user_query(front + message + SECTIONS))
    s = _session(SHORT)
    block = s.get_coherence_block(NOW)
    assert "5 words or less" in block and limits(block) == limits("") == {}
    assert limits(block, SHORT[0]) == {"max_words": 5}              # asked for now, it holds
    s.detect_constraints("For this session, keep answers under 40 words.", is_first_turn=True)
    assert limits(s.get_constraint_reminder() + block) == {"max_words": 40}     # so does a session rule


def test_the_ollama_path_reads_limits_from_the_message_only():
    from inference.ollama_orchestrator import OllamaOrchestrator

    model = OllamaOrchestrator.__new__(OllamaOrchestrator)
    model._model_name, model.verbose = "codette-test", False
    model._build_memory_context = lambda: ""
    reply = "It runs from the Delta through Chicago and on to every stage there is today."
    model._chat = lambda messages: {"content": reply, "tokens": 1}
    block = _session(SHORT).get_coherence_block(NOW)
    assert model.generate(block + NOW + SECTIONS, enable_tools=False)[0] == reply
    assert len(model.generate(SHORT[0], enable_tools=False)[0].split()) <= 5


@pytest.mark.parametrize("message", ["How much does the ball cost?", "- how much does the ball cost\n- show the steps\nthanks"])
def test_the_blocks_come_off_again_and_leave_the_message_whole(message):
    """Her memory keeps what the user typed, so what was put in front has to come off cleanly."""
    from inference.codette_forge_bridge import CodetteForgeBridge
    from scripts.clean_cocoon_queries import extract_user_query

    ball = "how much does the ball cost"
    s = _session((ball, "Five cents, since the bat is then a dollar five and the two come to a dollar ten."),
                 (f"- ball?\n- cost?\n\n{ball}", "A first line that says a little.\n\n- and a bullet\n[and] a bracket: it costs five cents."))
    s.detect_constraints("For this session, keep answers under 40 words.", is_first_turn=True)
    reminder, block = s.get_constraint_reminder(), s.get_coherence_block(message)
    assert reminder.startswith("[SESSION CONSTRAINTS]") and block.startswith("[COHERENCE ANCHORS")
    for front in (reminder, block, reminder + block):
        assert CodetteForgeBridge._extract_primary_user_query(front + message) == message
        assert extract_user_query(front + message) == message
