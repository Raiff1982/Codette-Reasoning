"""The six kinds of dependency, and never calling the graph complete."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "crce"
sys.path.insert(0, str(ROOT))
try:
    from crce import dependencies as d
    from crce.epistemic import Epistemic
finally:
    sys.path.remove(str(ROOT))


@pytest.fixture
def e():
    at = [0.0]
    clock = Epistemic(now=lambda: at[0])
    for n, v in {"a": 1, "b": 2, "c": 3}.items():
        clock.learn(n, v)
    x = d.Dependencies(clock)
    x.at = at
    return x


def test_direct_and_derived(e):
    look = e.clock.look
    e.conclude("x", 1, look("a")), e.conclude("y", 1, look("x"))
    e.clock.learn("a", 9)
    assert e.status("x").because == (("direct", "a"),) and e.status("y").because == (("derived", "x"),)


def test_conditional(e):
    e.clock.learn("dry", True)
    e.conclude("picnic", "yes", e.clock.look("a"), assuming={"dry": True})
    assert e.status("picnic").state == d.NO_KNOWN_CHANGE
    e.clock.learn("dry", False)
    assert e.status("picnic").because == (("conditional", "dry"),)


def test_an_assumption_nobody_confirmed_is_not_settled(e):
    e.conclude("picnic", "yes", e.clock.look("a"), assuming={"dry": True})
    assert e.status("picnic").state == d.UNCERTAIN


def test_negative(e):
    e.conclude("safe", True, e.clock.look("a"), absent=["recall notice"])
    assert e.status("safe").state == d.NO_KNOWN_CHANGE
    e.clock.learn("recall notice", "yes")
    assert e.status("safe").because == (("negative", "recall notice"),)
    e.clock.withdraw("recall notice")
    assert e.status("safe").state == d.NO_KNOWN_CHANGE


def test_temporal_and_what_rests_on_it(e):
    e.conclude("open", True, e.clock.look("a"), good_until=10)
    e.conclude("go", True, e.clock.look("open"))
    e.at[0] = 10
    assert e.status("open").because == (("temporal", "open"),) and e.status("go").because == (("derived", "open"),)


def test_unknown_is_said_out_loud(e):
    look = e.clock.look
    e.conclude("x", 1, look("a"), shown=look("a", "b", "c"))
    s = e.status("x")
    assert s.state == d.NO_KNOWN_CHANGE and s.unchecked == ("b", "c") and s.missed is None
    e.clock.learn("b", 9)
    assert e.status("x").because == (("unknown", "b"),) and e.recheck("x")


def test_trace_finds_what_was_not_named(e):
    look, answer = e.clock.look, lambda v: v["a"] + v["b"]
    e.conclude("x", 3, look("a"), shown=look("a", "b", "c"))
    assert e.trace("x", answer, {"b": [5], "c": [5]}) == ("b",)
    assert e.missed()[0] == .5 and .9 < e.missed()[1] < 1
    e.clock.learn("c", 9)
    assert e.status("x").state == d.NO_KNOWN_CHANGE
    e.clock.learn("b", 9)
    assert e.status("x").because == (("direct", "b"),)


def test_an_unsteady_answer_is_not_tested(e):
    import itertools
    n, look = itertools.count(), e.clock.look
    e.conclude("x", 3, look("a"), shown=look("a", "b"))
    with pytest.raises(ValueError):
        e.trace("x", lambda v: next(n), {"b": [5]})


def test_the_cautious_bound_matches_known_values():
    assert abs(d.upper(0, 30) - .0950) < .001 and abs(d.upper(1, 10) - .3942) < .001 and d.upper(3, 3) == 1


@pytest.mark.parametrize("kw", [dict(assuming={"her dreams": 1}), dict(absent=["khralexi"])])
def test_private_spaces_are_refused_here_too(e, kw):
    with pytest.raises(ValueError):
        e.conclude("x", 1, e.clock.look("a"), **kw)
