"""Cocoon ids are random and a write never replaces an existing cocoon (2026-12-16).

Action list item 7. Every test writes into a temp directory; none opens a real
cocoon. The encrypted case checks only the machinery (the file is skipped by
is_private_envelope), never what is inside.
"""
import json
import re
import sqlite3
from pathlib import Path

import pytest

from reasoning_forge import cocoon_files
from reasoning_forge.cocoon_files import is_private_envelope, new_cocoon_id
from reasoning_forge.cognition_cocooner import CognitionCocooner

ID_RE = re.compile(r"^cocoon_\d+_[0-9a-f]{16}$")


def test_id_shape_keeps_glob_prefix_and_is_random():
    ids = {new_cocoon_id(1_700_000_000) for _ in range(20_000)}
    assert len(ids) == 20_000                       # same second, no clash
    assert all(ID_RE.match(i) for i in ids)
    assert all(i.startswith("cocoon_1700000000_") for i in ids)


def test_many_wraps_in_one_second_keep_every_file(tmp_path):
    c = CognitionCocooner(storage_path=str(tmp_path))
    ids = [c.wrap({"n": i}, type_="prompt") for i in range(300)]
    assert len(set(ids)) == 300
    assert len(list(tmp_path.glob("cocoon_*.json"))) == 300


def test_clash_draws_a_new_id_and_never_overwrites(tmp_path, monkeypatch):
    c = CognitionCocooner(storage_path=str(tmp_path))
    first = c.wrap({"n": 1})
    before = (tmp_path / f"{first}.json").read_bytes()

    drawn = iter([first, first, "cocoon_1_00000000000000ff"])
    monkeypatch.setattr(cocoon_files, "new_cocoon_id", lambda ts=None: next(drawn))
    second = c.wrap({"n": 2})

    assert second == "cocoon_1_00000000000000ff"
    assert (tmp_path / f"{first}.json").read_bytes() == before


def test_clash_every_time_raises_rather_than_overwrite(tmp_path, monkeypatch):
    c = CognitionCocooner(storage_path=str(tmp_path))
    first = c.wrap({"n": 1})
    before = (tmp_path / f"{first}.json").read_bytes()
    monkeypatch.setattr(cocoon_files, "new_cocoon_id", lambda ts=None: first)
    with pytest.raises(FileExistsError):
        c.wrap({"n": 2})
    assert (tmp_path / f"{first}.json").read_bytes() == before


def test_encrypted_write_still_skipped_by_sweeps(tmp_path):
    fernet = pytest.importorskip("cryptography.fernet")
    c = CognitionCocooner(storage_path=str(tmp_path),
                          encryption_key=fernet.Fernet.generate_key())
    cid = c.wrap_encrypted({"test": "fixture"})
    assert ID_RE.match(cid)
    # Machinery only: the type tag is still first, so every sweep skips it.
    assert is_private_envelope(tmp_path / f"{cid}.json")
    assert list(cocoon_files.conversation_cocoons(tmp_path)) == []


def test_v3_writer_uses_random_ids(tmp_path):
    c = CognitionCocooner(storage_path=str(tmp_path))

    class V3:
        timestamp = 1_700_000_000.5

        def to_dict(self):
            return {"serialization_version": "3.0"}

    ids = [c.wrap_reasoning("q", "r", adapter="t", v3_cocoon=V3()) for _ in range(50)]
    ids = [i for i in ids if i]  # "" when the harness guard skips the write
    if not ids:
        pytest.skip("write skipped by the harness-traffic guard")
    assert len(set(ids)) == len(ids)
    for i in ids:
        assert i.startswith("cocoon_1700000000_") and ID_RE.match(i)
        assert json.loads((tmp_path / f"{i}.json").read_text("utf-8"))["id"] == i


def test_unified_memory_same_query_same_second_keeps_both(tmp_path):
    from reasoning_forge.unified_memory import UnifiedMemory
    m = UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=tmp_path / "none")
    a = m.store("same question", "first answer")
    b = m.store("same question", "second answer")
    assert a != b
    with sqlite3.connect(tmp_path / "m.db") as con:
        rows = con.execute("SELECT response FROM cocoons WHERE query=?",
                           ("same question",)).fetchall()
    assert sorted(r[0] for r in rows) == ["first answer", "second answer"]
