#!/usr/bin/env python3
"""When may the calculator be used? And Quantum's reworded third point without our own set phrase. (2026-12-28) A trial only: nothing in how Codette runs is changed.

The calculator took her from 10 to 23 of 24 (calculator_trial.py), but she writes a sum even about a sore knee. So plain code decides, in two steps, and when unsure it leaves her alone:
  asks_for_a_sum   the question is about money coming in or going out, holds two numbers or more, and asks for an amount. Not percentages, not several units of time ("$50 a week for
                   3 months"), not rules, reasons or advice.
  fits             every number in her sum is in the question, used no more often than it stands there, and no dollar amount in the question is left out.

THE PLAN, committed before any answer. 16 new questions that need a sum and 20 that hold money or numbers and do not. Version 1 and July adapters. It passes only if, for both versions:
  no wrong result is ever put in front of her; it is used on at least 11 of the 16; it is used on none of the 20.
Seen before the run: the first step alone lets 14 of the 16 through, none of the 20, and none of the 543 questions in her training sets. It was not adjusted after that.
The answers are shown whatever comes out. Quantum: the same 8 questions, third point as Jonathan preferred it, goal line without "what would settle the question". Jonathan reads them.
The word lists are ours and in English only. Questions put differently will be missed, which leaves her as she is now.
"""
import re
from collections import Counter

from calculator_trial import work_out
from wording_trial import NEW_POINT, OLD_GOAL, OLD_POINT

WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
MONEY = re.compile(r"\$\s?\d|\b(?:dollars?|bucks)\b", re.I)
FLOW = re.compile(r"\b(?:sold|sell|paid|pay|pays|cost|costs|spent|spend|earn(?:ed)?|made|make|took in|brought in|charged?|bought|rent|bills?|raised|saved|owe|came in|coming in|tips?|fee)\b", re.I)
AMOUNT = re.compile(r"\bhow much\b|\bwhat(?:'s| is| do i have| will i have| did (?:i|we)| do (?:i|we)) .{0,25}\b(?:left|make|made|clear|raise|take home|profit|have|end up with|total)\b|\bwhat'?s left\b"
                    r"|\bhow did (?:i|we|it|that|the \w+) (?:do|go|end up|turn out)\b|\bhow'?d (?:i|we) do\b|\bdid (?:i|we|it) (?:make|lose|break even|come out)\b|\b(?:are|were) we covered\b"
                    r"|\bwill (?:i|we) (?:be okay|have enough|be short|make it)\b|\b(?:do|did) (?:i|we) have enough\b|\bam i short\b", re.I)
NOT_A_SUM = re.compile(r"%|\bpercent|\bdozen|\bhalf\b|\btwice\b|\bdouble\b|\binterest\b|\btax(?:es)?\b|\bshould\b|\bwhy\b|\blegal\b|\bfair\b|\bnormal\b|\bworth\b|\bhow (?:do|can|would) (?:i|we|you)\b|\btips? (?:for|on)\b", re.I)
UNITS = re.compile(r"\b(hour|day|week|month|year)s?\b", re.I)


def numbers(text):
    found = [float(n.replace(",", "")) for n in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text)]
    return Counter(found + [float(WORDS[w]) for w in re.findall(r"[a-z]+", text.lower()) if w in WORDS])


def asks_for_a_sum(q):
    return bool(MONEY.search(q) and FLOW.search(q) and AMOUNT.search(q) and not NOT_A_SUM.search(q)
                and sum(numbers(q).values()) >= 2 and len({u.lower() for u in UNITS.findall(q)}) < 2)


def fits(q, sum_text):
    have, used = numbers(q), Counter(float(n) for n in re.findall(r"\d+(?:\.\d+)?", sum_text))
    dollars = Counter(float(n.replace(",", "")) for n in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", q))
    return not used - have and not dollars - used


def result_for(q, write_sum):
    """(sum, value) that may be shown to her, or None. write_sum(q) is asked only when the question passes."""
    if not asks_for_a_sum(q):
        return None
    found = work_out(write_sum(q))
    return found if found and fits(q, found[0]) else None


NEED = [
    ("I sold 22 scarves at $14 and the yarn cost $340. How did I do?", -32),
    ("We paid $275 for the band and 19 people gave $12 each. Are we covered?", -47),
    ("I bought three used phones for $80 each and sold them for $70 each. Did I make anything?", -30),
    ("My paycheck was $1,140. Rent took $875, the car $210 and the phone $90. What's left?", -35),
    ("I spent $64 on lemons and cups and sold 27 lemonades at $2. How did we do?", -10),
    ("The play sold 58 seats at $9. The hall was $400 and costumes were $165. Did we break even?", -43),
    ("I have $300 for the trip. The bus is $115, the room is $160 and food will be about $50. Will I have enough?", -25),
    ("I drove 14 rides at $11 today and spent $46 on gas. How much did I make?", 108),
    ("I sold my old desk for $120 and my chair for $45, and paid $30 for the van. How did I end up?", 135),
    ("In my 3rd market I sold 31 soaps at $5 and the table cost $40. What did I make?", 115),
    ("Two of us worked 6 hours at $17 an hour. How much did we earn altogether?", 204),
    ("I had $85, spent $19 on lunch and $23 on a book. How much do I have left?", 43),
    ("We charged $35 a dog for 9 dogs and spent $62 on shampoo. What did we clear?", 253),
    ("Dinner cost $96 and four of us are splitting it. How much do I pay?", 24),
    ("I bought 25 mugs at $4 and sold 20 of them at $9. How did I do?", 80),
    ("The club has $415 and the new nets cost $58 each. We're buying 5. What will we have left?", 125),
]
LEAVE = [
    "My rent went from $1,100 to $1,250. Why did it go up so much?",
    "I make $19 an hour. Is that normal for a cook?",
    "Should I pay $60 a month for a gym I use 3 times?",
    "I paid $200 for shoes and they fell apart in 2 weeks. What can I do?",
    "My brother owes me $300 and it's been 4 months. How do I bring it up?",
    "I'm 52 and I have $8,000 saved. Am I behind?",
    "We have $500 for a wedding with 30 guests. Any ideas?",
    "The jacket is $80 with 25% off. What do I pay?",
    "I save $50 a week. How much will I have in 6 months?",
    "I borrowed $2,000 at 9% interest. How much will I pay back?",
    "Which is better, a $15 lunch deal or cooking 5 meals at home?",
    "My son wants $40 sneakers and he's 7. Is that too much?",
    "I sold 3 paintings last year and nobody has bought one since. What did I do wrong?",
    "They charged me $35 twice. Who do I call?",
    "I lost $20 on the train and I feel so stupid.",
    "How much sleep does a 9 year old need?",
    "It's 3 miles to work and I leave at 8. Will I make it by 9?",
    "I got a $500 raise after 6 years. How did I do?",
    "I spent $90 on a gift and she only got me a card. Am I wrong to be hurt?",
    "Tickets are $45 and there are 2 left. Should I grab them?",
]


def reworded(prompt):
    assert OLD_GOAL in prompt and OLD_POINT in prompt
    return prompt.replace(OLD_GOAL, "Map the live possibilities, instead of forcing a single answer prematurely.").replace(OLD_POINT, NEW_POINT)
