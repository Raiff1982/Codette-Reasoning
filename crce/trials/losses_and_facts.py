"""Two repairs, tried separately: telling a loss from a gain, and choosing which facts belong. Codette's real voices, new problems. (2026-12-27)

After who_does_the_math.py: with both parts right she got 43 of 43 gains and 0 of 19 losses, and with a calculator 15 of Philosophy's 36 sums had facts that do not belong.
The boat job is reworded ("hours each crew member works today, in all"), because the old words could fairly be read as hours on each trip.

LOSSES: Multi-Perspective gets both amounts already right, so only the last step is tested. 48 problems, 8 losses and 8 gains from each job. Three wordings:
  now          "How much money is left after paying them?", only the answer
  room         the same question, with room to work first
  which first  the same room, first saying which amount is larger and whether money is left or they are short
A repair works if it is right on more of the 24 losses than "now" by an exact two-sided sign test with p < 0.025 and by at least 6, and is right on at most 2 fewer of the
24 gains. "Which first" counts as better than room alone only at p < 0.05 on the losses. A loss is right as -N, or as N with words that say it is short or a loss.

FACTS: the "paid out" sum, worked out by a calculator, 36 problems, from Philosophy and from Newton:
  sum only     as in who_does_the_math.py
  why first    one short line for each fact that belongs, saying why, then the sum
"Why first" works for a voice if more sums are right by a sign test with p < 0.025 and by at least 6 of 36. Philosophy working it out alone is reported beside it.
Rules committed before the runs.
"""
import copy
import random
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import who_does_the_math as D
import who_redoes as W

JOBS = copy.deepcopy(D.JOBS)
JOBS[1]["facts"][3] = ("hours each crew member works today, in all", 4, 9)
END = {"now": "How much money is left after paying them? Reply with only \"Answer: \" and the number.",
       "room": "How much money is left after paying them? Work it out briefly first. End with one line: \"Answer: \" and the number.",
       "which first": "How much money is left after paying them? First say which is larger, what came in or what was paid out, and so whether money is left or they are short. "
                      "Then work it out briefly. End with one line: \"Answer: \" and the number, with a minus sign if they are short."}
WHY = ("A calculator will work it out, so write only the sum it should do. Some facts do not belong in it.\nFirst write one short line for each fact that does belong, saying why. "
       "Then end with one line: \"Sum: \" and the sum, with the numbers from the facts and the signs + - * / and brackets.")


def use():
    W.JOBS = D.JOBS = JOBS                                 # the shared helpers read the jobs from there


def left(job, f):
    return D.product(job, "in", f) - D.product(job, "out", f)


def draw(r, job):
    return tuple(r.randint(lo, hi) for _, lo, hi in JOBS[job]["facts"])


def loss_problems(seed=6611, each=8):
    use()
    r, out = random.Random(seed), []
    for j in range(len(JOBS)):
        need = {True: each, False: each}
        while any(need.values()):
            f = draw(r, j)
            v = left(j, f)
            if v and need[v < 0]:
                need[v < 0] -= 1
                out.append((j, f))
    return out


def fact_problems(seed=6612, each=12):
    use()
    r = random.Random(seed)
    return [(j, draw(r, j)) for j in range(len(JOBS)) for _ in range(each)]


def loss_words(job, f, way):
    return D.last_words(job, f, f"Answer: {D.product(job, 'in', f)}", f"Answer: {D.product(job, 'out', f)}").rsplit("\n\n", 1)[0] + "\n\n" + END[way]


def why_words(job, f):
    return W.listed(job, f) + f"\n\nThis is needed: {JOBS[job]['out'][1]}. {WHY}"


def said(text):
    """The amount she ends on; a loss given in words counts as a loss."""
    v = W.number(text)
    if v is None:
        return None
    # Corrected 2026-12-27, after the first run: only what follows the last "Answer:" counts. "$1008 - $180 = $828. Answer: $828" on one line was read as -828.
    end = re.split(r"[Aa]nswer:", text)[-1].strip().split("\n")[0]
    minus = re.search(r"[-−–]\s*\$?\s*\d|\bshort\b|\bloss\b|\blost\b|\bowe", end, re.I)
    return -abs(v) if minus and not re.search(r"\bnot short\b|\bno loss\b", end, re.I) else v


def losses(ask, items, say=print):
    use()
    rows = [{"job": j, "facts": list(f), "right": left(j, f), "says": {}} for j, f in items]
    for w in END:
        for r, (j, f) in zip(rows, items):
            r["says"][w] = ask("multi_perspective", loss_words(j, f, w), 14 if w == "now" else 130)
        say("losses done", w)
    return rows


def facts(ask, items, say=print):
    use()
    rows = [{"job": j, "facts": list(f), "right": D.product(j, "out", f), "says": {}} for j, f in items]
    for v in ("philosophy", "newton"):
        for r, (j, f) in zip(rows, items):
            r["says"][v + ", sum only"] = ask(v, D.sum_words(j, "out", f), 110)
            r["says"][v + ", why first"] = ask(v, why_words(j, f), 190)
            if v == "philosophy":
                r["says"]["philosophy, alone"] = ask(v, W.part_words(j, "out", f), 110)
        say("facts done", v)
    return rows


def report(L, F, say=print):
    ok = {w: [said(r["says"][w]) == r["right"] for r in L] for w in END}
    down = [i for i, r in enumerate(L) if r["right"] < 0]
    up = [i for i, r in enumerate(L) if r["right"] > 0]
    n = {w: (sum(ok[w][i] for i in down), sum(ok[w][i] for i in up)) for w in END}
    for w in END:
        a, b, p = W.sign([ok[w][i] for i in down], [ok["now"][i] for i in down])
        works = p < .025 and n[w][0] - n["now"][0] >= 6 and n["now"][1] - n[w][1] <= 2
        say(f"LOSSES {w:12} losses right {n[w][0]}/{len(down)}  gains right {n[w][1]}/{len(up)}  unreadable {sum(said(r['says'][w]) is None for r in L)}" + ("" if w == "now" else f"  {a} to {b}, p={p:.2g} -> {'WORKS' if works else 'not shown'}"))
    a, b, p = W.sign([ok["which first"][i] for i in down], [ok["room"][i] for i in down])
    say(f"LOSSES which first against room alone: {a} to {b}, p={p:.2g}")
    val = {k: [(W.number if "alone" in k else D.calculate)(r["says"][k]) for r in F] for k in F[0]["says"]}
    hit = {k: [v == r["right"] for v, r in zip(val[k], F)] for k in val}
    for k in val:
        say(f"FACTS {k:24} right {sum(hit[k])}/{len(F)} (by job {' '.join(str(sum(h for h, r in zip(hit[k], F) if r['job'] == j)) for j in range(len(JOBS)))})  unreadable {sum(v is None for v in val[k])}")
    for v in ("philosophy", "newton"):
        x, y = hit[v + ", why first"], hit[v + ", sum only"]
        a, b, p = W.sign(x, y)
        say(f"FACTS {v}: why first against sum only {a} to {b}, p={p:.2g} -> {'WORKS' if p < .025 and sum(x) - sum(y) >= 6 else 'not shown'}")
