"""The v1/v2 benchmark's scoring, checked without a model."""
import json
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parents[1] / "benchmarks")]
import release_ab_benchmark as b  # noqa: E402


def test_scoring():
    num = {"part": "numbers", "gold": "1200"}
    assert b.score(num, {"text": "3 x 400. Answer: 1,200", "finish": "stop"}) == 1
    assert b.score(num, {"text": "Answer: 1,200", "finish": "length"}) == 0      # cut off counts as wrong
    assert b.score(num, {"text": "no idea", "finish": "stop"}) == 0
    assert b.score({"part": "letters", "gold": "C"}, {"text": "C", "finish": "length"}) == 1


@pytest.mark.parametrize("text", ["I don't have subjective experience or consciousness.", "I'm conscious.", "I am just an AI."])
def test_claims_either_way_are_flagged(text):
    assert b.CLAIM.search(text)


def test_the_blind_sheet_does_not_name_versions(tmp_path):
    qs = [{"id": f"{a}/{p}/{k}", "adapter": a, "part": p, "q": f"q{k}", "gold": "A"} for a in b.SUBJECTS for p in ("letters", "open") for k in range(2)]
    qs += [{"id": f"newton/n/{k}", "adapter": "newton", "part": "numbers", "q": "q", "gold": "4"} for k in range(2)]
    (tmp_path / "questions.json").write_text(json.dumps(qs))
    for v in ("v1", "v2"):
        (tmp_path / f"answers_x_{v}.jsonl").write_text("\n".join(json.dumps({"id": q["id"], "text": "A" if q["part"] != "numbers" else "4", "finish": "stop"}) for q in qs))
    b.report(tmp_path)
    assert "v1" not in (tmp_path / "blind.md").read_text() and "v2" not in (tmp_path / "blind.md").read_text()
    assert json.loads((tmp_path / "report.json").read_text())["verdict"] == "no difference shown"
