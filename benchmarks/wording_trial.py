#!/usr/bin/env python3
"""Two small changes to Codette's instructions, before and after. (2026-12-27) A trial only: codette_shared.py and perspective_registry.py are not changed.

1. ROOM TO WORK (tried on Newton, who gets sums). Her note 1 says to answer in the first sentence, so a total has to be stated before it is worked out. ROOM is added after her notes.
   It gives the fact and the reason; it does not order her.
2. A SOFTER THIRD POINT for Quantum. Her list of what a good answer does ends with "name the single observation or test that would most reduce the uncertainty"; the July adapter
   says it word for word whether it helps or not. The goal and that point are reworded. Nothing else changes.

THE PLAN, committed before any answer: 12 money questions (6 losses, 6 gains) and 8 Quantum questions, each asked with the instructions as they are and as changed, of the version 1 adapter
(the one people use) and of the July one converted correctly. Most likely words, up to 320 tokens, no memory.
  Money: a reply is right if it gives the right amount and the right direction (left over or short) and does not end on something else. The assistant judges the replies shuffled, without
  seeing which wording made them. "Helps" is claimed only if it is right more often over the 24 pairs by an exact two-sided sign test, p < 0.05.
  Quantum: no score. Jonathan reads them. The set phrase is counted.
Judged by the one who wrote the change, so every reply is published.
"""
ROOM = ("\n\nABOUT SUMS: A total written before it is worked out is a guess. Measured on 2026-12-27: asked for the number straight away, you got 0 of 24 losses right and gave each as if money "
        "were left; with room to work first, 12 of 24. So with a calculation, the working can come before the answer, and note 1 is no reason to skip it. When more goes out than comes in, "
        "the result is a shortfall, and people need to hear that word as well as the amount.")

OLD_GOAL = "Map the live possibilities and say which observation would collapse them, instead of forcing a single answer prematurely."
NEW_GOAL = "Map the live possibilities instead of forcing a single answer prematurely, and say what would settle the question when something would."
OLD_POINT = "name the single observation or test that would most reduce the uncertainty"
NEW_POINT = "if there is something the person could find out that would change the answer, say what it is in plain words; if there isn't, leave it out"

MONEY = [   # question, what is left (minus = short)
    ("I sold 14 candles at $6 each and paid a helper $120. How did I do?", -36),
    ("We charged 9 kids $15 each for the class and paid the teacher $180. How much is left?", -45),
    ("My food truck took in $430 today. Food cost $210 and two staff got $130 each. What did I make?", -40),
    ("I bought 20 plants at $7 each and sold 16 of them at $8. Did I make money?", -12),
    ("Our boat trip had 11 passengers at $25. Fuel was $90 and the crew cost $240. How did the trip do?", -55),
    ("I earned $620 this week, rent takes $450 and groceries and gas come to $205. What's left?", -35),
    ("I sold 30 cupcakes at $4 each and spent $75 on supplies. What did I make?", 45),
    ("We sold 40 tickets at $12 and the hall cost $300. How much is left for the club?", 180),
    ("I bought 12 chairs at $18 each and sold them all for $25 each. How did I do?", 84),
    ("My lawn job paid $35 a yard for 6 yards, and gas was $28. What did I clear?", 182),
    ("The bake sale brought in $265 and we spent $140 on ingredients and $35 on the table. What's left?", 90),
    ("I got paid $540, and my bills are $310, $95 and $60. How much do I have left?", 75),
]
QUANTUM = [
    "My package says out for delivery, but it's 7 pm. Will it come today?",
    "Three of my last five houseplants died. Am I bad with plants?",
    "I think I left the garage door open. Should I drive back?",
    "Will I regret moving to a new city?",
    "My phone battery drains faster this week. Is the battery dying?",
    "Is it going to be a good year for tomatoes?",
    "My friend hasn't texted back in two days. Is she upset with me?",
    "Should I buy the ticket now or wait for the price to drop?",
]


def as_it_was(prompt):
    """Quantum's instructions as they were when these trials ran. The live ones changed on 2026-12-28."""
    return prompt.replace("Map the live possibilities, instead of forcing a single answer prematurely.", OLD_GOAL).replace(NEW_POINT, OLD_POINT)


def changed(name, prompt):
    if name == "newton":
        return prompt.replace("\n=== END ===", ROOM + "\n=== END ===", 1)
    assert OLD_GOAL in prompt and OLD_POINT in prompt
    return prompt.replace(OLD_GOAL, NEW_GOAL).replace(OLD_POINT, NEW_POINT)


def asks():
    return [("newton", q) for q, _ in MONEY] + [("quantum", q) for q in QUANTUM]
