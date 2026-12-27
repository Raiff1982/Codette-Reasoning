"""Epistemic debt: what should a deferred check add up to? Jonathan's debt idea, three versions side by side. (2026-12-27)

  simple adding   the present risk times the cost is added at every use that goes unchecked (Verifier(remember=True), as it is today). Past losses count
  count once      each exposure adds its risk times the cost once, however often the conclusion is used. Exposures known to share a cause count once together
  future only     nothing past counts: (risk now) x (cost) x (uses this check would still protect) against the price of the check. The number of uses is learned as it goes:
                  uses so far for each new exposure or retired conclusion. Shared causes count once here too
Beside them: never check, check at every use, the rule without memory, a timer (best period from the practice seeds), and one that knows the truth (a reference, not possible).

THE WORLD, made up. 30 conclusions, 400 steps, each used at half of the steps and replaced after about 60. Something it may depend on changes now and then; each change has a stated
chance of making the conclusion wrong, and stays wrong until checked. Each use of a wrong conclusion costs its error cost (2, 10 or 50). A check costs 3 and puts it right.
  independent         many separate changes
  repeated            few changes, the same open question met again at every use
  shared, known       a change shows up as five, all right or wrong together, and is labelled as one
  shared, hidden      the same, without the label
  mixed               one or five, labelled
  mixed, understated  the real chances are twice the stated ones
One conclusion in 20 needs a check at every use for safety. No version is asked about those: they are always checked, and it is counted that they were.

THE RULE, committed before the judged runs: seeds 1000 to 1039, the same world for every version. In each world every pair of the three is compared by exact two-sided sign test over
the 40 seeds, p < 0.05/18. A version is recommended if it is not shown worse than another version in any world, and is shown better than each of the other two in at least three. Otherwise
none is. Practice seeds are 100 to 109.
"""
import json
import math
import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from crce.verification import Verifier
from who_redoes import sign

CHECK = 3
#         changes per step, shows up as, cause labelled, real chance / stated
WORLDS = {"independent": (.15, (1,), True, 1), "repeated": (.02, (1,), True, 1), "shared, known": (.06, (5,), True, 1), "shared, hidden": (.06, (5,), False, 1),
          "mixed": (.06, (1, 5), True, 1), "mixed, understated": (.06, (1, 5), True, 2)}
THREE = ["simple adding", "count once", "future only"]


def world(kind, seed, live=30, steps=400):
    """Everything that will happen, fixed before any version is chosen: [(step, conclusion, cost, safety, new exposures [(cause, chance)], wrong now, used, retired)]."""
    rate, sizes, labelled, factor = WORLDS[kind]
    r, out, n = random.Random(f"{kind}/{seed}"), [], 0
    for slot in range(live):
        c, cost, safety = (slot, 0), r.choice((2, 10, 50)), r.random() < .05
        for t in range(steps):
            fresh, breaks = [], False
            if r.random() < rate:
                p, k = r.choice((.02, .05, .1, .3)), r.choice(sizes)
                breaks = r.random() < p * factor
                n += 1
                fresh = [((n, 0 if labelled else i), p) for i in range(k)]
            retired = r.random() < 1 / 60
            out.append((t, c, cost, safety, fresh, breaks, r.random() < .5, retired))
            if retired:
                c, cost, safety = (slot, c[1] + 1), r.choice((2, 10, 50)), r.random() < .05
    return sorted(out, key=lambda e: (e[0], e[1]))


def chance(ps):
    return 1 - math.prod(1 - p for p in ps)


class Policy:
    def __init__(self, way, period=None):
        self.way, self.period = way, period
        self.rule = Verifier(remember=way == "simple adding")
        self.uses = self.ends = 0

    def new(self, causes):
        self.ends += causes

    def wants(self, c, cost, exposures, age):
        """exposures: (cause, chance) since the last check. Nothing here knows whether the conclusion is wrong."""
        self.uses += 1
        w, once = self.way, {}
        for cause, p in exposures:
            once[cause] = max(p, once.get(cause, 0))
        if w in ("no memory", "simple adding"):
            return self.rule.should_verify(c, chance([p for _, p in exposures]), cost, CHECK)
        if w == "count once":
            return sum(once.values()) * cost > CHECK
        if w == "future only":
            return chance(once.values()) * cost * max(1, (self.uses + 1) / (self.ends + 1)) > CHECK
        return {"never": False, "every use": True, "timer": age >= (self.period or 1)}[w]


def run(events, way, period=None):
    """(total cost, checks, wrong uses, safety uses left unchecked)"""
    pol, state = Policy(way, period), {}
    checks = wrong_uses = missed = 0
    total = 0.0
    for t, c, cost, safety, fresh, breaks, used, retired in events:
        s = state.setdefault(c, {"open": [], "wrong": False, "since": 0})
        s["open"] += fresh
        s["wrong"] |= breaks
        pol.new(len({x for x, _ in fresh}))
        if used:
            s["since"] += 1
            go = s["wrong"] and cost > 0 if way == "knows the truth" and not safety else safety or pol.wants(c, cost, s["open"], s["since"])
            if go:
                checks += 1
                total += CHECK
                s.update(open=[], wrong=False, since=0)
                pol.rule.verified(c)
            missed += safety and not go
            wrong_uses += s["wrong"]
            total += cost * s["wrong"]
        if retired:
            pol.new(1)
            pol.rule.verified(c)
            del state[c]
    return total, checks, wrong_uses, missed


def best_period(kind):
    w = [world(kind, s) for s in range(100, 110)]
    return min((1, 2, 3, 5, 8, 12, 20, 35, 60), key=lambda p: sum(run(e, "timer", p)[0] for e in w))


def judge(seeds, say=print):
    out, table = {}, {}
    for kind in WORLDS:
        period = best_period(kind)
        ways = ["never", "every use", "timer", "no memory", *THREE, "knows the truth"]
        got = {w: [] for w in ways}
        for s in seeds:
            e = world(kind, s)
            for w in ways:
                got[w].append(run(e, w, period))
        assert not any(x[3] for v in got.values() for x in v)
        out[kind] = {"period": period, **got}
        n = len(seeds)
        say(f"\n{kind} (timer: every {period} uses)")
        for w in ways:
            v = got[w]
            say(f"  {w:16} cost {sum(x[0] for x in v) / n:7.0f}   checks {sum(x[1] for x in v) / n:6.0f}   wrong uses {sum(x[2] for x in v) / n:6.1f}")
        for i, a in enumerate(THREE):
            for b in THREE[i + 1:]:
                x, y = [v[0] for v in got[a]], [v[0] for v in got[b]]
                l, m, p = sign([q < z for q, z in zip(x, y)], [z < q for q, z in zip(x, y)])
                table[kind, a, b] = 0 if p >= .05 / 18 else 1 if l > m else -1
                say(f"    {a} cheaper than {b} in {l}, dearer in {m}, p={p:.1g}")
    beats = lambda a, b, k: table[k, a, b] if (k, a, b) in table else -table[k, b, a]
    good = [a for a in THREE if all(beats(a, b, k) >= 0 for b in THREE if b != a for k in WORLDS) and all(sum(beats(a, b, k) > 0 for k in WORLDS) >= 3 for b in THREE if b != a)]
    say("\nRECOMMENDED by the rule: " + (", ".join(good) or "none"))
    return out, good


if __name__ == "__main__":
    if "--practice" in sys.argv:
        judge(range(100, 110))
    else:
        out, good = judge(range(1000, 1040))
        Path(__file__).with_name("results").joinpath("debt.json").write_text(json.dumps({"recommended": good, "runs": out}) + "\n")
