"""
Factual Coherence Tracker — cross-turn Q&A anchor memory.

Stores what Codette has asserted in prior turns and injects those anchors
into the system prompt before subsequent similar questions, preventing
silent factual drift without re-consulting the generation stack.

Two-phase design:
  1. get_coherence_block(query) — called BEFORE generation to inject prior answers
  2. record(query, response, turn) — called AFTER generation to store new anchor

This mirrors the constraint_tracker pattern: detect early, inject early.

Amended 2026-12-25, from Codette's own point that recency "is not a proxy for accuracy".
A new answer used to replace the earlier one to the same question, and she was told to
be consistent with whichever came last. A correction made in other words was not shown at
all, so she was held to the answer that had been corrected. Now nothing is replaced:
answers that differ are shown together, oldest first, and marked. When the next message
went back on an answer ("no, that is wrong", "are you sure?"), what she said then is shown
with it. She is asked to be consistent only where there is one answer and nobody went back
on it. Nothing here decides which one is right.
"""

import logging
import re
from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Optional, Tuple

from reasoning_forge.engagement_signal import rejects_previous
from reasoning_forge.statement_difference import same_question

logger = logging.getLogger(__name__)


@dataclass
class AnswerAnchor:
    """A Q→A fact stored from a prior turn."""
    query_key: FrozenSet[str]   # normalized content-word fingerprint
    query_raw: str              # original query
    answer_summary: str         # first meaningful sentence of the latest response
    turn: int                   # turn number of the latest response
    first: Dict                 # the first exchange on this question, whole
    latest: Dict                # the latest one; the same when asked once


# These reject nothing, but what she says next may replace what she had just said.
_CHECK_AGAIN = re.compile(
    r"^\W*(?:(?:are |r )?(?:you|u) (?:really |absolutely )?sure\b|(?:please |can you )?(?:double|re)[- ]?check\b)", re.I)


def _goes_back(message: str) -> bool:
    """Whether a message goes back on the reply before it, judged by how it is phrased."""
    return rejects_previous(message) or bool(_CHECK_AGAIN.match(message))


def _one_line(text: str, limit: int) -> str:
    """A line break here would end the block early, and the rest would read as hers or the user's."""
    return " ".join(text.split())[:limit]


class FactualCoherenceTracker:
    """
    Session-scoped tracker that anchors factual Q→A pairs across turns.

    Usage:
        tracker = FactualCoherenceTracker()

        # Before generating a response:
        block = tracker.get_coherence_block(query)
        if block:
            inject into system prompt

        # After receiving a response:
        tracker.record(query, response, turn)
    """

    _STOP_WORDS: FrozenSet[str] = frozenset({
        # Core function words (caught by 4-char min too, but explicit for clarity)
        "is", "are", "was", "were", "the", "a", "an", "and", "or", "but",
        "in", "on", "at", "to", "for", "of", "with", "by", "it", "this",
        "that", "what", "which", "how", "when", "where", "who", "why",
        "can", "could", "would", "should", "do", "does", "did", "have",
        "has", "had", "will", "be", "been", "being", "get", "got", "give",
        "use", "used", "using", "its", "my", "your", "their", "our",
        "me", "you", "we", "they", "he", "she", "not", "just", "also",
        "some", "any", "one", "two", "three", "more", "most", "than",
        "then", "about", "tell", "say", "said", "ask", "asked", "please",
        # 4-char+ words that pass the length filter but carry no semantic payload
        "them", "from", "after", "before", "these", "those", "each",
        "such", "both", "very", "over", "here", "there", "into", "onto",
        "upon", "many", "much", "like", "well", "even", "only", "just",
        "make", "made", "take", "took", "come", "came", "know", "knew",
        "look", "like", "good", "want", "need", "help", "mean", "case",
        "same", "back", "down", "time", "year", "people", "think",
    })

    _MAX_ANCHORS = 30
    _SIMILARITY_THRESHOLD = 0.35  # 0.30 false-positives on "proton mass" vs "electron mass"
    _MAX_INJECT = 3  # max prior anchors to inject per turn
    _MAX_SAID = 100  # exchanges kept to compare with: both halves of each fit the comparer's cache

    def __init__(self):
        self.anchors: List[AnswerAnchor] = []
        self.said: List[Dict] = []      # every exchange, whole, oldest first
        self._turn_count = 0

    def record(self, query: str, response: str, turn: int, anchor: bool = True) -> None:
        """Extract and store a Q→A anchor after generating a response.

        `anchor=False` keeps the exchange only to compare with: a reply too short to be
        worth a line in the prompt can still contradict one that is."""
        summary = self._answer_summary(response)
        if not summary:
            return
        self._turn_count += 1
        exchange = {"id": f"{turn}.{self._turn_count}", "query": query,
                    "response": response, "timestamp": turn}
        if self.said and _goes_back(query):
            exchange["after"] = self.said[-1]["timestamp"]
            self.said[-1]["next"] = exchange
        self.said = [*self.said, exchange][-self._MAX_SAID:]
        key = self._query_key(query)
        if not key or not anchor:
            return

        # Same question asked again: one anchor, which keeps its first answer too.
        for a in self.anchors:
            # The same words are not always the same question. "15 percent of 200" and
            # "20 percent of 300" share a key, and each used to get the other's answer.
            if a.query_key == key and same_question(a.query_raw, query):
                a.answer_summary, a.turn, a.latest = summary, turn, exchange
                return

        self.anchors.append(AnswerAnchor(
            query_key=key,
            query_raw=query,
            answer_summary=summary,
            turn=turn,
            first=exchange,
            latest=exchange,
        ))
        # Rolling cap — keep most recent
        if len(self.anchors) > self._MAX_ANCHORS:
            self.anchors = self.anchors[-self._MAX_ANCHORS:]

    def get_coherence_block(self, query: str) -> str:
        """Return a prompt-injectable block of relevant prior answers.

        Call this BEFORE generation so the model sees its own prior answers.
        Returns empty string when no relevant anchors exist.

        The shape matters: one bracketed line, then lines starting "- ", then a blank
        line. CodetteForgeBridge._extract_primary_user_query removes exactly that to get
        the user's own words back (tests/test_only_the_message.py checks the pair).
        """
        relevant = self._get_relevant_anchors(query)
        if not relevant:
            return ""

        lines: List[str] = []
        shown: Dict[str, Dict] = {}
        # Being consistent is only asked for while there is one answer to be consistent
        # with. The comparison misses most answers that disagree in different words.
        settled = True

        groups = self._that_differ(relevant, query)
        for group in groups:
            sides = {side.memory["id"]: side for side in group.sides}
            lines += self._lines([side.memory for side in group.sides], shown, sides)
            turns = [str(side.memory["timestamp"]) for side in group.sides]
            lines.append(
                f"- Where turns {', '.join(turns[:-1])} and {turns[-1]} differ: "
                + " / ".join(_one_line(side.label, 60) for side in group.sides)
                + ". Nothing has checked which is right."
                + (f" {group.not_shown} more differ on this and are not shown." if group.not_shown else ""))
        for a in relevant:
            if {a.first["id"], a.latest["id"]} & set(shown):
                continue
            answers = [a.latest]
            if a.first["response"].split() != a.latest["response"].split():
                answers.insert(0, a.first)
                settled = False
            lines += self._lines(answers, shown)

        if any("after" in e for e in shown.values()) or (self.said[-1]["id"] in shown and _goes_back(query)):
            settled = False
        rule = ("; some of them differ, as marked" if groups else
                "; maintain consistency with these" if settled else ", for reference")
        return "\n".join([f"[COHERENCE ANCHORS -- your prior answers{rule}]", *lines, "", ""])

    def _that_differ(self, relevant: List[AnswerAnchor], query: str) -> list:
        """Where anything said this session disagrees with the answers about to be shown.

        Compared with every exchange, not only the relevant ones: a correction is often
        asked for in words that look nothing like the question it is about."""
        try:
            from reasoning_forge.memory_conflicts import find
            mine = [e for a in relevant for e in (a.latest, a.first)]
            return find(mine, lambda _: self.said, query)
        except Exception as e:
            # Not the same as "nothing differs", so it is said out loud.
            logger.warning("Earlier answers in this session not compared: %s: %s", type(e).__name__, e)
            return []

    def _lines(self, exchanges: List[Dict], shown: Dict[str, Dict],
               sides: Optional[Dict] = None) -> List[str]:
        """A line for each exchange, and for the next one if that went back on it. Oldest first."""
        wanted = {e["id"]: e for e in exchanges}
        for e in exchanges:
            for _ in range(2):
                e = e.get("next")
                if e is None:
                    break
                wanted[e["id"]] = e
        new = sorted((e for i, e in wanted.items() if i not in shown), key=lambda e: e["timestamp"])
        shown.update((e["id"], e) for e in new)
        return [self._line(e, (sides or {}).get(e["id"])) for e in new]

    def _line(self, exchange: Dict, side=None) -> str:
        """One earlier exchange in the words used, saying so when the reply is shortened."""
        asked = _one_line(exchange["query"], 80)
        answer = _one_line(self._answer_summary(exchange["response"]), 150)
        line = (f"- Turn {exchange['timestamp']}"
                + (f", the next after turn {exchange['after']}" if "after" in exchange else "")
                + f": Q: \"{asked}\" -> A: {answer}")
        rest = " ".join(exchange["response"].split()).replace(answer, "", 1)
        sentence = _one_line(side.sentence, 160) if side else ""
        if side and side.said_by == "told" and sentence not in asked:
            line += f' (you were told: "{sentence}")'
        elif side and side.said_by == "reply" and sentence not in answer:
            line += f' ... "{sentence}"'
            rest = rest.replace(sentence, "", 1)
        left = len(rest.strip())
        return line + (f" [+{left:,} characters not shown]" if left else "")

    def check_contradiction(self, query: str, response: str) -> Tuple[bool, List[str]]:
        """Lightweight post-generation check for numeric factual contradictions.

        Numbers are normalised to float before comparison so that "300" and
        "300.0" are treated as equal, and "$1.10" and "1.10" agree.  The
        known limitation is unit-level equivalence ($0.05 vs 5 cents) — those
        still appear as disjoint and will be flagged.

        Returns:
            (is_consistent, issues_list)
        """
        relevant = self._get_relevant_anchors(query)
        if not relevant:
            return True, []

        issues = []

        for anchor in relevant:
            prior_nums = self._extract_numbers(anchor.answer_summary)
            resp_nums = self._extract_numbers(response)

            if not prior_nums or not resp_nums:
                continue

            if prior_nums.isdisjoint(resp_nums):
                issues.append(
                    f"COHERENCE_DRIFT: numeric answer differs from turn {anchor.turn} "
                    f"(prior: {anchor.answer_summary[:60]!r})"
                )

        return len(issues) == 0, issues

    @staticmethod
    def _extract_numbers(text: str) -> set:
        """Extract numeric values from text, normalised to float.

        Strips currency symbols and unit suffixes so '300', '300.0', and
        '$300' all resolve to the same float 300.0.
        """
        raw = re.findall(r'\d+(?:\.\d+)?', text)
        result = set()
        for n in raw:
            try:
                result.add(float(n))
            except ValueError:
                pass
        return result

    # ── Internal helpers ────────────────────────────────────────────────────

    def _get_relevant_anchors(self, query: str) -> List[AnswerAnchor]:
        """Find anchors whose query key overlaps significantly with current query."""
        current_key = self._query_key(query)
        if not current_key:
            return []

        scored = []
        for anchor in self.anchors:
            sim = self._jaccard(current_key, anchor.query_key)
            if sim >= self._SIMILARITY_THRESHOLD:
                # Between equal scores, this very question before one with the same words.
                scored.append((sim, same_question(anchor.query_raw, query), anchor))

        scored.sort(key=lambda x: (-x[0], not x[1]))
        return [a for _, _, a in scored[:self._MAX_INJECT]]

    def _query_key(self, query: str) -> FrozenSet[str]:
        """Extract a content-word fingerprint from a query.

        Returns empty frozenset when fewer than 2 meaningful content words
        are found — single-word or stop-word-only queries don't anchor.
        """
        tokens = re.findall(r'\b[a-z]{4,}\b', query.lower())
        key = frozenset(t for t in tokens if t not in self._STOP_WORDS)
        return key if len(key) >= 2 else frozenset()

    def _answer_summary(self, response: str) -> str:
        """Extract the first meaningful sentence as an answer summary."""
        clean = response.strip()
        # Skip markdown headers, code blocks, empty lines
        for line in clean.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('```'):
                continue
            if len(line) >= 15:
                return line[:150]
        # Fallback: first 150 chars of full text
        return clean[:150]

    @staticmethod
    def _jaccard(a: FrozenSet[str], b: FrozenSet[str]) -> float:
        if not a or not b:
            return 0.0
        return len(a & b) / len(a | b)

    def reset(self) -> None:
        """Clear all anchors — call between sessions."""
        self.anchors.clear()
        self.said.clear()
        self._turn_count = 0
