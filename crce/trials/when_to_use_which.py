"""Does the best way of taking turns depend on the task? Jonathan's idea: choose between them instead of settling on one.

His simulated task, with the information it needs arriving early, in the middle (as in his experiment) or late. Same 40-turn budget and
8 seconds for everyone; only theta, beta and gamma take turns; rhythms start at random phases. paced = plain turn-taking with a pause
between turns, the simple rival a rhythm has to beat. No model, so this says nothing about answers.   python crce/trials/when_to_use_which.py
"""
import math
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crce.rhythm import DOMAINS, TAU, Controller, Mode, State
from experiments.ablation import CAP, DT, HORIZON, SERVICE

ARRIVES = {"early": (0, 1), "middle": (.1, 3), "late": (3.5, 6.5)}
ARMS, N, TURN = ["plain", "paced", "adaptive", "coupled"], 400, ("theta", "beta", "gamma")
PACE = round(HORIZON / CAP / DT)     # spreads the turn budget over the whole time allowed


def trial(a):
    when, arm, seed = a
    rng = random.Random(seed)
    at = {d: rng.uniform(*ARRIVES[when]) for d in ("theta", "beta")}
    s = State(*[rng.random() for _ in range(4)])
    ctl = Controller(Mode(arm)) if arm in ("adaptive", "coupled") else None
    if ctl:
        pr = random.Random(seed + 10**6)
        ctl.phases = [pr.uniform(0, TAU) for _ in range(5)]
    got, act, starts, k, last = set(), None, 0, 0, -10**9
    for step in range(1, int(HORIZON / DT) + 1):
        if act and act[0] <= step:
            _, d, ok = act
            act = None
            if d == "gamma":
                return step * DT, starts
            if ok:
                got.add(d)
        if ctl:
            due = [d for d in sorted(ctl.step(s, DT).due, key=lambda d: (DOMAINS.index(d) - starts) % 5) if d in TURN]
        elif act is None and (arm == "plain" or step - last >= PACE):
            due, k = [TURN[k % 3]], k + 1
            if due == ["gamma"] and not {"theta", "beta"} <= got:     # not ready to combine: ask theta instead
                due, k = [TURN[0]], k + 1
        else:
            due = []
        for d in due:
            if act or starts >= CAP or (d == "gamma" and not {"theta", "beta"} <= got):
                continue
            starts, last, act = starts + 1, step, (step + SERVICE, d, d == "gamma" or step * DT >= at[d])
    return None, starts


if __name__ == "__main__":
    jobs = [(w, a, s) for w in ARRIVES for a in ARMS for s in range(N)]
    with Pool(4) as p:
        R = dict(zip(jobs, p.map(trial, jobs, chunksize=50)))
    cost = lambda w, a, s: R[w, a, s][0] if R[w, a, s][0] is not None else HORIZON
    print(f"{'information arrives':20}" + "".join(f"{a:>22}" for a in ARMS))
    for w in ARRIVES:
        print(f"{w:20}" + "".join(f"{100 * st.mean(R[w, a, s][0] is not None for s in range(N)):8.1f}% {st.mean(cost(w, a, s) for s in range(N)):5.2f}s {st.mean(R[w, a, s][1] for s in range(N)):4.0f}t" for a in ARMS))
    every = [(w, s) for w in ARRIVES for s in range(N)]
    print("\nAverage time over all three kinds (not finishing counts as 8 s):")
    for a in ARMS:
        print(f"  always {a:9} {st.mean(cost(w, a, s) for w, s in every):.2f}")
    for name, pool in (("plain, adaptive, coupled", ["plain", "adaptive", "coupled"]), ("plain, paced", ["plain", "paced"]), ("all four", ARMS)):
        pick = {w: min(pool, key=lambda a: st.mean(cost(w, a, s) for s in range(N // 2))) for w in ARRIVES}      # chosen on one half
        test = st.mean(cost(w, pick[w], s) for w in ARRIVES for s in range(N // 2, N))                             # measured on the other
        print(f"  choose by kind of task, from {name}: {test:.2f}   {pick}")
