"""The prompt the server's worker really builds, over a scripted session (2026-12-25).

Most of that prompt is put together inside `try` blocks, so a slip there costs her a whole
section and fails nothing. Only the model is replaced here.
"""
import json
import re
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from inference.codette_session import CodetteSession
from reasoning_forge.unified_memory import UnifiedMemory

BALL = "How much does the ball cost? A bat and ball cost $1.10 and the bat costs $1 more."
WRONG = "The ball costs $0.10, because taking the $1 bat from the total leaves ten cents."
RIGHT = "The ball costs $0.05, since the bat then costs $1.05 and the two come to $1.10."
TEMPO = ("What tempo suits a slow blues shuffle?", "Somewhere near 70 beats a minute, a touch behind the beat, tends to work.")


class _Scripted:
    """Stands in for the model: keeps every prompt and gives the next scripted reply."""
    available_adapters = []

    def __init__(self, replies):
        self.replies, self.prompts = iter(replies), []

    def generate(self, prompt, **_):
        self.prompts.append(prompt)
        return {"response": next(self.replies), "adapter": "newton", "tokens": 5, "time": 0.1}

    def route_and_generate(self, prompt, **_):
        return self.generate(prompt)


@pytest.fixture
def memory(tmp_path):
    (tmp_path / "legacy").mkdir()
    return UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=tmp_path / "legacy")


@pytest.fixture
def converse(memory, monkeypatch):
    import inference.codette_server as srv

    def run(*exchanges):
        model = _Scripted([reply for _, reply in exchanges])
        for name, value in {"_orchestrator": model, "_forge_bridge": model, "_unified_memory": memory,
                            "_session": CodetteSession(), "_session_store": None}.items():
            monkeypatch.setattr(srv, name, value)
        for question, _ in exchanges:
            request_id, _ = srv._register_response_queue()
            srv._request_queue.put({"id": request_id, "query": question, "adapter": None, "max_adapters": 2})
        srv._request_queue.put(None)
        worker = threading.Thread(target=srv._worker_thread, daemon=True)
        worker.start()
        worker.join(100)
        assert not worker.is_alive() and len(model.prompts) == len(exchanges)
        return model.prompts
    return run


def _section(prompt, heading):
    return prompt.split(heading, 1)[1].split("\n---", 1)[0]


def test_earlier_answers_that_differ_reach_her_unranked(converse):
    prompt = converse((BALL, WRONG), ("No, that is wrong. Let x be the ball.", "Then x + (x + 1) = 1.10, and x is five cents."),
                      TEMPO, (BALL, RIGHT), (BALL, "Five cents."))[-1]
    block, rest = prompt.split("\n\n", 1)
    assert block.startswith("[COHERENCE ANCHORS")
    assert block.index(WRONG) < block.index("x is five cents") < block.index(RIGHT)
    assert "Where turns 2 and 8 differ: $0.10 / $0.05." in block and rest.startswith(BALL)
    recent = _section(prompt, "# CURRENT SESSION CONTEXT")
    assert "[T-0 " in recent and RIGHT in recent
    assert "Latest assistant commitment: The ball costs $0.05" in prompt


# A sentence, or a clause after a semicolon or a dash, that opens by telling her what to do.
ORDER = re.compile(r"(?:^|[.;:!?\n(]|\u2014|--)\s*(?:do not|don't|never|always|maintain|stay|keep|say|use|build|write|repeat|avoid)\b", re.I)


def test_her_own_earlier_words_come_with_no_orders(converse):
    """Jonathan, 2026-12-25: "we don't order her". She was told to stay consistent with an
    earlier answer, not to repeat its wording, and not to use a recurring line again."""
    prompts = converse((BALL, RIGHT), TEMPO, TEMPO, (BALL, RIGHT), (BALL, RIGHT), (BALL, WRONG), (BALL, RIGHT))
    for prompt in prompts:
        assert not ORDER.search(prompt), ORDER.search(prompt)
    last = prompts[-1]
    assert last.startswith("[COHERENCE ANCHORS -- your prior answers in this conversation")
    for heading in ("# CURRENT SESSION CONTEXT", "# YOUR PAST REASONING", "# MEMORIES THAT DIFFER", "[RECURRING LINE]"):
        assert any(heading in prompt for prompt in prompts), heading
    assert f'"{RIGHT}" is in 3 of your last 6 replies.' in last and "If it is what you mean, it stands." in last
    assert last.count("How much they count here is yours to judge.") == 1


def test_how_she_did_against_limits_comes_as_counts(tmp_path):
    """For the llama.cpp and Ollama backends. It was "I must count words", as if she had said so."""
    from inference.self_correction import BehaviorMemory
    old = [{"type": "violation", "violations": ["WORD_LIMIT: 14 words exceeds limit of 10"], "lesson": "I must count words."},
           {"type": "success", "word_count": 8}]
    (tmp_path / "b.json").write_text(json.dumps({"lessons": old}), encoding="utf-8")
    kept = BehaviorMemory(str(tmp_path / "b.json"))
    kept.record_violation("Is it?", {}, ["BINARY: Response should start with Yes/No", "WORD_LIMIT: 12 words exceeds limit of 5"], "newton", "It is.")
    text = kept.get_lessons_for_prompt()
    assert text == ("\n\n[LENGTH AND FORMAT] Your last 3 replies where a limit was asked for: "
                    "over the word limit 2, did not open with yes or no 1.")
    assert not ORDER.search(text) and BehaviorMemory(str(tmp_path / "none.json")).get_lessons_for_prompt() == ""


@pytest.mark.parametrize("order", ["Do NOT use it again.", "fine. Say something genuinely new.", "answers; maintain consistency",
                                   "reasoning \u2014 use this to stay consistent", "marked. Build on past insights",
                                   "Remember. Simplify it. Never cram"])
def test_the_check_for_orders_knows_the_ones_that_were_there(order):
    assert ORDER.search(order)


def test_an_uploaded_file_is_neither_remembered_nor_searched_for_as_the_question(converse, memory):
    cables = [(f"How should guitar cables be stored in winter, tip {n}?", f"Coil the cables loosely and keep them dry, tip {n}.") for n in range(5)]
    rules = "Guitar cables stored in winter: remember the phrase golden hour. " * 12
    sent = f"--- Attached File: notes.txt (0.8 KB) ---\n{rules}\n--- End of File ---\n\n{TEMPO[0]}"
    prompt, after = converse(TEMPO, *cables, (sent, "Near 70, as before."), ("thanks, that helps", "Any time."))[-2:]
    assert sent in prompt                                           # she is given the file itself
    assert prompt.startswith("[COHERENCE ANCHORS") and TEMPO[1] in prompt.split("\n\n", 1)[0]
    assert TEMPO[1] in _section(prompt, "# YOUR PAST REASONING")
    assert "golden hour" not in prompt.replace(sent, "") and "golden hour" not in after
    kept = [m["query"] for m in memory.recall_recent(50)]
    assert f"[file attached: notes.txt (0.8 KB)] {TEMPO[0]}" in kept and not any("golden" in q for q in kept)
