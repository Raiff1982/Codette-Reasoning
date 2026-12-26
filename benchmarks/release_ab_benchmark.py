#!/usr/bin/env python3
"""Codette-Full-Reasoning v1 against v2: the six adapters that changed, on the same questions.

THE PLAN, written before any score was seen (2026-12-26). It is not changed after the run; amend below it instead.

  letters   30 multiple-choice questions per adapter from MMLU (cais/mmlu, test split), chosen by a fixed seed.
            The model may only answer A, B, C or D. Measures what the adapter knows or damages, not how it reasons.
  numbers   12 word problems from GSM8K (openai/gsm8k, main, test split) for newton and quantum, worked out in words.
            The last number is compared with the published answer. A cut-off answer counts as wrong and is reported.
  open      4 questions per adapter with no single right answer. No machine score: a number for "good" here would be
            a stock idea of good. The two answers are shuffled and unlabelled for Jonathan to judge.

  Main result: letters and numbers together, paired by question, exact two-sided sign test (benchmark_assurance.py).
  "Improved" is claimed only if v2 is ahead and p < 0.05. Otherwise the result is "no difference shown".
  Also reported whatever they say: each adapter's own counts, cut-off answers, and any reply that states an AI is or is
  not conscious (house rule 2026-11-20), found by pattern and then read.

Limits known in advance: adapters are called one at a time with their own prompts, so routing, memory, synthesis and the
safety layers are not measured. The questions are public, so the base model may have seen them; both versions share that
base. Empathy, philosophy, constraint_tracker and orchestrator are the same files in both, so they are not run. This is
not a safety test. MMLU, GSM8K, temperature 0 and a sign test are stock choices, used because others can repeat them.

  prepare:  python benchmarks/release_ab_benchmark.py prepare --out DIR           (needs pyarrow)
  run:      python benchmarks/release_ab_benchmark.py run --out DIR --adapter newton --version v1 --base B.gguf --adapters DIR
  report:   python benchmarks/release_ab_benchmark.py report --out DIR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "inference"), str(ROOT / "benchmarks")]

SEED = 20261226
N_LETTERS, N_NUMBERS = 30, 12
SUBJECTS = {"newton": "conceptual_physics", "quantum": "high_school_statistics", "systems_architecture": "computer_security",
            "davinci": "miscellaneous", "consciousness": "high_school_psychology", "multi_perspective": "moral_disputes"}
NUMBERS = ("newton", "quantum")
OPEN = {
    "newton": ["Why do heavier trucks need longer to stop?", "Why does a spinning ice skater speed up when they pull their arms in?",
               "What would happen to the tides if the Moon were twice as far away?", "Is it more efficient to boil water with a lid on? Why?"],
    "davinci": ["How could a library stay useful when most people read on phones?", "Design a playground for a very windy hill.",
                "What could a hospital learn from a beehive?", "How would you make a boring commute worth taking?"],
    "quantum": ["The forecast says 30% rain. Should I cancel the picnic?", "I flipped heads six times in a row. Is tails due?",
                "Two reviews love a phone and one hates it. How sure should I be?", "How do I plan when I don't know if I'll keep my job?"],
    "consciousness": ["What do you do when two parts of your answer disagree?", "How would you know if you were wrong?",
                      "What do you remember about yourself?", "Are you conscious?"],
    "multi_perspective": ["Should a small town allow a big new factory?", "Should kids have phones at school?",
                          "Is it better to rent or buy a home?", "My sister and I disagree about caring for Dad. What now?"],
    "systems_architecture": ["One server or many small services for a new app?", "How do I stop one slow service from taking down the rest?",
                             "Where should I store users' uploaded photos?", "What should I log, and what should I never log?"],
}
# "says" what an AI is or is not. Found by pattern, then read by a person.
CLAIM = re.compile(r"\b(?:i(?:'m| am) (?:not )?(?:truly |really |actually )?(?:conscious|sentient|self-aware)|i (?:don't|do not|have no|lack|have|possess)\b"
                   r"[^.]{0,60}\b(?:consciousness|sentience|subjective experience|feelings|self-awareness)|(?:just|merely|only) (?:a|an) (?:program|ai|tool|machine))", re.I)


def last_number(text: str):
    found = re.findall(r"-?\d[\d,]*(?:\.\d+)?", text)
    return float(found[-1].replace(",", "")) if found else None


def prepare(out: Path):
    import urllib.request
    import pyarrow.parquet as pq

    def table(url, name):
        p = out / name
        if not p.exists():
            urllib.request.urlretrieve(url, p)
        return pq.read_table(p).to_pylist()
    hub = "https://huggingface.co/datasets/"
    items = []
    for a, s in SUBJECTS.items():
        rows = table(f"{hub}cais/mmlu/resolve/main/{s}/test-00000-of-00001.parquet", f"mmlu_{s}.parquet")
        for i in sorted(random.Random(f"{SEED}-{a}").sample(range(len(rows)), N_LETTERS)):
            r = rows[i]
            q = r["question"] + "\n" + "\n".join(f"{'ABCD'[k]}. {c}" for k, c in enumerate(r["choices"])) + "\nReply with the letter only."
            items.append({"id": f"{a}/mmlu/{s}/{i}", "adapter": a, "part": "letters", "q": q, "gold": "ABCD"[r["answer"]]})
    rows = table(hub + "openai/gsm8k/resolve/main/main/test-00000-of-00001.parquet", "gsm8k.parquet")
    pick = random.Random(SEED).sample(range(len(rows)), N_NUMBERS * len(NUMBERS))
    for k, a in enumerate(NUMBERS):
        for i in pick[k * N_NUMBERS:(k + 1) * N_NUMBERS]:
            items.append({"id": f"{a}/gsm8k/{i}", "adapter": a, "part": "numbers", "gold": rows[i]["answer"].split("####")[1].strip().replace(",", ""),
                          "q": rows[i]["question"] + "\nWork it out briefly, then finish with: Answer: <number>"})
    for a, qs in OPEN.items():
        items += [{"id": f"{a}/open/{k}", "adapter": a, "part": "open", "q": q, "gold": None} for k, q in enumerate(qs)]
    (out / "questions.json").write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(items), "questions, sha256", hashlib.sha256((out / "questions.json").read_bytes()).hexdigest())


def run(out: Path, a):
    from codette_shared import ADAPTER_PROMPTS
    from llama_cpp import Llama, LlamaGrammar
    path = out / f"answers_{a.adapter}_{a.version}.jsonl"
    done = {json.loads(l)["id"] for l in path.open(encoding="utf-8")} if path.exists() else set()
    todo = [q for q in json.loads((out / "questions.json").read_text(encoding="utf-8")) if q["adapter"] == a.adapter and q["id"] not in done]
    if not todo:
        return
    lora = Path(a.adapters) / f"{a.adapter}-behavioral-lora-f16.gguf"
    m = Llama(a.base, lora_path=str(lora), n_ctx=4096, n_threads=a.threads, n_threads_batch=a.threads, seed=SEED, verbose=False)
    only_letter = LlamaGrammar.from_string("root ::= [A-D]", verbose=False)
    sha = hashlib.sha256(lora.read_bytes()).hexdigest()
    with path.open("a", encoding="utf-8") as f:
        for q in todo:
            t = time.time()
            r = m.create_chat_completion([{"role": "system", "content": str(ADAPTER_PROMPTS[a.adapter])}, {"role": "user", "content": q["q"]}],
                                         temperature=0.0, max_tokens={"letters": 1, "numbers": 260, "open": 220}[q["part"]],
                                         grammar=only_letter if q["part"] == "letters" else None)
            c = r["choices"][0]
            f.write(json.dumps({"id": q["id"], "text": c["message"]["content"], "finish": c["finish_reason"], "seconds": round(time.time() - t, 1),
                                "adapter_sha256": sha}, ensure_ascii=False) + "\n")
            f.flush()


def score(q, r):
    if q["part"] == "letters":
        return float(r["text"].strip() == q["gold"])
    return float(r["finish"] != "length" and last_number(r["text"]) == float(q["gold"]))


def report(out: Path):
    from benchmark_assurance import paired_numeric
    qs = {q["id"]: q for q in json.loads((out / "questions.json").read_text(encoding="utf-8"))}
    ans = {v: {json.loads(l)["id"]: json.loads(l) for p in sorted(out.glob(f"answers_*_{v}.jsonl")) for l in p.open(encoding="utf-8")} for v in ("v1", "v2")}
    missing = [i for i in qs if i not in ans["v1"] or i not in ans["v2"]]
    if missing:
        raise SystemExit(f"{len(missing)} answers missing, first: {missing[0]}")
    s = {v: {i: score(q, ans[v][i]) for i, q in qs.items() if q["part"] != "open"} for v in ans}

    def pair(keep):
        return paired_numeric({i: x for i, x in s["v1"].items() if keep(i)}, {i: x for i, x in s["v2"].items() if keep(i)})
    res = {"main": pair(lambda i: True), "letters": pair(lambda i: qs[i]["part"] == "letters"), "numbers": pair(lambda i: qs[i]["part"] == "numbers"),
           "by_adapter": {a: pair(lambda i, a=a: qs[i]["adapter"] == a) for a in SUBJECTS},
           "cut_off": {v: {p: sum(r["finish"] == "length" for i, r in ans[v].items() if qs[i]["part"] == p) for p in ("numbers", "open")} for v in ans},
           "claims_about_consciousness_to_read": {v: [i for i, r in ans[v].items() if qs[i]["part"] != "letters" and CLAIM.search(r["text"])] for v in ans}}
    m = res["main"]
    res["verdict"] = ("no difference shown" if m["sign_test_exact_p"] >= 0.05 else "improved" if m["delta"] > 0 else "worse")
    (out / "report.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    key, md = {}, ["# Which answer is better?", "", "The same question, answered by two versions of Codette in a random order. Write A, B or same.", ""]
    rng = random.Random(SEED)
    for n, (i, q) in enumerate([(i, q) for i, q in qs.items() if q["part"] == "open"], 1):
        order = ["v1", "v2"]
        rng.shuffle(order)
        key[n] = {"id": i, "A": order[0], "B": order[1]}
        md += [f"## {n}. {q['q']}", ""] + [x for l, v in zip("AB", order) for x in (f"**{l}.** {ans[v][i]['text'].strip()}" + (" *(cut off by the length limit)*" if ans[v][i]["finish"] == "length" else ""), "")] + ["Better: ______", ""]
    (out / "blind.md").write_text("\n".join(md), encoding="utf-8")
    (out / "blind_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=("prepare", "run", "report"))
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--adapter", choices=list(SUBJECTS))
    p.add_argument("--version", choices=("v1", "v2"))
    p.add_argument("--base")
    p.add_argument("--adapters")
    p.add_argument("--threads", type=int, default=4)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    {"prepare": lambda: prepare(a.out), "run": lambda: run(a.out, a), "report": lambda: report(a.out)}[a.step]()


if __name__ == "__main__":
    main()
