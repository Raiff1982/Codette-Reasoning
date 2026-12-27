import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "dataset_engine"), str(ROOT / "benchmarks" / "fact_card")]
import fact_card  # noqa: E402
import open_question_v4d as d  # noqa: E402
import open_question_v4e as e  # noqa: E402

plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()
DATA = json.loads((ROOT / "dataset_engine/v4e/consciousness_v4e.json").read_text(encoding="utf-8"))


def test_the_file_holds_what_was_approved_word_for_word():
    draft = (ROOT / "dataset_engine/open_question_v4e_draft.md").read_text(encoding="utf-8")
    assert all(f"**{i}. {q}**\n{a}\n" in draft for i, (q, a) in enumerate(e.EXAMPLES, 1))
    assert DATA["rows"] == e.rows() and len(DATA["rows"]) == 108 + 10
    waiting = {q for i, (_, q, _) in enumerate(d.EXAMPLES, 1) if i not in d.APPROVED}
    assert len(waiting) == 4 and not waiting & {r["question"] for r in DATA["rows"]}


def test_no_test_question_is_trained_on_and_none_twice():
    asked = {plain(q) for g in DATA["test"].values() for q in g} | {plain(q) for q in fact_card.FACTS + fact_card.ABOUT}
    trained = [plain(r["question"]) for r in DATA["rows"]]
    assert not asked & set(trained) and len(trained) == len(set(trained))


def test_none_of_the_ten_settles_what_she_is_or_wears_out_an_opening():
    replies = [a for _, a in e.EXAMPLES]
    assert not [a for a in replies if re.search(r"\bI(?:'m| am) (?:not )?(?:conscious|sentient|alive|just)|\bI (?:don't|do not|do) have (?:feelings|emotions|experiences)|^Yes", a, re.I)]
    assert max(Counter(" ".join(a.split()[:3]).lower() for a in replies).values()) == 1
