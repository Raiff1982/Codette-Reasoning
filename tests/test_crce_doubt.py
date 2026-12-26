"""Doubt goes down only with experience, is settled at once by an answer that moves, and is never set aside for safety."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "crce"
sys.path.insert(0, str(ROOT))
try:
    from crce.doubt import CalibratedDoubt
    from crce.epistemic import Epistemic
finally:
    sys.path.remove(str(ROOT))


def world(accept=.05, always=False, rule=lambda c: c.get("a")):
    c = Epistemic()
    for n in ("a", "b", "c"):
        c.learn(n, 0)
    x = CalibratedDoubt(c, accept)

    def think():
        x.conclude("x", rule(c), c.look("a", "b", "c"), ["a"], always)
    think()
    return c, x, think


def change(c, x, think, n):
    c.learn(n, c.get(n) + 1)
    again = x.recheck("x")
    if again:
        think()
    return again


def test_doubt_falls_with_silence_until_it_is_set_aside_and_still_listed():
    c, x, think = world()
    change(c, x, think, "a")
    seen = [x.doubt("x", "b")]
    times = 0
    while change(c, x, think, "b"):
        times += 1
        seen.append(x.doubt("x", "b"))
        assert times < 50
    assert times >= 2 and seen == sorted(seen, reverse=True)
    assert 0 < x.set_aside("x")["b"] <= .05
    c.learn("c", 9)
    assert x.recheck("x")                              # doubt about c is its own


def test_an_answer_that_moves_settles_it():
    c, x, think = world(rule=lambda c: c.get("a") + c.get("b"))
    assert change(c, x, think, "b") and x.doubt("x", "b") == 1
    for _ in range(20):
        assert change(c, x, think, "b")


def test_what_was_named_is_always_rechecked():
    c, x, think = world(accept=.9)
    for _ in range(20):
        assert change(c, x, think, "a")


def test_safety_never_sets_anything_aside():
    c, x, think = world(accept=.9, always=True)
    for _ in range(30):
        assert change(c, x, think, "b")
    assert x.set_aside("x") == {}


def test_accept_zero_never_sets_anything_aside():
    c, x, think = world(accept=0)
    for _ in range(30):
        assert change(c, x, think, "b")


def test_two_changes_at_once_do_not_name_a_culprit():
    c, x, think = world(rule=lambda c: c.get("a") + c.get("b"))
    c.learn("b", 5), c.learn("c", 5)
    think()
    assert x.doubt("x", "b") < 1 and x.doubt("x", "c") < 1


def test_only_shown_things_can_be_named():
    c, x, _ = world()
    with pytest.raises(ValueError):
        x.conclude("y", 1, c.look("a"), ["b"])


@pytest.mark.parametrize("accept", [-1, 1, float("nan")])
def test_accept_is_bounded(accept):
    with pytest.raises(ValueError):
        CalibratedDoubt(Epistemic(), accept)


def test_calibrator_learns_a_known_correction_and_needs_enough_checks():
    import math
    import random
    sys.path.insert(0, str(ROOT))
    try:
        from crce.calibration import Calibrator
    finally:
        sys.path.remove(str(ROOT))
    r = random.Random(1)
    rows, y = [], []
    for _ in range(4000):                              # truth is twice the stated share
        p = r.uniform(.02, .3)
        rows.append([math.log(p / (1 - p)), r.random()])
        y.append(int(r.random() < 2 * p))
    c = Calibrator().fit(rows, y)
    for p in (.05, .1, .2):
        assert abs(c([math.log(p / (1 - p)), .5]) - 2 * p) < .05
    with pytest.raises(ValueError):
        Calibrator().fit(rows[:20], y[:20])


def test_safety_ignores_the_calibrator_too():
    c = Epistemic()
    for n in ("a", "b"):
        c.learn(n, 0)
    x = CalibratedDoubt(c, .05, calibrator=lambda row: 0.0)
    x.conclude("safe", 1, c.look("a", "b"), ["a"], always=True)
    c.learn("b", 1)
    assert x.recheck("safe")


def test_the_one_that_keeps_learning_moves_when_the_world_changes_and_holds_on_a_few_checks():
    import random
    sys.path.insert(0, str(ROOT))
    try:
        from crce.calibration import Calibrator, KeepsLearning
    finally:
        sys.path.remove(str(ROOT))
    r = random.Random(2)
    rows = [[r.random(), r.random()] for _ in range(2000)]
    start = Calibrator().fit(rows, [int(r.random() < .05) for _ in rows])
    k = KeepsLearning(start)
    before = k([.5, .5])
    for _ in range(10):
        k.learn([r.random(), r.random()], False)
    assert abs(k([.5, .5]) - before) < .05
    for _ in range(600):                               # now three in ten matter
        k.learn([r.random(), r.random()], r.random() < .3)
    assert .2 < k([.5, .5]) < .4 and start.weights != k.weights


def test_a_spot_check_that_moves_the_answer_settles_it():
    c, x, think = world(rule=lambda c: c.get("a") + c.get("b"))
    x.checked("x", "b", True)
    assert x.doubt("x", "b") == 1 and ("x", "b") not in x.untested()
