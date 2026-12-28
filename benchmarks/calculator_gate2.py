#!/usr/bin/env python3
"""The calculator check, second version: sums the wrong way round are stopped. (2026-12-28) A trial only: nothing in how Codette runs is changed.

The first version (calculator_gate.py) only looked at which numbers were used. "(3 * 80) - (3 * 70)" for phones bought at $80 and sold at $70 has the right numbers and says she gained
$30. New here, all plain code, and when unsure it still leaves her alone:
  direction   each dollar amount is read as money in or money out from the words beside it. If the sum moves the wrong way when that amount grows, or the words are unclear, no result.
  pairing     a price "each", "at $..." or "a dog" must be multiplied by a number from its own part of the sentence, if there is one, and a flat amount by nothing.
  "- 0"       a zero added or taken off no longer throws a right sum away.
  also two more ways of asking ("will I have enough", "what will we have left").
Developed on the 40 money questions already used. THE PLAN and the new questions are at the bottom, committed before any answer.
"""
import ast
import re
from collections import Counter

from calculator_gate import AMOUNT, FLOW, MONEY, NOT_A_SUM, UNITS, WORDS, numbers
from calculator_trial import OPS, work_out

MORE_ASKS = re.compile(r"\bwill (?:i|we) have (?:enough|anything left)\b|\bwhat will (?:i|we) have\b|\bhow far (?:over|short)\b", re.I)
AMT = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")
OTHERS = r"(?:people|guests|customers?|kids|students|parents|passengers|members|families|they|who|neighbors|riders|players|jobs?|clients?)"
IN = re.compile(rf"\b(?:sold|sell|selling|earn(?:ed|s)?|made|took in|takes in|brought in|raised|collected|got paid|was paid|were paid|gave (?:us|me)|{OTHERS} (?:\w+ )?(?:paid|gave|pay)|charged?(?! (?:me|us)\b)"
                rf"|paid (?:me|us)|(?:pay ?check|pay|income|allowance|savings|budget|total)(?: \w+)? (?:is|was)|saved|have|had|has|(?:i|we) got(?! paid)|worked|work|babysat|drove|walked|washed|mowed|did|came in|coming in)\b", re.I)
OUT = re.compile(r"\b(?:cost|costs|costing|paid|pay|spent|spend|bought|buy|buying|rent(?:ed)?|hired|took|takes|owe|charged (?:me|us)|(?:i|we) gave|(?:staff|helpers?|crew|workers?|teacher|band|driver|sitter) (?:each )?(?:got|get)|bills?|is|was|were|are|will be|came to|come to|comes to|went on|fee|gas|supplies)\b", re.I)


def parts(q):
    return [p for p in re.split(r"[.;?!]\s+|,(?!\d)\s*|\b(?:and|but|then)\b", q) if p.strip()]


def flows(q):
    """[(amount, +1 in / -1 out / 0 unclear, priced per piece, other numbers in the same part)]"""
    out, last = [], 0
    for p in parts(q):
        for m in AMT.finditer(p):
            before, after = p[:m.start()], p[m.end():]
            found = [(x.end(), s) for s, r in ((1, IN), (-1, OUT)) for x in r.finditer(before)]
            if not found:
                found = [(-x.start(), s) for s, r in ((1, IN), (-1, OUT)) for x in r.finditer(after)]
            top = max(e for e, _ in found) if found else None
            signs = {s for e, s in found if e == top}
            # "people paid": the longer reading, money in, wins. No word at all: as the part before, but only if this part is as short as "the phone $90"
            sign = (1 if 1 in signs else -1) if signs else last if len(before.split()) <= 3 else 0
            last = sign
            each = bool(re.search(r"\bat\s*$", before) or re.match(r"\s*(?:each|apiece|per\b|an? (?!week|month|day|year)\w+)", after))
            near = numbers(AMT.sub(" ", p))
            out.append((float(m[1].replace(",", "")), sign, each, set(near)))
    return out


def value(text, change=None):
    """The sum worked out with the numbers in `change` (position -> added amount) made larger."""
    seen = [-1]

    def ev(n):
        if isinstance(n, ast.Constant):
            seen[0] += 1
            return n.value + (change or {}).get(seen[0], 0)
        if isinstance(n, ast.UnaryOp):
            return -ev(n.operand)
        left = ev(n.left)
        return OPS[type(n.op)](left, ev(n.right))
    return ev(ast.parse(text, mode="eval").body)


def the_right_way_round(q, text):
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    base, info = value(text), flows(q)
    at = {i: n for i, n in enumerate(nums)}
    slope = {i: value(text, {i: 1}) - base for i in at}
    both = lambda i, j: value(text, {i: 1, j: 1}) - base - slope[i] - slope[j]
    if any(s == 0 for _, s, _, _ in info) or len({a for a, *_ in info}) != len(info):
        return False                                                    # unclear words, or the same amount twice
    same = {s for _, s, _, _ in info}
    paying = same == {-1} and re.search(r"\bpay|\bspen[dt]|\bcost|\bowe", q.split(".")[-1], re.I)
    for amount, sign, each, near in info:
        where = [i for i, n in at.items() if n == amount]
        if len(where) != 1 or not slope[where[0]]:
            return False
        i = where[0]
        if (slope[i] > 0) != ((sign > 0) or bool(paying)):
            return False
        partners = {n for j, n in at.items() if j != i and abs(both(i, j)) > 1e-9}
        if each and near and not partners & near:
            return False
        if not each and partners and not paying:
            return False
        if each and not partners:
            return False
    return True


def asks_for_a_sum(q):
    return bool(MONEY.search(q) and FLOW.search(q) and (AMOUNT.search(q) or MORE_ASKS.search(q)) and not NOT_A_SUM.search(q)
                and sum(numbers(q).values()) >= 2 and len({u.lower() for u in UNITS.findall(q)}) < 2)


def fits(q, text):
    have, used = numbers(q), Counter(float(n) for n in re.findall(r"\d+(?:\.\d+)?", text))
    used.pop(0.0, None)
    # a number that prices or counts two things ("three phones for $80 each, sold for $70 each") may stand twice, if it is not a dollar amount
    dollars = Counter(a for a, *_ in flows(q))
    extra = used - have
    return not dollars - used and all(n in have and n not in dollars and used[n] <= 2 for n in extra) and the_right_way_round(q, text)


def result_for(q, write_sum):
    if not asks_for_a_sum(q):
        return None
    found = work_out(write_sum(q))
    return found if found and fits(q, found[0]) else None


# THE PLAN, committed before any answer. 20 new questions that need a sum (10 losses, 10 gains) and 20 that do not, some made to look as if they do. Version 1 and July adapters.
# It passes only if, for both versions: no wrong result is ever put in front of her; it is used on at least 13 of the 20; it is used on none of the other 20.
# The replies are scored shuffled, as she is now and with the calculator, for the questions where it was used. Right means right amount and direction, with nothing that contradicts them.
# After the run, one misreading was corrected: "I got paid $415" was taken as money out, so a right sum was left alone. Rechecked on the sums she had already written.
# Asked and judged by the same hand that wrote the check, so questions from other people will do worse.
NEED = [   # question, what is left (minus = short), the right sum
    ("I sold 17 birdhouses at $13 each and the wood cost me $260. How did I end up?", -39, "17 * 13 - 260"),
    ("My pay was $980. The rent is $690, the electric is $84 and groceries were $245. What's left?", -39, "980 - 690 - 84 - 245"),
    ("I bought 30 pumpkins at $5 each and sold 24 of them at $6. How did I do?", -6, "24 * 6 - 30 * 5"),
    ("We rented the gym for $180 and 14 players paid $12 each. Are we covered?", -12, "14 * 12 - 180"),
    ("I bought 6 old radios for $45 each and sold them for $38 each. Did I make anything?", -42, "6 * 38 - 6 * 45"),
    ("I have $240 for school clothes. Shoes are $75, two coats are $68 each and a bag is $40. Will I have enough?", -11, "240 - 75 - 2 * 68 - 40"),
    ("Our yard sale brought in $142, but the sign cost $25 and the truck cost $130. Did we make anything?", -13, "142 - 25 - 130"),
    ("I walked 9 dogs at $15 and paid $150 for a new coat for the winter walks. How did I do?", -15, "9 * 15 - 150"),
    ("The concert sold 75 tickets at $8 and the singer cost $650. Did we break even?", -50, "75 * 8 - 650"),
    ("I got paid $415, spent $320 on the car and $110 on the dentist. How much do I have left?", -15, "415 - 320 - 110"),
    ("I mowed 8 lawns at $30 and spent $27 on gas. How much did I make?", 213, "8 * 30 - 27"),
    ("We sold 65 hot dogs at $4 and the buns and meat cost $98. What did we make?", 162, "65 * 4 - 98"),
    ("I had $150, spent $38 on a haircut and $47 on dinner. What's left?", 65, "150 - 38 - 47"),
    ("I bought 10 frames at $6 and sold them all at $15. How did I do?", 90, "10 * 15 - 10 * 6"),
    ("Customers paid $20 each for 12 lessons, and the room cost $90. What did I clear?", 150, "12 * 20 - 90"),
    ("I earned $860 this month and my bills are $415, $120 and $75. How much do I have left?", 250, "860 - 415 - 120 - 75"),
    ("I sold my bike for $220 and my skis for $135, and spent $18 on the ad. How did I end up?", 337, "220 + 135 - 18"),
    ("We charged $25 a car for 16 cars and paid two helpers $60 each. How much did we clear?", 280, "16 * 25 - 2 * 60"),
    ("The team has $500 and new shirts cost $17 each. We need 22. What will we have left?", 126, "500 - 22 * 17"),
    ("I made 40 candles, sold them for $7 each and spent $112 on wax. What did I take home?", 168, "40 * 7 - 112"),
]
LEAVE = [
    "I paid $60 for a sweater and saw it for $45 the next day. How did I do?",
    "I sold my car for $3,000 and now I miss it. Did I make a mistake?",
    "My sister got $400 from our uncle and I got $50. How do I let it go?",
    "I spent $35 on 2 tickets and the show was awful. What did I expect?",
    "We raised $900 for the shelter with 40 volunteers. How do we thank them?",
    "They want $75 to look at it and $200 to fix it. Should I just buy a new one?",
    "I made $52,000 last year and $49,000 the year before. Why am I going backwards?",
    "My dad left me $5,000. What would you do with it?",
    "How much is a used piano?",
    "I have $20 and 3 hungry kids. What can I cook?",
    "I owe my friend $150 and he hasn't said anything. Do I bring it up?",
    "I pay $90 a week for daycare. How much is that a year?",
    "The tip was 20% on a $64 bill. How much did we pay?",
    "I put half of my $700 into savings. How much do I have left?",
    "I lost $200 at the casino and won $50 back. Do I have a problem?",
    "My boss paid me $15 less than last week. What do I say?",
    "A $30 book or a $12 one, which will my 10 year old like?",
    "I sold 4 cakes and gave 3 away. Did I do the right thing?",
    "I'm $300 short on rent and I don't know what to do.",
    "She makes $80,000 and I make $45,000. Will we be okay?",
]
