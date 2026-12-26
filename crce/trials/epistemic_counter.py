"""Does "only think again when something changed" save work without leaving conclusions out of date?

30 pieces of evidence, 40 conclusions, each resting on two to four pieces of evidence or earlier conclusions. 300 messages arrive one at a time; 6 in 10 repeat
what was already known. After each message a way of working rechecks some conclusions:
  everything   all 40, every time              timer      all 40, every tenth message
  counter      those crce/epistemic.py calls outdated
  with sweep   the counter, and all 40 every 25th message
"forgotten" is the share of dependencies the counter was never told about. A conclusion is right when it was worked out from the latest
evidence. No model: a recheck here is always done correctly, so this measures work and freshness, not the quality of answers.
    python crce/trials/epistemic_counter.py
"""
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.epistemic import Epistemic


def run(seed, way, forgotten=0.0):
    r = random.Random(seed)
    evidence = {f"e{i}": 0 for i in range(30)}
    rests = {}
    for i in range(40):
        rests[f"c{i}"] = r.sample(list(evidence) + list(rests), r.randint(2, 4))
    r2 = random.Random(seed + 10**6)
    told = {c: [d for d in ds if r2.random() >= forgotten] or ds[:1] for c, ds in rests.items()}
    clock, held, work, right = Epistemic(), {}, 0, []
    for e, v in evidence.items():
        clock.learn(e, v)

    def think(c):                                   # the answer depends on everything it truly rests on
        held[c] = hash(tuple(held[d] if d in rests else evidence[d] for d in rests[c]))
        clock.conclude(c, held[c], clock.look(*told[c]))

    for c in rests:
        think(c)
    for m in range(300):
        e = r.choice(list(evidence))
        evidence[e] += r.random() >= .6
        clock.learn(e, evidence[e])
        for c in rests:                             # in order, so a change travels down
            if way == "everything" or way == "timer" and m % 10 == 9 or way.startswith("counter") and (
                    clock.worth_another_look(c) or way == "counter+sweep" and m % 25 == 24):
                think(c)
                work += 1
        truth = {}
        for c in rests:
            truth[c] = hash(tuple(truth[d] if d in rests else evidence[d] for d in rests[c]))
        right.append(st.mean(held[c] == truth[c] for c in rests))
    return work, st.mean(right)


if __name__ == "__main__":
    print(f"{'way':28}{'rechecks':>10}{'up to date':>12}")
    p = Pool(4)
    for name, way, f in (("everything", "everything", 0), ("timer", "timer", 0), ("counter", "counter", 0),
                         ("counter, 5% forgotten", "counter", .05), ("counter, 10% forgotten", "counter", .1), ("counter, 25% forgotten", "counter", .25),
                         ("with sweep, 5% forgotten", "counter+sweep", .05), ("with sweep, 10% forgotten", "counter+sweep", .1)):
        x = p.starmap(run, [(s, way, f) for s in range(40)])
        print(f"{name:28}{st.mean(a for a, _ in x):10.0f}{100 * st.mean(b for _, b in x):11.1f}%")
