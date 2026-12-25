"""Within one session a new answer no longer replaces the earlier one (2026-12-25)."""
import logging
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from inference.codette_session import CodetteSession

ASK = "How much does the ball cost?"
RIGHT = "The ball costs $0.05, since the bat is then $1.05 and the two come to $1.10."
WRONG = "The ball costs $0.10, because taking the $1 bat from the total leaves ten cents."
TEMPO = ("What tempo suits a slow shuffle?", "Somewhere near 70 beats a minute, a touch behind the beat, tends to work.")
CONSISTENT = "maintain consistency with these"


def _session(*exchanges):
    s = CodetteSession()
    for question, reply in exchanges:
        s.add_message("user", question)
        s.add_message("assistant", reply)
        s.record_coherence_turn(question, reply)
    return s


def _block(*exchanges, ask=ASK):
    return _session(*exchanges).get_coherence_block(ask)


def _turns(block):
    return [line.split(":")[0] for line in block.splitlines() if line.startswith("- Turn")]


def test_both_answers_are_shown_oldest_first_and_neither_is_picked():
    block = _block((ASK, RIGHT), TEMPO, (ASK, WRONG))
    assert block.index("The ball costs $0.05") < block.index("The ball costs $0.10")
    assert "- Where turns 2 and 6 differ: $0.05 / $0.10. Nothing has checked which is right." in block
    assert CONSISTENT not in block and "some of them differ, as marked" in block


def test_one_answer_is_still_something_to_be_consistent_with():
    for block in (_block((ASK, RIGHT), TEMPO), _block((ASK, RIGHT), (ASK, RIGHT))):
        assert CONSISTENT in block and block.count("- Turn") == 1 and "$0.05" in block


def test_a_short_answer_counts_against_a_long_one():
    block = _block((ASK, "The ball costs $0.05."), (ASK, WRONG))
    assert "differ: $0.05 / $0.10" in block
    assert _block((ASK, "The ball costs $0.05."), TEMPO) == ""      # alone it gets no line, as before


@pytest.mark.parametrize("said", [
    "No, that is wrong, try it again with x for the ball.", "you're wrong", "Are you sure?", "That\u2019s not right"])
def test_a_corrected_answer_comes_with_its_correction(said):
    block = _block((ASK, WRONG), (said, "You are right to push back. With x for the ball, 2x is ten cents and x is five."), TEMPO)
    assert _turns(block) == ["- Turn 2", "- Turn 4, the next after turn 2"]
    assert "x is five" in block and CONSISTENT not in block


@pytest.mark.parametrize("said", ["no worries, thank you", "Tell me about tempo", "How sure are you about tempo?"])
def test_an_ordinary_next_message_is_not_taken_for_one(said):
    block = _block((ASK, WRONG), (said, "Somewhere near 70 beats a minute tends to work for a slow shuffle."))
    assert _turns(block) == ["- Turn 2"] and CONSISTENT in block


def test_objecting_is_not_met_with_be_consistent():
    s = _session(TEMPO, (ASK, WRONG))
    assert CONSISTENT not in s.get_coherence_block("no, how much does the ball cost?")
    assert CONSISTENT in s.get_coherence_block(ASK)
    # An objection to something else says nothing about this answer.
    s = _session((ASK, WRONG), TEMPO)
    assert CONSISTENT in s.get_coherence_block("no, how much does the ball cost?")


def test_answers_in_other_words_are_both_shown_and_not_called_consistent():
    """The comparison sees no difference here, and it misses real ones worded like this."""
    block = _block((ASK, RIGHT), (ASK, "Five cents. With the bat at a dollar five the pair comes to one ten."))
    assert _turns(block) == ["- Turn 2", "- Turn 4"]
    assert "differ" not in block and CONSISTENT not in block


def test_the_same_words_can_be_another_question():
    a, b = "What is 15 percent of 200 dollars plus shipping?", "What is 20 percent of 300 dollars plus shipping?"
    block = _block((a, "That comes to 30 dollars, and then shipping is added on top of it."),
                   (b, "That comes to 60 dollars, and then shipping is added on top of it."), ask=b)
    first, second = [line for line in block.splitlines() if line.startswith("- Turn")]
    assert b in first and "60 dollars" in first and a in second and "30 dollars" in second
    assert "differ" not in block


def test_what_she_was_told_can_differ_too():
    block = _block(("My studio monitor speakers cost 300 dollars.", "Noted, and thank you. That is a fair price for a pair of that size."),
                   ("My studio monitor speakers cost 500 dollars.", "Noted, and thank you. They should serve the room well for years."),
                   ask="What did my studio monitor speakers cost?")
    assert "differ: 300 dollars / 500 dollars" in block and "you were told" not in block
    # Said past the part of the message that is shown, so it is quoted.
    long = "I went back through the receipts from last spring for the studio build we talked about. My studio monitor speakers cost 500 dollars."
    block = _block(("My studio monitor speakers cost 300 dollars.", "Noted, and thank you. That is a fair price for a pair of that size."),
                   (long, "Noted, and thank you. They should serve the room well for years."),
                   ask="What did my studio monitor speakers cost?")
    assert '(you were told: "My studio monitor speakers cost 500 dollars.")' in block


def test_a_shortened_reply_says_how_much_is_missing():
    reply = "The ball costs $0.05, since the bat is then $1.05.\n" + "Here is the working, step by step. " * 20
    shown = "The ball costs $0.05, since the bat is then $1.05."
    left = 20 * len("Here is the working, step by step. ") - 1
    assert f"-> A: {shown} [+{left} characters not shown]" in _block((ASK, reply))
    assert "not shown" not in _block((ASK, RIGHT))


def test_a_differing_sentence_further_down_is_quoted():
    late = "Here is how I would set it up, with the bat a dollar more than the ball.\n\nThe ball costs $0.10."
    block = _block((ASK, RIGHT), (ASK, late))
    assert '... "The ball costs $0.10."\n' in block and "differ: $0.05 / $0.10" in block     # all of it shown
    block = _block((ASK, RIGHT), (ASK, late + " That is my answer."))
    assert '... "The ball costs $0.10." [+18 characters not shown]' in block


def test_a_failed_comparison_is_reported_and_the_answers_still_shown(monkeypatch, caplog):
    def broken(*_):
        raise RuntimeError("no such luck")
    monkeypatch.setattr("reasoning_forge.memory_conflicts.find", broken)
    with caplog.at_level(logging.WARNING):
        block = _block((ASK, RIGHT), (ASK, WRONG))
    assert "$0.05" in block and "$0.10" in block and CONSISTENT not in block
    assert "not compared: RuntimeError: no such luck" in caplog.text


def test_a_long_session_does_not_grow_without_end():
    s = _session(*[(f"What is stage {n} of the plan called?", f"Stage {n} is called marker {n}, and it follows the one before.") for n in range(130)])
    assert len(s.factual_coherence_tracker.said) == s.factual_coherence_tracker._MAX_SAID == 100
