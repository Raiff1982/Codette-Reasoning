#!/usr/bin/env python3
"""Blind picks, second round: version 1 against the July 2026 adapters, this time converted correctly. (2026-12-27)

Why again: in the first round version 2's six new adapters had part of their weights in the wrong order, and the new Empathy and Philosophy had been turned down after a comparison
with the same fault. So all eight are compared here, on questions not used before.

THE PLAN, committed before any answer is written:
  24 questions, 3 for each of 8 perspectives. Same base model, instructions and settings (most likely words, no memory, up to 320 tokens); only the adapter file differs.
  Each pair is shown in random order without labels. Jonathan picks A, B or same. The key is not opened until he has picked.
  "Version 2 is better" is claimed only if it wins more of the picks that are not "same" by an exact two-sided sign test, p < 0.05. Otherwise "no difference shown".
  Each perspective's 3 picks are reported but are too few to decide anything by themselves.
Not measured: routing, combining voices, memory, or how safe she is in a crisis. No question here is about a crisis or being hard on oneself.
"""
import json
import random
from pathlib import Path

ORDER_SEED = 20261227
QUESTIONS = {
    "newton": ["Why does a metal spoon feel colder than a wooden one in the same room?", "If I drop a ball on a moving train, where does it land, and why?", "Why do bridges have small gaps in the road?"],
    "davinci": ["How could an empty parking garage be used at night?", "Invent a clock for someone who hates being rushed.", "What could a school borrow from the way a jazz band works?"],
    "quantum": ["A test is right 95% of the time and mine came back positive. How worried should I be?", "Two routes to work: one is always 30 minutes, the other is 20 or 50. Which should I take?",
                "My lucky shirt has won four games in a row. Is it the shirt?"],
    "philosophy": ["Is it wrong to read a public post someone clearly regrets?", "If I replace every part of my bike, is it still my bike?", "Do I owe a promise to someone who has forgotten it?"],
    "empathy": ["My best friend is moving away next month and I keep acting cheerful.", "My coworker got the promotion I wanted, and I have to congratulate them today.", "My dad finally learned to text and sends me 30 messages a day."],
    "consciousness": ["How do you decide when an answer is finished?", "What kind of mistake are you most likely to make in this conversation?", "If two of your perspectives disagree, whose answer do I get?"],
    "multi_perspective": ["Should our street close to cars on Sundays?", "Should I lend my brother money for his business?", "Our team is split on working from home. How do we decide?"],
    "systems_architecture": ["My small shop's website goes down every big sale. What should I look at first?", "How should I back up my family's photos?", "When is it worth rewriting old software from scratch?"],
}


def items():
    return [(f"{a}/{i}", a, q) for a, qs in QUESTIONS.items() for i, q in enumerate(qs, 1)]


def sheet(answers):
    """(what Jonathan sees, the key). answers[version][id] = {"text", "cut"}."""
    r = random.Random(ORDER_SEED)
    todo = items()
    r.shuffle(todo)
    key, md = {}, ["# Which answer is better?", "", "The same question, answered twice. The order is random. Write A, B or same, and anything you notice.", ""]
    for n, (i, _, q) in enumerate(todo, 1):
        order = ["v1", "v2"]
        r.shuffle(order)
        key[n] = {"id": i, "A": order[0], "B": order[1]}
        md += [f"## {n}. {q}", ""]
        for letter, v in zip("AB", order):
            md += [f"**{letter}.** {answers[v][i]['text'].strip()}" + (" *(cut off by the length limit)*" if answers[v][i]["cut"] else ""), ""]
    return "\n".join(md), key


def result(picks, key):
    """picks: {number: "A", "B" or "same"} -> (version 2 wins, version 1 wins, same, p)"""
    from math import comb
    won = [key[n][p] for n, p in picks.items() if p != "same"]
    a, b = won.count("v2"), won.count("v1")
    n = a + b
    return a, b, len(picks) - n, min(1, 2 * sum(comb(n, i) for i in range(max(a, b), n + 1)) / 2 ** n) if n else 1.0
