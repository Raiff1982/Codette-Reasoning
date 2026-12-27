import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crce" / "trials"))
import debt as D  # noqa: E402

A, B = (1, 0), (2, 0)


def uses(way, exposures, cost, n):
    p = D.Policy(way)
    return [p.wants("c", cost, exposures, i + 1) for i in range(n)]


def test_the_same_open_question_met_again():
    one = [(A, .1)]                              # expected cost 1 a use, a check costs 3
    assert uses("simple adding", one, 10, 4) == [False, False, False, True]
    assert uses("count once", one, 10, 50) == [False] * 50
    assert uses("future only", one, 10, 3)[-1]   # nothing else has changed, so a check protects many uses


def test_five_signs_of_one_cause_count_once_only_where_the_cause_is_known():
    five = [(A, .1)] * 5
    assert not uses("count once", five, 10, 1)[0] and uses("count once", [((1, i), .1) for i in range(5)], 10, 1)[0]
    assert uses("simple adding", five, 10, 1)[0]


def test_every_version_meets_the_same_world_and_safety_is_never_weighed():
    e = D.world("mixed", 7, steps=60)
    assert e == D.world("mixed", 7, steps=60) and any(x[3] for x in e)
    r = {w: D.run(e, w, 5) for w in ["never", "every use", *D.THREE, "knows the truth"]}
    assert all(x[3] == 0 for x in r.values())
    assert r["every use"][2] == 0 and r["knows the truth"][0] == min(x[0] for x in r.values())


def test_a_check_puts_it_right_and_a_deferred_one_does_not():
    ev = [(0, "c", 10, False, [(A, .01)], True, True, False), (1, "c", 10, False, [], False, True, False)]
    assert D.run(ev, "never")[:3] == (20, 0, 2) and D.run(ev, "every use")[:3] == (6, 2, 0)
