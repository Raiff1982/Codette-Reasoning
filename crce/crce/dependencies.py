"""Epistemic Dependency Engine (EDE), a first small version. Jonathan Harrison's proposal, 2026-12-26.

"Codette should never silently assume its dependency graph is complete." Its job is to find out what a conclusion actually rests on, rather than
only recording what the model says it rests on. It keeps his six kinds apart:

  direct       an observation                               derived    another conclusion
  conditional  holds only under an assumption               negative   holds only while something has not turned up
  temporal     stops holding after a moment                 unknown    whatever else it rests on. Always there.

So status() never says "complete" or "true". The best it says is NO_KNOWN_CHANGE, together with what was in front of the thought and never checked.

How it finds out: trace() changes one thing at a time and asks again. If the answer moves, the conclusion rests on that. This is ablation, a stock method. It
finds nothing about dependencies that only show when two things change together, about values it did not try, or about what the model learned in
training, which nothing here can list.
"""
from dataclasses import dataclass
from typing import Callable, Optional

from .epistemic import Epistemic, Seen, _same, whole

NO_KNOWN_CHANGE, OUTDATED, UNCERTAIN = "no known change", "outdated", "uncertain"
DIRECT, DERIVED, CONDITIONAL, NEGATIVE, TEMPORAL, UNKNOWN = "direct", "derived", "conditional", "negative", "temporal", "unknown"


@dataclass(frozen=True)
class Status:
    state: str                                   # outdated, uncertain, or no known change
    because: tuple                               # (kind, name) pairs
    unchecked: tuple                             # what the thought was shown, was not named, and was never tested
    missed: Optional[tuple]                      # (estimate, cautious upper bound) of the share of unnamed things that matter; None = not known


def upper(found: int, tried: int) -> float:
    """95% one-sided upper bound on a share, exact (Clopper-Pearson), by bisection."""
    from math import comb
    if found >= tried:
        return 1.0
    lo, hi = found / tried, 1.0
    for _ in range(40):
        p = (lo + hi) / 2
        lo, hi = (p, hi) if sum(comb(tried, i) * p**i * (1 - p)**(tried - i) for i in range(found + 1)) > .05 else (lo, p)
    return hi


class Dependencies:
    def __init__(self, clock: Epistemic):
        self.clock, self._lock = clock, clock.together()     # one lock for both, so a conclusion and what it rests on appear together
        self._more: dict[str, dict] = {}
        self.tried = self.found = 0              # tests of things that were shown but not named

    @whole
    def conclude(self, name: str, value, named: Seen, *, shown: Optional[Seen] = None, assuming: Optional[dict] = None, absent=(), good_until: Optional[float] = None) -> bool:
        """named: what it is said to rest on. shown: everything that was in front of the thought. Both taken with clock.look() when it started."""
        self.clock._check(name)
        for n in (*(assuming or {}), *absent):
            self.clock._check(n)
        ok = self.clock.conclude(name, value, named)
        have = {n for n, _ in named.basis}
        self._more[name] = {"assuming": {n: _same(v) for n, v in (assuming or {}).items()}, "absent": tuple(absent), "good_until": good_until,
                            "shown": {n: t for n, t in shown.basis if n not in have} if shown else {}, "found": {}, "clear": {}}
        return ok

    def trace(self, name: str, answer: Callable[[dict], object], others: dict, repeat: int = 1) -> tuple:
        """Test each thing that was shown but not named: answer(everything shown, with that one thing changed). others = {name: [values to try]}.

        answer must be steady: asked the same thing twice, it has to say the same. That is checked first, `repeat` times."""
        with self._lock:                         # only to read and to write down; a voice may take minutes to answer, and evidence must not wait for it
            m = self._more[name]
            seen = {n: self._json(t) for n, t in (*self.clock.history(name)[-1].seen.basis, *m["shown"].items())}
        before = _same(answer(dict(seen)))
        if any(_same(answer(dict(seen))) != before for _ in range(repeat)):
            raise ValueError("the answer changes by itself, so a test would show nothing")
        for n in [n for n in m["shown"] if n in others and n not in m["found"] and n not in m["clear"]]:
            values = [v for v in others[n] if _same(v) != m["shown"][n]]
            if not values:
                continue
            moved = any(_same(answer({**seen, n: v})) != before for v in values)
            with self._lock:
                m["found" if moved else "clear"][n] = m["shown"][n]
                self.tried, self.found = self.tried + 1, self.found + moved
        return tuple(m["found"])

    @whole
    def missed(self) -> Optional[tuple]:
        """Of the things shown but not named, what share turned out to matter? Only from tests made; None before any."""
        return (self.found / self.tried, upper(self.found, self.tried)) if self.tried else None

    @whole
    def status(self, name: str, _done: Optional[dict] = None) -> Status:
        c, m, done = self.clock, self._more[name], {} if _done is None else _done
        kind = lambda n: DERIVED if n in c._conclusions else DIRECT
        broken = [(kind(n), n) for n in c.why_outdated(name)]
        broken += [(kind(n), n) for n, t in m["found"].items() if c._text(n) != t]
        broken += [(CONDITIONAL, n) for n, t in m["assuming"].items() if self._known(n) and c._text(n) != t]
        broken += [(NEGATIVE, n) for n in m["absent"] if self._known(n) and c._text(n)]
        if m["good_until"] is not None and c.now() >= m["good_until"]:
            broken.append((TEMPORAL, name))
        for n, _ in c.history(name)[-1].seen.basis:                    # trouble further down counts too
            if n in self._more and (DERIVED, n) not in broken:
                if n not in done:
                    done[n] = self.status(n, done).state
                if done[n] == OUTDATED:
                    broken.append((DERIVED, n))
        doubt = [(UNKNOWN, n) for n, t in m["shown"].items() if n not in m["found"] and n not in m["clear"] and c._text(n) != t]
        doubt += [(CONDITIONAL, n) for n in m["assuming"] if not self._known(n)]
        unchecked = tuple(n for n in m["shown"] if n not in m["found"] and n not in m["clear"])
        return Status(OUTDATED if broken else UNCERTAIN if doubt else NO_KNOWN_CHANGE, tuple(broken or doubt), unchecked, self.missed())

    @whole
    def recheck(self, name: str, accept: float = 0.0) -> bool:
        """Outdated, or something unnamed and untested changed and the share of such things that matter could be above `accept`."""
        s = self.status(name)
        if s.state == NO_KNOWN_CHANGE:
            return False
        return s.state == OUTDATED or s.missed is None or s.missed[1] > accept

    def _known(self, n):
        return n in self.clock._evidence or n in self.clock._conclusions

    @staticmethod
    def _json(text):
        import json
        return json.loads(text)
