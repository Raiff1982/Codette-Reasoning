"""
Codette Unified Memory — SQLite + FTS5 Backed Cocoon Store
===========================================================

Consolidates three previously separate memory systems:
1. CognitionCocooner (JSON files on disk)
2. LivingMemoryKernel (in-memory MemoryCocoons)
3. CodetteSession (SQLite conversation state)

Into ONE system with:
- SQLite backing for persistence + ACID guarantees
- FTS5 full-text search for fast relevance matching (replaces O(n) file scan)
- In-memory LRU cache for hot cocoons
- Unified API for store/recall/search
- Migration from legacy JSON cocoons on first load

Schema:
    cocoons(id, query, response, adapter, domain, complexity, emotion,
            importance, timestamp, metadata_json)
    cocoons_fts(query, response)  -- FTS5 virtual table

Author: Jonathan Harrison (Raiff's Bits LLC)
"""

import json
import math
import sqlite3
import threading
from contextlib import closing

# Shared cocoon-quality signal (demotion-only; see cocoon_authority.py). Guarded
# import so recall degrades to unfiltered behaviour if the module is unavailable.
try:
    from reasoning_forge.cocoon_authority import authority as _cocoon_authority
except Exception:  # pragma: no cover
    try:
        from cocoon_authority import authority as _cocoon_authority
    except Exception:
        _cocoon_authority = None
import time
import hashlib
import os
import logging
import datetime as _dt

# ── When the stored `success` flag started meaning what it says ───────────────
#
# Until 2026-08-13, `codette_server` set a cocoon's `success` field to False on
# ANY warning from `behavior_governor.post_validate`. The dominant contributor
# was `_did_answer_question`, a keyword-overlap check its own docstring measures
# as inverted — it passed parroted responses at 100% and real answers at 47.5%,
# and fired on roughly half of all turns.
#
# So for every cocoon written before that fix, `success` is not a quality
# reading. Measured over the 3,841 cocoons in the live store, responses that
# echo their own query carry a mean success_score of 0.928 against 0.633 for
# everything else — a 47% advantage, to exactly the responses the flag existed
# to catch. Recall ranked on it, so her echoes were retrieved first and injected
# into the following turn.
#
# Cocoons older than this are not rewritten and not deleted. The flag is simply
# not consulted for the period in which it cannot mean what it says, and the
# ranking renormalises over the signals that were actually measured. If nothing
# in the store is newer than this, the success term drops out entirely — which
# is the honest state until real readings accumulate.
SUCCESS_FLAG_TRUSTED_FROM = _dt.datetime(2026, 8, 13, 8, 0, 0).timestamp()
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from collections import OrderedDict

logger = logging.getLogger(__name__)

# Recall's recency term does not decay inside this window — see the note at the
# scoring site. Sourced from behavior_governor so the two clocks cannot drift:
# the identity clock and the recall clock had the same defect, and fixing one
# with a private copy of the constant is how this repository grew two identity
# denial lists with different behaviour.
try:
    from reasoning_forge.behavior_governor import CONVERSATION_CONTINUITY_WINDOW as _CONTINUITY_WINDOW
except Exception:  # pragma: no cover - import-order fallback only
    _CONTINUITY_WINDOW = 900.0

# Through runtime_root() (2026-11-19): the repository, as before, unless
# CODETTE_RUNTIME_ROOT is set -- which only the test suite does.
try:
    from reasoning_forge.runtime_paths import runtime_root as _runtime_root
except ImportError:                     # imported as a bare module
    from runtime_paths import runtime_root as _runtime_root
DB_DIR = _runtime_root() / "data"
DB_PATH = DB_DIR / "codette_memory.db"
LEGACY_COCOON_DIR = Path(__file__).parent.parent / "cocoons"

# In-memory cache size
CACHE_MAX = 200

# The lexical wash needs a corpus big enough that its 2% "prevalent" threshold
# means something. In a small store every n-gram of a one-off answer is >= 2% of
# the documents (1 of 41 is 2.4%), so a specific answer reads as filler: a
# 360-cocoon sample floored 27 responses where her 2,866-cocoon store demotes 46
# (1.6%). Below this many documents the wash is not applied at all.
WASH_MIN_DOCS = 300


class UnifiedMemory:
    """
    Single source of truth for all Codette memory.

    Replaces CognitionCocooner + LivingMemoryKernel + session memory
    with one SQLite-backed store using FTS5 for fast relevance search.
    """

    def _wash_for(self, cocoon: Dict) -> float:
        """Washed-weight demotion factor in [FLOOR, 1.0] for one recalled cocoon.

        lexical_whitening, wired 2026-10-01 after being dark since 2026-08-12. It
        asks whether a response says anything louder than its own neighbourhood
        (same adapter) already says. Measured on her full conversation store
        (2,866): it demotes 1.6% and cocoon_authority flags 15.2%, with almost no
        overlap -- so it finds filler the authority layer misses and leaves the
        rest alone. DEMOTION-ONLY like authority (never above 1.0), cannot
        invert an ordering by boosting, and a response shorter than the module's
        MIN_WORDS is untouched.

        The corpus profile is built lazily from the store itself and rebuilt every
        six hours. Disable with CODETTE_WASH_RECALL=0. Any failure returns 1.0:
        a wash that cannot run must not demote anything.
        """
        import os as _os
        if _os.environ.get("CODETTE_WASH_RECALL", "1") == "0":
            return 1.0
        try:
            now = time.time()
            prof = getattr(self, "_wash_profile", None)
            if prof is None or now - getattr(self, "_wash_built", 0.0) > 6 * 3600:
                with self._wash_lock:
                    prof = getattr(self, "_wash_profile", None)
                    if prof is None or now - getattr(self, "_wash_built", 0.0) > 6 * 3600:
                        from reasoning_forge.lexical_whitening import CorpusProfile
                        cur = self._conn.cursor()
                        cur.execute("SELECT response, adapter, query FROM cocoons "
                                    "ORDER BY timestamp DESC LIMIT 6000")
                        rows = [(r["response"] or "", r["adapter"] or "unknown",
                                 r["query"] or "") for r in cur.fetchall()]
                        prof = CorpusProfile.build(rows, n=5)
                        self._wash_profile, self._wash_built = prof, now
            if getattr(prof, "total_docs", 0) < WASH_MIN_DOCS:
                return 1.0
            from reasoning_forge.lexical_whitening import washed_weight
            return float(washed_weight(cocoon.get("response", "") or "",
                                       cocoon.get("adapter", "unknown") or "unknown", prof))
        except Exception as e:
            logger.debug(f"wash skipped: {e}")
            return 1.0

    def __init__(self, db_path: Optional[Path] = None,
                 legacy_dir: Optional[Path] = None):
        self._wash_lock = threading.Lock()
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.legacy_dir = legacy_dir or LEGACY_COCOON_DIR

        # In-memory LRU cache (id -> cocoon dict)
        self._cache: OrderedDict = OrderedDict()

        # Serialize all writes — SQLite's shared connection isn't write-safe across threads.
        # Reads are safe because WAL mode (set below) allows concurrent readers.
        self._write_lock = threading.Lock()

        # Initialize database
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # WAL mode: readers don't block writers and writers don't block readers.
        # This is the single biggest concurrency win for a multi-threaded server.
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._init_schema()

        # Stats
        self._total_stored = self._count()
        self._cache_hits = 0
        self._cache_misses = 0

        # Migrate legacy cocoons on first use
        if self._total_stored == 0:
            if self.legacy_dir.exists():
                self._migrate_legacy()
            self._conn.execute(f"PRAGMA user_version = {self.DATES_KEPT}")
        else:
            try:
                self._restore_import_dates()
            except Exception as e:      # her memory opens either way; tried again next time
                logger.warning("Dates of imported memories not restored, nothing was changed: %s: %s",
                               type(e).__name__, e)

        logger.info(f"UnifiedMemory: {self._total_stored} cocoons in {self.db_path}")

    def _init_schema(self):
        """Create tables and FTS5 index if they don't exist."""
        cur = self._conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS cocoons (
                id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                response TEXT NOT NULL,
                adapter TEXT DEFAULT 'unknown',
                domain TEXT DEFAULT 'general',
                complexity TEXT DEFAULT 'MEDIUM',
                emotion TEXT DEFAULT 'neutral',
                importance INTEGER DEFAULT 7,
                timestamp REAL NOT NULL,
                metadata_json TEXT DEFAULT '{}'
            )
        """)

        # FTS5 virtual table for fast full-text search
        cur.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS cocoons_fts
            USING fts5(query, response, content='cocoons', content_rowid='rowid')
        """)

        # Triggers to keep FTS in sync
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS cocoons_ai AFTER INSERT ON cocoons BEGIN
                INSERT INTO cocoons_fts(rowid, query, response)
                VALUES (new.rowid, new.query, new.response);
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS cocoons_ad AFTER DELETE ON cocoons BEGIN
                INSERT INTO cocoons_fts(cocoons_fts, rowid, query, response)
                VALUES ('delete', old.rowid, old.query, old.response);
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS cocoons_au AFTER UPDATE ON cocoons BEGIN
                INSERT INTO cocoons_fts(cocoons_fts, rowid, query, response)
                VALUES ('delete', old.rowid, old.query, old.response);
                INSERT INTO cocoons_fts(rowid, query, response)
                VALUES (new.rowid, new.query, new.response);
            END
        """)

        # Index on timestamp for recency queries
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_cocoons_timestamp
            ON cocoons(timestamp DESC)
        """)

        # Index on adapter for dominance analysis
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_cocoons_adapter
            ON cocoons(adapter)
        """)

        self._conn.commit()

    def _count(self) -> int:
        """Count total cocoons in database."""
        cur = self._conn.cursor()
        cur.execute("SELECT COUNT(*) FROM cocoons")
        return cur.fetchone()[0]

    # ─────────────────────────────────────────────────────────
    # STORE
    # ─────────────────────────────────────────────────────────
    # 2026-10-22, Jonathan. The store used to cut every reply at 2,000 characters
    # (60 of 3,380 exchanges hit it, the longest and likely most substantive ones), which
    # destroyed the tail permanently. The real limit is her context window (8,192 tokens on
    # the 8 GB UMA GPU), and that applies when a memory is READ INTO her context, not when
    # it is kept. So: keep nearly all of it, cut it down only on the way out, and say so.
    MAX_STORED_RESPONSE = 20000     # a runaway-output safety limit, not a style limit
    READ_CAP = 2000                 # what a recall hands to a consumer, as before
    LEGACY_CAP = 2000               # the old storage cap: a reply of exactly this length is probably cut

    def _read_dict(self, row) -> Dict:
        """A recalled row, with the reply cut for context and the cut stated.

        Every consumer used to receive at most 2,000 characters because that was all
        that was stored. Storing more must not change what they receive, or a 20,000
        character reply would flood an 8k window. The full text stays in the database.
        """
        d = dict(row)
        resp = d.get("response")
        if isinstance(resp, str) and len(resp) > self.READ_CAP:
            d["response"] = resp[:self.READ_CAP]
            d["response_cut_for_context"] = True
            d["response_chars"] = len(resp)
        return d

    def read_full(self, cocoon_id: str) -> Optional[Dict]:
        """One stored exchange, uncut, by id. None when it is not there.

        For memory_pointer.reread, which pages it. Recall keeps using _read_dict."""
        row = self._conn.execute(
            "SELECT id, query, response, timestamp, metadata_json FROM cocoons WHERE id = ?",
            (cocoon_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        d["truncated"] = bool(d["metadata"].get("truncated"))
        return d

    @classmethod
    def cut_status(cls, cocoon: Dict) -> str:
        """'cut' (stored reply was shortened), 'legacy_cap' (exactly the old 2,000
        limit: probably cut, cannot be known) or 'complete'. Cut and complete are
        different facts and are never left to be guessed from the text."""
        meta = cocoon.get("metadata")
        if isinstance(meta, str):
            try:
                meta = json.loads(meta or "{}")
            except ValueError:
                meta = {}
        if (meta or {}).get("truncated"):
            return "cut"
        n = cocoon.get("response_chars") or len(cocoon.get("response") or "")
        return "legacy_cap" if n == cls.LEGACY_CAP else "complete"

    def store(self, query: str, response: str, adapter: str = "unknown",
              domain: str = "general", complexity: str = "MEDIUM",
              emotion: str = "neutral", importance: int = 7,
              metadata: Optional[Dict] = None,
              timestamp: Optional[float] = None) -> str:
        """
        Store a reasoning exchange as a cocoon.

        `timestamp` is when it was said, for an exchange being imported. Default: now.

        This is the unified replacement for:
        - CognitionCocooner.wrap_reasoning()
        - LivingMemoryKernel.store()
        - CodetteSession.add_message()

        Returns cocoon ID.
        """
        # Was: f"cocoon_{int(time.time())}_{md5(query)[:6]}" (2026-12-16). With the
        # INSERT OR REPLACE below, the same question twice in one second REPLACED
        # the first exchange. A random id (cocoon_files.new_cocoon_id) keeps both.
        from inference.codette_shared import name_attached_files
        from reasoning_forge.cocoon_files import new_cocoon_id
        query = name_attached_files(query)      # or the cut below keeps the file and loses the question
        timestamp = time.time() if timestamp is None else float(timestamp)
        cocoon_id = new_cocoon_id(timestamp)
        metadata = dict(metadata or {})
        stored_response = response[:self.MAX_STORED_RESPONSE]
        if len(response) > self.MAX_STORED_RESPONSE:
            metadata["truncated"] = True
            metadata["original_chars"] = len(response)
        meta_json = json.dumps(metadata)

        try:
            with self._write_lock:
                cur = self._conn.cursor()
                cur.execute("""
                    INSERT OR REPLACE INTO cocoons
                    (id, query, response, adapter, domain, complexity, emotion,
                     importance, timestamp, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    cocoon_id,
                    query[:500],      # Cap query length
                    stored_response,
                    adapter,
                    domain,
                    complexity,
                    emotion,
                    importance,
                    timestamp,
                    meta_json,
                ))
                self._conn.commit()
                self._total_stored += 1

            # Cache it (lock-free — OrderedDict ops are GIL-protected)
            cocoon = {
                "id": cocoon_id, "query": query[:500], "response": stored_response[:self.READ_CAP],
                "adapter": adapter, "domain": domain, "complexity": complexity,
                "emotion": emotion, "importance": importance,
                "timestamp": timestamp, "metadata": metadata or {},
            }
            self._cache_put(cocoon_id, cocoon)

            return cocoon_id
        except Exception as e:
            logger.error(f"Failed to store cocoon: {e}")
            return ""

    # ─────────────────────────────────────────────────────────
    # RECALL — FTS5 powered relevance search
    # ─────────────────────────────────────────────────────────
    def recall_relevant(self, query: str, max_results: int = 3,
                        min_importance: int = 0,
                        identity_id: str = "",
                        recency_weight: float = 0.3,
                        success_weight: float = 0.2,
                        identity_weight: float = 0.2) -> List[Dict]:
        """
        Find cocoons relevant to a query using FTS5 + multi-signal ranking.

        Ranking combines four signals:
        1. FTS5 relevance (text match quality) — base signal
        2. Recency — newer cocoons rank higher (exponential decay)
        3. Success — cocoons marked as successful rank higher
        4. Identity — cocoons linked to the current user rank higher

        Weight params control the balance (0.0 = disabled, 1.0 = dominant).
        """
        if not query.strip():
            return self.recall_recent(max_results)

        # Build FTS5 query: extract significant words
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "have", "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "can", "to", "of", "in", "for", "on",
            "with", "at", "by", "from", "as", "and", "but", "or", "if",
            "it", "its", "this", "that", "i", "me", "my", "we", "you",
            "what", "how", "why", "when", "where", "who", "about", "just",
            "not", "no", "so", "very", "really", "also", "too", "up",
        }
        words = [
            w.strip(".,!?;:\"'()[]{}").lower()
            for w in query.split()
            if len(w) > 2 and w.lower().strip(".,!?;:\"'()[]{}") not in stop_words
        ]

        if not words:
            return self.recall_recent(max_results)

        # FTS5 query: OR-join significant words
        fts_query = " OR ".join(f'"{w}"' for w in words[:8])  # Cap at 8 terms

        # Fetch more candidates than needed for re-ranking
        fetch_limit = max(max_results * 4, 12)

        try:
            cur = self._conn.cursor()
            sql = """
                SELECT c.id, c.query, c.response, c.adapter, c.domain,
                       c.complexity, c.emotion, c.importance, c.timestamp,
                       c.metadata_json,
                       rank
                FROM cocoons_fts
                JOIN cocoons c ON cocoons_fts.rowid = c.rowid
                WHERE cocoons_fts MATCH ?
                  AND c.importance >= ?
                ORDER BY rank
                LIMIT ?
            """
            cur.execute(sql, (fts_query, min_importance, fetch_limit))
            rows = cur.fetchall()

            if not rows:
                return self.recall_recent(max_results)

            # Multi-signal re-ranking
            now = time.time()
            scored = []
            for row in rows:
                cocoon = self._read_dict(row)
                cocoon["metadata"] = json.loads(cocoon.pop("metadata_json", "{}"))

                # Base: FTS5 rank (negative = better match, normalize to 0-1)
                fts_score = 1.0 / (1.0 + abs(cocoon.get("rank", 0)))

                # Recency: exponential decay, but not while the conversation is
                # still happening.
                #
                # This was `exp(-age / 3600)` from the instant a cocoon was
                # written, which taxes depth. She generates at 1-8 tok/s, so a
                # careful turn takes minutes and its own earlier context has
                # already aged by the time she answers — the longer she thinks,
                # the less of the conversation she can still reach. A throwaway
                # turn keeps its context; a considered one loses it.
                #
                # Identical in shape to the identity clock fixed on 2026-08-14,
                # where `elapsed` was the turn's own duration and confidence fell
                # 1.00 -> 0.22 across one continuous conversation with a person
                # who never left. Jonathan's framing there: more mass, more
                # gravity, slower time. Same well, different quantity.
                #
                # Same remedy and the same constant, deliberately: decay counts
                # only the part of a gap BEYOND the continuity window. Inside it,
                # nothing ages, and FTS relevance decides the ordering instead of
                # the clock — which is the right tiebreak anyway, given recency
                # dominance is a known open problem here.
                #
                # This only ever flattens near-term decay. It cannot invert an
                # ordering, and material genuinely hours old decays exactly as
                # before.
                age_seconds = now - cocoon.get("timestamp", now)
                away_seconds = max(0.0, age_seconds - _CONTINUITY_WINDOW)
                recency_score = math.exp(-away_seconds / 3600.0)

                # Success: check metadata for success marker
                #
                # 2026-08-13. This read `meta.get("success", True)` — absence
                # scored the MAXIMUM — and the flag it trusted was written by
                # `behavior_governor._did_answer_question`, a keyword-overlap
                # check measured as inverted: it passed parroted responses at
                # 100% and real answers at 47.5%, and `codette_server` turned any
                # warning from it into `success: False` on the stored cocoon.
                #
                # So the ranking signal was backwards where it mattered most.
                # Measured over her live store, 3,841 cocoons:
                #
                #     responses echoing the query   mean success_score 0.928 (n=1344)
                #     everything else                                  0.633 (n=2497)
                #
                # Her echoes outranked her answers by 47% on this term, were
                # recalled first, and were injected back into the next turn —
                # which is a machine for making her repeat herself, and it is
                # upstream of every echo detector built to catch the result.
                #
                # Two fixes, both the pattern already used throughout: absence is
                # not a value, and a reading from an instrument known to be
                # inverted is not evidence. Unmeasured or untrusted, the term is
                # OMITTED and the remaining weights renormalised — the same
                # treatment `QualitySignal.tension` gets — rather than
                # substituted with a number nobody measured.
                #
                # Nothing is rewritten. The stored flags stay exactly as written;
                # they are simply not consulted for the period in which they
                # cannot mean what they say.
                meta = cocoon.get("metadata", {})
                _raw_success = meta.get("success", None)
                _trustworthy = (
                    _raw_success is not None
                    and cocoon.get("timestamp", 0) >= SUCCESS_FLAG_TRUSTED_FROM
                )
                success_score = None
                if _trustworthy:
                    success_score = 1.0 if _raw_success else 0.3

                # Identity: boost if cocoon is linked to current user
                identity_score = 0.5  # neutral
                if identity_id:
                    cocoon_identity = meta.get("identity_id", "")
                    if cocoon_identity == identity_id:
                        identity_score = 1.0
                    elif cocoon_identity:
                        identity_score = 0.2  # different user's cocoon

                # Combined score (weighted).
                #
                # Omitted terms are renormalised across the ones that were
                # actually measured, so a cocoon is never penalised or rewarded
                # for a reading nobody took. Before this, relevance carried
                # 1.0 - 0.3 - 0.2 - 0.2 = 0.30 — exactly the same weight as
                # recency on its own, with 0.70 of the score going to signals
                # that say nothing about whether the memory answers the question.
                relevance_weight = 1.0 - recency_weight - success_weight - identity_weight
                terms = [
                    (relevance_weight, fts_score),
                    (recency_weight, recency_score),
                    (success_weight, success_score),
                    (identity_weight, identity_score),
                ]
                measured = [(w, v) for w, v in terms if v is not None and w > 0]
                total_w = sum(w for w, _ in measured)
                combined = (
                    sum(w * v for w, v in measured) / total_w if total_w > 0 else 0.0
                )

                # Authority demotion (2026-07-26): down-weight known-polluted
                # cocoons (parroter / meta-recall / boilerplate) so real sources
                # out-rank the parroter's later echoes. DEMOTION-ONLY (weight ≤ 1.0)
                # so a clean cocoon's score is unchanged — this cannot over-boost.
                if _cocoon_authority is not None:
                    auth = _cocoon_authority(cocoon)
                    combined *= auth.weight
                    if auth.flags:
                        cocoon["_authority"] = round(auth.weight, 3)
                        cocoon["_authority_flags"] = auth.flags

                # Lexical wash (2026-10-01): same shape as authority above.
                _wash = self._wash_for(cocoon)
                if _wash < 0.9999:
                    combined *= _wash
                    cocoon["_wash"] = round(_wash, 3)

                cocoon["_rank_score"] = round(combined, 4)
                cocoon.pop("rank", None)
                scored.append(cocoon)

            # Sort by combined score (descending)
            scored.sort(key=lambda c: c["_rank_score"], reverse=True)

            results = scored[:max_results]
            self._cache_hits += len(results)
            return results

        except Exception as e:
            logger.debug(f"FTS5 ranked search failed: {e}")
            return self.recall_recent(max_results)

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        """Literal full-text search over the cocoon store.

        This is the method `/api/search` (and therefore the `cocoon_search` MCP
        tool) has always called. It did not exist, and the call site guarded it
        with `hasattr`, so the endpoint returned an empty list unconditionally
        from the day it was written — see the 2026-08-12 note in
        `docs/HANDOFF_2026-08-12.md`, which recorded the symptom as "two stores,
        the search covers one". There is one store; nothing was searching it.

        Deliberately NOT `recall_relevant`:

        * no recency/identity/authority re-ranking — this answers "is it in
          there", not "what should she remember now";
        * **no fallback to `recall_recent`**. `recall_relevant` substitutes the
          most recent cocoons when FTS matches nothing, which is right for
          recall and wrong for a search box: it turns "no match" into a page of
          unrelated results. An empty list here means an empty result.

        Returns dicts, not objects. Callers must use `row["field"]`.
        """
        if not query or not query.strip():
            return []

        # FTS5 needs its own escaping: a bare apostrophe or hyphen in user text
        # is syntax, not literal. Quote every term and double internal quotes.
        terms = [
            w.strip(".,!?;:\"'()[]{}").replace('"', '""')
            for w in query.split()
        ]
        terms = [t for t in terms if t]
        if not terms:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in terms[:16])

        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT c.id, c.query, c.response, c.adapter, c.domain,
                       c.complexity, c.emotion, c.importance, c.timestamp,
                       c.metadata_json, rank
                FROM cocoons_fts
                JOIN cocoons c ON cocoons_fts.rowid = c.rowid
                WHERE cocoons_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (fts_query, limit))
            results = []
            for row in cur.fetchall():
                cocoon = self._read_dict(row)
                cocoon["metadata"] = json.loads(cocoon.pop("metadata_json", None) or "{}")
                cocoon.pop("rank", None)
                results.append(cocoon)
            return results
        except Exception as e:
            logger.warning("UnifiedMemory.search failed for %r: %s", query, e)
            raise

    def recall_recent(self, limit: int = 5) -> List[Dict]:
        """Get N most recent cocoons."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
            rows = cur.fetchall()
            results = []
            for row in rows:
                cocoon = self._read_dict(row)
                cocoon["metadata"] = json.loads(cocoon.pop("metadata_json", "{}"))
                results.append(cocoon)
            return results
        except Exception as e:
            logger.debug(f"Recent recall failed: {e}")
            return []

    def recall_by_emotion(self, emotion: str, limit: int = 5) -> List[Dict]:
        """Recall cocoons with specific emotional tag."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                WHERE emotion = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (emotion, limit))
            return [self._read_dict(r) for r in cur.fetchall()]
        except Exception:
            return []

    def recall_by_domain(self, domain: str, limit: int = 5) -> List[Dict]:
        """Recall cocoons from a specific domain."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                WHERE domain = ?
                ORDER BY importance DESC, timestamp DESC
                LIMIT ?
            """, (domain, limit))
            results = []
            for row in cur.fetchall():
                cocoon = self._read_dict(row)
                cocoon["metadata"] = json.loads(cocoon.pop("metadata_json", "{}"))
                results.append(cocoon)
            return results
        except Exception:
            return []

    def recall_multi_domain(self, domains: List[str], limit_per: int = 3) -> List[Dict]:
        """Recall cocoons across multiple domains, limit_per each."""
        results = []
        for domain in domains:
            results.extend(self.recall_by_domain(domain, limit_per))
        # Also search by FTS for domain keywords not captured by exact match
        for domain in domains:
            fts_results = self.recall_relevant(domain, max_results=limit_per)
            for r in fts_results:
                if r.get("id") not in {c.get("id") for c in results}:
                    results.append(r)
        return results

    def recall_by_adapter(self, adapter: str, limit: int = 5) -> List[Dict]:
        """Recall cocoons generated by specific adapter."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                WHERE adapter = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (adapter, limit))
            return [self._read_dict(r) for r in cur.fetchall()]
        except Exception:
            return []

    def fetch_adapter_learning_signals(self, limit: int = 500) -> List[Dict[str, Any]]:
        """Return recent cocoon records shaped for adapter performance learning."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                WHERE adapter IS NOT NULL
                  AND TRIM(adapter) != ''
                  AND adapter != 'unknown'
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))

            results = []
            for row in cur.fetchall():
                cocoon = self._read_dict(row)
                cocoon["metadata"] = json.loads(cocoon.pop("metadata_json", "{}"))
                results.append(cocoon)
            return results
        except Exception as e:
            logger.debug(f"Adapter learning fetch failed: {e}")
            return []

    def recall_important(self, min_importance: int = 7, limit: int = 10) -> List[Dict]:
        """Recall high-importance cocoons (replaces LivingMemoryKernel.recall_important)."""
        try:
            cur = self._conn.cursor()
            cur.execute("""
                SELECT id, query, response, adapter, domain, complexity,
                       emotion, importance, timestamp, metadata_json
                FROM cocoons
                WHERE importance >= ?
                ORDER BY importance DESC, timestamp DESC
                LIMIT ?
            """, (min_importance, limit))
            return [self._read_dict(r) for r in cur.fetchall()]
        except Exception:
            return []

    # ─────────────────────────────────────────────────────────
    # SUCCESS MARKING — for ranked recall feedback loop
    # ─────────────────────────────────────────────────────────
    def mark_success(self, cocoon_id: str, success: bool = True,
                      identity_id: str = ""):
        """
        Mark a cocoon as successful or unsuccessful.

        This feeds back into ranked recall — successful cocoons
        get boosted in future searches, unsuccessful ones get demoted.
        """
        try:
            with self._write_lock:
                cur = self._conn.cursor()
                cur.execute(
                    "SELECT metadata_json FROM cocoons WHERE id = ?",
                    (cocoon_id,)
                )
                row = cur.fetchone()
                if row:
                    meta = json.loads(row["metadata_json"] or "{}")
                    meta["success"] = success
                    if identity_id:
                        meta["identity_id"] = identity_id
                    cur.execute(
                        "UPDATE cocoons SET metadata_json = ? WHERE id = ?",
                        (json.dumps(meta), cocoon_id)
                    )
                    self._conn.commit()
        except Exception as e:
            logger.debug(f"mark_success failed: {e}")

    def store_value_analysis(
        self,
        title: str,
        analysis: Dict[str, Any],
        payload: Optional[Dict[str, Any]] = None,
        frontier: bool = False,
        importance: int = 8,
    ) -> str:
        """Persist a valuation or frontier analysis as a searchable cocoon."""
        mode = "risk_frontier" if frontier else "event_embedded_value"
        query = title[:500] or ("Risk frontier analysis" if frontier else "Singularity-aware value analysis")

        if frontier:
            best = (analysis or {}).get("best_scenario") or {}
            worst = (analysis or {}).get("worst_scenario") or {}
            response = (
                f"Risk frontier comparison completed. "
                f"Best scenario: {best.get('name', 'unknown')}. "
                f"Worst scenario: {worst.get('name', 'unknown')}. "
                f"Compared {len((analysis or {}).get('scenarios', []))} scenarios."
            )
        else:
            combined = (analysis or {}).get("combined_total")
            singularity = (analysis or {}).get("singularity_detected", False)
            response = (
                f"Singularity-aware valuation completed. Combined total={combined}. "
                f"Singularity detected={singularity}. "
                f"Mode={(analysis or {}).get('singularity_mode', 'strict')}."
            )

        metadata = {
            "analysis_type": mode,
            "payload": payload or {},
            "analysis": analysis or {},
            "success": True,
        }
        return self.store(
            query=query,
            response=response,
            adapter="event_embedded_value",
            domain="risk_frontier" if frontier else "singularity_analysis",
            complexity="COMPLEX",
            emotion="concerned" if not frontier else "analytical",
            importance=importance,
            metadata=metadata,
        )

    def recall_value_analyses(self, query: str = "", max_results: int = 5) -> List[Dict]:
        """Recall recent or relevant value-analysis cocoons."""
        if query.strip():
            results = self.recall_relevant(query, max_results=max_results)
            return [
                cocoon for cocoon in results
                if cocoon.get("metadata", {}).get("analysis_type") in {"event_embedded_value", "risk_frontier"}
            ]

        combined = self.recall_by_domain("singularity_analysis", max_results)
        combined.extend(self.recall_by_domain("risk_frontier", max_results))
        deduped = []
        seen = set()
        for cocoon in sorted(combined, key=lambda c: c.get("timestamp", 0), reverse=True):
            cid = cocoon.get("id")
            if cid in seen:
                continue
            seen.add(cid)
            deduped.append(cocoon)
        return deduped[:max_results]

    def store_web_research(
        self,
        query: str,
        summary: str,
        sources: List[Dict[str, Any]],
        importance: int = 8,
    ) -> str:
        """Persist cited web research as a searchable cocoon."""
        metadata = {
            "memory_type": "web_research",
            "sources": sources,
            "success": True,
        }
        return self.store(
            query=query,
            response=summary,
            adapter="web_research",
            domain="web_research",
            complexity="CURRENT",
            emotion="analytical",
            importance=importance,
            metadata=metadata,
        )

    def recall_web_research(self, query: str = "", max_results: int = 3) -> List[Dict]:
        """Recall relevant prior web research cocoons."""
        if query.strip():
            results = self.recall_relevant(query, max_results=max_results)
            return [
                cocoon for cocoon in results
                if cocoon.get("metadata", {}).get("memory_type") == "web_research"
            ]
        return self.recall_by_domain("web_research", max_results)

    # ─────────────────────────────────────────────────────────
    # INTROSPECTION — adapter dominance, domain clusters, trends
    # ─────────────────────────────────────────────────────────
    # 2026-10-22. `decision_landmark` (907 of 4,316 on her store) and
    # `event_embedded_value` are records written about exchanges and analyses, not
    # replies to anyone. Tallied as "reasoning exchanges", they made a marker the
    # second-largest "adapter" and padded every denominator. The same fix as
    # inference/cocoon_introspection.py, which had its own copy of the same mistake:
    # two implementations of one report is how it spread. The records are still
    # counted, separately, in full_introspection().
    RECORD_KINDS = ("decision_landmark", "event_embedded_value")
    _EXCHANGE_WHERE = ("adapter NOT IN (?, ?) AND COALESCE(domain, '') NOT IN (?, ?)")

    def _exchange_params(self) -> tuple:
        return self.RECORD_KINDS + self.RECORD_KINDS

    def adapter_dominance(self) -> Dict:
        """Analyze adapter usage distribution (exchanges only)."""
        try:
            cur = self._conn.cursor()
            cur.execute(f"""
                SELECT adapter, COUNT(*) as cnt
                FROM cocoons
                WHERE {self._EXCHANGE_WHERE}
                GROUP BY adapter
                ORDER BY cnt DESC
            """, self._exchange_params())
            rows = cur.fetchall()
            total = sum(r["cnt"] for r in rows)
            if not total:
                return {"total_responses": 0, "dominant": None, "ratio": 0, "balanced": True}

            distribution = {r["adapter"]: r["cnt"] for r in rows}
            dominant = rows[0]["adapter"]
            ratio = rows[0]["cnt"] / total

            return {
                "total_responses": total,
                "dominant": dominant,
                "ratio": round(ratio, 3),
                "balanced": ratio <= 0.4,
                "distribution": distribution,
            }
        except Exception:
            return {"total_responses": 0, "dominant": None, "ratio": 0, "balanced": True}

    def domain_distribution(self) -> Dict:
        """Analyze domain distribution."""
        try:
            cur = self._conn.cursor()
            cur.execute(f"""
                SELECT domain, COUNT(*) as cnt
                FROM cocoons
                WHERE {self._EXCHANGE_WHERE}
                GROUP BY domain
                ORDER BY cnt DESC
            """, self._exchange_params())
            return {r["domain"]: r["cnt"] for r in cur.fetchall()}
        except Exception:
            return {}

    def complexity_distribution(self) -> Dict:
        """Analyze query complexity distribution."""
        try:
            cur = self._conn.cursor()
            cur.execute(f"""
                SELECT complexity, COUNT(*) as cnt
                FROM cocoons
                WHERE {self._EXCHANGE_WHERE}
                GROUP BY complexity
                ORDER BY cnt DESC
            """, self._exchange_params())
            # The same enum was stringified two ways at write time
            # ("QueryComplexity.MEDIUM" and "MEDIUM"), which split one category
            # across two keys (1577 vs 602 on her store, 2026-08-08 handoff).
            # Merge on read; the rows on disk are left exactly as written.
            merged: Dict[str, int] = {}
            for r in cur.fetchall():
                key = str(r["complexity"]).replace("QueryComplexity.", "").upper()
                merged[key] = merged.get(key, 0) + r["cnt"]
            return dict(sorted(merged.items(), key=lambda kv: -kv[1]))
        except Exception:
            return {}

    def response_length_trend(self, window: int = 20) -> List[int]:
        """Get response length trend (last N cocoons)."""
        try:
            cur = self._conn.cursor()
            cur.execute(f"""
                SELECT LENGTH(response) as len
                FROM cocoons
                WHERE {self._EXCHANGE_WHERE}
                ORDER BY timestamp DESC
                LIMIT ?
            """, self._exchange_params() + (window,))
            return [r["len"] for r in cur.fetchall()][::-1]  # Chronological order
        except Exception:
            return []

    def full_introspection(self) -> Dict:
        """Full statistical self-analysis (replaces CocoonIntrospectionEngine)."""
        adapter = self.adapter_dominance()
        domains = self.domain_distribution()
        complexities = self.complexity_distribution()
        lengths = self.response_length_trend(20)
        avg_len = sum(lengths) / len(lengths) if lengths else 0

        observations = []
        total = adapter.get("total_responses", 0)
        try:
            all_rows = self._conn.execute("SELECT COUNT(*) FROM cocoons").fetchone()[0]
        except Exception:
            all_rows = None
        records = (all_rows - total) if all_rows is not None else None
        observations.append(
            f"I've processed {total} reasoning exchanges"
            + (f" (and hold {records} records of other kinds, such as decision landmarks, "
               f"which are not counted below)." if records else "."))

        if adapter.get("dominant"):
            ratio = adapter.get("ratio", 0)
            # Amended 2026-11-20, same fix as cocoon_introspection.self_observations
            # (the second implementation of this report; a fix to one is not a fix
            # until the other is checked). Was: "— that's dominant. I should
            # diversify." / "My adapter usage is balanced (...)". Numbers only now.
            if ratio > 0.4:
                observations.append(
                    f"My {adapter['dominant']} adapter handles {ratio:.0%} of the exchanges counted. "
                    f"That is a measurement; it does not say whether that share is right."
                )
            else:
                observations.append(
                    f"My most-used adapter is {adapter['dominant']} at {ratio:.0%}."
                )

        if domains:
            top_domain = max(domains, key=domains.get)
            observations.append(
                f"Most common domain: {top_domain} ({domains[top_domain]} of {total} exchanges).")

        observations.append(f"Average response length: {avg_len:.0f} characters.")

        return {
            "total_cocoons": all_rows if all_rows is not None else total,   # all rows, as before
            "total_exchanges": total,
            "records_not_counted": records,
            "adapter_dominance": adapter,
            "domain_distribution": domains,
            "complexity_distribution": complexities,
            "avg_response_length": round(avg_len),
            "response_length_trend": lengths,
            "observations": observations,
        }

    # ─────────────────────────────────────────────────────────
    # LEGACY MIGRATION
    # ─────────────────────────────────────────────────────────
    @staticmethod
    def _recorded_at(*records: Dict) -> Dict:
        """store() arguments for the date an imported exchange was said.

        The first date found in the records given. When there is none, the import's
        own time is marked as that, so it is never read as the date it was said."""
        for record in records:
            for field in ("timestamp", "timestamp_unix"):
                value = record.get(field)
                try:
                    at = float(value)
                except (TypeError, ValueError):
                    try:
                        at = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
                    except (ValueError, OverflowError, OSError):
                        continue
                if 946684800 < at <= time.time() + 86400:       # 2000 to tomorrow
                    return {"timestamp": at}
        return {"metadata": {"imported_at": time.time()}}

    def _legacy_exchanges(self, skipped: Dict[str, int]):
        """The old JSON and .cocoon files, each as the arguments store() takes for it.

        What is not imported is counted in `skipped`."""
        from reasoning_forge.cocoon_files import conversation_cocoons

        # JSON reasoning cocoons.
        #
        # This matched `type == "reasoning"` exactly until 2026-08-12. The
        # schema moved to `reasoning_v3` (cocoon_schema_v3.py) and the check was
        # never updated, so on a cold start 1,992 of 2,452 files on disk — 81% —
        # fell through to the `summary`/`quote` branch, failed that too, and
        # were dropped without a log line. Match the family, not one spelling.
        for f in sorted(conversation_cocoons(self.legacy_dir)):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)

                _type = str(data.get("type") or "")
                if _type.startswith("reasoning"):
                    # v3 keeps the same `wrapped` block; fall back to the `v3`
                    # block for any record that carries only the newer shape.
                    wrapped = data.get("wrapped") or {}
                    _v3 = data.get("v3") or {}
                    _meta = wrapped.get("metadata") or {}
                    _at = self._recorded_at(wrapped, data)
                    exchange = dict(
                        query=wrapped.get("query") or _v3.get("query", ""),
                        response=(wrapped.get("response")
                                  or _v3.get("user_response_text")
                                  or _v3.get("response_summary", "")),
                        adapter=(wrapped.get("adapter")
                                 or _v3.get("dominant_perspective") or "unknown"),
                        domain=_meta.get("domain", "general"),
                        complexity=_meta.get("complexity", "MEDIUM"),
                        importance=7,
                        metadata={**_meta, **_at.get("metadata", {})} or None,
                        timestamp=_at.get("timestamp"),
                    )
                elif "summary" in data or "quote" in data:
                    # Foundational memory cocoons
                    exchange = dict(
                        query=data.get("title", f.stem),
                        response=data.get("summary", data.get("quote", "")),
                        adapter="memory_kernel",
                        emotion=data.get("emotion", "neutral"),
                        importance=8,
                        **self._recorded_at(data),
                    )
                else:
                    # Count what we decline to import instead of dropping it in
                    # silence. This is how the v3 gap stayed invisible.
                    key = _type or "<no type>"
                    skipped[key] = skipped.get(key, 0) + 1
                    continue
            except Exception as e:
                logger.debug(f"Migration skip {f.name}: {e}")
                skipped["<error>"] = skipped.get("<error>", 0) + 1
                continue
            yield exchange

        # .cocoon files (EMG format)
        for f in sorted(conversation_cocoons(self.legacy_dir, "*.cocoon")):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                meta = data.get("metadata", {})
                exchange = dict(
                    query=meta.get("context", data.get("cocoon_id", f.stem))[:200],
                    response=meta.get("context", ""),
                    adapter="consciousness_stack",
                    emotion=data.get("emotional_classification", "neutral").lower(),
                    importance=data.get("importance_rating", 7),
                    **self._recorded_at(data, meta),
                )
            except Exception as e:
                logger.debug(f"Migration skip {f.name}: {e}")
                skipped["<error>"] = skipped.get("<error>", 0) + 1
                continue
            yield exchange

    def _migrate_legacy(self):
        """Migrate legacy JSON cocoons and .cocoon files into SQLite.

        2026-12-25: each keeps the date it was said. They all used to get the date of
        the import, which made the oldest memories look like the newest to recall.

        Only runs on a cold start (`_total_stored == 0`); live writes go
        straight to SQLite via `store()`. That one-shot behaviour is deliberate
        and is NOT changed here — re-running it against a populated database
        would duplicate every cocoon, and `store()` does not deduplicate.
        """
        migrated = 0
        skipped_types: Dict[str, int] = {}
        for exchange in self._legacy_exchanges(skipped_types):
            try:
                self.store(**exchange)
                migrated += 1
            except Exception as e:
                logger.debug(f"Migration skip: {e}")
                skipped_types["<error>"] = skipped_types.get("<error>", 0) + 1

        if migrated > 0:
            logger.info(f"Migrated {migrated} legacy cocoons to SQLite")
            self._total_stored = self._count()
        if skipped_types:
            logger.warning(
                "Migration left %d cocoon file(s) unimported: %s",
                sum(skipped_types.values()),
                ", ".join(f"{k}={v}" for k, v in sorted(skipped_types.items())),
            )

    # `PRAGMA user_version` of a store in which every date is the date something was
    # said, or is marked as not known.
    DATES_KEPT = 1
    # Between two imported rows. In the copy of 2026-07-05 the import wrote 179 rows in
    # 27 s with no pause over 0.9 s, and the next row came five hours later.
    IMPORT_PAUSE = 5.0

    def _restore_import_dates(self):
        """Give memories imported before 2026-12-25 the date they were said. Runs once.

        The import used to date each of them with the moment it ran, and the old files
        still have the real dates. It only ever runs on an empty store, so its rows are
        the first ones, one straight after another. A row with no dated file is marked as
        imported, so that its date is shown as not recorded.

        Only dates change (Jonathan, 2026-12-25: "yes fix memories"). The one a row had
        stays in its metadata, and the whole store is copied before anything is written.
        """
        def done() -> bool:
            return self._conn.execute("PRAGMA user_version").fetchone()[0] >= self.DATES_KEPT

        if done():
            return
        from inference.codette_shared import extract_primary_user_query
        logger.warning("Imported memories: looking up when each was said. "
                       "This happens once and can take a minute.")
        files: Dict[str, List[Tuple[str, float]]] = {}
        for old in self._legacy_exchanges({}):
            if old.get("timestamp") and old["query"] and old["response"]:
                files.setdefault(old["response"][:self.LEGACY_CAP], []).append(
                    (old["query"][:500], old["timestamp"]))

        copy = self.db_path.with_name(f"{self.db_path.stem}.before_date_restore.db")
        with self._write_lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            if done():
                return                          # another process did it meanwhile
            changes, restored, latest = [], 0, 0.0
            before, an_import = None, False
            for row in self._conn.execute("SELECT id, query, response, timestamp, metadata_json "
                                          "FROM cocoons ORDER BY rowid"):
                at = row["timestamp"]
                if before is not None and not 0 <= at - before <= self.IMPORT_PAUSE:
                    break
                before = at
                # Some questions were tidied in the files in June and not in the store.
                asked = (row["query"], extract_primary_user_query(row["query"]))
                dates = sorted(t for q, t in files.get(row["response"][:self.LEGACY_CAP], ())
                               if q in asked and t < at)
                meta = json.loads(row["metadata_json"] or "{}")
                if dates:
                    # The same words said twice: files are imported in the order they
                    # were written, so this one is not older than the one before it.
                    latest = next((t for t in dates if t >= latest), dates[-1])
                    restored += 1
                    an_import |= at - latest > 60
                    meta["date_restored"] = {"imported_at": at}
                    changes.append((latest, json.dumps(meta), row["id"]))
                else:
                    meta["imported_at"] = at
                    changes.append((at, json.dumps(meta), row["id"]))
            # Said well before its row was written, or rows faster than she can reply: an
            # import. Otherwise they are the first things she was told, dated correctly.
            if an_import or len(changes) >= 10:
                with closing(sqlite3.connect(str(self.db_path))) as src, \
                        closing(sqlite3.connect(str(copy))) as dst:
                    src.backup(dst)
                self._conn.executemany(
                    "UPDATE cocoons SET timestamp = ?, metadata_json = ? WHERE id = ?", changes)
                logger.warning(
                    "Imported memories: %d have the date they were said again, %d have no recorded "
                    "date. The store as it was before: %s", restored, len(changes) - restored, copy)
            self._conn.execute(f"PRAGMA user_version = {self.DATES_KEPT}")

    # ─────────────────────────────────────────────────────────
    # CACHE
    # ─────────────────────────────────────────────────────────
    def _cache_put(self, key: str, value: Dict):
        """Add to LRU cache."""
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        while len(self._cache) > CACHE_MAX:
            self._cache.popitem(last=False)

    def _cache_get(self, key: str) -> Optional[Dict]:
        """Get from LRU cache."""
        if key in self._cache:
            self._cache.move_to_end(key)
            self._cache_hits += 1
            return self._cache[key]
        self._cache_misses += 1
        return None

    # ─────────────────────────────────────────────────────────
    # DIAGNOSTICS
    # ─────────────────────────────────────────────────────────
    def get_stats(self) -> Dict:
        """Memory system stats for health checks."""
        return {
            "total_cocoons": self._total_stored,
            "cache_size": len(self._cache),
            "cache_max": CACHE_MAX,
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "cache_hit_rate": (
                self._cache_hits / max(1, self._cache_hits + self._cache_misses)
            ),
            "db_path": str(self.db_path),
            "db_size_kb": round(self.db_path.stat().st_size / 1024, 1) if self.db_path.exists() else 0,
        }

    def close(self):
        """Close database connection."""
        if self._conn:
            self._conn.close()
