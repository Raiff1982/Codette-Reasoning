import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crce" / "trials"))
import losses_and_facts as L  # noqa: E402


@pytest.mark.parametrize("text,value", [("Answer: -$18", -18), ("Answer: $-1,316", -1316), ("Answer: 18", 18), ("They are short.\nAnswer: 18", 18), ("Answer: 18 short", -18),
                                        ("240 - 525\nAnswer: -285", -285), ("no idea", None), ("In: $1008 - $180 = $828. Answer: $828.", 828),
                                        ("$288 - $392 = -$104. Answer: -$104", -104)])
def test_what_she_says_is_read_from_the_answer_line(text, value):
    assert L.said(text) == value


def test_half_the_problems_are_losses_and_the_question_words_change_only_at_the_end():
    p = L.loss_problems()
    assert len(p) == 48 and sum(L.left(j, f) < 0 for j, f in p) == 24
    j, f = p[0]
    heads = {L.loss_words(j, f, w).rsplit("\n\n", 1)[0] for w in L.END}
    assert len(heads) == 1 and str(L.D.product(j, "in", f)) in heads.pop()


def test_the_report_runs_on_a_voice_that_drops_the_sign():
    items = L.loss_problems(each=2)
    ans = {L.loss_words(j, f, w): (abs if w == "now" else int)(L.left(j, f)) for j, f in items for w in L.END}
    rows = L.losses(lambda v, words, n: f"Answer: {ans[words]}", items, say=lambda *a: None)
    F = L.fact_problems(each=1)
    sums = {t: L.D.product(j, "out", f) for j, f in F for t in (L.why_words(j, f), L.D.sum_words(j, "out", f), L.W.part_words(j, "out", f))}
    got = []
    L.report(rows, L.facts(lambda v, words, n: f"Sum: {sums[words]}\nAnswer: {sums[words]}", F, say=lambda *a: None), say=got.append)
    assert "losses right 0/6  gains right 6/6" in got[0] and "losses right 6/6" in got[2]
    assert any("philosophy, why first" in g and "right 3/3" in g for g in got)
