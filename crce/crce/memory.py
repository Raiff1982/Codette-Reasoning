"""Opt-in local memory sidecar, not a native Codette v3 cocoon writer."""
from dataclasses import dataclass
import sqlite3
from typing import Protocol

@dataclass(frozen=True)
class Record:
    run_id: str
    scope: str
    text: str

class Memory(Protocol):
    def recent(self, scope: str, limit: int) -> tuple[Record, ...]: ...
    def commit(self, record: Record) -> None: ...

class SQLiteMemory:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS crce_memory (run_id TEXT PRIMARY KEY, scope TEXT NOT NULL, text TEXT NOT NULL)")
        self.db.commit()

    def recent(self, scope, limit=5):
        if not 0 <= limit <= 100:
            raise ValueError("limit out of range")
        return tuple(Record(*row) for row in self.db.execute(
            "SELECT run_id, scope, text FROM crce_memory WHERE scope=? ORDER BY rowid DESC LIMIT ?", (scope,limit)))

    def commit(self, record):
        with self.db:
            self.db.execute("INSERT INTO crce_memory VALUES (?,?,?)", (record.run_id,record.scope,record.text))

    def delete_scope(self, scope):
        with self.db:
            self.db.execute("DELETE FROM crce_memory WHERE scope=?", (scope,))

    def close(self):
        self.db.close()
