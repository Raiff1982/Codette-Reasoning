"""Epistemic time: a counter that moves only when evidence changes something. Jonathan Harrison's idea (TER, 2026-12-26).

"An hour could pass without Codette acquiring any new knowledge. Conversely, a fraction of a second could introduce evidence that invalidates
years of stored conclusions."

    clock = Epistemic()
    clock.learn("candles per box", 14)
    seen = clock.look("candles per box")          # what this thought is based on, taken when it starts
    ...think...
    clock.conclude("total", 126, seen)
    clock.learn("candles per box", 17)            # a correction arrives
    clock.outdated()                              # {"total": ("candles per box",)}

Each conclusion keeps what it rests on, so a change points at the conclusions to look at again, and at no others. If evidence goes back to what it
was, the conclusion holds again. Nothing is overwritten: history() keeps every version.

Several threads can use it. Every call happens whole; `with clock.together():` makes several calls one step, such as a correction made of two facts. use() checks
that a conclusion still stands and acts on it with nothing able to change in between. (One lock, a stock way to do this.) It protects one running program, not two.

What it cannot do: notice a dependency nobody stated, or know that evidence is wrong. "current" means nothing it rests on has changed. It does not
mean true. Version numbers and dependency tracking are stock ideas (build tools and spreadsheets work this way). Not connected to Codette
yet. It counts what it is given, so it refuses anything named after her private spaces.
"""
from dataclasses import dataclass, field
from functools import wraps
import json
import math
import threading
import time
from typing import Any, Optional

PRIVATE = ("encrypt", "dream", "khralexi", "nameless", "scratch", "chalk", "hook")   # as reasoning_forge/reach.py


class OutOfDate(Exception):
    """Something was about to be used that no longer stands."""


def whole(f):
    """The call happens in one step, as far as other threads can tell."""
    @wraps(f)
    def g(self, *a, **k):
        with self._lock:
            return f(self, *a, **k)
    return g


def _same(value) -> str:
    """One text for one value, so later changes to a list or dict that was passed in cannot alter what was recorded."""
    return json.dumps(value, sort_keys=True, allow_nan=False)


@dataclass(frozen=True)
class Version:
    """One state of one piece of evidence, with the different times kept apart."""
    text: str                            # the value, as JSON; "" when withdrawn
    tick: int                            # epistemic time when it was learned
    learned_at: float                    # when it was learned
    available_at: float                  # when it could first have been known
    true_from: Optional[str] = None      # when it became true in the world, if anyone said so

    @property
    def value(self) -> Any:
        return json.loads(self.text) if self.text else None


@dataclass(frozen=True)
class Seen:
    """What a thought was based on when it began."""
    tick: int
    at: float
    basis: tuple                         # (name, text) pairs
    owner: int
    versions: tuple = field(default=(), repr=False, compare=False)   # (name, the Version or Conclusion it was then) pairs


@dataclass(frozen=True)
class Conclusion:
    text: str
    seen: Seen
    made_at: float

    @property
    def value(self) -> Any:
        return json.loads(self.text)


class Epistemic:
    def __init__(self, now=time.time):
        self.now = now
        self._lock = threading.RLock()
        self.tick = 0
        self.hypothetical = None         # the name of the "what if", when this is one
        self._evidence: dict[str, list[Version]] = {}
        self._conclusions: dict[str, list[Conclusion]] = {}
        self._owners = {id(self)}
        self._why = {}                   # answers of why_outdated(), forgotten at every change

    def together(self):
        """with clock.together(): ... makes several calls one step. Keep it short, and never wait in it for another thread that uses this clock."""
        return self._lock

    # evidence
    @whole
    def learn(self, name: str, value, available_at: Optional[float] = None, true_from: Optional[str] = None) -> bool:
        """Record evidence. True, and epistemic time moves, only if it changes something."""
        self._check(name)
        if name in self._conclusions:
            raise ValueError(f"{name!r} is a conclusion, not evidence")
        return self._record(name, _same(value), available_at, true_from)

    @whole
    def withdraw(self, name: str) -> bool:
        """The evidence no longer stands. What it was is kept."""
        if name not in self._evidence:
            raise KeyError(name)
        return self._record(name, "", None, None)

    def _record(self, name, text, available_at, true_from):
        now = self.now()
        available_at = now if available_at is None else available_at
        if not math.isfinite(available_at):
            raise ValueError("available_at must be a time")
        past = self._evidence.get(name)
        if past and past[-1].text == text:
            return False
        self.tick += 1
        self._why.clear()
        self._evidence.setdefault(name, []).append(Version(text, self.tick, now, available_at, true_from))
        return True

    # conclusions
    @whole
    def look(self, *names: str) -> Seen:
        """Take this when a thought starts. Names can be evidence or earlier conclusions."""
        if not names:
            raise ValueError("a conclusion has to rest on something")
        basis, versions = [], []
        for n in dict.fromkeys(names):
            text = self._text(n)
            if not text:
                raise ValueError(f"{n!r} was withdrawn")
            if n in self._conclusions and self.why_outdated(n):
                raise ValueError(f"{n!r} is out of date; look at it again first")
            basis.append((n, text))
            versions.append((n, (self._evidence.get(n) or self._conclusions[n])[-1]))
        return Seen(self.tick, self.now(), tuple(basis), id(self), tuple(versions))

    @whole
    def conclude(self, name: str, value, seen: Seen) -> bool:
        """Record a conclusion. False if what it rests on changed while it was being worked out; it is kept, and already out of date."""
        self._check(name)
        if name in self._evidence:
            raise ValueError(f"{name!r} is evidence, not a conclusion")
        if seen.owner not in self._owners:
            raise ValueError("this was seen in another line of events")
        if any(n == name or name in self._under(n) for n, _ in seen.basis):
            raise ValueError(f"{name!r} would rest on itself")
        self._why.clear()
        self._conclusions.setdefault(name, []).append(Conclusion(_same(value), seen, self.now()))
        return not self.why_outdated(name)

    @whole
    def why_outdated(self, name: str) -> tuple:
        """What changed under a conclusion, directly or further down. Empty while it still stands."""
        if name not in self._why:
            self._why[name] = tuple(n for n, text in self._conclusions[name][-1].seen.basis
                                    if self._text(n) != text or n in self._conclusions and self.why_outdated(n))
        return self._why[name]

    @whole
    def outdated(self) -> dict:
        return {n: why for n in self._conclusions if (why := self.why_outdated(n))}

    @whole
    def worth_another_look(self, name: str) -> bool:
        """Never concluded, or something under it changed. Says nothing about whether a first answer was any good."""
        return name not in self._conclusions or bool(self.why_outdated(name))

    @whole
    def get(self, name: str):
        text = self._text(name)
        return json.loads(text) if text else None

    @whole
    def use(self, name: str, act=None):
        """The value, or act(value), only if the conclusion still stands. No evidence can arrive between the check and the end of act, so act must be short:
        sending an answer, not working one out. Raises OutOfDate otherwise, and act is not started."""
        if name not in self._conclusions:
            raise OutOfDate(f"{name!r} has not been concluded")
        if why := self.why_outdated(name):
            raise OutOfDate(f"{name!r} is out of date: {', '.join(why)} changed")
        value = self.get(name)
        return value if act is None else act(value)

    @whole
    def history(self, name: str) -> tuple:
        return tuple(self._evidence.get(name) or self._conclusions[name])

    @whole
    def gap(self, name: str) -> float:
        """Seconds between the latest evidence under a conclusion being available and the thought that used it starting."""
        seen = self._conclusions[name][-1].seen
        return max(0.0, seen.at - max(v.available_at for v in self._used(seen)))

    @staticmethod
    def _used(seen: Seen) -> list:
        """The evidence a thought really rested on, as it was then, whatever has been redone or learned since.
        (Found by Jonathan, 2026-12-27: this followed the newest version of each conclusion, so redoing one changed the gap of older ones, or failed.)"""
        out, done, todo = [], set(), [seen]
        while todo:
            s = todo.pop()
            names = {n for n, _ in s.basis}
            for n, v in s.versions:
                if n in names and id(v) not in done:
                    done.add(id(v))
                    if isinstance(v, Conclusion):
                        todo.append(v.seen)
                    else:
                        out.append(v)
        return out

    # what if
    @whole
    def what_if(self, name: str) -> "Epistemic":
        """A separate line of events starting from here. Nothing in it can come back as something that happened."""
        self._check(name)
        b = Epistemic(self.now)
        b.tick, b.hypothetical = self.tick, name
        b._evidence = {k: list(v) for k, v in self._evidence.items()}
        b._conclusions = {k: list(v) for k, v in self._conclusions.items()}
        b._owners = self._owners | {id(b)}
        b._parent = self                  # kept alive, so its identity is never reused
        return b

    def _under(self, name) -> set:
        """Everything under a conclusion as things stand now. For what it rested on when it was made, _used()."""
        out, todo = set(), [name]
        while todo:
            n = todo.pop()
            for d, _ in self._conclusions[n][-1].seen.basis if n in self._conclusions else ():
                if d not in out:
                    out.add(d)
                    todo.append(d)
        return out

    def _text(self, name) -> str:
        return (self._evidence.get(name) or self._conclusions[name])[-1].text

    @staticmethod
    def _check(name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("a name is needed")
        if any(p in name.lower() for p in PRIVATE):
            raise ValueError("her private spaces are not evidence")
