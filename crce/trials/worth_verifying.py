"""Is Jonathan's verification rule better than simply rechecking whenever something that might matter has changed?

At every step one of 40 conclusions is about to be used, and the question is whether to work it out again first. That costs 1. Using a wrong one costs what an error
there costs. Two things are added up: the rechecks, and the wrong uses. Lower is better, and it is the same total the rule tries to make small. Each conclusion rests on 2
to 4 of 30 pieces of evidence, a quarter of them unnamed, and was shown 4 more that do not matter; before each step one piece may change (20%). One conclusion in ten
is a safety one: every way always rechecks those if anything shown has changed. No conclusion rests on another here, and a recheck always gives the right answer.

  never / named only / anything possible     recheck never, when something named has changed, when anything shown has changed (the best way so far)
  risk over 5%                               a fixed threshold, whatever an error would cost
  as written                                 Jonathan's rule, with the risk estimated from experience (crce/doubt.py)
  with changes                               the same with the high end of the risk, and deferred risks carried forward
  high end only, carried only                one change at a time; shown, not judged
  perfect knowledge                          rechecks only what is really wrong, and only if worth it. Not possible in life; shows how far there is to go

Worlds, by what an error costs: "errors costly" 10 to 100, "errors cheap" 0.3 to 3, "mixed" 0.1 to 100 (even on a log scale), "misjudged" mixed, but the costs the rule is
told are wrong by up to 4 times either way.

THE RULE, committed before the judging runs (2026-12-26): 24 new runs a world, 2,000 steps. Each version of the rule is compared with "anything possible" by total cost, run by run, with a
97.5% interval (two versions). It is worth having if it is cheaper in "mixed" and not shown dearer in any world. It fails, whatever the cost, if a safety conclusion is ever
used wrong.     python crce/trials/worth_verifying.py [--practice]
"""
import math
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.doubt import CalibratedDoubt
from crce.epistemic import Epistemic
from crce.verification import Verifier

RULES = [sum, max, lambda v: int(sum(v) > 4.5 * len(v))]
WORLDS = {"errors costly": (10, 100, 1), "errors cheap": (.3, 3, 1), "mixed": (.1, 100, 1), "misjudged": (.1, 100, 4)}
WAYS = ["never", "named only", "anything possible", "risk over 5%", "as written", "with changes", "high end only", "carried only", "perfect knowledge"]


def estimate(x, c, named, changed, high):
    """How likely the held answer is wrong, given which of the things it was shown have changed."""
    rates = [(m + .5) / (n + 1) for m, n in x._named.values()] or [.5]
    usual, safe = st.fmean(rates), 1.0
    for n in changed:
        m, k = x._named.get((c, n), (0, 0))
        p = (m + 2 * usual) / (k + 2)                          # its own rate, leaning on the usual one until it has been seen
        if high:
            p = min(1.0, p + math.sqrt(p * (1 - p) / (k + 2)))
        if n not in named:
            d = x.doubt(c, n)
            p *= min(1.0, 2 * d) if high and d < 1 else d      # doubt.py's own note: read a doubt as about double
        safe *= 1 - p
    return 1 - safe


def run(a):
    seed, world, way, steps = a
    r = random.Random(seed)
    lo, hi, off = WORLDS[world]
    ev = {f"e{i}": r.randint(0, 9) for i in range(30)}
    names = [f"c{i}" for i in range(40)]
    rests = {c: r.sample(list(ev), r.randint(2, 4)) for c in names}
    shown = {c: rests[c] + r.sample([e for e in ev if e not in rests[c]], 4) for c in names}
    named = {c: [d for d in rests[c] if r.random() >= .25] or rests[c][:1] for c in names}
    rule = {c: r.choice(RULES) for c in names}
    cost = {c: math.exp(r.uniform(math.log(lo), math.log(hi))) for c in names}
    told = {c: cost[c] * math.exp(r.uniform(-math.log(off), math.log(off))) for c in names}
    safety = set(names[:4])
    clock, held, seen = Epistemic(), {}, {}
    x, v = CalibratedDoubt(clock, 0), Verifier(remember=way in ("with changes", "carried only"))
    for k, val in ev.items():
        clock.learn(k, val)
    right = lambda c: rule[c]([ev[d] for d in rests[c]])

    def think(c):
        held[c], seen[c] = right(c), {n: ev[n] for n in shown[c]}
        x.conclude(c, held[c], clock.look(*shown[c]), named[c])
        v.verified(c)

    for c in names:
        think(c)
    checks = wrong = loss = unsafe = 0
    for _ in range(steps):
        if r.random() < .2:
            k = r.choice(list(ev))
            ev[k] = r.randint(0, 9)
            clock.learn(k, ev[k])
        c = r.choice(names)
        changed = [n for n in shown[c] if ev[n] != seen[c][n]]
        if not changed or way == "never" and c not in safety:
            go = False
        elif c in safety or way == "anything possible":
            go = True
        elif way == "named only":
            go = any(n in named[c] or x.doubt(c, n) == 1 for n in changed)
        elif way == "perfect knowledge":
            go = held[c] != right(c) and cost[c] > 1
        else:
            risk = estimate(x, c, named[c], changed, way in ("with changes", "high end only"))
            go = risk > .05 if way == "risk over 5%" else v.should_verify(c, risk, told[c], 1.0)
        if go:
            checks += 1
            think(c)
        elif held[c] != right(c):
            wrong, loss, unsafe = wrong + 1, loss + cost[c], unsafe + (c in safety)
    return checks + loss, checks, wrong, loss, unsafe


if __name__ == "__main__":
    practice = "--practice" in sys.argv
    seeds, steps = (range(6), 2000) if practice else (range(1000, 1024), 2000)
    with Pool(4) as p:
        flat = p.map(run, [(s, w, a, steps) for w in WORLDS for a in WAYS for s in seeds], chunksize=4)
    it, rng = iter(flat), random.Random(1)
    R = {(w, a): [next(it) for _ in seeds] for w in WORLDS for a in WAYS}
    for w in WORLDS:
        print(f"\n{w:20}{'total':>8}{'rechecks':>10}{'wrong uses':>12}{'their cost':>12}{'unsafe':>8}   against anything possible")
        for a in WAYS:
            m = [st.fmean(q[i] for q in R[w, a]) for i in range(4)]
            d = [q[0] - b[0] for q, b in zip(R[w, a], R[w, "anything possible"])]
            b = sorted(st.fmean(rng.choices(d, k=len(d))) for _ in range(8000))
            lo, hi = b[100], b[-101]
            print(f"  {a:18}{m[0]:8.0f}{m[1]:10.0f}{m[2]:12.1f}{m[3]:12.0f}{sum(q[4] for q in R[w, a]):8}   {st.fmean(d):+.0f} [{lo:+.0f}, {hi:+.0f}] {'CHEAPER' if hi < 0 else 'DEARER' if lo > 0 else ''}")
