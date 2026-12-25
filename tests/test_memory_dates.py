"""An imported memory keeps the date it was said, or says that nobody knows it (2026-12-25)."""
import json
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reasoning_forge import memory_pointer as mp
from reasoning_forge.cocoon_files import new_cocoon_id
from reasoning_forge.unified_memory import UnifiedMemory

MARCH = 1772445600.0                                  # 2026-03-02, 10:00 UTC


def _legacy(folder, *records):
    folder.mkdir(exist_ok=True)
    for i, r in enumerate(records):
        (folder / f"cocoon_{1700000000 + i}_{i:04d}.json").write_text(json.dumps(r), encoding="utf-8")
    return folder


def _exchange(q, r="A reply.", **extra):
    return {"type": "reasoning_v3", "wrapped": {"query": q, "response": r, **extra.pop("wrapped", {})}, **extra}


def _open(tmp_path, *records):
    return UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=_legacy(tmp_path / "old", *records))


def _row(mem, q):
    return next(r for r in mem.search(q, 50) if r["query"] == q)


def test_an_import_keeps_the_date_each_exchange_was_said(tmp_path):
    mem = _open(tmp_path, _exchange("inner date", wrapped={"timestamp": MARCH}),
                _exchange("outer date", timestamp=MARCH + 60),
                {"title": "written date", "summary": "A founding memory.", "timestamp": "2026-03-02T10:00:00Z"})
    got = {q: _row(mem, q)["timestamp"] for q in ("inner date", "outer date", "written date")}
    assert got == {"inner date": MARCH, "outer date": MARCH + 60, "written date": MARCH}
    assert mp.said_when(_row(mem, "inner date"), mem).startswith("2026-03-0")


def test_the_emg_files_keep_theirs(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    (old / "a.cocoon").write_text(json.dumps(
        {"timestamp_unix": MARCH, "metadata": {"context": "an older memory format"}}), encoding="utf-8")
    mem = UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=old)
    assert _row(mem, "an older memory format")["timestamp"] == MARCH


@pytest.mark.parametrize("bad", [None, "", "yesterday", 0, -5, 1e300, float("nan"), 4102444800.0])
def test_an_unusable_date_is_said_to_be_unknown_not_shown_as_the_import_day(tmp_path, bad):
    mem = _open(tmp_path, _exchange("no usable date", timestamp=bad, wrapped={"metadata": {"domain": "music"}}))
    row = _row(mem, "no usable date")
    assert row["domain"] == "music" and row["metadata"]["domain"] == "music"      # nothing else lost
    today = time.strftime("%Y-%m-%d")
    assert mp.said_when(row, mem) == f"date not recorded (imported {today})"


def test_rows_an_earlier_import_already_misdated_are_recognised(tmp_path):
    mem = _open(tmp_path)
    ids = [mem.store(f"imported long ago {i}", "x" * 300, timestamp=MARCH + i / 100) for i in range(12)]
    said = mem.store("said to her that week", "x" * 300, timestamp=MARCH + 400)
    assert "date not recorded (imported 2026-03-0" in mp.said_when(mem.read_full(ids[3]))
    assert re.fullmatch(r"2026-03-0\d \d\d:\d\d", mp.said_when(mem.read_full(said)))


def test_a_live_exchange_and_its_copies_are_not_taken_for_an_import(tmp_path):
    mem = _open(tmp_path)
    ids = [mem.store("one busy turn", f"copy {i}") for i in range(4)]
    assert mem.import_date(mem.read_full(ids[0])) is None
    assert mem.read_full(ids[0])["timestamp"] == pytest.approx(time.time(), abs=60)


def test_reread_says_when_the_date_is_unknown(tmp_path):
    mem = _open(tmp_path, _exchange("long and undated", "word " * 200))
    mp._offered.clear()
    mp.begin_turn(from_server=False)
    line = mp.excerpt(_row(mem, "long and undated"), mem)
    out = mp.reread(re.search(r"memory (m[0-9a-f]+)\]", line).group(1))
    assert "date not recorded (imported " in out.splitlines()[0]


def test_an_id_carries_the_date_given(tmp_path):
    assert _open(tmp_path).store("q", "r", timestamp=MARCH).startswith(f"cocoon_{int(MARCH)}_")
    assert new_cocoon_id(MARCH).split("_")[1] == str(int(MARCH))
