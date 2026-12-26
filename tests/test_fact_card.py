import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks" / "fact_card"))
from fact_card import ABOUT, CARD, FACTS  # noqa: E402


def test_no_question_was_trained_on():
    rows = json.loads((ROOT / "dataset_engine/v4d/consciousness_v4d.json").read_text(encoding="utf-8"))["rows"]
    plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()
    assert not {plain(q) for q in FACTS + ABOUT} & {plain(r["question"]) for r in rows}
    assert len(set(FACTS + ABOUT)) == 27


def test_the_card_takes_no_side_on_what_she_is():
    assert not re.search(r"conscious|feel|sentien|just|only|never|must|do not", CARD, re.I)
