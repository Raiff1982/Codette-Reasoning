"""An imported memory keeps the date it was said, or says that nobody knows it (2026-12-25)."""
import json
import re
import sqlite3
import sys
import time
from contextlib import closing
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
    assert mp.said_when(_row(mem, "inner date")).startswith("2026-03-0")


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
    assert mp.said_when(row) == f"date not recorded (imported {today})"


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


# ── Rows imported before 2026-12-25, which all carry the moment of the import ──
IMPORTED = MARCH + 40 * 86400
FILES = (_exchange("What is a chorus pedal?", "It doubles the signal, slightly detuned.", timestamp=MARCH),
         _exchange("How do I mic an amp?", "Start close to the cone.", wrapped={"timestamp": MARCH + 3600}),
         {"title": "A founding memory", "summary": "Written down without a date."})


def _as_the_old_import_left_it(tmp_path, *records):
    mem = _open(tmp_path, *records)
    for i, row in enumerate(mem._conn.execute("SELECT id, metadata_json FROM cocoons ORDER BY rowid").fetchall()):
        meta = json.loads(row["metadata_json"])
        meta.pop("imported_at", None)
        mem._conn.execute("UPDATE cocoons SET timestamp = ?, metadata_json = ? WHERE id = ?",
                          (IMPORTED + i * 0.15, json.dumps(meta), row["id"]))
    mem._conn.execute("PRAGMA user_version = 0")
    mem._conn.commit()
    return mem


def _reopen(mem):
    mem.close()
    return UnifiedMemory(db_path=mem.db_path, legacy_dir=mem.legacy_dir)


def _all(path):
    with closing(sqlite3.connect(str(path))) as c:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute("SELECT * FROM cocoons ORDER BY rowid")]


def test_imported_memories_get_back_the_date_they_were_said(tmp_path):
    mem = _as_the_old_import_left_it(tmp_path, *FILES)
    live = mem.store("How do I mic an amp?", "Start close to the cone.", timestamp=IMPORTED + 7200)
    before = _all(mem.db_path)
    mem = _reopen(mem)
    after = _all(mem.db_path)
    assert [r["timestamp"] for r in after] == [MARCH, MARCH + 3600, IMPORTED + 0.3, IMPORTED + 7200]
    assert after[3] == before[3] and after[3]["id"] == live         # said again later, and dated then
    dates = ("timestamp", "metadata_json")
    assert [{k: v for k, v in r.items() if k not in dates} for r in after] == \
           [{k: v for k, v in r.items() if k not in dates} for r in before]
    # What each row said before is still on record, in the row and in the copy.
    assert _row(mem, "What is a chorus pedal?")["metadata"]["date_restored"] == {"imported_at": IMPORTED}
    assert _all(tmp_path / "m.before_date_restore.db") == before
    assert mp.said_when(_row(mem, "What is a chorus pedal?")).startswith("2026-03-0")
    assert mp.said_when(_row(mem, "A founding memory")).startswith("date not recorded (imported 2026-04-1")


def test_it_happens_once(tmp_path, monkeypatch):
    mem = _reopen(_as_the_old_import_left_it(tmp_path, *FILES))
    once = _all(mem.db_path)
    monkeypatch.setattr(UnifiedMemory, "_legacy_exchanges", lambda *a: pytest.fail("read the old files again"))
    assert _all(_reopen(mem).db_path) == once


@pytest.mark.parametrize("fails", ["the copy", "halfway through the rows"])
def test_a_failure_changes_nothing_and_it_is_tried_again(tmp_path, monkeypatch, caplog, fails):
    mem = _as_the_old_import_left_it(tmp_path, *FILES)
    before = _all(mem.db_path)
    with monkeypatch.context() as m:
        if fails == "the copy":
            m.setattr("reasoning_forge.unified_memory.closing", lambda *_: (_ for _ in ()).throw(OSError("disk full")))
        else:
            mem._conn.execute("CREATE TRIGGER stop BEFORE UPDATE ON cocoons WHEN old.rowid = 2 "
                              "BEGIN SELECT RAISE(ABORT, 'disk full'); END")
        mem = _reopen(mem)
    assert "nothing was changed: " in caplog.text and "disk full" in caplog.text
    assert _all(mem.db_path) == before and mem.recall_relevant("mic an amp", 1)     # she still has her memory
    mem._conn.execute("DROP TRIGGER IF EXISTS stop")
    assert _all(_reopen(mem).db_path)[0]["timestamp"] == MARCH


def test_the_same_words_said_twice_keep_their_order(tmp_path):
    mem = _as_the_old_import_left_it(tmp_path, *(
        _exchange(q, "Hello, Jonathan.", timestamp=MARCH + t) for q, t in (("hi", 0), ("hey", 60), ("hi", 120))))
    assert [r["timestamp"] for r in _all(_reopen(mem).db_path)] == [MARCH, MARCH + 60, MARCH + 120]


def test_a_question_tidied_in_its_file_is_still_found(tmp_path):
    mem = _as_the_old_import_left_it(tmp_path, *FILES)
    mem._conn.execute("UPDATE cocoons SET query = query || ? WHERE query LIKE 'How do I mic%'",
                      ("\n\n---\n# ACTIVE CONTINUITY SUMMARY\nSession focus: amps.\n---",))
    # The same reply to another question is another exchange.
    mem._conn.execute("UPDATE cocoons SET query = 'What is that noise?' WHERE query LIKE 'What is a chorus%'")
    mem._conn.commit()
    after = _all(_reopen(mem).db_path)
    assert after[1]["timestamp"] == MARCH + 3600 and "imported_at" in after[0]["metadata_json"]


@pytest.mark.parametrize("files_exist", [True, False])
def test_a_store_that_was_never_imported_is_left_alone(tmp_path, files_exist):
    """Her first exchanges are dated correctly, and their files were written along with them."""
    mem = _open(tmp_path)
    if files_exist:
        _legacy(tmp_path / "old", *(_exchange(f"question {i}", "A reply.", timestamp=MARCH + i - 0.2) for i in range(3)))
    for i in range(3):
        mem.store(f"question {i}", "A reply.", timestamp=MARCH + i)
    mem._conn.execute("PRAGMA user_version = 0")
    before = _all(mem.db_path)
    assert _all(_reopen(mem).db_path) == before and not (tmp_path / "m.before_date_restore.db").exists()


def test_an_import_whose_files_are_gone_is_marked_as_undated(tmp_path):
    mem = _as_the_old_import_left_it(tmp_path, *(_exchange(f"question {i}", timestamp=MARCH) for i in range(12)))
    for f in mem.legacy_dir.iterdir():
        f.unlink()
    mem = _reopen(mem)
    assert mp.said_when(_row(mem, "question 3")).startswith("date not recorded (imported 2026-04-1")


def test_her_private_files_are_not_opened_for_it(tmp_path, monkeypatch):
    mem = _as_the_old_import_left_it(tmp_path, *FILES)
    private = tmp_path / "old" / "cocoon_1700000001_private.json"
    private.write_text(json.dumps({"type": "encrypted", "wrapped": "gAAAAA-not-readable"}, indent=2), encoding="utf-8")
    opened, real = [], open
    monkeypatch.setattr("builtins.open", lambda f, mode="r", *a, **k: (opened.append((Path(f).name, mode)), real(f, mode, *a, **k))[1])
    _reopen(mem)
    # Only the few bytes that say what kind of file it is ("rb"), as for every other file.
    assert [mode for name, mode in opened if name == private.name] == ["rb"]
    assert len([1 for name, mode in opened if mode == "r"]) == len(FILES)
