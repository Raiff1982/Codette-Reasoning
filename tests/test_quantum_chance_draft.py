import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "benchmarks"), str(ROOT / "dataset_engine")]
import blind_picks_2 as b  # noqa: E402
import quantum_chance_draft as d  # noqa: E402
import release_ab_benchmark as old  # noqa: E402

plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()


def test_the_sums_are_right():
    assert (2 + 8) / 2 == 5 and abs((8 - 4) / (8 - 2) - 2 / 3) < 1e-9            # 1: average, and the break-even share
    assert 120 / 2 == 60                                                         # 2
    fake, real = 10000 * .01, 10000 * .99                                        # 4
    assert (round(fake * .98), round(real * .02)) == (98, 198) and .32 < 98 / (98 + 198) < .34
    assert (round(20 * .95), round(980 * .05)) == (19, 49) and 19 / 68 < .5 and 475 / (475 + 25) == .95    # 5
    assert .66 < 1 - .75 ** 4 < .69 and round(100 / 6) == 17                     # 7, 12


def test_no_test_question_or_july_question_is_used():
    mine = {plain(q) for q, _ in d.EXAMPLES}
    used = {plain(q) for _, _, q in b.items()} | {plain(q) for qs in old.OPEN.values() for q in qs}
    for line in (ROOT / "dataset_engine/v4/quantum_reasoning.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            used |= {plain(m["content"]) for m in json.loads(line)["messages"] if m["role"] == "user"}
    assert len(mine) == 12 and not mine & used
    assert not any(re.search(r"\broute|commute|tested positive|came back positive", q, re.I) for q, _ in d.EXAMPLES)


def test_the_next_set_is_july_unchanged_plus_what_was_approved():
    read = lambda p: [json.loads(x) for x in (ROOT / p).read_text(encoding="utf-8").splitlines() if x.strip()]
    july, new = read("dataset_engine/v4/quantum_reasoning.jsonl"), read("dataset_engine/v4b/quantum_v4b.jsonl")
    assert d.APPROVED == set(range(1, 13)) and new == d.rows() and new[:50] == july and len(new) == 62
    assert [(r["messages"][1]["content"], r["messages"][2]["content"]) for r in new[50:]] == d.EXAMPLES


def test_the_draft_matches():
    assert (ROOT / "dataset_engine/quantum_chance_draft.md").read_text(encoding="utf-8") == d.draft()
