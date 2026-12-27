import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crce" / "trials"))
import losses_again as A  # noqa: E402


def test_new_problems_same_words_and_a_working_report():
    old = {(j, f) for j, f in A.L.loss_problems()}
    new = A.L.loss_problems(seed=6613)
    assert len(new) == 48 and not old & set(new)
    key = {A.words(j, f, w): (A.L.left(j, f), w) for j, f in new for w in A.WAYS}
    assert len(key) == 144

    def ask(voice, words, n):
        v, w = key[words]
        return f"1 - 2. Answer: ${abs(v) if w == 'now' else v}"
    got = []
    A.report(A.trial(ask, say=lambda *a: None), say=got.append)
    assert "losses right 0/24  gains right 24/24" in got[0] and got[1].endswith("WORKS")
