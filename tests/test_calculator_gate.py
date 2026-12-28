import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "inference"), str(ROOT / "benchmarks")]
import calculator_gate as g  # noqa: E402
import calculator_trial as c  # noqa: E402
import wording_trial as w  # noqa: E402
from codette_shared import ADAPTER_PROMPTS  # noqa: E402


def test_the_answers_are_right_and_new():
    sums = [22*14-340, 19*12-275, 3*70-3*80, 1140-875-210-90, 27*2-64, 58*9-400-165, 300-115-160-50, 14*11-46, 120+45-30, 31*5-40, 2*6*17, 85-19-23, 9*35-62, 96/4, 20*9-25*4, 415-58*5]
    assert sums == [a for _, a in g.NEED]
    assert not {q for q, _ in g.NEED} & {q for q, _ in c.MONEY + w.MONEY}


def test_it_leaves_other_questions_alone():
    assert not [q for q in g.LEAVE + c.NO_SUM if g.asks_for_a_sum(q)]


def test_a_sum_must_use_the_questions_numbers():
    q = "I bought a bike for $150, spent $65 fixing it, and sold it for $190. How did I do?"
    assert g.result_for(q, lambda q: "190 - 150 - 65") == ("190 - 150 - 65", -25)
    for bad in ("190 - 150", "190 - 150 - 65 - 65", "190 - 150 - 65 - 10", "none", "41 - 3 - 1"):
        assert g.result_for(q, lambda q: bad) is None, bad
    assert g.result_for("Two staff got $130 each and we took in $430. What's left?", lambda q: "430 - 2 * 130") == ("430 - 2 * 130", 170)


def test_she_is_not_asked_for_a_sum_when_none_is_needed():
    def never(q):
        raise AssertionError(q)
    assert all(g.result_for(q, never) is None for q in g.LEAVE)


def test_only_quantums_goal_and_third_point_change():
    live = str(ADAPTER_PROMPTS["quantum"])
    p = w.as_it_was(live)
    n = g.reworded(p)
    assert n == live                    # what Jonathan read and chose is what she now has
    assert g.NEW_POINT in n and "would settle" not in n and len(set(p.split("\n")) - set(n.split("\n"))) == 2
