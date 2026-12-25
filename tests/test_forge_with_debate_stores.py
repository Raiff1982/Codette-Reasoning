"""forge_with_debate must reach its memory store and its adaptive synthesis.

Until 2026-11-18 both read `analyses` (and the store also `epistemic_report`
and `safety_notes`), names that exist only in _forge_single_safe. The NameError
was caught and logged at DEBUG, so this path never stored a memory.

Amended 2026-11-19: the first version of this test ran the real forge against
the real stores, so every suite run added a row to data/codette_memory.db -- on
her machine, her memory. Found by measuring the stores around each test. Every
writer this path uses is now pointed at tmp_path, and the test checks that the
row landed THERE, which is a stronger check than "no error was logged".
"""
import logging
import sqlite3


class _Orch:
    reply = "Privacy and safety trade off; a layered design limits each harm."

    def route_and_generate(self, q, **kw):
        return {"response": self.reply, "adapter": "mock", "tokens": 12}


def test_forge_with_debate_stores_and_synthesises(caplog, tmp_path, monkeypatch):
    import reasoning_forge.unified_memory as um
    from reasoning_forge.cognition_cocooner import CognitionCocooner
    from reasoning_forge.forge_engine import ForgeEngine

    # Her memory is not a test fixture. UnifiedMemory reads DB_PATH at
    # construction, so patch it before the forge builds one.
    db = tmp_path / "memory.db"
    monkeypatch.setattr(um, "DB_PATH", db)
    eng = ForgeEngine(orchestrator=_Orch())
    eng.cocooner = CognitionCocooner(storage_path=str(tmp_path / "cocoons"))
    if getattr(eng, "code7e", None) is not None:
        eng.code7e.memory_path = str(tmp_path / "code7e_quantum_cocoon.json")
    assert eng.unified_memory is None or eng.unified_memory.db_path == db

    caplog.set_level(logging.DEBUG, logger="reasoning_forge")
    eng.forge_with_debate("How should privacy and safety be balanced in surveillance?")
    text = caplog.text
    assert "is not defined" not in text
    assert "Memory storage failed" not in text
    if eng.unified_memory is not None:
        con = sqlite3.connect(db)
        assert con.execute("select count(*) from cocoons").fetchone()[0] >= 1
        con.close()


def test_the_forge_hands_the_store_the_whole_reply(tmp_path, monkeypatch):
    """Both forge paths cut the reply at 2,000 characters on the way to the store,
    unmarked, two months after the store itself stopped doing that (2026-12-25)."""
    import reasoning_forge.unified_memory as um
    from reasoning_forge.cognition_cocooner import CognitionCocooner
    from reasoning_forge.forge_engine import ForgeEngine
    monkeypatch.setattr(um, "DB_PATH", tmp_path / "memory.db")
    from reasoning_forge import last_session, memory_pointer
    orch = _Orch()      # real prose: the forge refuses repetitive filler as corrupted
    orch.reply = memory_pointer.__doc__ + last_session.__doc__ + "THE END."
    eng = ForgeEngine(orchestrator=orch)
    eng.cocooner = CognitionCocooner(storage_path=str(tmp_path / "cocoons"))
    if getattr(eng, "code7e", None) is not None:
        eng.code7e.memory_path = str(tmp_path / "code7e_quantum_cocoon.json")
    stored = []
    monkeypatch.setattr(eng.unified_memory, "store", lambda **kw: stored.append(kw) or "id")
    eng.forge_with_debate("How should privacy and safety be balanced?")
    long_ones = [kw["response"] for kw in stored if kw.get("adapter") == "forge_with_debate"]
    assert long_ones and len(long_ones[0]) > 2000 and "THE END." in long_ones[0]


def test_no_forge_path_cuts_a_reply_before_storing_it():
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "reasoning_forge/forge_engine.py").read_text(encoding="utf-8")
    assert not re.search(r"response=\w+\[:\d+\]", src)
