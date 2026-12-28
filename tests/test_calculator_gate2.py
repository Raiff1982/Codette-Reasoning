import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "benchmarks")]
import calculator_gate as g  # noqa: E402
import calculator_gate2 as h  # noqa: E402
import calculator_trial as c  # noqa: E402
import wording_trial as w  # noqa: E402


def test_the_answers_are_right_and_new():
    assert all(c.work_out(s)[1] == a for _, a, s in h.NEED) and sum(a < 0 for _, a, _ in h.NEED) == 10
    old = {q for q, _ in c.MONEY + g.NEED + w.MONEY} | set(g.LEAVE + c.NO_SUM)
    assert len({q for q, *_ in h.NEED} | set(h.LEAVE)) == 40 and not ({q for q, *_ in h.NEED} | set(h.LEAVE)) & old


@pytest.mark.parametrize("q,a,s", h.NEED)
def test_no_wrong_sum_gets_through(q, a, s):
    """Every sign turned round, two numbers changed over, or a number left out: whatever is shown must be the right amount."""
    signs = [m.start() for m in re.finditer(r"[+-]", s)]
    nums = list(re.finditer(r"\d+", s))
    tries = [s[:i] + ("-" if s[i] == "+" else "+") + s[i + 1:] for i in signs] + [f"-1 * ({s})", f"0 - ({s})"]
    if " - " in s:
        first, rest = s.split(" - ", 1)
        tries.append(f"({rest}) - ({first})")
    for i, x in enumerate(nums):
        for y in nums[i + 1:]:
            tries.append(s[:x.start()] + y[0] + s[x.end():y.start()] + x[0] + s[y.end():])
    for t in tries:
        shown = h.result_for(q, lambda q: t)
        assert shown is None or shown[1] == a, (t, shown)


def test_the_backwards_sum_that_started_this():
    q = "I bought three used phones for $80 each and sold them for $70 each. Did I make anything?"
    assert h.result_for(q, lambda q: "(3 * 80) - (3 * 70)") is None
    assert h.result_for(q, lambda q: "(3 * 70) - (3 * 80)")[1] == -30


def test_got_paid_is_money_in():
    q = "I got paid $415, spent $320 on the car and $110 on the dentist. How much do I have left?"
    assert h.result_for(q, lambda q: "415 - 320 - 110")[1] == -15 and h.result_for(q, lambda q: "320 + 110 - 415") is None


def test_a_zero_does_no_harm():
    q = "Two of us worked 6 hours at $17 an hour. How much did we earn altogether?"
    assert h.result_for(q, lambda q: "(2 * 6 * 17) - 0")[1] == 204 and h.result_for(q, lambda q: "2 * 6 * 17 * 0") is None


def test_earlier_trick_questions_still_left_alone():
    assert not [q for q in g.LEAVE + c.NO_SUM if h.asks_for_a_sum(q)]
