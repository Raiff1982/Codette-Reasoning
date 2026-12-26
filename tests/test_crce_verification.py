import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "crce"
sys.path.insert(0, str(ROOT))
try:
    from crce.verification import Verifier, verification_value
finally:
    sys.path.remove(str(ROOT))


def test_the_formula_as_jonathan_wrote_it():
    assert verification_value(.04, .04 * .08, 100, 2) == pytest.approx(1.68)
    assert verification_value(.04, .04 * .08, 20, 2) == pytest.approx(-1.264)


def test_safety_is_never_weighed_even_when_the_numbers_are_missing():
    v = Verifier()
    assert v.should_verify("x", 0, 0, 1e9, safety=True) and v.should_verify("x", float("nan"), 0, 0, safety=True)


def test_an_unreadable_number_is_never_taken_as_no_need():
    for risk, cost in ((float("nan"), 1), (1.2, 1), (.5, float("nan")), (.5, float("inf")), (.5, -1)):
        with pytest.raises(ValueError):
            Verifier().should_verify("x", risk, cost, 1)


def test_small_deferred_risks_add_up_only_when_remembered():
    plain, keeps = Verifier(), Verifier(remember=True)
    asked = [(plain.should_verify("x", .1, 3, 1), keeps.should_verify("x", .1, 3, 1)) for _ in range(4)]
    assert not any(a for a, _ in asked) and [b for _, b in asked] == [False, False, False, True]
    assert plain.unverified()["x"] == pytest.approx(1.2)
    keeps.verified("x")
    assert keeps.unverified() == {} and not keeps.should_verify("x", .1, 3, 1)
