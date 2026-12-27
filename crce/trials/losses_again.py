"""Telling a loss from a gain, run again fairly. (2026-12-27)

The first run (losses_and_facts.py) was spoiled in two ways by the assistant: the reader took the minus sign out of "$1008 - $180 = $828. Answer: $828", and 130 tokens cut 25 of 96 worked
answers off. Read correctly, room to work got 13 losses and 19 gains of 24 each, against 0 and 22 with only the answer; "which is larger" first got 14 and 13, and often said it
the wrong way round. So that wording is dropped, and the simplest repair is tried again:
  now          only the answer, as today
  room         room to work first, 320 tokens
  room, minus  the same, plus "Use a minus sign if they are short."
48 new problems (seed 6613), 8 losses and 8 gains from each job. Both amounts are given, already right.

THE RULE, committed before the run: a wording works if it is right on more of the 24 losses than "now" by an exact two-sided sign test, p < 0.025, and by at least 6, and is right on at
most 2 fewer of the 24 gains. "Room, minus" is preferred to room alone only at p < 0.05 over all 48. Answers without an "Answer:" number count as wrong.
"""
import losses_and_facts as L

WAYS = {"now": L.END["now"], "room": L.END["room"], "room, minus": L.END["room"] + " Use a minus sign if they are short."}


def words(job, f, way):
    return L.loss_words(job, f, "now")[:-len(L.END["now"])] + WAYS[way]


def trial(ask, say=print, each=8):
    rows = [{"job": j, "facts": list(f), "right": L.left(j, f), "says": {}} for j, f in L.loss_problems(seed=6613, each=each)]
    for w in WAYS:
        for r in rows:
            r["says"][w] = ask("multi_perspective", words(r["job"], r["facts"], w), 14 if w == "now" else 320)
        say("done", w)
    return rows


def report(rows, say=print):
    ok = {w: [L.said(r["says"][w]) == r["right"] and "nswer:" in r["says"][w] for r in rows] for w in WAYS}
    part = lambda w, loss: [o for o, r in zip(ok[w], rows) if (r["right"] < 0) == loss]
    for w in WAYS:
        a, b, p = L.W.sign(part(w, True), part("now", True))
        x, y = sum(part(w, True)), sum(part(w, False))
        works = p < .025 and x - sum(part("now", True)) >= 6 and sum(part("now", False)) - y <= 2
        say(f"{w:12} losses right {x}/{len(part(w, True))}  gains right {y}/{len(part(w, False))}  no answer {sum('nswer:' not in r['says'][w] for r in rows)}" + ("" if w == "now" else f"  losses {a} to {b}, p={p:.2g} -> {'WORKS' if works else 'not shown'}"))
    a, b, p = L.W.sign(ok["room, minus"], ok["room"])
    say(f"room, minus against room, all problems: {a} to {b}, p={p:.2g}")
