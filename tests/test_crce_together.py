"""Two things at once. Each race is forced to happen at its worst moment, not left to luck."""
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "crce"))
from crce.dependencies import Dependencies, OUTDATED  # noqa: E402
from crce.doubt import CalibratedDoubt  # noqa: E402
from crce.epistemic import Epistemic, OutOfDate  # noqa: E402
from crce.verification import Verifier  # noqa: E402


def meanwhile(f, wait=.3):
    """Start f in another thread and give it time to finish, or to be made to wait."""
    t = threading.Thread(target=f, daemon=True)
    t.start()
    t.join(wait)
    return t


class AtTheReset(dict):
    """The saved answers of why_outdated(); asks again at the very moment they are thrown away."""
    ask = None

    def clear(self):
        super().clear()
        if self.ask:
            ask, self.ask = self.ask, None
            self.thread = meanwhile(ask)


def test_asking_while_a_correction_lands_cannot_save_the_old_answer():
    c = Epistemic()
    c.learn("a", 1), c.conclude("x", 1, c.look("a"))
    c._why = AtTheReset()
    c._why.ask = lambda: c.why_outdated("x")
    c.learn("a", 2)
    c._why.thread.join(5)
    assert c.why_outdated("x") == ("a",)


def test_nothing_changes_between_the_check_and_the_use():
    c, seen = Epistemic(), []
    c.learn("a", 1), c.conclude("x", "yes", c.look("a"))

    def act(value):
        seen.append(meanwhile(lambda: c.learn("a", 2)))
        assert c.get("a") == 1
        return value + "!"
    assert c.use("x", act) == "yes!"
    seen[0].join(5)
    assert c.get("a") == 2
    with pytest.raises(OutOfDate, match="a"):
        c.use("x", act)
    assert len(seen) == 1                        # the second act never started


def test_a_correction_made_of_two_facts_is_seen_whole_or_not_at_all():
    c, got = Epistemic(), []
    c.learn("a", 1), c.learn("b", 1)
    with c.together():
        c.learn("a", 2)
        t = meanwhile(lambda: got.append(dict(c.look("a", "b").basis)))
        c.learn("b", 2)
    t.join(5)
    assert got == [{"a": "2", "b": "2"}]


def test_a_thought_finished_after_a_correction_is_kept_but_never_used():
    c = Epistemic()
    c.learn("a", 1)
    seen = c.look("a")
    meanwhile(lambda: c.learn("a", 2)).join(5)
    assert not c.conclude("x", 1, seen)
    with pytest.raises(OutOfDate):
        c.use("x")
    with pytest.raises(OutOfDate):
        c.use("never thought about")
    assert len(c.history("x")) == 1


@pytest.mark.parametrize("make", [Dependencies, CalibratedDoubt])
def test_the_modules_on_top_publish_a_conclusion_and_what_it_rests_on_together(make):
    c = Epistemic()
    c.learn("a", 1), c.learn("b", 1)
    e, got = make(c), []
    status = e.status if make is Dependencies else e.deps.status
    inner = c.conclude

    def conclude(*a):
        ok = inner(*a)                           # the conclusion is in, what it rests on is not yet
        got.append(meanwhile(lambda: got.append(status("x"))))
        return ok
    c.conclude = conclude
    e.conclude("x", 1, c.look("a"), **({} if make is Dependencies else {"named": ["a"]}))
    got[0].join(5)
    assert len(got) == 2 and got[1].state != OUTDATED


def test_testing_a_voice_does_not_hold_up_new_evidence():
    c = Epistemic()
    c.learn("a", 1), c.learn("b", 1)
    e = Dependencies(c)
    e.conclude("x", 1, c.look("a"), shown=c.look("a", "b"))
    waited = []

    def answer(f):                               # a voice can take minutes
        waited.append(meanwhile(lambda: c.learn("news", len(waited)), 5).is_alive())
        return f["a"]
    e.trace("x", answer, {"b": [2]})
    assert waited and not any(waited)


def test_many_at_once_lose_nothing():
    c, v = Epistemic(), Verifier(remember=True)

    def work(k):
        for i in range(200):
            c.learn(f"e{k}", i)
            c.conclude(f"x{k}", i, c.look(f"e{k}"))
            v.should_verify("shared", .001, 1, 1e9)
    ts = [threading.Thread(target=work, args=(k,)) for k in range(6)]
    [t.start() for t in ts], [t.join(30) for t in ts]
    assert c.tick == 1200 and sorted(x.tick for k in range(6) for x in c.history(f"e{k}")) == list(range(1, 1201))
    assert not c.outdated() and abs(v.unverified()["shared"] - 1.2) < 1e-9
