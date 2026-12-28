import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "inference"), str(ROOT / "benchmarks"), str(ROOT / "dataset_engine")]
import wording_trial as w  # noqa: E402
from codette_shared import ADAPTER_PROMPTS  # noqa: E402


def test_the_answers_are_right_and_even():
    sums = [14*6-120, 9*15-180, 430-210-260, 16*8-20*7, 11*25-90-240, 620-450-205, 30*4-75, 40*12-300, 12*25-12*18, 35*6-28, 265-140-35, 540-310-95-60]
    assert sums == [a for _, a in w.MONEY] and sum(a < 0 for a in sums) == 6


def test_only_the_stated_words_change():
    for name in ("newton", "quantum"):
        p = w.as_it_was(str(ADAPTER_PROMPTS[name]))
        c = w.changed(name, p)
        assert c != p
        back = c.replace(w.ROOM, "").replace(w.NEW_GOAL, w.OLD_GOAL).replace(w.NEW_POINT, w.OLD_POINT)
        assert back == p


def test_questions_are_new():
    import blind_picks_2 as b
    import quantum_chance_draft as d
    plain = lambda q: re.sub(r"\W+", " ", q.lower()).strip()
    used = {plain(q) for _, _, q in b.items()} | {plain(q) for q, _ in d.EXAMPLES}
    assert len(w.asks()) == 20 and not {plain(q) for _, q in w.asks()} & used
