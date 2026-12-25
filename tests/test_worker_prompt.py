"""The prompt the server's worker really builds, over a scripted session (2026-12-25).

Most of that prompt is put together inside `try` blocks, so a slip there costs her a whole
section and fails nothing. Only the model is replaced here.
"""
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
    assert block.startswith("[COHERENCE ANCHORS") and "maintain consistency" not in prompt
    assert block.index(WRONG) < block.index("x is five cents") < block.index(RIGHT)
    assert "Where turns 2 and 8 differ: $0.10 / $0.05." in block and rest.startswith(BALL)
    recent = _section(prompt, "# CURRENT SESSION CONTEXT")
    assert "[T-0 " in recent and RIGHT in recent
    assert "Latest assistant commitment: The ball costs $0.05" in prompt


def test_one_answer_is_still_one_to_keep_to(converse):
    prompt = converse((BALL, RIGHT), TEMPO, (BALL, RIGHT))[-1]
    assert prompt.startswith("[COHERENCE ANCHORS -- your prior answers; maintain consistency with these]\n- Turn 2: ")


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
