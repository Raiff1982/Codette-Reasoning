import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "dataset_engine"), str(ROOT / "inference")]
import quantum_v4b_run as r  # noqa: E402

DATA = json.loads((ROOT / "dataset_engine" / "v4b" / "quantum_v4b_run.json").read_text(encoding="utf-8"))
plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()


def test_only_the_approved_rows_are_in_it():
    rows = r.approved_rows()
    assert [(x["question"], x["reply"]) for x in DATA["rows"]] == [(m["messages"][1]["content"], m["messages"][2]["content"]) for m in rows]
    assert len(rows) == 62 and [x["times"] for x in DATA["rows"]] == [1] * 50 + [2] * 12
    assert DATA["test"] == {"new": list(r.LOOK_FOR), "used before": r.SEEN}


def test_no_test_question_is_trained_on():
    asked = [plain(q) for g in DATA["test"].values() for q in g]
    assert len(set(asked)) == len(asked) == 17 and not set(asked) & {plain(x["question"]) for x in DATA["rows"]}


def test_the_sums_in_what_a_good_answer_needs():
    assert abs((75 - 40) / (75 - 25) - .7) < 1e-9 and .05 * 80 == 4 and 6 / 36 == 1 / 6 and round(100 * (1 - (1 / 3) ** 3)) == 96
