"""When a correction arrives, who should redo their part? Jonathan's verification rule deciding, with Codette's real voices doing the work.

A standing job with eight facts. Newton works out what comes in, Philosophy what is paid out, and each names the facts used. Two facts matter to neither. At every step
one fact, picked at random, is corrected, and Multi-Perspective gives the money left with only room for the answer. The last voice always sees the corrected facts and
which one changed; the ways differ only in whether the notes she is given were redone.
  told only          the notes are the ones from just before this correction
  redo everything    both voices redo their part every time
  what she named     a voice redoes the part if a fact she named has changed since
  the rule           crce/verification.py with both changes: the risk from crce/doubt.py (high end), deferred risks carried. A redo costs 1 and a wrong part 10
(A practice run of 6 steps had Philosophy wrong in 4 of 6 without showing any work, so both voices are now asked for the calculation first.)
The first start of the test was stopped after the notes, before any result was seen: Newton and Multi-Perspective turned out to be wrongly converted (see
adapters/convert_peft_to_gguf.py). It was started again with corrected copies and the same facts, words and rule.
All start with both parts done, and nothing learned. Notes are steady (temperature 0) and depend only on the facts, so they are written once and shared.

THE RULE FOR JUDGING, committed before the test runs (2026-12-26): two jobs, 24 corrections each, 48 in all. The rule "works" if all three hold: it is right more
often than told only (exact two-sided sign test on the steps where one of them is right, p < 0.05); it is right on at most 2 fewer steps than redo everything; and it
redoes at least 25% fewer parts than redo everything. "What she named" is reported beside it. The steps of one job hang together, so the test is a little too sure.
"""
import random
import re
import sys
from math import comb
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from crce.doubt import CalibratedDoubt
from crce.epistemic import Epistemic
from crce.verification import Verifier
from worth_verifying import estimate

JOBS = [
    {"about": "a candle stall", "facts": [("boxes packed", 6, 15), ("helpers", 2, 5), ("candles in each box", 8, 19), ("visitors yesterday", 40, 90), ("price of a candle in dollars", 3, 8),
     ("hours each helper works", 3, 8), ("age of the stall in years", 2, 30), ("pay per helper per hour in dollars", 9, 16)],
     "in": ((0, 2, 4), "the money that comes in if every packed candle is sold"), "out": ((1, 5, 7), "what the helpers are paid in all")},
    {"about": "a boat trip", "facts": [("length of the boat in meters", 8, 25), ("crew members", 2, 6), ("trips today", 3, 7), ("hours each crew member works", 4, 9), ("passengers on each trip", 11, 28),
     ("pay per crew member per hour in dollars", 11, 19), ("ticket price in dollars", 12, 25), ("boats in the harbor", 20, 60)],
     "in": ((2, 4, 6), "the money that comes in from tickets, with every trip carrying that many passengers"), "out": ((1, 3, 5), "what the crew is paid in all")},
]
PARTS = {"in": "newton", "out": "philosophy"}
WAYS = ["told only", "redo everything", "what she named", "the rule"]


def stream(job, seed, steps):
    r, facts = random.Random(seed), [None] * 8
    for i, (_, lo, hi) in enumerate(JOBS[job]["facts"]):
        facts[i] = r.randint(lo, hi)
    out = [(tuple(facts), None)]
    for _ in range(steps):
        i = r.randrange(8)
        _, lo, hi = JOBS[job]["facts"][i]
        old, facts[i] = facts[i], r.choice([x for x in range(lo, hi + 1) if x != facts[i]])
        out.append((tuple(facts), (i, old)))
    return out


def listed(job, facts):
    return f"Facts about {JOBS[job]['about']}:\n" + "\n".join(f"{i + 1}. {n}: {v}" for i, ((n, _, _), v) in enumerate(zip(JOBS[job]["facts"], facts)))


def part_words(job, part, facts):
    return listed(job, facts) + f"\n\nWork out only this: {JOBS[job][part][1]}. Write out the calculation first, briefly.\nEnd with two lines: \"Facts used: \" and the numbers of the facts you used, then \"Answer: \" and the number."


def last_words(job, facts, change, notes):
    i, old = change
    return (listed(job, facts) + f"\n\nJust corrected: fact {i + 1}, {JOBS[job]['facts'][i][0]}, is {facts[i]}, not {old}.\n\n"
            + "\n\n".join(f"{PARTS[p].title()} worked out {JOBS[job][p][1]}:\n{notes[p]}" for p in PARTS)
            + "\n\nHow much money is left after paying them? Reply with only \"Answer: \" and the number.")


def truth(job, facts, part=None):
    a, b = ([facts[i] for i in JOBS[job][p][0]] for p in PARTS)
    a, b = a[0] * a[1] * a[2], b[0] * b[1] * b[2]
    return a - b if part is None else a if part == "in" else b


def number(x):
    m = re.findall(r"[Aa]nswer:\**\s*\$?\s*(-?\$?[\d,]*\d(?:\.\d+)?)", x) or re.findall(r"^\s*\$?(-?[\d,]*\d(?:\.\d+)?)\.?\s*$", x)
    return float(re.sub(r"[$,]", "", m[-1])) if m else None


def used(x):
    """The facts a voice names. None readable: all of them, the careful reading."""
    m = re.findall(r"[Ff]acts? used:\**\s*([^\n]*)", x)
    got = {int(n) - 1 for n in re.findall(r"\b[1-8]\b", m[-1])} if m else set()
    return got or set(range(8))


def plan(way, facts, notes):
    """Which step's note each part is at, step by step, and how many parts were redone. notes[part][step] is the note written from that step's facts."""
    clock, x, v = Epistemic(), CalibratedDoubt(Epistemic(), 0), Verifier(remember=True)
    x = CalibratedDoubt(clock, 0)
    for i, f in enumerate(facts[0]):
        clock.learn(f"f{i}", f)
    at, redone, out = {}, 0, []

    def do(p, t):
        n = notes[p][t]
        at[p] = t
        value = number(n)
        x.conclude(p, n if value is None else value, clock.look(*[f"f{i}" for i in range(8)]), {f"f{i}" for i in used(n)})
        v.verified(p)

    for p in PARTS:
        do(p, 0)
    for t in range(1, len(facts)):
        for i, f in enumerate(facts[t]):
            clock.learn(f"f{i}", f)
        for p in PARTS:
            named = {f"f{i}" for i in used(notes[p][at[p]])}
            changed = [f"f{i}" for i in range(8) if facts[t][i] != facts[at[p]][i]]
            if way == "told only":
                go = False
            elif way == "redo everything":
                go = True
            elif way == "what she named":
                go = bool(named & set(changed))
            else:
                go = bool(changed) and v.should_verify(p, estimate(x, p, named, changed, True), 10, 1)
            if go:
                do(p, t)
                redone += 1
        out.append(dict(at) if way != "told only" else {p: t - 1 for p in PARTS})
    return out, redone


def sign(a, b):
    a, b = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    n = a + b
    return a, b, min(1, 2 * sum(comb(n, i) for i in range(max(a, b), n + 1)) / 2 ** n) if n else 1.0


def trial(ask, seeds, steps, say=print):
    """ask(voice, words, length) -> reply. Every voice does all its work in one go, so there are few changes of voice."""
    runs = [(j, stream(j, s, steps)) for j, s in seeds]
    facts = [[f for f, _ in st] for _, st in runs]
    notes = [{p: [] for p in PARTS} for _ in runs]
    for p, voice in PARTS.items():
        for k, (j, _) in enumerate(runs):
            notes[k][p] = [ask(voice, part_words(j, p, f), 110) for f in facts[k]]
        say("done", voice)
    rows, redone, cache = [], {w: 0 for w in WAYS}, {}
    for k, (j, st) in enumerate(runs):
        plans = {}
        for w in WAYS:
            plans[w], n = plan(w, facts[k], notes[k])
            redone[w] += n
        for t in range(1, steps + 1):
            f, change = st[t]
            row = {"job": j, "step": t, "changed": change[0] + 1, "right": truth(j, f), "notes": {p: notes[k][p][t] for p in PARTS},
                   "notes right": {p: number(notes[k][p][t]) == truth(j, f, p) for p in PARTS}, "ways": {}}
            for w in WAYS:
                at = plans[w][t - 1]
                words = last_words(j, f, change, {p: notes[k][p][at[p]] for p in PARTS})
                if words not in cache:
                    cache[words] = ask("multi_perspective", words, 14)
                got = cache[words]
                row["ways"][w] = {"notes from": at, "says": got, "right": number(got) == row["right"]}
            rows.append(row)
        say("done job", j)
    return rows, redone


def report(rows, redone):
    ok = {w: [r["ways"][w]["right"] for r in rows] for w in WAYS}
    n = len(rows)
    print(f"notes right when redone: " + ", ".join(f"{PARTS[p]} {sum(r['notes right'][p] for r in rows)}/{n}" for p in PARTS))
    for w in WAYS:
        print(f"  {w:16} right {sum(ok[w]):3} of {n}   parts redone {redone[w]:3} of {2 * n}   unreadable {sum(number(r['ways'][w]['says']) is None for r in rows)}")
    a, b, p = sign(ok["the rule"], ok["told only"])
    tests = [a > b and p < .05, sum(ok["the rule"]) >= sum(ok["redo everything"]) - 2, redone["the rule"] <= .75 * redone["redo everything"]]
    print(f"the rule against told only: right alone {a}, wrong alone {b}, p={p:.2g} | the three tests: {tests} -> {'WORKS' if all(tests) else 'DOES NOT PASS'}")


if __name__ == "__main__":                       # a dry run with stand-in voices that never slip, but copy the notes as they are
    def ask(voice, words, length):
        if voice == "multi_perspective":
            a, b = [float(q) for q in re.findall(r"Answer: (-?[\d.]+)", words)[:2]]
            return f"Answer: {a - b:g}"
        j = 0 if "candle" in words else 1
        f = [int(q) for q in re.findall(r"^\d\. .*: (\d+)$", words, re.M)]
        p = "in" if voice == "newton" else "out"
        return f"Facts used: {', '.join(str(i + 1) for i in JOBS[j][p][0])}\nAnswer: {truth(j, f, p)}"
    report(*trial(ask, [(0, 1), (1, 2)], 24, say=lambda *a: None))
