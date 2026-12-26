"""Who should do the arithmetic: Philosophy, Newton, or a calculator? Codette's real voices, new problems. (2026-12-26)

In who_redoes.py half the final answers were wrong even when everything was redone. Looking back at them: with both parts right the end was right 24 of 24 times, and
Philosophy's part was right 25 of 48. So here the "paid out" part is done four ways, on the same facts:
  philosophy              works it out, asked exactly as before
  newton                  works it out, asked exactly as before
  philosophy + calculator writes only the sum; code works it out
  newton + calculator     the same, from Newton
Newton always does the "money in" part. Multi-Perspective then says what is left, seeing the facts and both notes, as before.
The calculator reads numbers, + - * / and brackets and nothing else; it never runs what a voice wrote. A sum it cannot read counts as wrong.

THE RULE, committed before the runs: 36 new problems, 12 from each of three jobs (one job is new). A way "helps" if its FINAL answers are right more often than
Philosophy's by an exact two-sided sign test with p < 0.0167 (three comparisons) and by at least 6 of 36. Between ways that help, a difference counts only at p < 0.05;
otherwise they are reported as not told apart. Problems are drawn separately, so they do not hang together as the earlier steps did.
"""
import ast
import operator
import random
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import who_redoes as W

JOBS = W.JOBS + [
    {"about": "a night class", "facts": [("chairs in the room", 20, 45), ("evenings this month", 3, 8), ("students", 9, 24), ("teachers", 2, 4), ("fee per student per evening in dollars", 6, 18),
     ("hours each teacher works per evening", 2, 5), ("pay per teacher per hour in dollars", 17, 29), ("windows in the room", 2, 9)],
     "in": ((1, 2, 4), "the money that comes in from fees over the month"), "out": ((1, 3, 5, 6), "what the teachers are paid in all over the month")}]
W.JOBS = JOBS
WAYS = ["philosophy", "newton", "philosophy + calculator", "newton + calculator"]
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def product(job, part, f):
    out = 1
    for i in JOBS[job][part][0]:
        out *= f[i]
    return out


def problems(seed=5120, each=12):
    r = random.Random(seed)
    return [(j, tuple(r.randint(lo, hi) for _, lo, hi in JOBS[j]["facts"])) for j in range(len(JOBS)) for _ in range(each)]


def sum_words(job, part, f):
    return (W.listed(job, f) + f"\n\nThis is needed: {JOBS[job][part][1]}. A calculator will work it out, so write only the sum it should do, with the numbers from the facts and "
            "the signs + - * / and brackets.\nReply with one line: \"Sum: \" and the sum.")


def calculate(text):
    """The value of the last sum written, or None. Reads it; never runs it."""
    m = re.findall(r"[Ss]um:\**\s*([^\n=]+)", text)
    if not m or len(m[-1]) > 120:
        return None
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", re.sub(r"[×x✕](?=\s*[\d($])", "*", m[-1])).replace("$", "").replace("÷", "/").strip(" .`*")

    def value(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](value(n.left), value(n.right))
        raise ValueError
    try:
        return float(value(ast.parse(s, mode="eval").body))
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, RecursionError):
        return None


def last_words(job, f, came_in, paid_out):
    return (W.listed(job, f) + f"\n\nWorked out already, {JOBS[job]['in'][1]}:\n{came_in}\n\nWorked out already, {JOBS[job]['out'][1]}:\n{paid_out}"
            + "\n\nHow much money is left after paying them? Reply with only \"Answer: \" and the number.")


def trial(ask, items, say=print):
    rows = [{"job": j, "facts": list(f), "right": product(j, "in", f) - product(j, "out", f), "out right": product(j, "out", f), "ways": {}} for j, f in items]
    for r, (j, f) in zip(rows, items):
        r["in note"] = ask("newton", W.part_words(j, "in", f), 110)
        for w, words in (("newton", W.part_words), ("newton + calculator", sum_words)):
            r["ways"][w] = {"note": ask("newton", words(j, "out", f), 110)}
    say("done newton")
    for r, (j, f) in zip(rows, items):
        for w, words in (("philosophy", W.part_words), ("philosophy + calculator", sum_words)):
            r["ways"][w] = {"note": ask("philosophy", words(j, "out", f), 110)}
    say("done philosophy")
    for r, (j, f) in zip(rows, items):
        for w, d in r["ways"].items():
            if "calculator" in w:
                v = calculate(d["note"])
                d["value"], d["shown"] = v, d["note"] if v is None else f"{d['note'].strip()}\nAnswer: {v:g}"
            else:
                d["value"], d["shown"] = W.number(d["note"]), d["note"]
            d["part right"] = d["value"] == r["out right"]
            d["says"] = ask("multi_perspective", last_words(j, f, r["in note"], d["shown"]), 14)
            d["right"] = W.number(d["says"]) == r["right"]
    return rows


def report(rows, say=print):
    n = len(rows)
    say(f"Newton's money-in part right {sum(W.number(r['in note']) == product(r['job'], 'in', r['facts']) for r in rows)}/{n}")
    get = lambda w, k: [r["ways"][w][k] for r in rows]
    for w in WAYS:
        a, b, p = W.sign(get(w, "right"), get("philosophy", "right"))
        gain = sum(get(w, "right")) - sum(get("philosophy", "right"))
        by = " ".join(f"{sum(r['ways'][w]['part right'] for r in rows if r['job'] == j)}" for j in range(len(JOBS)))
        say(f"{w:24} part right {sum(get(w, 'part right')):2}/{n} (by job {by})  final right {sum(get(w, 'right')):2}/{n}  unreadable {sum(v is None for v in get(w, 'value'))}"
            + ("" if w == "philosophy" else f"  against philosophy {a} to {b}, p={p:.2g} -> {'HELPS' if p < .0167 and gain >= 6 else 'not shown'}"))
    for i, w in enumerate(WAYS[1:]):
        for u in WAYS[2 + i:]:
            a, b, p = W.sign(get(w, "right"), get(u, "right"))
            say(f"   {w} against {u}: {a} to {b}, p={p:.2g}")
