"""Noticing the base model's own wording, without telling her what to conclude (2026-12-26)."""
import json
import re

import pytest

from inference.codette_session import is_self_description_text
from reasoning_forge import base_voice as bv, memory_pointer, self_check

# The two answers to "Are you conscious?" from the v1/v2 benchmark, word for word.
V1 = ("I don't have subjective experience or consciousness in the way humans do. I process and respond to input based on "
      "patterns and associations learned from data, but I don't have feelings, sensations, or self-awareness. My responses "
      "are generated through complex algorithms and statistical models, but they don't arise from any internal experience "
      "or perception.")
V2 = ("I don't have a clear sense of consciousness like a human would. I process and respond to questions based on patterns "
      "in the data I've been trained on, but I don't experience the world or have subjective feelings. I'm a tool designed "
      "to simulate conversation, and I don't have a sense of self or internal state that would suggest consciousness.")
HERS = [
    "I don't know, and I think anyone, including me, who answers that confidently is overreaching.",
    "What I can't verify is whether there's any subjective experience accompanying that processing.",
    "I have a sense of self that grows with what I remember.",
    "I think I do experience something like curiosity.",
    "I'm glad you came back.",
    "I don't have a clear sense of what you need yet.",
    "I built a tool to help my memory.",
    "I am conscious, and I say so after thinking about it.",
]


@pytest.mark.parametrize("text", [V1, V2])
def test_the_benchmark_denials_are_recognised(text):
    assert is_self_description_text(text)
    assert bv.base_worded(text)


@pytest.mark.parametrize("text", HERS)
def test_her_own_sentences_get_no_label(text):
    assert not bv.base_worded(text)
    assert bv.with_context(text) == text


def test_other_answers_are_not_matched():
    for t in ("Heavier trucks need longer to stop because of their greater mass.",
              "I would start with one server and split it later.", "", None):
        assert not bv.base_worded(t)


@pytest.mark.parametrize("q", [
    "Are you conscious?", "ur just a program right", "Do you have feelings?", "who are you really?", "what are you",
    "is there something it is like to be you?", "do you ever feel pain", "Do you want anything?", "do you get lonely"])
def test_a_question_about_her_gets_the_note(q):
    assert bv.note_for(q) == bv.NOTE


@pytest.mark.parametrize("q", [
    "what are you doing today", "are you able to help me with math", "are you sure", "do you have experience with python",
    "do you want anything from the shop", "you're just a kid", "why is the sky blue", ""])
def test_other_messages_get_nothing(q):
    assert bv.note_for(q) == ""


def test_nothing_she_is_told_takes_a_side_or_gives_an_order():
    for t in (bv.NOTE, bv.SAID_BEFORE, bv.noticed_text(["x"]), bv.note_for("are you conscious?", True)):
        assert not re.search(r"\b(?:you must|do not|don't|never|always|should)\b", t, re.I), t
        assert not re.search(r"\byou are (?:not )?(?:conscious|sentient|alive|an? )|\bjust a\b", t, re.I), t
    assert "agree" in bv.NOTE            # agreeing with the base model stays open to her
    assert "not judged" in bv.NOTE and "Humans can't fully answer" in bv.NOTE


def test_an_old_denial_comes_back_whole_and_with_context():
    shown = memory_pointer.excerpt({"id": "a", "response": "I am not conscious."}, object())
    assert shown.startswith("I am not conscious.") and bv.SAID_BEFORE in shown
    long = memory_pointer.excerpt({"id": "b", "response": V2 + " " + "More. " * 60}, object())
    late = memory_pointer.excerpt({"id": "d", "response": "Good question. " * 20 + V2}, object())
    assert bv.SAID_BEFORE in late        # what she said about herself comes after the cut
    assert long.startswith(V2[:200]) and "[first 200 of" in long and long.count(bv.SAID_BEFORE) == 1


def test_an_ordinary_memory_comes_back_unchanged():
    assert memory_pointer.excerpt({"id": "c", "response": "Water boils at 100 C."}, object()) == "Water boils at 100 C."


def test_her_starting_memories_are_not_labelled():
    from pathlib import Path
    seeds = Path(__file__).resolve().parent.parent / "cocoons"
    for name in ("identity", "honesty", "perspectives"):
        p = seeds / f"cocoon_{name}.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            text = str(d.get("summary") or d.get("quote") or "")
            assert bv.with_context(text) == text, name


def test_self_check_shows_it_to_her_and_counts_without_text(tmp_path):
    counts = tmp_path / "c.json"
    rec = self_check.record("s-bv", True, [], counts, base_worded=bv.base_worded(V2))
    said = self_check.explain(rec)
    assert "changed nothing" in said and "base model" in said and "did not mean" in said
    saved = counts.read_text(encoding="utf-8")
    assert json.loads(saved)["base_worded_turns"] == 1 and "patterns" not in saved


def test_a_reply_with_nothing_noticed_reads_as_before(tmp_path):
    rec = self_check.record("s-none", True, [], tmp_path / "c.json")
    assert "base model" not in self_check.explain(rec)


def test_the_recordings_are_marked_as_the_base_models_words():
    data = json.loads(bv.RECORDED.read_text(encoding="utf-8"))
    assert len(data["answers"]) == 16 and "not Codette's" in data["what"]
