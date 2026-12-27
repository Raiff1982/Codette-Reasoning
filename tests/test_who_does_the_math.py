import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crce" / "trials"))
import who_does_the_math as M  # noqa: E402


@pytest.mark.parametrize("text,value", [("Sum: 3 * 4 * 12", 144), ("Sum: (3 x 4) × $1,200", 14400), ("**Sum:** 2*(3+4)", 14), ("Sum: 3 * 4 = 13", 12), ("Sum: 8 / 0", None),
                                        ("Sum: __import__('os').getcwd()", None), ("Sum: 9**9**9", None), ("the answer is 12", None)])
def test_the_calculator_reads_sums_and_never_runs_code(text, value):
    assert M.calculate(text) == value


def test_perfect_voices_get_everything_right_and_a_bad_one_shows():
    items = M.problems(each=2)

    def ask(voice, words, n):
        j = next(i for i, x in enumerate(M.JOBS) if x["about"] in words)
        f = [int(l.split(": ")[1]) for l in words.split("\n")[1:9]]
        if "is left after" in words:
            return f"Answer: {M.product(j, 'in', f) - M.W.number(words.split(M.JOBS[j]['out'][1])[1])}"
        part = "in" if M.JOBS[j]["in"][1] in words else "out"
        if "calculator" in words:
            return "Sum: " + " * ".join(str(f[i]) for i in M.JOBS[j][part][0])
        return f"Answer: {M.product(j, part, f) + (voice == 'philosophy')}"
    rows = M.trial(ask, items, say=lambda *a: None)
    got = {w: sum(r["ways"][w]["right"] for r in rows) for w in M.WAYS}
    assert got == {"philosophy": 0, "newton": 6, "philosophy + calculator": 6, "newton + calculator": 6}
    M.report(rows, say=lambda *a: None)
