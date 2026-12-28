"""The calculator as connected to her replies (reasoning_forge/calculator.py)."""
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "benchmarks")]
import calculator_gate as g  # noqa: E402
import calculator_gate2 as h  # noqa: E402
import calculator_trial as c  # noqa: E402
from reasoning_forge import calculator as calc  # noqa: E402

BIKE = "I bought a bike for $150, spent $65 fixing it, and sold it for $190. How did I do?"


class Engine:
    def __init__(self, reply):
        self.asked, self._llm = [], self
        self.reply = reply

    def create_chat_completion(self, messages, **k):
        self.asked.append((messages, k))
        return {"choices": [{"message": {"content": self.reply}}]}


def test_it_agrees_with_the_version_that_was_tested():
    n = 0
    for f in ("calculator_trial_2026-12-27", "calculator_gate_2026-12-28", "calculator_gate2_2026-12-28"):
        for r in map(json.loads, (ROOT / "benchmarks/results" / f / "answers.jsonl").read_text(encoding="utf-8").splitlines()):
            if r["w"] == "sum":
                n += 1
                assert calc.result_for(r["q"], lambda q: r["text"]) == h.result_for(r["q"], lambda q: r["text"])
    assert n > 80
    assert calc.SUM_ASK == c.SUM_ASK and calc.SUM_SYSTEM == c.SUM_SYSTEM
    assert c.with_result("Q", ("1 - 2", -1)) == "Q\n\n" + calc.note(("1 - 2", -1)) and c.with_result("Q", ("2 - 1", 1)) == "Q\n\n" + calc.note(("2 - 1", 1))


def test_the_result_stands_beside_the_question():
    e = Engine("190 - 150 - 65")
    note, used = calc.for_question(BIKE, e)
    assert note == "(Worked out by a calculator: 190 - 150 - 65 = -25. The result is below zero.)" and used == {"sum": "190 - 150 - 65", "result": -25}
    assert e.asked[0][1] == {"temperature": 0.0, "max_tokens": 60}


@pytest.mark.parametrize("reply", ["150 + 65 - 190", "190 - 150", "none", "", None, "I think you made $75."])
def test_anything_doubtful_changes_nothing(reply):
    assert calc.for_question(BIKE, Engine(reply)) == (None, None)


def test_other_questions_never_reach_her_as_a_sum():
    e = Engine("1 - 1")
    for q in g.LEAVE + c.NO_SUM + ["I want to die", "I lost $300 and I can't go on"]:
        assert calc.for_question(q, e) == (None, None)
    assert not e.asked


def test_the_switch_and_engines_without_the_door(monkeypatch):
    assert calc.for_question(BIKE, types.SimpleNamespace()) == (None, None)
    e = Engine("190 - 150 - 65")
    monkeypatch.setenv("CODETTE_CALCULATOR", "0")
    assert calc.for_question(BIKE, e) == (None, None) and not e.asked


def test_the_server_adds_it_last_and_not_on_a_care_message():
    t = (ROOT / "inference/codette_server.py").read_text(encoding="utf-8")
    i = t.index("calculator.for_question(query, orch)")
    assert 'if not request.get("care_facts"):' in t[i - 300:i] and t.index("_forge_bridge.generate(", i) > i
    assert 'response_data["calculator"] = result["calculator"]' in t


def test_quantum_has_the_words_jonathan_chose():
    from reasoning_forge.perspective_registry import PERSPECTIVES
    p = PERSPECTIVES["quantum"]
    assert not any("most reduce" in x for x in p.answer_must) and len(p.answer_must) == 3 and "collapse" not in p.goal
