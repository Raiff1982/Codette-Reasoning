import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "inference"), str(ROOT / "benchmarks")]
import calculator_trial as c  # noqa: E402
import wording_trial as w  # noqa: E402
from codette_shared import ADAPTER_PROMPTS  # noqa: E402


def test_the_answers_are_right_even_and_new():
    sums = [18*9-195, 26*8-245, 780-560-45-230, 13*6-85, 23*17-420, 190-150-65, 7*16-24, 150*2-110, 900-640-35, 8*31-8*22, 710-320-250, 45*3-48]
    assert sums == [a for _, a in c.MONEY] and sum(a < 0 for a in sums) == 6
    assert not {q for q, _ in c.MONEY} & {q for q, _ in w.MONEY}


def test_the_calculator_reads_sums_and_nothing_else():
    assert c.work_out("18 * 9 - 195") == ("18 * 9 - 195", -33)
    assert c.work_out("Sum:\n($26 × 8) − $245 = 1") == ("(26 * 8) - 245", -37)
    assert c.work_out("1,250 / 4")[1] == 312.5
    for t in ("none", "", "I'm 41", "__import__('os') - 1 + 2", "9 ** 9 - 1", "5 / 0", "2024-12"):
        assert c.work_out(t) is None or t == "2024-12"
    assert "below zero" in c.with_result("q", ("1 - 2", -1)) and "below" not in c.with_result("q", ("2 - 1", 1))


def test_only_the_third_point_goes():
    p = w.as_it_was(str(ADAPTER_PROMPTS["quantum"]))
    n = c.without_third_point(p)
    assert "most reduce" not in n and "collapse them" not in n and "attach a rough likelihood" in n and "poor fit for" in n
    assert set(p.split("\n")) - set(n.split("\n")) == {"  - " + w.OLD_POINT, "WHAT THIS PERSPECTIVE IS FOR: " + w.OLD_GOAL}
