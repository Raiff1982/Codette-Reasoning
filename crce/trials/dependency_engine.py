"""Can the Epistemic Dependency Engine make up for dependencies nobody named?

30 pieces of evidence, 40 conclusions. Each truly rests on two to four things, but was also shown four that do not matter. A quarter of the things it truly rests on
are left out when it says what it rests on. A conclusion is a sum, the largest value, or whether the sum passes a limit, so for some a change often makes no
difference. 300 messages, 6 in 10 with nothing new. Ways of working:
  named            recheck when something named changed
  named + doubt    also when something shown, unnamed and untested changed
  named + test     test each unnamed thing once at the start, with one other value, and add what matters
  all shown        treat everything shown as a dependency
"asked" counts every time a conclusion had to be worked out, tests included. No model: the working out is always right, and everything it rests on was
shown. With a real model neither is certain.      python crce/trials/dependency_engine.py
"""
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.dependencies import Dependencies
from crce.epistemic import Epistemic

RULES = [sum, max, lambda v: int(sum(v) > 4.5 * len(v))]


def run(seed, way, messages=300):
    r = random.Random(seed)
    evidence = {f"e{i}": r.randint(0, 9) for i in range(30)}
    rests, shown, named, rule = {}, {}, {}, {}
    for i in range(40):
        c, pool = f"c{i}", list(evidence) + list(rests)
        rests[c] = r.sample(pool, r.randint(2, 4))
        shown[c] = rests[c] + r.sample([p for p in pool if p not in rests[c]], 4)
        named[c] = [d for d in rests[c] if r.random() >= .25] or rests[c][:1]
        rule[c] = r.choice(RULES)
    if way == "all shown":
        named = shown
    clock = Epistemic()
    e, held, asked, right = Dependencies(clock), {}, 0, []
    for k, v in evidence.items():
        clock.learn(k, v)
    work = lambda c, v: rule[c]([v[d] for d in rests[c]])

    def think(c):
        nonlocal asked
        asked += 1
        held[c] = work(c, {**evidence, **held})
        e.conclude(c, held[c], clock.look(*named[c]), shown=clock.look(*shown[c]) if way in ("named + doubt", "named + test") else None)

    for c in rests:
        think(c)
        if way == "named + test":
            def answer(v, c=c):
                nonlocal asked
                asked += 1
                return work(c, v)
            found = e.trace(c, answer, {d: [r.choice([x for x in range(10) if x != clock.get(d)])] for d in shown[c]})
            named[c] = named[c] + list(found)
            shown[c] = named[c]
            e.conclude(c, held[c], clock.look(*named[c]))
    for _ in range(messages):
        k = r.choice(list(evidence))
        if r.random() >= .6:
            evidence[k] = r.randint(0, 9)
        for c in rests if clock.learn(k, evidence[k]) else ():       # nothing new, nothing to look at
            if e.recheck(c):
                think(c)
        truth = dict(evidence)
        for c in rests:
            truth[c] = work(c, truth)
        right.append(st.mean(held[c] == truth[c] for c in rests))
    return asked, st.mean(right), e.missed()


if __name__ == "__main__":
    print(f"{'way':18}{'asked':>8}{'up to date':>12}")
    with Pool(4) as p:
        for way in ("named", "named + doubt", "named + test", "all shown"):
            x = p.starmap(run, [(s, way) for s in range(24)], chunksize=1)
            print(f"{way:18}{st.mean(a for a, _, _ in x):8.0f}{100 * st.mean(b for _, b, _ in x):11.1f}%"
                  + (f"   unnamed things that mattered when tested: {100 * st.mean(m[0] for _, _, m in x):.0f}%" if x[0][2] else ""))
