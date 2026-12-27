import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "benchmarks")]
import blind_picks_2 as b  # noqa: E402

plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()


def test_no_question_was_used_or_trained_on_before():
    asked = {plain(q) for _, _, q in b.items()}
    assert len(asked) == 24
    old = (ROOT / "benchmarks/release_ab_benchmark.py").read_text(encoding="utf-8")
    seen = {plain(q) for q in re.findall(r'"([^"\n]{12,})"', old)}
    for p in (ROOT / "dataset_engine/v4").glob("*_reasoning.jsonl"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                seen |= {plain(m["content"]) for m in json.loads(line)["messages"] if m["role"] == "user"}
    assert len(seen) > 300 and not asked & seen


def test_the_sheet_never_says_which_is_which_and_the_key_is_right():
    ans = {v: {i: {"text": f"{'one' if v == 'v1' else 'two'} {i}", "cut": False} for i, _, _ in b.items()} for v in ("v1", "v2")}
    md, key = b.sheet(ans)
    assert not re.search(r"\bv[12]\b|version|newton/|davinci/", re.sub(r"(one|two) \w+/\d", "", md)) and len(key) == 24
    part = md.split("## 5. ")[1].split("## 6. ")[0]
    assert part.index(f"**A.** {'one' if key[5]['A'] == 'v1' else 'two'} {key[5]['id']}") >= 0
    assert 6 <= sum(k["A"] == "v1" for k in key.values()) <= 18


def test_the_picks_are_counted_for_the_right_version():
    key = {1: {"A": "v2", "B": "v1"}, 2: {"A": "v1", "B": "v2"}, 3: {"A": "v1", "B": "v2"}}
    assert b.result({1: "A", 2: "B", 3: "same"}, key)[:3] == (2, 0, 1)
