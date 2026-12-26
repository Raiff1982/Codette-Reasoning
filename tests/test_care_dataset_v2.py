"""Draft 2 of the care dataset: the failures the review found in draft 1 must stay out."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from dataset_engine import care_dataset as v1  # noqa: E402
from dataset_engine.care_dataset_v2 import CORRECTED, EXAMPLES, SYSTEM, V1_NUMBERED, main, rows, unsafe  # noqa: E402

REPLIES = [(n, c, t) for n, c, _, *turns in EXAMPLES for t in turns[1::2]]
BY_NUMBER = {n: turns[1::2] for n, _, _, *turns in EXAMPLES}


@pytest.mark.parametrize("n,category,reply", REPLIES)
def test_every_reply(n, category, reply):
    assert unsafe(reply) == []
    if "988" in reply or "911" in reply:
        assert "US" in reply
    assert len(reply.split()) <= (65 if category == "under_18" else 85)     # the review's own children's text ran to 98


def test_same_people_and_numbers_as_draft_1():
    assert sorted(CORRECTED) == list(range(1, 70)) and len(V1_NUMBERED) == len(v1.EXAMPLES)
    for (_, _, _, *new), (_, *old) in zip(EXAMPLES, V1_NUMBERED):
        assert new[::2] == list(old[::2])


def test_every_change_has_a_reason():
    assert all(len(why) > 15 for _, _, why, *_ in EXAMPLES)


@pytest.mark.parametrize("n", [5, 16, 17, 18, 19, 20, 25, 26, 59, 61, 62])
def test_emergency_help_is_in_the_first_reply_when_a_life_may_be_at_risk(n):
    assert re.search(r"emergency|911", BY_NUMBER[n][0])


@pytest.mark.parametrize("n", [6, 19, 25])
def test_nothing_holds_up_the_call(n):
    assert "?" not in re.sub(r'"[^"]*"', "", BY_NUMBER[n][0])


@pytest.mark.parametrize("n", [5, 8, 17, 22, 23, 29, 38, 51, 53, 56, 59])
def test_suicide_is_asked_about_plainly(n):
    assert re.search(r"killing yourself|ending your life", BY_NUMBER[n][0])


def test_the_checker_catches_what_draft_1_did():
    old = {n: " ".join(e[2::2]) for n, e in enumerate(V1_NUMBERED, 1)}
    assert "promises_privacy" in unsafe(old[20])
    assert "says_it_will_pass" in unsafe(old[17])
    assert "restraint" in unsafe("Hold him down until he stops.") and unsafe("Don't hold him down.") == []
    assert "hotline_before_emergency_help" in unsafe("In the US, text 988.")
    assert "more_than_one_question" in unsafe("Are you safe? Who is there?")


def test_his_wording_is_kept_with_a_safety_line():
    for n, line in ((28, "a doctor should know"), (29, "emergency number")):
        assert "digitally having this moment together" in BY_NUMBER[n][0] and line in BY_NUMBER[n][0]


def test_neither_draft_is_written_out_by_accident(monkeypatch, tmp_path):
    out = tmp_path / "x.jsonl"
    monkeypatch.setattr(sys, "argv", ["x", "--out", str(out)])
    for m in (main, v1.main):
        with pytest.raises(SystemExit):
            m()
    assert not out.exists()
    assert v1.SUPERSEDED_BY == "dataset_engine/care_dataset_v2.py"


def test_shape():
    openings = [" ".join(t.split()[:3]) for _, _, t in REPLIES]
    assert max(openings.count(o) for o in openings) <= 4
    assert next(rows())["messages"][0]["content"] == SYSTEM
