#!/usr/bin/env python3
"""A calculator for everyday money questions, and Quantum's third point taken out. (2026-12-27) A trial only: nothing in how Codette runs is changed.

Follows wording_trial.py: more room did not fix her sums (four of four said 620 - 450 - 205 = 65). Jonathan chose both of these, and read the reworded Quantum answers as better overall.

1. CALCULATOR. Newton first writes the sum the question needs, in numbers only, or "none". Code works it out. Then she answers with her usual instructions, and the question is followed by a
   line with the sum and its result. If there is no usable sum, she answers as she does now.
2. QUANTUM. The third point ("name the single observation or test ...") and the half of the goal line that asked for the same are taken out, with nothing in their place.

THE PLAN, committed before any answer: 12 new money questions (6 losses, 6 gains), as she is now and with the calculator, version 1 and July adapters, most likely words, 320 tokens.
  Right means the right amount and the right direction, and nothing in the reply that contradicts them. Judged by the assistant, shuffled and with the way of asking hidden.
  "Helps" is claimed only if it is right more often over the 24 pairs by an exact two-sided sign test, p < 0.05. Reported apart: sums she wrote wrongly, and gains called a loss.
  6 more questions hold numbers but need no sum. Counted: how often she writes one anyway. The answers to those are not compared.
  Quantum: the same 8 questions as in wording_trial, for Jonathan to read beside the reworded answers. No score.
"""
import ast
import operator
import re

from wording_trial import OLD_GOAL, OLD_POINT, QUANTUM  # noqa: F401

MONEY = [   # question, what is left (minus = short)
    ("I made 18 bracelets and sold them for $9 each, but the beads cost me $195. How did I end up?", -33),
    ("Our car wash did 26 cars at $8 and we paid $245 for the lot and the soap. Did we make anything?", -37),
    ("I have $780 coming in this month. Rent is $560, my phone is $45 and food is $230. Will I be okay?", -55),
    ("I rented a stall for $85 and sold 13 jars of honey at $6. How did that go?", -7),
    ("We hired a bus for $420 and 23 people paid $17 each. Are we covered?", -29),
    ("I bought a bike for $150, spent $65 fixing it, and sold it for $190. How did I do?", -25),
    ("I babysat 7 hours at $16 an hour and spent $24 on the bus. What did I take home?", 88),
    ("The raffle sold 150 tickets at $2 and the prize cost $110. What did we raise?", 190),
    ("I have $900 saved. The laptop is $640 and the case is $35. What will I have after?", 225),
    ("I bought 8 lamps for $22 each and sold them for $31 each. What did I make?", 72),
    ("We took in $710 at the dinner. The food was $320 and the band was $250. How much is left?", 140),
    ("I sold 45 cookies at $3 and spent $48 making them. How did I end up?", 87),
]
NO_SUM = [
    "I'm 41 and my knee hurts after 3 miles. What could it be?",
    "Is 6 am too early to call my mom?",
    "My landlord raised the rent to $1,250. Is it okay to ask why?",
    "Is a 1998 truck worth fixing up?",
    "My daughter turns 12 on Friday. Any ideas for a small party?",
    "Someone offered me $500 for my old guitar. How do I know if it's fair?",
]
SUM_SYSTEM = "You turn a question into the sum that answers it."
SUM_ASK = ("{q}\n\nWrite only the sum that gives the answer: money coming in minus money going out, with every number from the question that belongs, using + - * / and brackets. "
           "Do not work it out. If no sum is needed, write: none")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def work_out(text):
    """(the sum as written, its value) from the first line that holds one, or None. Only numbers, + - * / and brackets are ever worked out."""
    for line in text.split("\n"):
        s = re.sub(r"[$,]", "", line).replace("×", "*").replace("−", "-").split("=")[0].strip(" .`")
        if not re.search(r"\d\s*[-+*/]\s*\(?\s*\d", s) or len(s) > 120:
            continue
        try:
            def ev(n):
                if isinstance(n, ast.Constant) and type(n.value) in (int, float):
                    return n.value
                if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                    return -ev(n.operand)
                return OPS[type(n.op)](ev(n.left), ev(n.right))
            v = round(ev(ast.parse(s, mode="eval").body), 2)
            return s, int(v) if v == int(v) else v
        except (SyntaxError, KeyError, AttributeError, ZeroDivisionError, ValueError, OverflowError):
            continue
    return None


def with_result(q, found):
    s, v = found
    return f"{q}\n\n(Worked out by a calculator: {s} = {v}." + (" The result is below zero.)" if v < 0 else ")")


def without_third_point(prompt):
    assert OLD_GOAL in prompt and "\n  - " + OLD_POINT in prompt
    return prompt.replace(OLD_GOAL, "Map the live possibilities, instead of forcing a single answer prematurely.").replace("\n  - " + OLD_POINT, "")
