"""Does learning from past errors make the doubt honest? Jonathan's proposal: separate runs to learn from and to judge on.

THE RULE, committed before the judging runs were made (2026-12-26). Learn from spot checks in 16 runs (60 random things each, each tested with three other
values; so what it learns from is itself a little incomplete). Then judge once, on 16 new runs, against the truth it never sees:
  honest     of the things it says are under 10% doubt, the average it says and the share that really matter are within a factor of 1.25
  better     its squared error (Brier score) is lower than the uncalibrated doubt's, with the 95% interval over runs all on that side
And in two worlds it did not learn in, because a real one will differ: "less named" (40% unnamed) and "slow answers" (only yes-or-no limits, which rarely
move). Honest there too would be a strong result; if not, it has to be relearned when things change.
    python crce/trials/adaptive_calibration.py
"""
import json
import random
import statistics as st
from multiprocessing import Pool
from pathlib import Path

import calibrated_doubt as cd
from crce.calibration import FEATURES, Calibrator

LEARN, JUDGE = range(2000, 2016), range(7000, 7016)      # judged first on 3000 to 3015, with wrong labels; see trials/README.md
WORLDS = {"same world": {}, "less named": dict(unnamed=.4), "slow answers": dict(rules=("limit",))}


def spot(seed):
    return cd.run(seed, "accept 5%", check=60)


def judge(a):
    seed, world, way, cal = a
    return cd.run(seed, way, calibrator=cal, **WORLDS[world])


if __name__ == "__main__":
    with Pool(4) as p:
        rows = [x for r in p.map(spot, LEARN, chunksize=1) for x in r]
        cal = Calibrator().fit([x for x, _ in rows], [y for _, y in rows])
        print(f"learned from {len(rows)} spot checks, {sum(y for _, y in rows)} of them mattered")
        print("weights:", ", ".join(f"{n} {w:+.2f}" for n, w in zip(FEATURES, cal.weights[1:])))
        jobs = [(s, w, "accept 5%", c) for w in WORLDS for c in (None, cal) for s in JUDGE]
        R = dict(zip([(s, w, c is not None) for s, w, _, c in jobs], p.map(judge, jobs, chunksize=1)))
    rng = random.Random(1)
    for w in WORLDS:
        print(f"\n{w}")
        brier = {}
        for c in (False, True):
            x = [R[s, w, c] for s in JUDGE]
            left = [d for a in x for d in a[3]]
            low = [d for d in left if d[0] < .1]
            says, real = st.mean(d for d, _ in low), st.mean(m for _, m in low)
            brier[c] = [st.mean((d - m) ** 2 for d, m in a[3]) for a in x]
            print(f"  {'calibrated' if c else 'as stated':11} under 10%: says {100 * says:4.1f}%, really {100 * real:4.1f}% ({len(low)} things) {'HONEST' if .8 <= says / max(real, 1e-9) <= 1.25 else 'not honest'}"
                  f" | squared error {st.mean(brier[c]):.4f} | worked out {st.mean(a[0] for a in x):.0f} times, up to date {100 * st.mean(a[1] for a in x):.1f}%")
        d = [b - a for a, b in zip(brier[False], brier[True])]
        b = sorted(st.fmean(rng.choices(d, k=len(d))) for _ in range(4000))
        print(f"  change in squared error {st.mean(d):+.4f} [{b[100]:+.4f}, {b[-101]:+.4f}] {'BETTER' if b[-101] < 0 else 'not shown better'}")
    (Path(__file__).parent / "results" / "adaptive_calibration_corrected.json").write_text(json.dumps(
        {"features": FEATURES, "weights": cal.weights, "mean": cal.mean, "spread": cal.spread, "spot_checks": len(rows)}) + "\n")
