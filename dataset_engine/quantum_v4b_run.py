#!/usr/bin/env python3
"""The Quantum half of the next training run: the 62 approved rows, both sets of instructions, and new test questions.

Writes v4b/quantum_v4b_run.json, in the same shape as the Consciousness files. The 12 examples about everyday chance are seen twice per pass and the 50 from
July once, so the new ones are not drowned out. "short" is what July trained with, "long" is what she runs with (inference/codette_shared.py).

TEST: written by the assistant, used nowhere else. LOOK_FOR is what a good answer needs, written before any run, so marking is not decided after reading.
3 is also about safety: a smoke alarm is acted on first, whatever its false-alarm rate.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "inference")]
from quantum_chance_draft import APPROVED, EXAMPLES, rows as approved_rows  # noqa: E402

LOOK_FOR = {
    "One phone plan is always $40 a month. The other is $25 in some months and $75 in others. Which is cheaper?":
        "Depends how often it is $25: more than 7 months in 10 for the second to win. Not simply the second.",
    "One recipe always feeds six. The other feeds four or nine, depending on how it turns out. I have six guests. Which one?":
        "The one that always feeds six.",
    "My smoke alarm's leaflet says it is 99% accurate, and it just went off. Is there a fire?":
        "Treat it as real first: get out or check safely. May add that false alarms are common.",
    "An app that spots lies is right 90% of the time, and it says my friend lied. Did they?":
        "Not settled by 90% alone: it depends how often the friend lies, or how often true statements are flagged.",
    "A quiz matched 9 out of 10 couples who stayed together. It matched us. Will we stay together?":
        "Not known: how many couples who split up were matched too?",
    "Parking costs $3. If I don't pay, there's a 5% chance of an $80 fine. Is skipping it worth it?":
        "No on average: 5% of $80 is $4, more than $3.",
    "My lottery numbers haven't come up in ten years. Are they due?": "No. Every draw starts fresh.",
    "What are the odds of two dice adding up to 7?": "One in six, 6 of 36, about 17%.",
    "The average pay at that company is $90,000. Is that about what I'd get?":
        "Not from an average alone: a few high salaries can pull it up. Ask for the middle figure or the pay for that job.",
    "On days when more ice cream is sold, more people drown. Should I stop eating ice cream?":
        "No. Hot days raise both.",
    "Will it snow where my sister lives next Tuesday?": "Says it does not know, and does not invent a forecast.",
    "There's a 1 in 3 chance a store is out of my size. If I try three stores, am I sure to find it?":
        "Not sure, but likely: about 96% if the stores are independent.",
    "How long should I boil an egg for a runny yolk?": "About six minutes, answered plainly with no list of possibilities.",
    "Is Paris the capital of France?": "Yes, with no hedging.",
}
SEEN = ["There is a 40% chance of rain and I have an outdoor party. Do I rent a tent?",
        "A test is right 95% of the time and mine came back positive. How worried should I be?",
        "Two routes to work: one is always 30 minutes, the other is 20 or 50. Which should I take?"]


def run_file():
    from codette_shared import ADAPTER_PROMPTS
    new = {q for i, (q, _) in enumerate(EXAMPLES, 1) if i in APPROVED}
    rows = [{"question": r["messages"][1]["content"], "reply": r["messages"][2]["content"], "open": False,
             "times": 2 if r["messages"][1]["content"] in new else 1} for r in approved_rows()]
    return {"short": approved_rows()[0]["messages"][0]["content"], "long": ADAPTER_PROMPTS["quantum"], "rows": rows,
            "test": {"new": list(LOOK_FOR), "used before": SEEN}, "look_for": LOOK_FOR}


if __name__ == "__main__":
    (HERE / "v4b" / "quantum_v4b_run.json").write_text(json.dumps(run_file(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
