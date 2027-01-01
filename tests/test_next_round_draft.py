import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "dataset_engine"), str(ROOT / "benchmarks" / "fact_card"), str(ROOT / "benchmarks")]
import blind_picks_2  # noqa: E402
import fact_card  # noqa: E402
import next_round_draft as d  # noqa: E402

plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()
read = lambda p: json.loads((ROOT / "dataset_engine" / p).read_text(encoding="utf-8"))


def test_the_sums_are_right():
    assert 9 * 6 == 54 and abs((35 - 20) / (35 - 15) - .75) < 1e-9 and (15 + 35) / 2 == 25
    assert (20 + 20 + 60) / 2 == 50 and round(100 * (1 - .25 ** 2)) == 94


def test_nothing_repeats_a_test_or_an_earlier_example():
    used = {plain(q) for _, _, q in blind_picks_2.items()} | {plain(q) for q in fact_card.FACTS + fact_card.ABOUT}
    for f in ("v4e/consciousness_v4e.json", "v4b/quantum_v4b_run.json"):
        x = read(f)
        used |= {plain(q) for g in x["test"].values() for q in g} | {plain(r["question"]) for r in x["rows"]}
    mine = [plain(q) for q, _ in d.EXAMPLES]
    assert len(set(mine)) == len(mine) == 24 and not set(mine) & used
    starts = [" ".join(plain(a).split()[:3]) for _, a in d.EXAMPLES]
    assert len(set(starts)) == len(starts)


def test_no_reply_circles_or_says_what_she_is():
    for _, a in d.EXAMPLES:
        assert not re.search(r"i'd be guessing|i can't tell you|separate question|i am conscious|i'm conscious|just a program|only a tool", a, re.I)
        assert len(re.findall(r"don't know", a)) <= 1


def test_the_readable_copy_is_current():
    assert (ROOT / "dataset_engine" / "next_round_draft.md").read_text(encoding="utf-8") == d.draft() and d.APPROVED <= set(range(1, 25))


def test_the_run_files_hold_only_approved_rows_and_unseen_tests():
    for name, n, old in (("consciousness_v4f", 130, "v4e/consciousness_v4e.json"), ("quantum_v4c", 74, "v4b/quantum_v4b_run.json")):
        x = read(f"v4f/{name}.json")
        before = read(old)["rows"]
        assert len(x["rows"]) == n and x["rows"][:-12] == before
        assert {(r["question"], r["reply"]) for r in x["rows"][-12:]} <= {(q, a) for i, (q, a) in enumerate(d.EXAMPLES, 1) if i in d.APPROVED}
        asked = [plain(q) for g in x["test"].values() for q in g]
        assert len(set(asked)) == len(asked) and not set(asked) & {plain(r["question"]) for r in x["rows"]}
    assert read("v4f/consciousness_v4f.json")["long"].endswith(fact_card.CARD)
    assert 100 / 5 == 20 and 8 * 5 == 40
