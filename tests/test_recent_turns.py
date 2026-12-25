"""The recent-turns view shows the newest exchange, and never hides a changed answer (2026-12-25)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from inference.codette_session import CodetteSession

TOPICS = ["mastering levels", "vocal chain", "drum bus", "string arrangement", "release schedule", "cover artwork"]


def _session(*exchanges):
    s = CodetteSession()
    for question, reply in exchanges:
        s.add_message("user", question)
        s.add_message("assistant", reply)
    return s


def _view(*exchanges, turns=5, chars=900):
    return _session(*exchanges).build_prompt_context(max_turns=turns, max_chars=chars)


def _full_length(topic):
    """An exchange about one topic, as long as the view lets a line be."""
    word = topic.replace(" ", "")
    return (" ".join(f"{word}{n} asks" for n in range(30)), " ".join(f"{word}{n} answers" for n in range(30)))


@pytest.mark.parametrize("turns", [2, 3, 4, 5])
def test_the_newest_exchange_is_always_there(turns):
    """When the exchanges before it were long, her last reply used to be left out, unsaid."""
    view = _view(*map(_full_length, TOPICS), turns=turns)
    newest = [line for line in view.splitlines() if "[T-0 " in line]
    assert ["USER" in newest[0], "ASSISTANT" in newest[1]] == [True, True] and "coverartwork0" in newest[1]
    offsets = [int(line[5]) for line in view.splitlines() if line.startswith("- [T-")]
    assert offsets == sorted(offsets, reverse=True)                 # still read oldest first
    left_out = 2 * turns - len(offsets)
    assert (f"messages omitted from this view: {left_out} older" in view) == (left_out > 0)


def test_an_older_exchange_is_shown_whole_or_not_at_all():
    """Half of one is an answer without its question."""
    for chars in range(400, 1300, 50):
        lines = [line for line in _view(*map(_full_length, TOPICS), chars=chars).splitlines() if line.startswith("- [T-")]
        assert len(lines) % 2 == 0 and "USER" in lines[0], chars


@pytest.mark.parametrize("before, after", [
    ("Rex is 3 years old", "Rex is 5 years old"),
    ("The build is safe to ship today", "The build is not safe to ship today"),
    ("The new song for the album is in the key of A minor", "The new song for the album is in the key of C minor"),
    ("The meeting with the label about the single is on Tuesday", "The meeting with the label about the single is on Thursday"),
    ("The master does clip on the loud chorus", "The master doesn\u2019t clip on the loud chorus"),
])
def test_a_changed_answer_is_not_a_repeat(before, after):
    view = _view(("What did we settle on?", before), ("Tell me about tempo.", "A slow shuffle sits well."), ("What did we settle on?", after))
    assert before in view and after in view and "omitted" not in view
    assert view.count("USER: What did we settle on?") == 2          # each answer keeps its question


def test_a_repeated_phrase_is_still_shown_once_and_the_newest_copy_stays():
    echo = "Let's keep continuity and move forward together"
    view = _view(("How is the mix?", echo + "."), ("And the vocal?", echo + ", always."), ("Is the bass too loud?", echo + "!"))
    assert view.count("keep continuity") == 1 and "[T-0 " in view.splitlines()[-2] and echo + "!" in view.splitlines()[-2]
    assert "messages omitted from this view: 2 near-duplicate" in view
    assert all(q in view for q in ("How is the mix?", "And the vocal?", "Is the bass too loud?"))


def test_an_answer_is_not_hidden_for_resembling_its_question():
    view = _view(("The ball costs five cents and the bat a dollar five?", "The ball costs five cents and the bat a dollar five."))
    assert "USER: The ball" in view and "ASSISTANT: The ball" in view
    said = "The shuffle sits near seventy beats a minute"
    view = _view(("What tempo is it?", said + "."), (said + "?", "Yes, give or take a few."))
    assert f"ASSISTANT: {said}." in view and f"USER: {said}?" in view and "omitted" not in view


def test_a_message_dropped_for_a_length_limit_is_counted():
    view = _view(("Explain compression briefly please.", "It turns loud parts down."), ("And limiting?", "The same with a hard ceiling."))
    assert "briefly" not in view and "1 with a length or format limit" in view


def test_latest_means_the_last_one_said():
    s = _session(*[(f"Question number {n}?", f"Reply number {n}.") for n in ("one", "two", "three", "four", "five")])
    assert "Recent user intent: Question number five?" in s.active_continuity_summary
    assert "Latest assistant commitment: Reply number five." in s.active_continuity_summary


# ── A line that keeps coming back ──
def _said(*replies):
    return _session(*(("And now?", r) for r in replies)).detect_runaway_phrase()


def test_a_line_is_counted_by_the_replies_it_is_in():
    line = "The ball costs $0.05, and the bat a dollar more."
    assert _said("Well then. " + line, "Something else entirely this time.", line, line + " As before.") == (line, 3, 4)
    assert _said(line, line) is None
    assert _said(" ".join([line] * 5), "Nothing like it here at all.") is None       # one reply is one reply


def test_the_same_line_dressed_differently_is_the_same_line():
    assert _said("So the Drum Bus wants glue!", "**So the drum bus wants glue.**", "Yes. So the drum bus\nwants glue")[1:] == (3, 3)


@pytest.mark.parametrize("a, b, c", [("$0.10", "$0.50", "$0.05"), ("1.5", "15", "150"), ("-5", "5", "+5"), ("9:30", "930", "9.30")])
def test_different_numbers_are_different_lines(a, b, c):
    """Cut at every full stop, the first three were all "So by now it is at $0"."""
    assert _said(*(f"So by now it is at {n}" for n in (a, b, c))) is None


def test_a_few_words_are_not_a_line():
    assert _said(*(f"Good question, thanks. The {t} came up before now." for t in TOPICS[:4])) is None


def test_only_her_recent_replies_are_looked_at():
    line = "The mix needs a little more air on top."
    assert _said(line, line, line, *(f"Reply number {n} is about its own subject." for n in range(12))) is None

