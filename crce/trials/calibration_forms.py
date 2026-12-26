"""Jonathan's formula for calibrated doubt, tested as he wrote it (2026-12-26):

  D_calibrated = sigmoid(b + w1*D_estimated + w2*novelty + w3*contradiction_rate + w4*dependency_failure_rate + w5*(1 - evidence_reliability))

against the form in crce/calibration.py, which uses the log-odds of D_estimated and three more features. In this simulation all evidence is reliable, so the
w5 term is zero and is NOT tested. Each is learned twice: from spot checks that try 3 other values, and from thorough ones that try all 9, because
the guess was that shallow checks teach the wrong lesson.

THE RULE, written before the judging runs: learned on the 16 runs used before (60 random things each). Judged once on 12 new runs in each world. "Honest" is as in
adaptive_calibration.py: of the things given under 10%, what it says and what is true within a factor of 1.25. The doubt is only judged here, not used to
steer the rechecks.      python crce/trials/calibration_forms.py
"""
import random
import statistics as st
from multiprocessing import Pool

import calibrated_doubt as cd
from adaptive_calibration import LEARN, WORLDS
from crce.calibration import Calibrator

JUDGE = range(8000, 8012)                                # judged first on 4000 to 4011, with wrong labels; see trials/README.md
HIS = lambda row, d: [d, row[3], row[4], row[6]]        # estimated doubt, novelty, contradiction, dependency failures
OURS = lambda row, d: row


def everything(a):
    seed, world = a
    return cd.run(seed, "accept 5%", check="all", **WORLDS[world])


if __name__ == "__main__":
    with Pool(2) as p:
        jobs = [(s, "same world") for s in LEARN] + [(s, w) for w in WORLDS for s in JUDGE]
        R = p.map(everything, jobs, chunksize=1)
    rng = random.Random(1)
    learn = [x for r in R[:len(LEARN)] for x in rng.sample(r, 60)]
    ways = {"as stated": None}
    for form, f in (("Jonathan's", HIS), ("log-odds", OURS)):
        for depth, col in (("3 values", 1), ("all 9 values", 2)):
            ways[f"{form}, {depth}"] = (f, Calibrator().fit([f(x[0], x[4]) for x in learn], [x[col] for x in learn]))
    print(f"spot checks {len(learn)}: truly matter {sum(x[3] for x in learn)}, caught with 3 values {sum(x[1] for x in learn)}, with all 9 {sum(x[2] for x in learn)}")
    for i, w in enumerate(WORLDS):
        items = [x for r in R[len(LEARN) + i * len(JUDGE):len(LEARN) + (i + 1) * len(JUDGE)] for x in r]
        print(f"\n{w}: {len(items)} things, {100 * st.mean(x[3] for x in items):.1f}% truly matter")
        for name, c in ways.items():
            d = [(x[4] if c is None else c[1](c[0](x[0], x[4])), x[3]) for x in items]
            low = [q for q in d if q[0] < .1]
            says, real = (st.mean(a for a, _ in low), st.mean(b for _, b in low)) if low else (0, 0)
            print(f"  {name:26} under 10%: {len(low):5} things, says {100 * says:4.1f}%, really {100 * real:4.1f}%  {'HONEST' if real and .8 <= says / real <= 1.25 else 'not honest'}   squared error {st.mean((a - b) ** 2 for a, b in d):.4f}")
