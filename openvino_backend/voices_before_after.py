#!/usr/bin/env python3
"""Codette's voices on OpenVINO, before and after the repair (2026-12-31).

    python openvino_backend/voices_before_after.py

Close Codette first. Loads the model once and asks one question per voice, twice, with that voice's own instructions:
BEFORE is the model without the voice's weights, which is what the old way gave; AFTER has them. Same settings and the
same starting number for both, so the voice is the only difference. No memory, tools or session: nothing of hers is
read or changed. The answers are printed and saved to voices_before_after.txt in this folder.
"""
import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parent / "inference")]

QUESTIONS = {
    "newton": "Why does a heavy ball not fall faster than a light one?",
    "davinci": "How could I keep a garden shed cool in summer without electricity?",
    "empathy": "My best friend forgot my birthday and I feel silly for being upset.",
    "philosophy": "Is it ever right to break a promise?",
    "quantum": "There is a 40% chance of rain and I have an outdoor party. Do I rent a tent?",
    "consciousness": "How do you know when one of your own answers is wrong?",
    "multi_perspective": "Should a small town close its main street to cars?",
    "systems_architecture": "My small shop's website goes down every Friday evening. Where do I start?",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", default="GPU")
    p.add_argument("--tokens", type=int, default=160)
    p.add_argument("--voice", help="only this one")
    a = p.parse_args()
    import backend as b
    from codette_shared import ADAPTER_PROMPTS
    her = b.OpenVINOBackend(device=a.device)
    if her._voices is None or not her._voices.adapters:
        sys.exit("No voices were loaded, so there is nothing to compare. Paste the lines above.")
    out, same = [f"Running on {her.device}"], []

    def ask(name, voice):
        cfg = her._make_gen_config(voice, a.tokens)
        cfg.rng_seed = 7
        t = time.time()
        text = str(her._pipe.generate(her._format_chat(ADAPTER_PROMPTS.get(name, ADAPTER_PROMPTS["_base"]), QUESTIONS[name]), cfg)).strip()
        return text, time.time() - t

    for name in QUESTIONS:
        if (a.voice and name != a.voice) or name not in her._voices.adapters:
            continue
        (old, t0), (new, t1) = ask(name, None), ask(name, name)
        if old == new:
            same.append(name)
        out.append(f"\n{'=' * 80}\n{name.upper()}: {QUESTIONS[name]}\n\nBEFORE ({t0:.0f}s)\n{old}\n\nAFTER ({t1:.0f}s)\n{new}")
        print(out[-1], flush=True)
    out.append("\n" + "=" * 80 + "\n" + (f"NOT CHANGED BY THE REPAIR: {', '.join(same)}" if same else "Every voice asked changes the answer."))
    print(out[-1])
    (HERE / "voices_before_after.txt").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
