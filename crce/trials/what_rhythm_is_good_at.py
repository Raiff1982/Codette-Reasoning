"""Step 1 of choosing between ways of taking turns: is there a kind of task where rhythm beats every simple way?

THE RULE, written and committed before the test runs were made (2026-12-26):
  A rhythm is "uniquely good" at a kind of task if, on the 400 test runs, it beats the best simple way, which was picked on 200 separate
  practice runs, by at least 5% of that way's cost, and the paired bootstrap interval for the difference is all on its side. There are
  25 comparisons (5 rhythms, 5 kinds), so the interval is 99.8%, not 95%. Otherwise the answer is "not shown". Everything is reported.

Kinds of task, chosen as places where rhythm might help. Theta and beta each read one source; gamma combines them.
  overlap     three voices can work at once and take different times (0.4, 0.8, 0.3 s). Cost: seconds to the first good answer.
  interrupts  the sources keep changing. Cost: share of the time her latest answer is out of date.
  goes_stale  a reading is only usable for half a second. Cost: seconds to the first good answer.
  go_back     6 in 10 combinations fail, and beta must then look again. Cost: seconds to the first good answer.
  both        interrupts and overlap together. Cost as for interrupts.
Her state tells everyone the same thing: novelty jumps for a second after a source changes, uncertainty after a failed combination.

Simple ways: plain (no pause), paced (turns spread evenly over the time allowed), signalled (paced, faster when her state calls for it, by
the same formula the rhythms use for beta), random (theta, beta and gamma come due at the coupled rhythm's own rates but at random moments:
the same speed with the rhythm taken out). Rhythms: his five modes, starting at random phases. Same turn budget for all, five per second.

No model anywhere: this is about scheduling, not about the quality of answers. The tasks are the assistant's inventions.
    python crce/trials/what_rhythm_is_good_at.py --practice      python crce/trials/what_rhythm_is_good_at.py
"""
import json
import math
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.rhythm import BANDS, DOMAINS, TAU, Controller, Mode, State

DT, TURN = .01, ("theta", "beta", "gamma")
SIMPLE, RHYTHM = ["plain", "paced", "signalled", "random"], [m.value for m in Mode]
KINDS = {"overlap": dict(time=8, workers=3, takes=(.4, .8, .3)), "interrupts": dict(time=20, workers=1, takes=(.08,) * 3, change=.5),
         "goes_stale": dict(time=8, workers=1, takes=(.08,) * 3, keeps=.5), "go_back": dict(time=8, workers=1, takes=(.08,) * 3, fails=.6),
         "both": dict(time=20, workers=3, takes=(.4, .8, .3), change=.25)}
PRACTICE, TEST = range(10**6, 10**6 + 200), range(400)


def run(a):
    kind, arm, seed = a
    k, rng = KINDS[kind], random.Random(seed)
    changing, keeps, fails = "change" in k, k.get("keeps", 1e9), k.get("fails", 0)
    takes = {d: round(x / DT) for d, x in zip(TURN, k["takes"])}
    calm = [rng.random() * .5 for _ in range(4)]
    news = {}                                                       # when each source has something new to read
    for d in ("theta", "beta"):
        news[d] = [rng.uniform(*k.get("arrives", (.1, 3)))]
        while changing and news[d][-1] < k["time"]:
            news[d].append(news[d][-1] + rng.expovariate(k["change"]))
    luck = [rng.random() for _ in range(400)]
    own = random.Random(seed + 10**7)
    event = None                                                    # event_driven.py passes its own way of taking turns in here
    if callable(arm):
        event = arm(k, news, random.Random(seed + 3 * 10**7))
    ctl = Controller(Mode(arm if event is None and arm in RHYTHM else "coupled"))
    ctl.phases = [own.uniform(0, TAU) for _ in range(5)]
    version = lambda d, t: sum(x <= t for x in news[d])
    cap, busy, read, used, combos = 5 * k["time"], {}, {}, {}, 0
    starts = turn = 0
    last, failed_at, shown, stale = -1e9, -1e9, None, 0
    for step in range(1, round(k["time"] / DT) + 1):
        t = step * DT
        for d in [d for d in busy if busy[d][0] <= step]:
            _, what, begun = busy.pop(d)
            if d != "gamma":
                if what:
                    read[d] = (what, begun, t)
                continue
            if luck[combos] < fails:
                failed_at = t
            elif not changing:
                return t
            else:
                shown = what
            combos += 1
        now = {d: version(d, t) for d in ("theta", "beta")} if changing else None
        if changing:
            stale += shown != (now["theta"], now["beta"])
        fresh = not k.get("unannounced") and any(0 <= t - x <= 1 for d in news for x in news[d])
        state = State(1. if t - failed_at <= 1 else calm[0], calm[1], 1. if fresh else calm[2], calm[3])
        ready = {"theta", "beta"} <= read.keys() and all(t - read[d][2] <= keeps for d in ("theta", "beta")) and \
            read["beta"][1] > failed_at and (read["theta"], read["beta"]) != used.get("last")
        if event:
            due = event(t, state, t - failed_at < DT / 2, read, busy, ready, k["workers"], cap - starts)
        elif arm in RHYTHM or arm == "random":
            tick = ctl.step(state, DT)
            due = tick.due if arm in RHYTHM else [d for d, f in zip(DOMAINS, tick.frequencies)
                                                  if own.random() < f * DT * (tick.gamma_gate if d == "gamma" else 1)]
            due = [d for d in sorted(due, key=lambda d: (DOMAINS.index(d) - starts) % 5) if d in TURN]
        else:
            gap = 0 if arm == "plain" else 1 / 5
            if arm == "signalled":
                a_, b_, c_, d_ = BANDS[3].sensitivity
                gap /= math.exp(a_ * state.uncertainty + b_ * state.complexity + c_ * state.novelty - d_ * state.load)
            due = []
            if t - last >= gap - 1e-9:                              # next in turn that is free and, for gamma, ready
                order = [TURN[(turn + i) % 3] for i in range(3)]
                due = [d for d in order if d not in busy and (d != "gamma" or ready)][:1 if gap else k["workers"]]
        for d in due:
            if d in busy or len(busy) >= k["workers"] or starts >= cap or (d == "gamma" and not ready):
                continue
            starts, last, turn = starts + 1, t, TURN.index(d) + 1
            what = version(d, t) if d != "gamma" else (read["theta"][0], read["beta"][0])
            if d == "gamma":
                used["last"] = (read["theta"], read["beta"])
            busy[d] = (step + takes[d], what, t)
    return stale * DT / k["time"] if changing else float(k["time"])


def table(seeds):
    jobs = [(k, a, s) for k in KINDS for a in SIMPLE + RHYTHM for s in seeds]
    with Pool(4) as p:
        flat = p.map(run, jobs, chunksize=25)
    out = {k: {a: [] for a in SIMPLE + RHYTHM} for k in KINDS}
    for (k, a, _), x in zip(jobs, flat):
        out[k][a].append(x)
    return out


def show(R):
    print(f"{'average cost, lower is better':30}" + "".join(f"{a:>11}" for a in SIMPLE + RHYTHM))
    for k in KINDS:
        print(f"{k:30}" + "".join(f"{st.mean(R[k][a]):11.3f}" for a in SIMPLE + RHYTHM))


if __name__ == "__main__":
    P = table(PRACTICE)
    best = {k: min(SIMPLE, key=lambda a: st.mean(P[k][a])) for k in KINDS}
    if "--practice" in sys.argv:
        show(P)
        print("best simple way in practice:", best)
        sys.exit()
    R, rng = table(TEST), random.Random(1)
    show(R)
    print("\nEach rhythm against the best simple way (difference in cost, 99.8% interval; below 0 means rhythm is better)")
    for k in KINDS:
        base = st.mean(R[k][best[k]])
        for a in RHYTHM:
            d = [x - y for x, y in zip(R[k][a], R[k][best[k]])]
            b = sorted(st.fmean(rng.choices(d, k=len(d))) for _ in range(4000))
            m, lo, hi = st.mean(d), b[4], b[-5]
            print(f"  {k:11} {a:9} vs {best[k]:9} {m:+.3f} [{lo:+.3f}, {hi:+.3f}] {100 * m / base:+5.0f}%  "
                  + ("UNIQUELY GOOD" if hi < 0 and -m >= .05 * base else "not shown"))
    print("\nIs it the rhythm or just the speed? Coupled against random moments at the same rates:")
    for k in KINDS:
        d = [x - y for x, y in zip(R[k]["coupled"], R[k]["random"])]
        b = sorted(st.fmean(rng.choices(d, k=len(d))) for _ in range(4000))
        print(f"  {k:11} {st.mean(d):+.3f} [{b[4]:+.3f}, {b[-5]:+.3f}]")
    (Path(__file__).parent / "results" / "what_rhythm_is_good_at.json").write_text(json.dumps(
        {"best_simple_in_practice": best, "test": {k: {a: [round(x, 4) for x in v] for a, v in R[k].items()} for k in KINDS}}) + "\n")
