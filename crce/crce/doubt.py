"""Calibrated doubt: how thoroughly to look into what a conclusion might rest on. Jonathan Harrison's idea and name, 2026-12-26.

The dependency engine says something unnamed changed. This decides whether that is still worth a recheck. Every recheck is also a test: when something
unnamed changed and the answer stayed the same, that is a little evidence that it does not matter. So doubt starts high and goes down only with
experience, and an answer that moves settles it at once.

    leftover doubt = P(it matters | it changed k times and the answer never moved)

worked out with Bayes' rule, a stock method, from two things measured as it goes and never assumed:
  how often unnamed things turn out to matter, allowing for those not seen enough yet; it starts at one half
  how often the answer moves when something that does matter changes, taken from the named dependencies, each with its own rate, because some
  conclusions move easily and others hardly at all

NOT WELL CALIBRATED YET: on fresh simulated runs, things given about 3.6% really mattered about 7.5% of the time. Read a doubt as roughly double what it
says, and set `accept` with that in mind.

Below `accept` the thing is set aside: no recheck when it changes. It is still listed, with its doubt, and never called irrelevant.
`always=True` is for conclusions where being wrong is not acceptable, safety above all: nothing is ever set aside for those.
"""
from dataclasses import replace
import math

from .dependencies import OUTDATED, UNCERTAIN, UNKNOWN, Dependencies
from .epistemic import Epistemic, Seen, _same, whole

OWN = 10                                         # a plain choice, not measured


class CalibratedDoubt:
    def __init__(self, clock: Epistemic, accept: float = .05, calibrator=None):
        if not math.isfinite(accept) or not 0 <= accept < 1:
            raise ValueError("accept is a share from 0 up to 1")
        self.clock, self.accept, self.deps, self._lock = clock, accept, Dependencies(clock), clock.together()
        self._last: dict[str, tuple] = {}        # conclusion -> (what it was shown, its answer)
        self._named: dict[tuple, list] = {}      # (conclusion, named thing) -> [times the answer moved, times it alone changed]
        self._silent: dict[tuple, int] = {}      # (conclusion, unnamed thing) -> times it changed and nothing moved
        self._found: set[tuple] = set()          # unnamed things that turned out to matter
        self._always: set[str] = set()
        self._unclear: dict[str, int] = {}       # conclusion -> times its answer moved and the cause stayed unclear
        self.calibrator = calibrator             # from calibration.py, already fitted; None uses the stated doubt as it is
        self.reliability: dict[str, float] = {}  # source -> how often what it reports is right, if known; anything else counts as 1
        self._cache = None

    @whole
    def conclude(self, name: str, value, shown: Seen, named, always: bool = False) -> bool:
        """shown: everything in front of the thought, from clock.look() when it started. named: the part it is said to rest on."""
        basis, named = dict(shown.basis), set(named)
        if not named or not named <= set(basis):
            raise ValueError("name at least one thing, and only things that were shown")
        text = _same(value)
        if name in self._last:
            self._learn(name, basis, named, text)
        known = named | {n for c, n in self._found if c == name}
        ok = self.deps.conclude(name, value, replace(shown, basis=tuple(b for b in shown.basis if b[0] in known)), shown=shown)
        self._last[name] = (basis, text)
        if always:
            self._always.add(name)
        for n in basis.keys() - known:
            self._silent.setdefault((name, n), 0)
        self._cache = None
        return ok

    def _learn(self, name, basis, named, text):
        old, before = self._last[name]
        changed = [n for n in basis if n in old and old[n] != basis[n]]
        if set(old) != set(basis):
            return                               # it was shown different things, so a different answer proves nothing
        unnamed = [n for n in changed if n not in named and (name, n) not in self._found]
        if len(unnamed) == len(changed):         # only when nothing known to matter changed too. Otherwise a move would prove nothing, so silence
            for n in unnamed:                    # may not count either: counting one and not the other makes doubt fall too fast
                if text == before:               # two effects that cancel out would fool this; that is one reason doubt never reaches zero
                    self._silent[name, n] += 1
                elif len(unnamed) == 1:
                    self._found.add((name, n))
                else:
                    self._unclear[name] = self._unclear.get(name, 0) + (n == unnamed[0])
                    self._silent[name, n] = 0    # one of these moved it, and which is not known: start over for all of them
        if len(changed) == 1 and changed[0] in named:
            r = self._named.setdefault((name, changed[0]), [0, 0])
            r[0], r[1] = r[0] + (text != before), r[1] + 1

    def _quiet(self, name: str, k: int) -> float:
        """How likely something that matters is to stay silent k times: from this conclusion's own named things, leaning on all the others until it has
        been seen to change about OWN times itself. Hardly any conclusion moves every time, so one rate for all would be too sure of the slow ones."""
        quiet, own = self._cache
        if k not in quiet:
            rates = [(m + .5) / (n + 1) for m, n in self._named.values()] or [.5]
            quiet[k] = sum((1 - r) ** k for r in rates) / len(rates)
        if name not in own:
            own[name] = [(m, n) for (c, _), (m, n) in self._named.items() if c == name]
        seen = sum(n for _, n in own[name])
        if not seen:
            return quiet[k]
        mine = sum((1 - (m + .5) / (n + 1)) ** k for m, n in own[name]) / len(own[name])
        return (seen * mine + OWN * quiet[k]) / (seen + OWN)

    @whole
    def matters(self) -> float:
        """Estimated share of unnamed things that matter. Things hardly tested yet count for little either way."""
        if self._cache is None:
            self._cache = {}, {}
            tested = sum(1 - self._quiet(c, k) for (c, n), k in self._silent.items() if (c, n) not in self._found)
            self._share = min(1.0, (len(self._found) + 1) / (len(self._found) + tested + 2))
        return self._share

    @whole
    def doubt(self, name: str, thing: str) -> float:
        """How likely it still is that this unnamed thing matters to this conclusion."""
        if (name, thing) in self._found:
            return 1.0
        if self.calibrator:
            return self.calibrator(self.calibrator.features(self, name, thing))
        return self.stated(name, thing)

    @whole
    def untested(self) -> list:
        """Every (conclusion, thing) still in doubt, for picking spot checks at random."""
        return [i for i in self._silent if i not in self._found]

    @whole
    def checked(self, name: str, thing: str, moved: bool):
        """The outcome of a spot check: the thing was changed on purpose. Teaches the calibrator if it is one that keeps learning."""
        if hasattr(self.calibrator, "learn"):
            self.calibrator.learn(self.calibrator.features(self, name, thing), moved)
        if moved:
            self._found.add((name, thing))
            self._cache = None

    @whole
    def stated(self, name: str, thing: str) -> float:
        """The same before calibration."""
        p, q = self.matters(), self._quiet(name, self._silent[name, thing])
        return p * q / (p * q + 1 - p) if p < 1 else 1.0

    @whole
    def recheck(self, name: str) -> bool:
        s = self.deps.status(name)
        return s.state == OUTDATED or s.state == UNCERTAIN and any(
            kind != UNKNOWN or name in self._always or self.doubt(name, n) > self.accept for kind, n in s.because)

    @whole
    def set_aside(self, name: str) -> dict:
        """What is no longer rechecked for this conclusion, and how much doubt is left about each."""
        if name in self._always:
            return {}
        return {n: d for (c, n) in self._silent if c == name and (c, n) not in self._found and (d := self.doubt(c, n)) <= self.accept}
