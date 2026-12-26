"""Does calibrated doubt save work, and is it honest about what is left?

The world of dependency_engine.py: 30 pieces of evidence, 40 conclusions, a quarter of what each truly rests on left unnamed, four things shown to each that do not
matter. 1,000 messages, 6 in 10 with nothing new. It has to learn as it goes. accept is the leftover doubt at which a thing is set aside.
Honest means: of the things given about a 5% chance of mattering, about 5% do. Checked at the end, against the truth it never sees.
    python crce/trials/calibrated_doubt.py
"""
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.doubt import CalibratedDoubt
from crce.epistemic import Epistemic

RULES = {"sum": sum, "largest": max, "limit": lambda v: int(sum(v) > 4.5 * len(v))}
WAYS = {"named only": None, "never set aside": 0, "accept 2%": .02, "accept 5%": .05, "accept 10%": .1, "accept 20%": .2}


class Fresh:
    """Makes a new learner for each run, so that runs do not teach each other."""
    def __init__(self, make):
        self.make = make

    def __call__(self, seed):
        return self.make()


def shows(rule, rests, n, r, tries=3):
    """A spot check that also varies the other things: does changing n ever move the answer? Stops when it does. -> (it did, workings-out used)"""
    for i in range(tries):
        other = {d: r.randint(0, 9) for d in rests}
        a, b = r.sample(range(10), 2)
        if rule([a if d == n else other[d] for d in rests]) != rule([b if d == n else other[d] for d in rests]):
            return True, 2 * i + 2
    return False, 2 * tries


def run(seed, way, messages=1000, unnamed=.25, rules=tuple(RULES), extra=4, calibrator=None, check=0, false=0.0, every=0, know=True, vary=0):
    r = random.Random(seed)
    evidence = {f"e{i}": r.randint(0, 9) for i in range(30)}
    rests, shown, named, rule = {}, {}, {}, {}
    for i in range(40):
        c, pool = f"c{i}", list(evidence) + list(rests)
        rests[c] = r.sample(pool, r.randint(2, 4))
        shown[c] = rests[c] + r.sample([p for p in pool if p not in rests[c]], extra)
        named[c] = [d for d in rests[c] if r.random() >= unnamed] or rests[c][:1]
        rule[c] = RULES[r.choice(list(rules))]
    if WAYS[way] is None:
        shown = named
    clock = Epistemic()
    x, held, asked, right = CalibratedDoubt(clock, WAYS[way] or 0, calibrator(seed) if isinstance(calibrator, Fresh) else calibrator), {}, 0, []
    r3, liars = random.Random(seed + 10**8), {}
    if false:                                       # some sources report changes that never happened
        liars = {k: false for k in r3.sample(list(evidence), 10)}
        x.reliability = {k: 1 - v for k, v in liars.items()} if know else {}
    for k, v in evidence.items():
        clock.learn(k, v)

    def think(c):
        nonlocal asked
        asked += 1
        held[c] = rule[c]([held[d] if d in held else evidence[d] for d in rests[c]])
        x.conclude(c, held[c], clock.look(*shown[c]), named[c])

    for c in rests:
        think(c)
    for m in range(messages):
        k = r.choice(list(evidence))
        if r.random() >= .6:
            evidence[k] = r.randint(0, 9)
        report = r3.randint(0, 9) if k in liars and r3.random() < liars[k] else evidence[k]
        if clock.learn(k, report):
            for c in rests:
                if x.recheck(c):
                    think(c)
        if every and m % every == every - 1 and x.untested():      # a spot check, picked at random: three other values of the real thing
            c, n = r3.choice(x.untested())
            now = {**evidence, **held}
            base = rule[c]([now[d] for d in rests[c]])
            moved, cost = shows(rule[c], rests[c], n, r3, vary) if vary else (None, 3)
            asked += cost
            x.checked(c, n, moved if vary else any(rule[c]([o if d == n else now[d] for d in rests[c]]) != base for o in r3.sample([a for a in range(10) if a != now[n]], 3)))
        truth = dict(evidence)
        for c in rests:
            truth[c] = rule[c]([truth[d] for d in rests[c]])
        right.append(st.mean(held[c] == truth[c] for c in rests))
    if check:                                       # spot checks for calibration.py: picked at random, tested with three other values each
        from crce.calibration import features
        now, rows = {**evidence, **held}, []
        left = [i for i in x._silent if i not in x._found]
        for c, n in left if check == "all" else r.sample(left, check):
            base = rule[c]([now[d] for d in rests[c]])          # worked out afresh. Until 2026-12-26 this was held[c], which can be out of date,
            # and then harmless things looked as if they mattered
            v = [rule[c]([o if d == n else now[d] for d in rests[c]]) != base for o in r.sample([a for a in range(10) if a != now[n]], 9 if check == "all" else 3)]
            rows.append((features(x, c, n), int(any(v[:3]))) + ((int(any(v)), int(n in rests[c]), x.stated(c, n), int(shows(rule[c], rests[c], n, r3, vary or 3)[0])) if check == "all" else ()))
        return rows
    left = [(x.doubt(c, n), n in rests[c]) for c, n in x._silent if (c, n) not in x._found]
    return asked, st.mean(right), st.mean(right[-200:]), left


if __name__ == "__main__":
    print(f"{'way':18}{'asked':>8}{'up to date':>12}{'last 200':>10}")
    n, first = 16, 0 if "--tuning" in sys.argv else 1000      # the doubt was corrected once after looking at the tuning runs
    with Pool(4) as p:
        flat = p.starmap(run, [(s, w) for w in WAYS for s in range(first, first + n)], chunksize=1)
    R = {w: flat[i * n:(i + 1) * n] for i, w in enumerate(WAYS)}
    for w, x in R.items():
        print(f"{w:18}{st.mean(a[0] for a in x):8.0f}{100 * st.mean(a[1] for a in x):11.1f}%{100 * st.mean(a[2] for a in x):9.1f}%")
    for w in ("never set aside", "accept 5%"):
        print(f"\nIs the doubt honest? ({w})\n{'doubt left':14}{'things':>8}{'it says':>10}{'really':>10}")
        left = [d for a in R[w] for d in a[3]]
        for lo, hi in ((0, .02), (.02, .05), (.05, .1), (.1, .2), (.2, 1.01)):
            b = [d for d in left if lo <= d[0] < hi]
            if b:
                print(f"{100 * lo:3.0f}% to {100 * min(hi, 1):3.0f}% {len(b):8}{100 * st.mean(d for d, _ in b):9.1f}%{100 * st.mean(m for _, m in b):9.1f}%")
