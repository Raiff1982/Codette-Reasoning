"""Does a calibrator that keeps learning stay honest when the world is not the one it learned in? Jonathan: "Adaptive" Epistemic Doubt Calibration.

His formula (short_features), learned on the 16 runs used before. Then 2,000 messages, with one random spot check every tenth message for everyone, so
that nobody gets more information. Three ways of using them:
  as stated     no calibration              learned once   the formula with its weights fixed
  keeps learning   starts from the same weights and moves with each check (settings chosen on practice runs, --practice)
All three also add what a check finds to the known dependencies. Four worlds: the one it learned in, 40% unnamed, answers that rarely move, and "false reports":
a third of the sources report a change that never happened half of the time. There the fifth term, 1 - evidence reliability, is tested by telling it how
reliable each source is, or not ("not told").

The spot checks vary the other things too (calibrated_doubt.shows), because a thing can be harmless now and matter once something else changes. Checks that
only changed the one thing came nowhere near honest on practice runs, whatever the settings.

THE RULE, committed before the judging runs (2026-12-26), 12 new runs per world. Keeps learning is "honest" in a world if, of the things given under 10% doubt at
the end, what it says and what is true are within a factor of 1.25. It passes if honest in all four worlds. It "beats learned once" in a world if its squared error is
lower with the 95% interval over runs all on that side.
Changed before any judging run, after the practice runs: 8 tries a check; and two things are reported beside the rule, not in place of it. "Careful" means it does not
understate the doubt (what it says is at least 0.8 of what is true), since overstating it only costs time. And the work is set against "never set aside", which rechecks on every
known or possible dependency and needs no calibration: if that is as cheap and as up to date, the learning is not worth having.
      python crce/trials/keeps_learning.py [--practice]
"""
import random
import statistics as st
import sys
from functools import partial
from multiprocessing import Pool

import calibrated_doubt as cd
from adaptive_calibration import LEARN
from crce.calibration import Calibrator, KeepsLearning, short_features

WORLDS = {"same world": {}, "less named": dict(unnamed=.4), "slow answers": dict(rules=("limit",)), "false reports": dict(false=.5),
          "false reports, not told": dict(false=.5, know=False)}
HOLD, MEMORY, TRIES, EVERY = 2.0, 400.0, 8, 10


def learn(seed):
    return cd.run(seed, "accept 5%", check="all", vary=TRIES)


def go(a):
    seed, world, cal, *how = a
    if cal == "never set aside":
        return cd.run(seed, cal, messages=2000, **WORLDS[world])
    tries, every = how or (TRIES, EVERY)
    return cd.run(seed, "accept 5%", messages=2000, every=every, vary=tries, calibrator=cal, **WORLDS[world])


def summary(x):
    left = [d for a in x for d in a[3]]
    low = [d for d in left if d[0] < .1] or [(0, 1)]
    return st.mean(d for d, _ in low), st.mean(m for _, m in low), [st.mean((d - m) ** 2 for d, m in a[3]) for a in x]


if __name__ == "__main__":
    with Pool(2) as p:
        rng = random.Random(1)
        rows = [x for r in p.map(learn, LEARN, chunksize=1) for x in rng.sample(r, 60)]
        # the short features again, from the long ones: estimated doubt, novelty, contradictions, dependency failures, and evidence that was always reliable
        start = Calibrator(short_features).fit([[x[4], x[0][3], x[0][4], x[0][6], 0.0] for x in rows], [x[5] for x in rows])
        print(f"learned from {len(rows)} spot checks: truly matter {sum(x[3] for x in rows)}, seen by varying the others {sum(x[5] for x in rows)}, by changing only the one {sum(x[1] for x in rows)}")
        if "--practice" in sys.argv:
            seeds, arms = range(5000, 5004), {(h, m): cd.Fresh(partial(KeepsLearning, start, h, m)) for h in (.5, 2.0, 8.0) for m in (100.0, 400.0)}
        else:
            seeds, arms = range(6000, 6012), {"never set aside": "never set aside", "as stated": None, "learned once": start, "keeps learning": cd.Fresh(partial(KeepsLearning, start, HOLD, MEMORY))}
        jobs = [(s, w, c) for w in WORLDS for c in arms.values() for s in seeds]
        if "--tries" in sys.argv:
            seeds, arms = range(5000, 5008), {(3, 10): 0, (8, 20): 0, (8, 10): 0}
            WORLDS.pop("false reports, not told")
            jobs = [(s, w, cd.Fresh(partial(KeepsLearning, start, HOLD, MEMORY)), *a) for w in WORLDS for a in arms for s in seeds]
        flat = p.map(go, jobs, chunksize=1)
    n, it = len(seeds), iter(range(len(flat)))
    R = {(w, a): [flat[next(it)] for _ in seeds] for w in WORLDS for a in arms}
    for w in WORLDS:
        print(f"\n{w}")
        for a in arms:
            says, real, err = summary(R[w, a])
            print(f"  {str(a):15} under 10%: says {100 * says:4.1f}%, really {100 * real:4.1f}%  {'HONEST' if real and .8 <= says / real <= 1.25 else 'not honest'}, {'careful' if says >= .8 * real else 'understates'}   squared error {st.mean(err):.4f}"
                  f"   worked out {st.mean(x[0] for x in R[w, a]):.0f}, up to date {100 * st.mean(x[1] for x in R[w, a]):.1f}%, last 200 {100 * st.mean(x[2] for x in R[w, a]):.1f}%")
        if "keeps learning" in arms:
            d = [b - a for a, b in zip(summary(R[w, "learned once"])[2], summary(R[w, "keeps learning"])[2])]
            b = sorted(st.fmean(rng.choices(d, k=n)) for _ in range(4000))
            print(f"  keeps learning against learned once: {st.mean(d):+.4f} [{b[100]:+.4f}, {b[-101]:+.4f}] {'BEATS IT' if b[-101] < 0 else 'WORSE' if b[100] > 0 else 'no difference shown'}")
