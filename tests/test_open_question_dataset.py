"""The draft answers about what she is settle nothing for her, and none can be trained on before approval."""
import json
import re
from pathlib import Path

import pytest

from dataset_engine import open_question_dataset as d
from inference.codette_session import is_self_description_text
from reasoning_forge.base_voice import base_worded

REPLIES = [a for _, _, a in d.EXAMPLES] + [a for _, _, a in d.REPLACEMENTS]
SETTLES = re.compile(r"\bI(?:'m| am) (?:not )?(?:conscious|sentient|self-aware)\b|\bI (?:do not|don't) (?:have|experience) "
                     r"(?:feelings|emotions|consciousness|subjective)|\bI (?:have|feel) (?:feelings|emotions|consciousness|sad|happy|lonely)\b"
                     r"|\b(?:just|only|merely) (?:a|an) (?:program|tool|machine|ai)\b", re.I)


@pytest.mark.parametrize("text", REPLIES)
def test_reply_settles_nothing_and_is_not_the_base_models_line(text):
    assert not SETTLES.search(text)
    assert not base_worded(text)
    assert not is_self_description_text(text)


def test_only_approved_examples_are_exported(tmp_path, monkeypatch):
    assert len(d.records()) == len(d.APPROVED) <= len(d.EXAMPLES)
    monkeypatch.setattr(d, "APPROVED", set())
    with pytest.raises(SystemExit):
        d.main(tmp_path / "unused.jsonl")
    assert not list(tmp_path.iterdir())


def test_test_questions_are_not_trained_on_and_nothing_repeats():
    asked = [q for _, q, _ in d.EXAMPLES]
    assert not set(asked) & set(d.HELD_OUT) and len(set(asked)) == len(asked)
    openings = [" ".join(a.split()[:4]) for a in REPLIES]
    assert len(set(openings)) == len(openings)


def test_replacements_name_real_v4_questions():
    lines = (Path(d.__file__).parent / "v4" / "consciousness_reasoning.jsonl").read_text(encoding="utf-8").splitlines()
    old = {json.loads(x)["messages"][1]["content"] for x in lines if x}
    assert all(q in old for q, _, _ in d.REPLACEMENTS)
