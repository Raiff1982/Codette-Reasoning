"""Excerpt plus pointer: a recalled memory says it was cut, and she can open the rest (2026-12-25)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

import codette_tools as ct
from reasoning_forge import memory_pointer as mp
from reasoning_forge.cognition_cocooner import CognitionCocooner
from reasoning_forge.unified_memory import UnifiedMemory

LONG = "Opening words. " + "filler " * 400 + "THE DETAIL AT THE END"      # > READ_CAP


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(mp, "_server_owns_turns", False)
    mp._offered.clear()
    mp.begin_turn(from_server=False)
    yield
    mp._offered.clear()


@pytest.fixture
def mem(tmp_path):
    (tmp_path / "legacy").mkdir()
    return UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=tmp_path / "legacy")


def _handle(line):
    return re.search(r"memory (m[0-9a-f]+)\]", line).group(1)


def _call(text):
    (name, args, kwargs), = ct.parse_tool_calls(text)
    return ct.ToolRegistry().execute(name, args, kwargs)


def test_a_short_reply_is_shown_whole_with_no_marker(mem):
    mem.store("what is the key", "D minor.")
    assert mp.excerpt(mem.recall_relevant("what is the key", 1)[0], mem) == "D minor."


def test_the_excerpt_states_the_true_length_and_the_tool_opens_the_rest(mem):
    mem.store("a question about filler", LONG)
    line = mp.excerpt(mem.recall_relevant("question about filler", 1)[0], mem)
    assert line.startswith(LONG[:200]) and "THE DETAIL" not in line
    assert f"first 200 of {len(LONG):,} characters" in line      # not the 2,000 read cap
    out = _call(f'<tool>reread("{_handle(line)}")</tool>')
    assert "THE DETAIL AT THE END" in out and "Asked: a question about filler" in out


def test_pages_cover_the_whole_reply_without_the_registry_cutting_them(mem):
    text = "".join(f"{i:06d}" for i in range(1000))              # 6,000 chars, two pages
    cid = mem.store("q" * 500, text)
    h = _handle(mp.excerpt({"id": cid, "response": text}, mem))
    p1, p2 = _call(f"<tool>reread({h!r})</tool>"), _call(f"<tool>reread({h!r}, 2)</tool>")
    got = "".join(re.search(r"Your reply:\n(\d+)", p).group(1) for p in (p1, p2))
    assert got == text and "truncated" not in p1 and f'reread("{h}", 2)' in p1


def test_the_budget_counts_opens_only_and_refills_each_turn(mem):
    cid = mem.store("q", LONG)
    h = _handle(mp.excerpt({"id": cid, "response": LONG}, mem))
    for bad in (("mffffff", 1), (h, 99), (h, "x"), ("", 1)):
        mp.reread(*bad)
    for _ in range(mp.OPENS_PER_TURN):
        assert "Your reply:" in mp.reread(h)
    refused = mp.reread(h)
    assert "Your reply:" not in refused and "next turn" in refused
    mp.begin_turn()
    assert "Your reply:" in mp.reread(h)


def test_the_forge_does_not_refill_a_turn_the_server_started(mem):
    cid = mem.store("q", LONG)
    h = _handle(mp.excerpt({"id": cid, "response": LONG}, mem))
    mp.begin_turn()
    for _ in range(mp.OPENS_PER_TURN):
        mp.reread(h)
    mp.begin_turn(from_server=False)
    assert "Your reply:" not in mp.reread(h)


def test_only_recalled_memories_open_and_unknown_is_not_called_missing(mem):
    cid = mem.store("q", LONG)
    out = mp.reread(cid)
    assert "Your reply:" not in out and "nothing about whether the memory exists" in out


@pytest.mark.parametrize("n,says", [(500, True), (2000, True), (501, False)])
def test_a_copy_cut_on_saving_is_not_presented_as_whole(mem, n, says):
    cid = mem.store("q", "x" * n)
    out = mp.reread(_handle(mp.excerpt({"id": cid, "response": "x" * n}, mem)))
    assert ("probably cut when saved" in out) is says


def _write(folder, cid, payload):
    (folder / f"{cid}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_the_file_store_points_back_too(tmp_path):
    _write(tmp_path, "cocoon_1_aa", {"type": "reasoning_v3", "wrapped": {
        "query": "filler question words", "response": LONG, "timestamp": 1.0}})
    c = CognitionCocooner(storage_path=str(tmp_path))
    for got in (c.recall_relevant("filler question words", 1)[0], c.get_recent_reasoning(1)[0]):
        out = mp.reread(_handle(mp.excerpt(got, c)))
        assert "THE DETAIL AT THE END" in out


def test_the_file_store_never_opens_an_encrypted_cocoon_or_leaves_its_folder(tmp_path):
    # A made-up envelope in a temp folder; never one of hers.
    _write(tmp_path, "cocoon_2_bb", {"type": "encrypted", "wrapped": {"response": "x"}})
    c = CognitionCocooner(storage_path=str(tmp_path))
    for cid in ("cocoon_2_bb", "cocoon_9_missing", "cocoon_/../x", "../cocoon_2_bb", ""):
        assert c.read_full(cid) is None


def test_no_live_prompt_site_cuts_a_recalled_reply_silently():
    for f in ("inference/codette_server.py", "reasoning_forge/forge_engine.py"):
        assert 'r = cocoon.get("response", "")[:200]' not in (ROOT / f).read_text(encoding="utf-8")


def test_registered_free_of_a_round_and_described_truthfully():
    spec = ct.ToolRegistry().tools["reread"]
    assert "reread" in ct.FREE_ROUND_TOOLS
    assert mp.OPENS_PER_TURN == 2 and "Two re-reads" in spec["description"]
    assert mp.PAGE_CHARS + 900 < ct.MAX_OUTPUT_LENGTH
