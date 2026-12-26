"""What should set off the next turn? Jonathan's five answers, compared:

  Sequential        the previous operation completes                       here: plain
  Paced sequential  a configured delay expires                             here: paced, and signalled (the delay follows her state)
  Rhythmic          an oscillator schedules an opportunity                 here: fixed, adaptive, phase, pac, coupled
  Event-driven      new relevant information becomes available             here: event
  Hybrid            information events, deadlines and adaptive scheduling  here: hybrid

THE RULE, written and committed before the test runs were made (2026-12-26):
  Event-driven, or hybrid, is "shown better" at a kind of task if, on 400 new test runs, it beats the best of the other ways (everything in
  OTHERS, picked on practice runs) by at least 5% of that way's cost and the 99.9% paired interval is all on its side (42 comparisons). It is
  "shown worse" the same way round. Its one setting, the first wait, is picked on practice runs from 0.2, 0.4 and 0.8 s, once for all kinds.

Event-driven: read both sources when something seems to have changed, or only beta after a failed combination; combine as soon as there is
something new to combine; otherwise wait. Adaptive waiting: if nothing happens it looks again anyway, after a wait that doubles each time up
to 4 s and starts over at the next event. That is ordinary exponential backoff, a stock pattern.

Hybrid: the same events set off reading at once. In between it keeps reading the older of the two sources, with the turns it has left spread
over the time it has left (the deadline), faster when her state calls for it (his formula for beta). It combines as soon as it can, but only
if what it read is different from last time, or the last combination failed. It has no setting to pick.
  no_events   hybrid with its events switched off (it still looks again after a failed combination). It counts as one of the other ways.
Hybrid is also compared with the best of the nine earlier ways alone, because in practice no_events was nearly as good as hybrid: the first
comparison asks what the events add, the second whether the whole idea helps.

What counts as an event, because this decides everything:
  event   her state's novelty rising. The other ways are given exactly the same state. It is not told which source changed, and a second
          change inside the same second makes no new signal.
  noisy   (event~ and hybrid~) 3 in 10 changes are never noticed, the rest are noticed up to a second late, and there is a false alarm every ten seconds.
  told    told at once which source changed. No real system gets this. It is only here to show the limit, and is not judged.

Two kinds are added to the five in what_rhythm_is_good_at.py: "late" (information arrives after 3.5 to 6.5 of 8 seconds) and "unannounced"
(interrupts, but nothing in her state gives a change away), where waiting for events ought to do badly.
No model: this is about scheduling, not the quality of answers.   python crce/trials/event_driven.py [--practice]
"""
import json
import random
import statistics as st
import sys
from functools import partial
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import what_rhythm_is_good_at as w

w.KINDS.update(late=dict(time=8, workers=1, takes=(.08,) * 3, arrives=(3.5, 6.5)),
               unannounced=dict(time=20, workers=1, takes=(.08,) * 3, change=.5, unannounced=True))
OTHERS, FIRST, LONGEST = w.SIMPLE + w.RHYTHM + ["no_events"], (.2, .4, .8), 4
NEW_TEST = range(2 * 10**6, 2 * 10**6 + 400)


class Events:
    def __init__(self, sense, first, k, news, rng):
        self.sense, self.first = sense, first
        self.todo, self.wait, self.look_at, self.high = {"theta", "beta"}, first, first, False
        self.notes = []                                             # (when noticed, what) for noisy and told
        if not k.get("unannounced"):
            for d in news:
                for x in news[d]:
                    if sense == "told":
                        self.notes.append((x, {d}))
                    elif sense == "noisy" and rng.random() < .7:
                        self.notes.append((x + rng.random(), {"theta", "beta"}))
        if sense == "noisy":
            x = rng.expovariate(.1)
            while x < k["time"]:
                self.notes.append((x, {"theta", "beta"}))
                x += rng.expovariate(.1)
        self.notes.sort(key=lambda n: n[0])

    def hear(self, t, state, failed):
        heard = set()
        if self.sense == "event":
            if state.novelty == 1 and not self.high:
                heard = {"theta", "beta"}
            self.high = state.novelty == 1
        while self.notes and self.notes[0][0] <= t:
            heard |= self.notes.pop(0)[1]
        if failed:
            heard |= {"beta"}
        return heard

    def __call__(self, t, state, failed, read, busy, ready, workers, left):
        heard = self.hear(t, state, failed)
        if heard:
            self.todo |= heard
            self.wait, self.look_at = self.first, t + self.first
        elif t >= self.look_at and not self.todo:
            self.todo = {"theta", "beta"}
            self.wait = min(LONGEST, 2 * self.wait)
            self.look_at = t + self.wait
        due = [d for d in ("theta", "beta") if d in self.todo and d not in busy]
        if ready and not self.todo and not busy:
            due = ["gamma"]
        due = due[:max(0, min(workers - len(busy), left))]
        self.todo -= set(due)
        return due


class Hybrid(Events):
    def __init__(self, sense, k, news, rng):
        super().__init__(sense, 1, k, news, rng)
        self.time, self.last, self.used, self.failed = k["time"], -1e9, None, False
        self.read_at = {"theta": -2, "beta": -1}

    def __call__(self, t, state, failed, read, busy, ready, workers, left):
        self.failed |= failed
        self.todo |= self.hear(t, state, failed)
        due = []
        if ready and "gamma" not in busy:
            found = (read["theta"][0], read["beta"][0])
            if found != self.used or self.failed:
                due = ["gamma"]
        due += [d for d in ("theta", "beta") if d in self.todo and d not in busy]
        if not due and left:
            a, b, c, d = w.BANDS[3].sensitivity
            speed = w.math.exp(a * state.uncertainty + b * state.complexity + c * state.novelty - d * state.load)
            if t - self.last >= (self.time - t) / left / speed:
                due = [d for d in sorted(self.read_at, key=self.read_at.get) if d not in busy][:1]
        due = due[:max(0, min(workers - len(busy), left))]
        for d in due:
            self.last = t
            if d == "gamma":
                self.used, self.failed = found, False
            else:
                self.read_at[d] = t
        self.todo -= set(due)
        return due


def table(arms, seeds):
    jobs = [(k, a, s) for k in w.KINDS for a in arms for s in seeds]
    with Pool(4) as p:
        flat = p.map(w.run, [(k, arms[a], s) for k, a, s in jobs], chunksize=25)
    out = {k: {a: [] for a in arms} for k in w.KINDS}
    for (k, a, _), x in zip(jobs, flat):
        out[k][a].append(x)
    return out


def show(R, arms):
    print(f"{'average cost, lower is better':30}" + "".join(f"{a:>10}" for a in arms))
    for k in w.KINDS:
        print(f"{k:30}" + "".join(f"{st.mean(R[k][a]):10.3f}" for a in arms))


if __name__ == "__main__":
    waits = {f"{s} {f}": partial(Events, s, f) for s in ("event", "noisy") for f in FIRST}
    same = {**{a: a for a in OTHERS}, "no_events": partial(Hybrid, "none"), "hybrid": partial(Hybrid, "event"), "hybrid~": partial(Hybrid, "noisy")}
    P = table({**same, **waits}, w.PRACTICE[:100])
    best = {k: min(OTHERS, key=lambda a: st.mean(P[k][a])) for k in w.KINDS}
    nine = {k: min(OTHERS[:-1], key=lambda a: st.mean(P[k][a])) for k in w.KINDS}
    first = min(FIRST, key=lambda f: sum(st.mean(P[k][f"{s} {f}"]) / st.mean(P[k][best[k]]) for k in w.KINDS for s in ("event", "noisy")))
    if "--practice" in sys.argv:
        show(P, P["late"])
        print("best other way in practice:", best, "| first wait:", first)
        sys.exit()
    ways = {**same, "event": partial(Events, "event", first), "event~": partial(Events, "noisy", first), "told": partial(Hybrid, "told")}
    R, rng = table(ways, NEW_TEST), random.Random(1)
    print("first wait picked in practice:", first)
    show(R, ways)
    for title, best_of, judged in (("the best other way", best, ("event", "event~", "hybrid", "hybrid~")), ("the best of the nine earlier ways", nine, ("hybrid", "hybrid~"))):
        print(f"\nAgainst {title} (99.9% interval; below 0 means event-driven or hybrid is better)")
        for k in w.KINDS:
            base = st.mean(R[k][best_of[k]])
            for a in judged:
                d = [x - y for x, y in zip(R[k][a], R[k][best_of[k]])]
                b = sorted(st.fmean(rng.choices(d, k=len(d))) for _ in range(4000))
                m, lo, hi = st.mean(d), b[2], b[-3]
                said = "BETTER" if hi < 0 and -m >= .05 * base else "WORSE" if lo > 0 and m >= .05 * base else "no difference shown"
                print(f"  {k:11} {a:7} vs {best_of[k]:9} {m:+.3f} [{lo:+.3f}, {hi:+.3f}] {100 * m / base:+5.0f}%  {said}")
    print("\nOne way for everything, average cost compared with the best way for each kind (1.00 is perfect):")
    top = {k: min(st.mean(R[k][a]) for a in ways if a != "told") for k in w.KINDS}
    for a in ways:
        print(f"  {a:10} {st.mean(st.mean(R[k][a]) / top[k] for k in w.KINDS):.2f}")
    (Path(__file__).parent / "results" / "event_driven.json").write_text(json.dumps(
        {"best_other_in_practice": best, "best_of_nine_in_practice": nine, "first_wait": first, "test": {k: {a: [round(x, 4) for x in v] for a, v in R[k].items()} for k in w.KINDS}}) + "\n")
