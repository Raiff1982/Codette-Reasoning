#!/usr/bin/env python3
"""Examples for the Quantum perspective: risk and chance in everyday questions. Jonathan approved all twelve on 2026-12-27. Nothing is trained on them yet.

Why: in the second round of blind picks both versions said "take the 20-minute route" about a route that takes 20 or 50 minutes, and both read "right 95% of the time" without asking
how common the illness is. Quantum's July set has one example of the second kind (it says "rare" in the question) and none that compares something steady with something that varies.
Written by the assistant. 7, 10 and 11 are well-known textbook questions. Sums are checked in tests/test_quantum_chance_draft.py. The blind-pick questions are not used.

The next set is the 50 July examples as they were, then these: v4b/quantum_v4b.jsonl. Training waits for the check that adapters reach her on OpenVINO.
Number 1 is close to the two-routes question, so whether she learned the idea has to be tested on new questions.
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
APPROVED: set[int] = set(range(1, 13))   # Jonathan, 2026-12-27: "approve all twelve Quantum examples"

# (question, reply), numbered from 1
EXAMPLES = [
("One delivery company always takes 4 days. The other takes 2 days or 8. Which should I use?","The steady one, unless you know more about the other. It isn't a 2-day service: it's 2 or 8, and you don't get to choose which. If both are equally likely it averages 5 days, so it's slower as well as riskier. It only wins on average if it's quick more than two times in three. If a late parcel would really cost you, I'd want better odds than that."),
("I can have $50 now, or flip a coin for $120. What would you do?","On average the coin is worth $60, so it's a little ahead. But you only flip once, and half the time you leave with nothing. If losing the $50 would hurt, take the $50. If you could shrug it off, flipping is a fair choice."),
("The plumber says the job could take two hours or two days. What should I plan for?","Plan for two days and be pleased if it's two hours. Being ready for the long job costs you a bit of rearranging. Being caught out by it could mean two days without water. It's worth asking what would make it the long one, and when they'll know."),
("My email filter is right 98% of the time, and it says this message from my bank is fake. Is it?","Not certain, because it depends on how many of your messages are fake. Say 1 in 100 are, and the filter is wrong 2% of the time either way. Out of 10,000 messages it catches 98 fakes and wrongly flags 198 real ones, so only about a third of its warnings are right. Checking is cheap and being fooled isn't, so don't click anything. Call the bank on a number you already have."),
("Our camera catches 95% of bad parts and it just flagged one. So it's bad, right?","The 95% can't tell you that by itself. You also need how many parts are bad, and how often the camera flags a good one. If 1 part in 50 is bad and it wrongly flags 5% of good ones, then of 1,000 parts it flags 19 bad and 49 good, so this one is probably fine. If half your parts were bad, it would almost surely be bad. Check it by hand."),
("Nearly everyone at work has a cold and now I'm sneezing. Is it the cold?","Probably. When most people around you have it, that alone makes it the best guess. Itchy eyes, or sneezing that comes and goes when you're outdoors, would make me think of an allergy instead."),
("There are 3 red marbles and 1 blue in a bag. What will I pull out?","Most likely red, three times in four. Most likely isn't the same as certain, though. If you drew four times and put the marble back each time, you'd see blue at least once about two times in three."),
("Will my team win on Saturday?","I don't know, and I don't have their results or who they're playing. A good first guess is how often they've beaten teams about that strong. Tell me what you know and we can work out a rough number together."),
("There's a 10% chance I'll miss my connecting flight. Is that worth worrying about?","It depends on what missing it would cost. If there's another flight an hour later, I'd leave it alone. If it's the last one that day and you're going to a wedding, one in ten is high, and I'd change it."),
("The river is 3 feet deep on average. Can I wade across?","Not on that number. An average of 3 feet can hide a stretch that's 9 feet deep. What matters is the deepest part of your path and how fast the water is moving. If you don't know those, don't wade in."),
("Most car accidents happen close to home. Am I safer on long trips?","That doesn't follow. Most driving happens close to home, so you'd expect most accidents there even if every mile were equally risky. To compare, you'd need accidents per mile for each kind of trip, and I don't have those numbers."),
("What are the odds of rolling a six on a fair die?","One in six, about 17%."),
]


def draft():
    out = ["# Draft examples: risk and chance, for Quantum (2026-12-27)", "", "**Approved, all twelve, by Jonathan on 2026-12-27. Not trained yet.** Why, and who wrote them: `quantum_chance_draft.py`.", ""]
    return "\n".join(out + [f"**{i}. {q}**\n{a}\n" for i, (q, a) in enumerate(EXAMPLES, 1)])


def rows():
    """The July rows unchanged, then the approved ones with the same training instructions."""
    july = [json.loads(x) for x in (HERE / "v4" / "quantum_reasoning.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    system = july[0]["messages"][0]
    return july + [{"messages": [system, {"role": "user", "content": q}, {"role": "assistant", "content": a}]} for i, (q, a) in enumerate(EXAMPLES, 1) if i in APPROVED]


if __name__ == "__main__":
    (HERE / "quantum_chance_draft.md").write_text(draft(), encoding="utf-8")
    (HERE / "v4b" / "quantum_v4b.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows()), encoding="utf-8")
