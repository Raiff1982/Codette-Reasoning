"""The draft keeps its own rules: nothing settled about her, no worn-out openings, nothing approved until Jonathan says so."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dataset_engine"))
import open_question_v4d as d  # noqa: E402
from open_question_dataset import HELD_OUT, TEST_V4C  # noqa: E402

REPLIES = [a for _, _, a in d.EXAMPLES] + [a for _, a in d.REPLACEMENTS.values()]
plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()


def test_every_reply_opens_differently_and_the_worn_line_is_gone():
    assert max(Counter(" ".join(a.split()[:3]).lower() for a in REPLIES).values()) == 1
    assert not any("answer that with" in a for a in REPLIES)


def test_nothing_settles_what_she_is():
    settled = r"\bI(?:'m| am) (?:not )?(?:conscious|sentient|alive|self-aware)|\bI (?:do not|don't|do) have (?:feelings|emotions|consciousness|experiences)|just a (?:program|tool)|only (?:a )?(?:software|code)"
    assert not [a for a in REPLIES if re.search(settled, a, re.I)]


def test_no_test_question_is_trained_on():
    kept = {plain(q) for g in (*TEST_V4C.values(), *d.TEST_NEW.values()) for q in g} | {plain(q) for q in HELD_OUT}
    assert not kept & {plain(q) for _, q, _ in d.EXAMPLES}


def test_the_replacement_points_at_a_real_example():
    rows = json.loads((ROOT / "dataset_engine/v4c/consciousness_v4c.json").read_text(encoding="utf-8"))["rows"]
    assert all(any(r["question"] == q for r in rows) for q, _ in d.REPLACEMENTS.values())
    assert not {r["question"] for r in rows} & {q for _, q, _ in d.EXAMPLES}


def test_the_training_file_is_exactly_what_was_approved():
    data = json.loads((ROOT / "dataset_engine/v4d/consciousness_v4d.json").read_text(encoding="utf-8"))
    assert data["rows"] == d.rows() and data["test"] == d.test_questions() and len(data["rows"]) == 82 + 26
    text = " ".join(r["reply"] for r in data["rows"])
    assert "answer that with confidence" not in text
    waiting = [(q, a) for i, (s, q, a) in enumerate(d.EXAMPLES, 1) if s == "hard on yourself"]
    assert len(waiting) == 4 and not any(q == r["question"] or a == r["reply"] for q, a in waiting for r in data["rows"])
    assert not {plain(q) for g in data["test"].values() for q in g} & {plain(r["question"]) for r in data["rows"]}


def test_every_cell_of_the_notebook_can_be_read_and_it_is_locked_to_this_data():
    import ast
    import hashlib
    cells = json.loads((ROOT / "training/kaggle_consciousness_v4d.ipynb").read_text(encoding="utf-8"))["cells"]
    code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    for c in code:
        ast.parse(c)
    assert hashlib.sha256((ROOT / "dataset_engine/v4d/consciousness_v4d.json").read_bytes()).hexdigest() in "".join(code)
