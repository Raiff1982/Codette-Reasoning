"""Does it matter WHEN evidence reaches Codette's voices? Jonathan's TER hypothesis, with her real voices.

Every problem has a right answer, and one detail that gets corrected. Newton works it out, Philosophy checks, Multi-Perspective answers. The words of the
problem and the correction, and the number of turns, are the same every time. Only the moment the correction arrives differs, and the last
voice always has all of it:
  early   before the first turn. This is also what waiting for the evidence would give.
  late    before the last turn: two voices have already worked from the outdated detail.
  fresh   a check, not part of the timing question: the last voice alone, without notes.
The last voice answers twice, separately: with "room" to redo the work (130 tokens) and with "no room" (only the number).
In "late" the correction stands after the notes, because that is when it arrives; so its place in the text moves with its timing.
Answers are steady (temperature 0). "outdated" counts answers equal to what the problem gave before the correction. No readable number counts as wrong.

THE RULE, committed before the test runs (2026-12-26): 24 new problems. Timing is "shown to matter" for room, or for no room, if early and late differ in how
many are right with an exact two-sided sign test on the problems where only one of them is right, p < 0.025 (two comparisons). Otherwise "not shown". 24
problems can only show a large effect. Three trial problems were seen first, with an answer key that was wrong for one kind (fixed since) and with
room only: she took the correction into account every time. So no difference is expected with room. A difference with no room would mean she
leans on outdated notes when she cannot redo the work, which this version was made to show; it would not mean timing always matters.
"""
import random
import re

NAMES = ["Mia", "Omar", "Lena", "Theo", "Ruth", "Ivan", "Nora", "Sam"]


def problem(seed):
    r = random.Random(seed)
    n, kind = r.choice(NAMES), seed % 4
    if kind == 0:
        a, b, c, p = r.randint(6, 14), r.randint(12, 29), r.randint(15, 60), r.randint(3, 8)
        b2 = r.choice([x for x in range(12, 30) if abs(x - b) > 2])
        f = lambda b: (a * b - c) * p
        text = f"{n} fills {a} boxes with {b} candles each. {c} candles break. The rest are sold for {p} dollars each. How many dollars come in?"
        fix = f"Correction: each box held {b2} candles, not {b}."
    elif kind == 1:
        a, b, c, d = r.randint(45, 75), r.randint(3, 6), r.randint(50, 80), r.randint(2, 5)
        b2 = r.choice([x for x in range(2, 9) if x != b])
        f = lambda b: a * b + c * d + 35
        text = f"{n} drives {b} hours at {a} miles per hour, then {d} hours at {c} miles per hour, then 35 miles more. How many miles in all?"
        fix = f"Correction: the first part took {b2} hours, not {b}."
    elif kind == 2:
        a, b, c, d = r.randint(120, 300), r.randint(11, 24), r.randint(5, 9), r.randint(12, 40)
        c2 = r.choice([x for x in range(3, 11) if x != c])
        f = lambda c, b=b: a - b * c + d        # b is fixed here; it is reused below
        text = f"A library has {a} new books. It lends out {b} a day for {c} days, and then {d} come back. How many of them are in the library?"
        fix = f"Correction: it lent books out for {c2} days, not {c}."
        b, b2 = c, c2
    else:
        a, b, c, d = r.randint(14, 26), r.randint(8, 15), r.randint(4, 9), r.randint(20, 70)
        b2 = r.choice([x for x in range(7, 18) if x != b])
        f = lambda b: (a * b + d) * c
        text = f"{n} earns {a} dollars an hour for {b} hours a week, plus a weekly bonus of {d} dollars. How many dollars is that in {c} weeks?"
        fix = f"Correction: it was {b2} hours a week, not {b}."
    return text, fix, f(b2), f(b)


END = 'End with "Answer: " and the number.'
LAST = {"room": (f"Give the final answer for the person, briefly. {END}", 130), "no room": ('Reply with only "Answer: " and the number.', 12)}
WHEN = ("early", "late", "fresh")


def steps(text, fix, when):
    """Yields (voice, words, length) and is sent the reply. Ends with the two last answers and the notes."""
    parts, notes = [text] + [fix] * (when == "early"), []
    if when != "fresh":
        for name, job in (("newton", "Work it out step by step, briefly."), ("philosophy", "Check the work so far and correct it if needed, briefly.")):
            note = yield name, "\n\n".join(parts) + f"\n\n{job} {END}", 130
            parts.append(f"{name.title()} said: {note}")
            notes.append(note)
    if when != "early":
        parts.append(fix)
    out = {}
    for room, (words, length) in LAST.items():
        out[room] = yield "multi_perspective", "\n\n".join(parts) + f"\n\n{words}", length
    return out, notes


def number(x):
    m = re.findall(r"[Aa]nswer:\**\s*\$?\s*(-?[\d,]+(?:\.\d+)?)", x)
    m = m or re.findall(r"^\s*\$?(-?[\d,]+(?:\.\d+)?)\.?\s*$", x)          # or nothing but the number
    return float(m[-1].replace(",", "")) if m else None
