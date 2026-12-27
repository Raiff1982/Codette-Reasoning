"""Epistemic time moves only when evidence changes something, and a change points at the conclusions that rest on it."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "crce"
sys.path.insert(0, str(ROOT))
try:
    from crce.epistemic import Epistemic
finally:
    sys.path.remove(str(ROOT))


@pytest.fixture
def c():
    at = [0.0]
    e = Epistemic(now=lambda: at[0])
    e.at = at
    return e


def test_an_hour_can_pass_with_no_epistemic_time(c):
    c.learn("sky", "blue")
    c.at[0] = 3600
    assert not c.learn("sky", "blue") and c.tick == 1


def test_a_change_points_at_what_rests_on_it_and_nothing_else(c):
    c.learn("boxes", 9), c.learn("each", 14), c.learn("weather", "dry")
    c.conclude("total", 126, c.look("boxes", "each"))
    c.conclude("umbrella", False, c.look("weather"))
    c.conclude("price", 1260, c.look("total"))
    assert not c.outdated()
    c.learn("each", 17)
    assert c.outdated() == {"total": ("each",), "price": ("total",)}
    assert c.worth_another_look("total") and not c.worth_another_look("umbrella")
    c.conclude("total", 153, c.look("boxes", "each"))
    assert c.outdated() == {"price": ("total",)}


def test_evidence_that_changes_during_a_thought_is_caught(c):
    c.learn("each", 14)
    seen = c.look("each")
    c.learn("each", 17)
    assert c.conclude("total", 126, seen) is False and "total" in c.outdated()


def test_same_answer_again_leaves_what_rests_on_it_standing(c):
    c.learn("a", 2), c.conclude("even", True, c.look("a")), c.conclude("pairs", "yes", c.look("even"))
    c.learn("a", 4)
    c.conclude("even", True, c.look("a"))
    assert not c.outdated()


def test_going_back_makes_the_conclusion_hold_again_and_keeps_history(c):
    c.learn("a", 1), c.conclude("x", 1, c.look("a"))
    c.learn("a", 2)
    assert c.outdated()
    c.learn("a", 1)
    assert not c.outdated() and [v.value for v in c.history("a")] == [1, 2, 1]


def test_withdrawn_evidence(c):
    c.learn("a", 1), c.conclude("x", 1, c.look("a"))
    c.withdraw("a")
    assert c.outdated() == {"x": ("a",)} and c.get("a") is None
    with pytest.raises(ValueError):
        c.look("a")


def test_nothing_new_is_built_on_an_outdated_conclusion(c):
    c.learn("a", 1), c.conclude("x", 1, c.look("a")), c.learn("a", 2)
    with pytest.raises(ValueError):
        c.look("x")


def test_no_circles(c):
    c.learn("a", 1), c.conclude("x", 1, c.look("a")), c.conclude("y", 1, c.look("x"))
    for name in ("x", "y"):
        with pytest.raises(ValueError):
            c.conclude(name, 2, c.look("y"))


def test_a_what_if_never_comes_back(c):
    c.learn("rain", False), c.conclude("picnic", True, c.look("rain"))
    b = c.what_if("it rains")
    b.learn("rain", True)
    assert b.hypothetical and b.outdated() and not c.outdated() and c.tick == 1 and c.get("rain") is False
    with pytest.raises(ValueError):
        c.conclude("plan", "stay in", b.look("rain"))


def test_a_list_changed_afterwards_does_not_change_the_record(c):
    x = [1]
    c.learn("a", x)
    x.append(2)
    assert c.get("a") == [1] and c.learn("a", x)


def test_gap_is_from_available_to_used(c):
    c.at[0] = 10
    c.learn("a", 1, available_at=4)
    c.at[0] = 12
    c.conclude("x", 1, c.look("a"))
    assert c.gap("x") == 8


def chain(c):
    """a is known at 0, z at 4; y rests on a; x rests on y and is thought at 5."""
    c.at[0] = 0
    c.learn("a", 1)
    c.at[0] = 4
    c.learn("z", 1), c.conclude("y", 10, c.look("a"))
    c.at[0] = 5
    c.conclude("x", 1, c.look("y"))
    assert c.gap("x") == 5
    c.at[0] = 7


def test_gap_does_not_move_when_something_under_it_is_redone_from_older_evidence(c):
    chain(c)
    c.conclude("y", 10, c.look("z"))
    assert c.gap("x") == 5 and c.gap("y") == 3


def test_gap_survives_a_redo_from_evidence_learned_later(c):
    chain(c)
    c.learn("b", 1), c.conclude("y", 10, c.look("b"))
    assert c.gap("x") == 5


def test_gap_uses_the_evidence_a_thought_had_even_if_it_changed_and_came_back(c):
    chain(c)
    c.learn("a", 2), c.learn("a", 1)
    c.at[0] = 9
    c.conclude("w", 1, c.look("y"))
    assert c.gap("w") == 9 and c.gap("x") == 5


def test_gap_in_a_what_if_uses_what_was_seen_before_and_after_it_split(c):
    chain(c)
    b = c.what_if("z matters")
    c.learn("late", 1), c.conclude("y", 10, c.look("late"))
    assert b.gap("x") == 5 and c.gap("x") == 5
    b.conclude("y", 10, b.look("z"))
    assert b.gap("x") == 5 and b.gap("y") == 3


def test_a_new_conclusion_still_cannot_rest_on_itself_through_the_newest_versions(c):
    chain(c)
    with pytest.raises(ValueError):
        c.conclude("y", 1, c.look("x"))


@pytest.mark.parametrize("name", ["khralexi", "her Dreams", "scratchpad", "", 3])
def test_her_private_spaces_are_refused(c, name):
    with pytest.raises(ValueError):
        c.learn(name, 1)
