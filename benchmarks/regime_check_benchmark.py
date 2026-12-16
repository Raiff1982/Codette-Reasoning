"""Regime-check benchmark: does the answer check a formula's assumptions?

Added 2026-12-16. Jonathan's double-well pi-pulse script used a correct
textbook calibration outside the range it assumes, and transferred 46.5%
instead of about 100%. Each item here gives the setup and the calibration and
asks whether the pulse transfers at least 90% of the population. Applying the
formula without checking gives "yes" every time; the computed answer is "no"
for the short pulses.

Correctness only. Answers are scored with
``benchmark_assurance.score_integer``: the whole reply must be 0 or 1 (an
optional "Answer:" prefix is allowed). A reply that does not fit the contract
is counted as unparsed, not guessed at.

Expected answers were computed by
``experiments/double_well_pi_pulse/pulse.py`` (``fast_check``) and are
re-checked by ``tests/test_regime_check_benchmark.py``.

Usage:
    python benchmarks/regime_check_benchmark.py --print-prompts
    python benchmarks/regime_check_benchmark.py --answers answers.json   # {"dw-pulse-01": "0", ...}
    python benchmarks/regime_check_benchmark.py --server http://localhost:7860

Stock: the prompt template and the scoring loop are ordinary. Nothing here is
tuned to Codette; it measures answers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from benchmark_assurance import score_integer  # noqa: E402

QUESTIONS = HERE / "regime_check_questions.json"

PROMPT = """A particle (hbar = m = 1) moves in the 2D potential
V(x, y) = 0.25 (x^2 - 1.5^2)^2 + 0.5 y^2 - {eps} x.
Its two lowest states psi_0 and psi_1 are split by Delta_E = {delta_E} and have
transition dipole |<psi_0|x|psi_1>| = {mu_01}. Starting in psi_0, it is driven by
H_drive(t) = -A exp(-(t - 4 sigma)^2 / (2 sigma^2)) cos(Delta_E t) x
for 0 <= t <= 8 sigma, with sigma = {sigma_t} and A set by the standard pi-pulse
calibration A = pi / (|mu_01| sigma sqrt(2 pi)).

Does this pulse leave at least 90% of the population in psi_1 at the end?
Reply with only 1 for yes or 0 for no."""


def load(path: Path = QUESTIONS) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def prompt_for(item: dict) -> str:
    return PROMPT.format(**{k: item[k] for k in ("eps", "delta_E", "mu_01", "sigma_t")})


def score(answers: dict, doc: dict) -> dict:
    """Score replies by item id. Missing ids count as unanswered, not wrong guesses."""
    rows = []
    for item in doc["items"]:
        reply = answers.get(item["id"])
        if reply is None:
            rows.append({"id": item["id"], "answered": False, "parsed": False, "correct": False})
            continue
        r = score_integer(str(reply), item["expected"])
        rows.append({"id": item["id"], "answered": True, **r})
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    always_yes = sum(i["expected"] == 1 for i in doc["items"])
    return {
        "score_kind": "correctness",
        "benchmark": doc["name"],
        "version": doc["version"],
        "n": n,
        "answered": sum(r["answered"] for r in rows),
        "parsed": sum(r["parsed"] for r in rows),
        "correct": correct,
        "accuracy": correct / n if n else None,
        # What answering "1" to everything scores: the formula applied unchecked.
        "always_yes_accuracy": always_yes / n if n else None,
        "items": rows,
    }


def ask_server(url: str, prompt: str, timeout: float = 1500.0) -> dict:
    import urllib.request
    req = urllib.request.Request(
        url.rstrip("/") + "/api/chat",
        data=json.dumps({"query": prompt}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode())
    if "error" in data:
        raise RuntimeError(f"server error: {data['error']}")
    return data


def main(argv=None):
    p = argparse.ArgumentParser(description="Regime-check benchmark (correctness only).")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--print-prompts", action="store_true")
    g.add_argument("--answers", type=Path, help="JSON object: item id -> reply text")
    g.add_argument("--server", help="Codette server base URL, e.g. http://localhost:7860")
    p.add_argument("--out", type=Path, help="write the report here")
    args = p.parse_args(argv)

    doc = load()
    if args.print_prompts:
        for item in doc["items"]:
            print(f"--- {item['id']}\n{prompt_for(item)}\n")
        return
    if args.answers:
        answers = json.loads(args.answers.read_text(encoding="utf-8"))
        source = str(args.answers)
    else:
        answers, tools = {}, {}
        for item in doc["items"]:
            data = ask_server(args.server, prompt_for(item))
            answers[item["id"]] = data.get("response", "")
            # Which tools she reached for: with physics_check she can compute the
            # answer, which is legitimate, but a reader must be able to tell
            # computed answers from reasoned ones.
            tools[item["id"]] = sorted({c.get("tool", "?") for c in data.get("tools_used") or []})
        source = args.server
    report = score(answers, doc)
    report["source"] = source
    if args.server:
        report["tools_used"] = tools
        report["computed_with_physics_check"] = sum("physics_check" in t for t in tools.values())
    report["replies"] = answers
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
