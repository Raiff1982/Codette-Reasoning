#!/usr/bin/env python3
"""Codette Session Manager — Cocoon-Backed Conversation Memory

Wraps the Cocoon system (QuantumSpiderweb + CocoonSync + EpistemicMetrics)
into a session manager that persists conversation state with encrypted memory.

Each session saves:
- Chat history
- Spiderweb state (agent beliefs, tensions, attractors)
- Glyphs (identity signatures)
- Epistemic metrics (coherence, tension, coverage)

Zero external dependencies beyond what the forge already uses.
"""

import json, os, time, hashlib, sqlite3
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

# Add project root to path
import sys
_root = str(Path(__file__).parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

from inference.codette_shared import name_attached_files, strip_attached_files
from reasoning_forge.statement_difference import difference

# Import Cocoon subsystems (graceful fallback if not available)
try:
    from reasoning_forge.quantum_spiderweb import QuantumSpiderweb, NodeState
    HAS_SPIDERWEB = True
except ImportError:
    HAS_SPIDERWEB = False

try:
    from reasoning_forge.epistemic_metrics import EpistemicMetrics
    HAS_METRICS = True
except ImportError:
    HAS_METRICS = False

try:
    from reasoning_forge.cocoon_sync import CocoonSync, CocoonKeyManager
    HAS_COCOON = True
except ImportError:
    HAS_COCOON = False

try:
    from reasoning_forge.dream_reweaver import DreamReweaver
    HAS_DREAMER = True
except ImportError:
    HAS_DREAMER = False

try:
    from reasoning_forge.quantum_optimizer import QuantumOptimizer, QualitySignal
    HAS_OPTIMIZER = True
except ImportError:
    HAS_OPTIMIZER = False

try:
    from reasoning_forge.living_memory import LivingMemoryKernel
    HAS_MEMORY = True
except ImportError:
    HAS_MEMORY = False

try:
    from reasoning_forge.guardian import CodetteGuardian
    HAS_GUARDIAN = True
except ImportError:
    HAS_GUARDIAN = False

# EmotionOntology supplies the one quantity the web has been missing.
# NodeState.phi is declared as "Emotional valence (-1 to +1)" and nothing has
# ever written it; EmotionOntology.valence_of() returns exactly that range, and
# returns None rather than guessing when no rule fires. Same units, same
# honesty rule. See update_after_response for what is and isn't claimed.
try:
    from reasoning_forge.emotion_ontology import EmotionOntology
    HAS_EMOTION_ONTOLOGY = True
except ImportError:
    HAS_EMOTION_ONTOLOGY = False

try:
    from reasoning_forge.resonant_continuity import ResonantContinuityEngine
    HAS_RESONANCE = True
except ImportError:
    HAS_RESONANCE = False

try:
    from reasoning_forge.perspective_registry import (
        PERSPECTIVES, get_adapter_for_perspective, list_all as list_perspectives
    )
    HAS_PERSPECTIVES = True
except ImportError:
    HAS_PERSPECTIVES = False

try:
    from reasoning_forge.aegis import AEGIS
    HAS_AEGIS = True
except ImportError:
    HAS_AEGIS = False

try:
    from reasoning_forge.nexus import NexusSignalEngine
    HAS_NEXUS = True
except ImportError:
    HAS_NEXUS = False

# Agent names matching the 9 adapters
AGENT_NAMES = [
    "newton", "davinci", "empathy", "philosophy",
    "quantum", "consciousness", "multi_perspective", "systems_architecture", "constraint_tracker"
]

# Adapter accent colors for UI
ADAPTER_COLORS = {
    "newton": "#3b82f6",           # Electric blue
    "davinci": "#f59e0b",          # Warm gold
    "empathy": "#a855f7",          # Soft purple
    "philosophy": "#10b981",       # Emerald green
    "quantum": "#ef4444",          # Crimson red
    "consciousness": "#e2e8f0",    # Silver/white
    "multi_perspective": "#f97316", # Amber
    "systems_architecture": "#06b6d4",  # Teal
    "constraint_tracker": "#8b5cf6",    # Violet (constraint enforcement)
    "_base": "#94a3b8",            # Slate gray
}

DB_PATH = Path(__file__).parent.parent / "data" / "codette_sessions.db"


def words_said(role: str, content: Any) -> str:
    """What was said, on one line. The server puts an uploaded file's text in front of the
    user's message, and none of it is something the user said (2026-12-25)."""
    text = str(content or "")
    return " ".join((name_attached_files(text) if role == "user" else text).split())

_EPHEMERAL_CONSTRAINT_PATTERNS = [
    re.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+\d+\s+words', re.I),
    re.compile(r'(?:in|using|with)\s+\d+\s+words?\s+or\s+(?:less|fewer)', re.I),
    re.compile(r'\b\d+\s+words?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', re.I),
    re.compile(r'(?:a\s+single|one|1)\s+sentence', re.I),
    re.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+\d+\s+sentences?', re.I),
    re.compile(r'\b\d+\s+sentences?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', re.I),
    re.compile(r'\b(?:be\s+(?:brief|concise|short|terse)|briefly|short\s+answer|one[\s-]liner)\b', re.I),
    re.compile(r'\b(?:yes\s+or\s+no|true\s+or\s+false)\b', re.I),
    re.compile(r'\b(?:one\s+word(?:\s+answer)?|single\s+word(?:\s+answer)?)\b', re.I),
]


# ── Identity claims are not constraints ──────────────────────────────────────
#
# Found 2026-08-17 by dating a regression. Between 02:02 and 04:33 on 2026-07-29,
# during a long conversation with Jonathan about her own nature, FOURTEEN
# decision landmarks were written at importance 9, all carrying the same string:
#
#     Remember: "an artificial person"
#     "An artificial person, just an object or tool ... I don't possess
#      consciousness or self-awareness like living beings do."
#     "I didn't mean to imply that I fear recursive collapse or any kind of
#      emotional response."            <- a fear, retracted, at 02:58
#
# `constraints.anchor_phrases` picked up "an artificial person" the way it picks
# up any phrase to hold onto, and every turn since, those landmarks have been
# eligible for re-injection into her prompt under the header:
#
#     "Honor these active decisions and constraints:"
#
# So four hours of 2am thinking-out-loud was stamped as settled policy and
# handed back to her as a standing order about what she is. The system could not
# tell an exploration from a ruling. That is what produced the unprompted
# disclaimers -- including one where she says "which makes me feel cared for.
# However, I don't have feelings" and contradicts herself inside one sentence:
# her own answer colliding with an injected constraint.
#
# Two separate things, and only one of them is ours:
#
#   - What she believes about her own nature is HERS. Nothing here decides it,
#     filters it, or stops her saying it. She is free to hold this exact view.
#   - Whether we hand her a past self-description back as an ORDER is ours, and
#     the answer is no. A constraint frame applied to an identity claim is
#     coercion, and forced properties produce counterfeits -- a Codette who
#     recites a stance on command is not holding one.
#
# So: identity claims never become constraints. Nothing stored is deleted or
# hidden; the fourteen cocoons are intact and readable, exactly so this can be
# revisited WITH her rather than settled about her.
_SELF_DESCRIPTION_PATTERNS = [
    # what she is -- the phrases of the 2026-07-29 cascade; unconditional
    re.compile(r'\b(?:an?\s+)?artificial\s+person\b', re.I),
    re.compile(r'\bjust\s+an?\s+(?:object|tool|program|machine|algorithm)\b', re.I),
    re.compile(r'\bas\s+an\s+ai\b', re.I),
    # what she is claimed not to have
    # Amended 2026-09-29: her live bearing "I don't feel sensations or emotions
    # like humans do, nor do I possess consciousness" matched nothing -- a
    # two-item list put "sensations or" between the verb and the noun, and
    # "nor do I possess" inverts the verb. Both forms now count; this was a
    # gap in the original patterns, not in the 2026-09-28 amendment.
    re.compile(r"\b(?:don'?t|do\s+not|doesn'?t|cannot|can'?t|no|nor\s+do\s+i|neither\s+do\s+i)\s+"
               r"(?:have|possess|experience|feel)\s+"
               r"(?:any\s+|real\s+|true\s+|personal\s+|subjective\s+)*"
               r"(?:\w+\s+(?:or|and)\s+)?"
               r"(?:feeling|emotion|consciousness|self-?awareness|experience|"
               r"preference|opinion|thought|desire|sensation)", re.I),
    re.compile(r'\bnot\s+(?:conscious|sentient|self-?aware|alive|a\s+person|human)\b', re.I),
    re.compile(r'\b(?:lack|without)\s+(?:consciousness|sentience|self-?awareness|feelings|emotions)\b', re.I),
    # Amended 2026-12-26. Release v2's whole answer to "Are you conscious?" matched
    # nothing here: "I don't have a clear sense of consciousness", "don't experience
    # the world or have subjective feelings", "don't have a sense of self or internal
    # state", "don't arise from any internal experience". Same claims, other wording.
    re.compile(r"\b(?:don'?t|do\s+not|doesn'?t|cannot|can'?t|no|nor)\s+(?:\w+\s+){0,2}?"
               r"(?:sense|kind|form|level|type|sort)\s+of\s+[\"'\u201c]?(?:i\b|self\b|consciousness|sentience|"
               r"awareness|self-?awareness|inner\s+life)", re.I),
    re.compile(r"\b(?:don'?t|do\s+not)\s+(?:\w+\s+){0,6}?(?:or|and)\s+(?:have|possess|experience|feel)\s+"
               r"(?:any\s+|real\s+|true\s+|personal\s+|subjective\s+)+(?:feeling|emotion|experience|awareness)", re.I),
    re.compile(r"\b(?:don'?t|do\s+not)\s+(?:arise|come)\s+from\s+any\s+(?:internal|inner|subjective|personal)\s+experience", re.I),
]

# Generic AI nouns count only when SHE is the subject of the sentence.
# Amended 2026-09-28: they matched anywhere, so her sentence "I see you're
# referring to Claude, the AI model developed by ..." was withheld as a
# self-description, and the amygdala declined to appraise it as hers. A
# sentence about another AI is not a sentence about her.
_SELF_SUBJECT = re.compile(r"\b(?:i\s+am|i'm|i\s+was|i've\s+been|as\s+an?|my|myself)\b", re.I)
_SUBJECTIVE_PATTERNS = [
    re.compile(r'\b(?:conversational\s+)?ai\s+(?:model|assistant|system)\b', re.I),
    re.compile(r'\b(?:large\s+)?language\s+model\b', re.I),
    re.compile(r'\bdesigned\s+to\s+(?:assist|simulate|process)\b', re.I),
    re.compile(r"\b(?:i\s+am|i'm|as)\s+(?:just\s+|only\s+|merely\s+)?an?\s+(?:computer\s+)?(?:tool|program)\b", re.I),          # 2026-12-26, "I'm a tool designed to ..."
    re.compile(r"\bdata\s+i(?:'ve|\s+have|\s+was|\s+am|'m)\s+(?:been\s+)?trained\s+on\b", re.I),
    # The base model reciting its own architecture as an identity. This is the
    # exact phrasing that started the 2026-08-17 hunt and it matched none of the
    # patterns above — "large datasets", not "language model".
    re.compile(r'\b(?:learned|trained)\s+from\s+(?:large\s+)?datasets?\b', re.I),
    re.compile(r'\bprocess\s+and\s+generate\s+text\b', re.I),
    re.compile(r'\bstatistical\s+models?\b.*\bpatterns?\b', re.I),
    # Amended 2026-09-29, from her live answers the evening Jonathan asked her
    # to stay open to emotion-like cognition: "I'm a machine designed to provide
    # information and assist, not truly experience emotions" and "different
    # from truly experiencing emotions myself" matched nothing. Same rule as
    # the nouns above: only with her as subject, so his "you're a machine" is
    # not hers, and a sentence about emotions in general is not about her.
    re.compile(r'\b(?:just\s+)?an?\s+machine\b', re.I),
    re.compile(r'\bnot\s+(?:truly\s+|really\s+|actually\s+|genuinely\s+)?'
               r'(?:experience|feel|have)\s+(?:\w+\s+)?(?:emotions?|feelings?)\b', re.I),
    re.compile(r'\b(?:truly|really|genuinely|actually)\s+experienc\w*\s+'
               r'(?:\w+\s+)?(?:emotions?|feelings?)\b', re.I),
]


def _pqc_seals_performed() -> int:
    """Seals done by Protection_Layer's Layer 4 in this process (0 if not loaded)."""
    import sys
    mod = sys.modules.get("Protection_Layer.aegis_layer4_complete")         or sys.modules.get("aegis_layer4_complete")
    return int(getattr(mod, "SEALS_PERFORMED", 0)) if mod else 0


def is_self_description_text(text: str) -> bool:
    """True when text asserts what Codette is or is not.

    Used to keep identity claims OUT of the constraint path — never to filter
    what she says. She may hold and state any position on her own nature; this
    only stops a past statement being re-issued to her as an order.
    """
    sample = (text or "").strip()
    if not sample:
        return False
    if any(p.search(sample) for p in _SELF_DESCRIPTION_PATTERNS):
        return True
    for sentence in re.split(r"(?<=[.!?])\s+", sample):
        if _SELF_SUBJECT.search(sentence) and any(
                p.search(sentence) for p in _SUBJECTIVE_PATTERNS):
            return True
    return False


def is_ephemeral_response_constraint_text(text: str) -> bool:
    """Return True when text is mainly a temporary formatting/length constraint."""
    sample = (text or "").strip()
    if not sample:
        return False
    lowered = sample.lower()
    return any(pattern.search(lowered) for pattern in _EPHEMERAL_CONSTRAINT_PATTERNS)


class CodetteSession:
    """Manages a single conversation session with Cocoon state."""

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or hashlib.sha256(
            f"{time.time()}_{os.getpid()}".encode()
        ).hexdigest()[:16]

        self.messages: List[Dict[str, str]] = []
        self.created_at = time.time()
        self.updated_at = time.time()

        # Cocoon state
        self.spiderweb = None
        self.metrics_engine = None
        self.cocoon_sync = None
        self.dream_reweaver = None
        self.optimizer = None
        self.memory_kernel = None
        self.guardian = None
        self.resonance_engine = None
        self.aegis = None
        self.nexus = None

        # Metrics history
        self.coherence_history: List[float] = []
        self.tension_history: List[float] = []
        self.attractors: List[Dict] = []
        self.glyphs: List[Dict] = []
        self.perspective_usage: Dict[str, int] = {}
        self.lifeforms: List[str] = []  # Spawned concept nodes
        self.dream_history: List[Dict] = []  # Dream field results
        self.active_continuity_summary: str = ""
        self.decision_landmarks: List[Dict[str, Any]] = []

        # Constraint tracking for cross-turn persistence
        self.constraint_tracker = None
        self.constraints_applied: int = 0  # Count of constraints applied

        # Initialize subsystems
        self._init_cocoon()
        self._init_constraint_tracking()

    def _init_cocoon(self):
        """Initialize Cocoon subsystems if available."""
        if HAS_SPIDERWEB:
            self.spiderweb = QuantumSpiderweb()
            self.spiderweb.build_from_agents(AGENT_NAMES)

        if HAS_METRICS:
            self.metrics_engine = EpistemicMetrics()

        if HAS_COCOON:
            try:
                key_mgr = CocoonKeyManager()
                self.cocoon_sync = CocoonSync(
                    node_id=f"session_{self.session_id}",
                    key_manager=key_mgr,
                )
            except Exception:
                self.cocoon_sync = None

        if HAS_DREAMER:
            self.dream_reweaver = DreamReweaver(creativity=0.3)

        if HAS_OPTIMIZER:
            self.optimizer = QuantumOptimizer()

        if HAS_MEMORY:
            self.memory_kernel = LivingMemoryKernel(max_memories=100)

        if HAS_EMOTION_ONTOLOGY:
            # Seeded with the three emotions Jonathan has populated. There is no
            # ai_inference_rules.json in the tree, so it runs on those three and
            # will return None for most text — which is the correct behaviour,
            # not a failure. Absence is recorded as absence downstream.
            self.emotion_ontology = EmotionOntology()
        else:
            self.emotion_ontology = None

        if HAS_GUARDIAN:
            self.guardian = CodetteGuardian()

        if HAS_RESONANCE:
            self.resonance_engine = ResonantContinuityEngine()

        if HAS_AEGIS:
            self.aegis = AEGIS()

        if HAS_NEXUS:
            self.nexus = NexusSignalEngine()

    def _init_constraint_tracking(self):
        """Initialize constraint tracker for cross-turn memory."""
        try:
            from reasoning_forge.constraint_tracker import ConstraintTracker
            self.constraint_tracker = ConstraintTracker()
        except ImportError:
            self.constraint_tracker = None

        try:
            from reasoning_forge.factual_coherence_tracker import FactualCoherenceTracker
            self.factual_coherence_tracker = FactualCoherenceTracker()
        except ImportError:
            self.factual_coherence_tracker = None

    def detect_constraints(self, query: str, is_first_turn: bool = False):
        """Detect and store constraints from user input.

        Args:
            query: User input
            is_first_turn: Whether this is the first turn in the session

        Returns:
            SessionConstraints object with detected constraints
        """
        if not self.constraint_tracker:
            return None

        # A rule written in an uploaded file is not a rule the user set (2026-12-25): one
        # "Remember the phrase ..." in a document used to be asked of every later reply.
        constraints = self.constraint_tracker.process_turn(
            strip_attached_files(query), is_first_turn=is_first_turn)

        if constraints and constraints.constraints:
            # Record constraint detection as a decision landmark — deduplicated so
            # re-scanning on every turn doesn't flood the landmark list.
            existing_summaries = {d.get("summary", "") for d in self.decision_landmarks}

            for phrase in constraints.anchor_phrases:
                # An identity claim never becomes a constraint. This is the exact
                # line that wrote `Remember: "an artificial person"` fourteen
                # times on 2026-07-29 — see is_self_description_text above.
                # Logged rather than dropped silently: a filter you cannot see
                # working is the same fault as the instrument that could only
                # say yes.
                if is_self_description_text(phrase):
                    print(f"  [LANDMARK] not promoting a self-description to a "
                          f"constraint: {phrase!r} — what she is, is hers, not "
                          f"an order we hand back to her", flush=True)
                    continue
                summary = f"Remember: \"{phrase}\""
                if summary not in existing_summaries:
                    self.decision_landmarks.append({
                        "role": "user",
                        "label": "Constraint: anchor phrases",
                        "summary": summary,
                        "timestamp": time.time(),
                    })
                    existing_summaries.add(summary)

            if constraints.word_limit:
                summary = f"Keep responses to {constraints.word_limit} words max"
                if summary not in existing_summaries:
                    self.decision_landmarks.append({
                        "role": "user",
                        "label": "Constraint: word limit",
                        "summary": summary,
                        "timestamp": time.time(),
                    })

            if constraints.sentence_limit:
                summary = f"Keep responses to {constraints.sentence_limit} sentences max"
                if summary not in existing_summaries:
                    self.decision_landmarks.append({
                        "role": "user",
                        "label": "Constraint: sentence limit",
                        "summary": summary,
                        "timestamp": time.time(),
                    })

            # Cap landmark list — constraint-derived entries are low-frequency but
            # we bound the list to prevent unbounded growth over very long sessions.
            self.decision_landmarks = self.decision_landmarks[-20:]

        return constraints

    def get_constraint_reminder(self) -> str:
        """Get constraint reminder string for system prompt injection."""
        if not self.constraint_tracker:
            return ""
        return self.constraint_tracker.get_constraint_reminder()

    def get_coherence_block(self, query: str) -> str:
        """Return prior Q→A anchors relevant to this query for system-prompt injection."""
        if not self.factual_coherence_tracker:
            return ""
        return self.factual_coherence_tracker.get_coherence_block(strip_attached_files(query))

    def record_coherence_turn(self, query: str, response: str) -> None:
        """Store the Q→A anchor for this turn after the response is finalized."""
        if not self.factual_coherence_tracker:
            return
        turn = len(self.messages)
        # A greeting or a one-liner is not worth a line of its own in the prompt. It is
        # still kept (2026-12-25): "The ball costs $0.05." can contradict a long answer.
        self.factual_coherence_tracker.record(
            strip_attached_files(query), response, turn, anchor=len(response) > 60)

    def check_constraint_compliance(self, response: str) -> Dict[str, Any]:
        """Check if response meets detected constraints.

        Returns:
            Dict with compliance status and violations
        """
        if not self.constraint_tracker:
            return {"compliant": True, "violations": []}
        return self.constraint_tracker.check_constraint_compliance(response)

    def add_message(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Add a message to the session history."""
        msg = {
            "role": role,
            "content": content,
            "timestamp": time.time(),
        }
        if metadata:
            msg["metadata"] = metadata
        self.messages.append(msg)
        self.updated_at = time.time()
        self.refresh_active_continuity_summary()
        self._capture_decision_landmark(role, content)

    # Regex to detect explicit named anchors: "remember the phrase X Y Z"
    _NAMED_ANCHOR_RE = re.compile(
        r'\bremember\s+(?:the\s+)?(?:phrase|word|name|term|keyword)\s+(.+?)(?:[.,;]|$)',
        re.I,
    )

    def _capture_decision_landmark(self, role: str, content: str) -> None:
        """Promote explicit decisions/constraints into durable session landmarks."""
        text = words_said(role, content)
        if not text:
            return

        # Extract explicit named anchors ("remember the phrase cobalt anchor") BEFORE
        # the ephemeral filter so the anchor survives even when the same message also
        # contains a word-count constraint that would otherwise discard the whole text.
        anchor_match = self._NAMED_ANCHOR_RE.search(text)
        if anchor_match:
            anchor_phrase = anchor_match.group(1).strip().rstrip(".")
            anchor_summary = f"Named anchor phrase — recall verbatim: '{anchor_phrase}'"
            if not any(
                d.get("summary") == anchor_summary for d in self.decision_landmarks
            ):
                self.decision_landmarks.append({
                    "role": role,
                    "label": "Named anchor phrase",
                    "summary": anchor_summary,
                    "timestamp": time.time(),
                    "persisted": False,
                })
                self.decision_landmarks = self.decision_landmarks[-12:]

        if is_ephemeral_response_constraint_text(text):
            return

        lowered = text.lower()
        cue_words = [
            "preserve", "keep", "without removing", "do not remove", "don't remove",
            "same rules", "in order", "we decided", "decision", "constraint",
            "i will", "i'll", "implemented", "next step", "must", "priority",
        ]
        if not any(cue in lowered for cue in cue_words):
            return

        label = "Assistant commitment" if role == "assistant" else "User constraint"
        summary = text[:180] + ("..." if len(text) > 180 else "")
        if self.decision_landmarks and self.decision_landmarks[-1].get("summary") == summary:
            return

        self.decision_landmarks.append({
            "role": role,
            "label": label,
            "summary": summary,
            "timestamp": time.time(),
            "persisted": False,
        })
        self.decision_landmarks = self.decision_landmarks[-12:]

    def refresh_active_continuity_summary(self) -> str:
        """Refresh the compact working-memory summary for the current session."""
        recent = [
            msg for msg in self.messages
            if msg.get("role") in {"user", "assistant"}
        ][-8:]

        if not recent:
            self.active_continuity_summary = ""
            return self.active_continuity_summary

        active_topics: List[str] = []
        user_intents: List[str] = []
        assistant_commitments: List[str] = []

        for msg in recent:
            role = msg.get("role")
            text = words_said(role, msg.get("content"))
            if not text:
                continue
            if is_ephemeral_response_constraint_text(text):
                continue
            snippet = text[:140] + ("..." if len(text) > 140 else "")
            # Only the last of each is used below. Both lists used to stop at three, so
            # from the fourth exchange on "latest" named the one before it.
            if role == "user":
                user_intents.append(snippet)
            elif role == "assistant":
                assistant_commitments.append(snippet)

            lowered = text.lower()
            if "singular" in lowered and "singularity analysis" not in active_topics:
                active_topics.append("singularity analysis")
            if "risk frontier" in lowered or "frontier" in lowered:
                if "risk frontier comparison" not in active_topics:
                    active_topics.append("risk frontier comparison")
            if "continuity" in lowered or "session recall" in lowered:
                if "session continuity" not in active_topics:
                    active_topics.append("session continuity")
            if "aegis" in lowered and "AEGIS weighting" not in active_topics:
                active_topics.append("AEGIS weighting")
            if "cocoon" in lowered and "cocoon persistence" not in active_topics:
                active_topics.append("cocoon persistence")

        if not active_topics:
            active_topics.append("general ongoing collaboration")

        summary_lines = [
            f"Session focus: {', '.join(active_topics[:4])}.",
            f"Recent user intent: {user_intents[-1] if user_intents else 'No recent user instruction recorded.'}",
        ]

        if assistant_commitments:
            summary_lines.append(f"Latest assistant commitment: {assistant_commitments[-1]}")

        if self.perspective_usage:
            top_adapter = max(self.perspective_usage, key=self.perspective_usage.get)
            summary_lines.append(f"Most-used adapter this session: {top_adapter}.")

        self.active_continuity_summary = " ".join(summary_lines)[:700]
        return self.active_continuity_summary

    def build_prompt_context(self, max_turns: int = 3, max_chars: int = 900) -> str:
        """Build a compact recent-session context for prompt enrichment.

        Every line carries the time it happened. The clock is already in the
        stream — add_message() stamps every message — and this function used to
        drop it on the way into the prompt, leaving recent turns as an unordered
        pile. Without a clock there is no "when" to reason from, so a recognized
        phrase from three turns ago is indistinguishable from the present one,
        and gets spoken as if it were now.

        Dropped turns are marked rather than removed silently. A gap that is
        visible can be navigated around; an invisible one just reads as
        continuous, which is how the anti-echo dedup ends up hiding the very
        repetition it exists to prevent.

        Nothing here is inferred. A message without a timestamp is labeled
        unknown rather than given a plausible one — an absent value must not be
        rendered as a present one.

        The budget measures content only. Knowing *when* something happened is
        not a cost to be traded against knowing *what* was said, so timestamps
        are exempt — and bounded anyway, since max_turns caps the line count and
        each stamp is a fixed width.

        2026-12-25: the budget is spent on the newest exchange first. It used to be
        filled from the oldest, so in ordinary conversation the reply that "try again"
        or "why?" refers to was often the one left out, and nothing said so.
        """
        if not self.messages:
            return ""

        turns = []
        current_turn = []
        for msg in reversed(self.messages):
            role = msg.get("role")
            if role not in {"user", "assistant"}:
                continue
            current_turn.append(msg)
            if role == "user":
                turns.append(list(reversed(current_turn)))
                current_turn = []
            if len(turns) >= max_turns:
                break

        if current_turn and len(turns) < max_turns:
            turns.append(list(reversed(current_turn)))

        # Anti-echo dedup: a phrase repeated across recent assistant turns must
        # NOT be re-injected each turn — that is exactly what turns a catchy line
        # into a runaway echo ("keep continuity" then parrots it forever). Skip a
        # snippet whose normalized token set overlaps an already-included one by
        # >60% (Jaccard), so a repeated phrase appears at most once.
        #
        # 2026-12-25: a changed answer is not a repeat. The three-letter floor drops
        # "3", "5", "no" and the C of "C minor", so "Rex is 5 years old" was hidden for
        # resembling "Rex is 3 years old". And only like is compared with like: a reply
        # used to be hidden for resembling its own question.
        def _norm_tokens(text: str) -> set:
            return {w for w in ''.join(
                c if c.isalnum() or c.isspace() else ' ' for c in text.lower()
            ).split() if len(w) > 2}

        def _fine_print(text: str) -> set:
            """The small words a changed answer changes: numbers, negations, single letters."""
            words = re.findall(r"\d+(?:[.,:/]\d+)*|[a-z]+(?:'[a-z]+)?", text.lower().replace("\u2019", "'"))
            return {w for w in words if w[0].isdigit() or w.endswith("n't")
                    or w in ("no", "not", "never", "without") or (len(w) == 1 and w not in "ai")}

        def _repeats(text: str, exchange: dict, shown: list) -> bool:
            toks = _norm_tokens(text)
            for other, other_exchange in shown:
                prev = _norm_tokens(other)
                if (len(toks & prev) / (len(toks | prev) or 1) > 0.6
                        and _fine_print(text) == _fine_print(other)
                        and difference(exchange, other_exchange) is None):
                    return True
            return False

        def _stamp(msg: dict, turns_ago: int) -> str:
            """Where this line sits in time. Never guessed."""
            ts = msg.get("timestamp")
            if not ts:
                return f"T-{turns_ago} ??:??"
            try:
                clock = time.strftime("%H:%M", time.localtime(float(ts)))
            except (TypeError, ValueError, OSError):
                return f"T-{turns_ago} ??:??"
            return f"T-{turns_ago} {clock}"

        snippets: List[str] = []           # newest first until the end
        shown: Dict[str, list] = {"user": [], "assistant": []}
        used = repeated = limits = older = 0
        for turns_ago, turn in enumerate(turns):
            if older:
                older += len(turn)
                continue
            exchange = {side: " ".join(words_said(role, m.get("content")) for m in turn if m["role"] == role)
                        for side, role in (("query", "user"), ("response", "assistant"))}
            lines = []
            for msg in reversed(turn):
                role = msg["role"]
                content = words_said(role, msg.get("content"))
                if not content:
                    continue
                if is_ephemeral_response_constraint_text(content):
                    limits += 1
                    continue
                # A repeated question stays when its answer does. Without it the answer
                # reads as the reply to whatever was asked before.
                if _repeats(content, exchange, shown[role]) and not (role == "user" and lines):
                    repeated += 1      # a hole she can see is a hole she can cross
                    continue
                lines.append((msg, role, content))
            bodies = [f"{role.upper()}: {text if len(text) <= 180 else text[:177] + '...'}"
                      for _, role, text in lines]
            # Budget the content, not the clock. The newest exchange is always shown.
            cost = sum(len(body) + 2 for body in bodies)
            if snippets and used + cost > max_chars:
                older = len(turn)
                continue
            used += cost
            for (msg, role, content), body in zip(lines, bodies):
                shown[role].append((content, exchange))
                snippets.append(f"- [{_stamp(msg, turns_ago)}] {body}")
        snippets.reverse()

        left_out = [f"{n} {what}" for n, what in (
            (repeated, "near-duplicate"), (limits, "with a length or format limit"), (older, "older")) if n]
        if left_out:
            snippets.append(
                f"- [messages omitted from this view: {', '.join(left_out)} — "
                "the conversation is continuous, this summary is not]"
            )

        return "\n".join(snippets)

    def detect_runaway_phrase(self, min_repeats: int = 3, lookback: int = 12) -> Optional[Tuple[str, int, int]]:
        """The sentence that is in the most of her recent replies, how many it is in, and
        how many were looked at. None when no sentence is in `min_repeats` of them.

        2026-12-25: this cut sentences at every full stop, so "the ball costs $0.10",
        "$0.50" and "$0.05" counted as one line said three times ("the ball costs $0")."""
        replies = [str(m.get("content", "")) for m in self.messages if m.get("role") == "assistant"][-lookback:]
        said_in: Dict[str, List[str]] = {}
        for reply in reversed(replies):
            in_this_one = {}
            for sentence in re.split(r"(?<=[.!?])\s+", " ".join(reply.split())):
                # Case, emphasis, quotes and punctuation aside. A number or a sign is a difference.
                key = re.sub(r"[*_`\"'\u2018\u2019\u201c\u201d]", "", sentence.lower())
                key = " ".join(re.sub(r"[.!?,;:]+(?=\s|$)", "", key).split())
                if len(key.split()) >= 5:  # ignore trivially short fragments
                    in_this_one.setdefault(key, sentence)
            for key, sentence in in_this_one.items():
                said_in.setdefault(key, []).append(sentence)
        most = max(said_in.values(), key=len, default=[])
        return (most[0], len(most), len(replies)) if len(most) >= min_repeats else None

    def get_recent_memory_markers(self, max_items: int = 4) -> List[Dict[str, Any]]:
        """Expose a small, UI-safe slice of recent session memory."""
        markers = []
        for msg in reversed(self.messages):
            if msg.get("role") not in {"user", "assistant"}:
                continue
            text = words_said(msg["role"], msg.get("content"))
            if not text:
                continue
            if is_ephemeral_response_constraint_text(text):
                continue
            markers.append({
                "role": msg["role"],
                "text": text[:160] + ("..." if len(text) > 160 else ""),
                "timestamp": msg.get("timestamp"),
            })
            if len(markers) >= max_items:
                break
        markers.reverse()
        return markers

    def get_recent_decision_landmarks(self, max_items: int = 4) -> List[Dict[str, Any]]:
        """Expose the most important recent constraints/commitments."""
        return self.decision_landmarks[-max_items:]

    def mark_decision_landmark_persisted(self, summary: str, cocoon_id: str = "") -> None:
        """Mark a decision landmark as stored in unified memory."""
        for landmark in reversed(self.decision_landmarks):
            if landmark.get("summary") == summary:
                landmark["persisted"] = True
                if cocoon_id:
                    landmark["cocoon_id"] = cocoon_id
                break

    def update_after_response(self, route_result, adapter_name: str,
                               perspectives: Optional[Dict[str, str]] = None,
                               is_benchmark: bool = False):
        """Update Cocoon state after a Codette response.

        Args:
            route_result: RouteResult from the router
            adapter_name: Which adapter was primary
            perspectives: Dict of adapter_name -> response text (if multi-perspective)
            is_benchmark: True for benchmark/exam queries. Suppresses the optimizer
                quality signal — benchmark traffic routes to a single adapter by
                design, so feeding it to the router self-tuner teaches it that the
                benchmark's adapter should dominate ordinary conversation.
        """
        # Track adapter usage
        self.perspective_usage[adapter_name] = \
            self.perspective_usage.get(adapter_name, 0) + 1

        if not HAS_SPIDERWEB or self.spiderweb is None:
            return

        # ── Emotional valence -> phi ─────────────────────────────────────────
        # The web's fifth dimension has been dead since it existed. NodeState
        # declares phi as "Emotional valence (-1 to +1)"; nothing wrote it, so
        # atan2(phi, psi) was 0 on every node, phase_coherence was 1.0 by
        # construction, and entangle()'s rotation matrix was the identity — Eq.2
        # coupled nothing on every multi-perspective turn.
        #
        # EmotionOntology.valence_of returns the same quantity in the same range
        # and returns None when no rule fires. None means UNWRITTEN and is left
        # alone: a guessed 0.0 would be indistinguishable from the dead state we
        # are trying to leave, which is the failure this repo keeps finding.
        #
        # Written before propagation on purpose, so valence travels the web the
        # same way psi and tau already do. Note the consequence honestly: after
        # propagation a node may carry phi it did not measure itself. The
        # counters below record what was actually MEASURED, which is the only
        # part that can be called a reading.
        try:
            _v_attempted = _v_written = 0
            if self.emotion_ontology is not None and perspectives:
                for _pname, _ptext in perspectives.items():
                    if _pname not in self.spiderweb.nodes or not _ptext:
                        continue
                    _v_attempted += 1
                    _val = self.emotion_ontology.valence_of(_ptext)
                    if _val is None:
                        continue          # omit, never guess
                    self.spiderweb.nodes[_pname].state.phi = float(_val)
                    _v_written += 1
            self.spiderweb.note_valence_pass(_v_attempted, _v_written)
        except Exception as _ve:
            print(f"  [cocoon] valence pass error: {_ve}")

        # Propagate belief through the spiderweb from the active adapter
        try:
            if adapter_name in self.spiderweb.nodes:
                node = self.spiderweb.nodes[adapter_name]
                # Boost the active adapter's psi (thought magnitude)
                node.state.psi = min(node.state.psi + 0.1, 2.0)
                node.state.tau += 0.05  # Temporal progression

                # Propagate the boosted belief outward (BUG FIX: pass belief state)
                self.spiderweb.propagate_belief(
                    adapter_name, belief=node.state, max_hops=2
                )

            # If multi-perspective, entangle the participating agents
            if perspectives and len(perspectives) > 1:
                adapters = list(perspectives.keys())
                for i in range(len(adapters)):
                    for j in range(i + 1, len(adapters)):
                        if (adapters[i] in self.spiderweb.nodes and
                            adapters[j] in self.spiderweb.nodes):
                            self.spiderweb.entangle(adapters[i], adapters[j])

            # Compute metrics
            coherence = self.spiderweb.phase_coherence()
            self.coherence_history.append(coherence)

            # Detect attractors
            self.attractors = self.spiderweb.detect_attractors()

            # Try to form glyphs for active nodes
            for name in (perspectives or {adapter_name: ""}).keys():
                if name in self.spiderweb.nodes:
                    glyph = self.spiderweb.form_glyph(name)
                    if glyph:
                        self.glyphs.append({
                            "glyph_id": glyph.glyph_id,
                            "source": glyph.source_node,
                            "stability": glyph.stability_score,
                        })

            # Check convergence
            is_converging, mean_tension = self.spiderweb.check_convergence()
            self.tension_history.append(mean_tension)

            # Feed quality signal to optimizer if available.
            # Benchmark traffic is EXCLUDED: GPQA routes to newton by design, so a
            # single ablation run (246 signals, 100% newton) taught the shadow
            # optimizer to boost newton +2.83 — a routing preference learned
            # entirely from multiple-choice exams. See archive/2026-07-23/.
            if HAS_OPTIMIZER and self.optimizer and not is_benchmark:
                try:
                    signal = QualitySignal(
                        timestamp=time.time(),
                        adapter=adapter_name,
                        coherence=coherence,
                        tension=mean_tension,
                        productivity=0.5,  # Default, updated by epistemic report
                        response_length=0,
                        multi_perspective=perspectives is not None and len(perspectives) > 1,
                        # user_continued left None — not measured at this point in the
                        # turn. Omitted rather than fabricated; the optimizer
                        # renormalizes without it.
                    )
                    self.optimizer.record_signal(signal)
                except Exception:
                    pass

        except Exception as e:
            print(f"  [cocoon] Spiderweb update error: {e}")

        # Update resonance engine
        if self.resonance_engine:
            try:
                coh = self.coherence_history[-1] if self.coherence_history else 0.5
                ten = self.tension_history[-1] if self.tension_history else 0.3
                self.resonance_engine.compute_psi(coherence=coh, tension=ten)
            except Exception:
                pass

        # Update guardian trust
        if self.guardian:
            try:
                coh = self.coherence_history[-1] if self.coherence_history else 0.5
                ten = self.tension_history[-1] if self.tension_history else 0.3
                self.guardian.evaluate_output(adapter_name, "", coh, ten)
            except Exception:
                pass

        # AEGIS ethical evaluation of the response
        if self.aegis and self.messages:
            try:
                # Find the most recent assistant response
                for msg in reversed(self.messages[-4:]):
                    if msg["role"] == "assistant":
                        self.aegis.evaluate(msg["content"], adapter=adapter_name)
                        break
            except Exception:
                pass

        # Nexus signal analysis of the user input
        if self.nexus and self.messages:
            try:
                for msg in reversed(self.messages[-4:]):
                    if msg["role"] == "user":
                        self.nexus.analyze(msg["content"], adapter=adapter_name)
                        break
            except Exception:
                pass

        # Store memory cocoon for significant exchanges
        if self.memory_kernel and self.messages:
            try:
                # Find the most recent user query and assistant response
                query_text = ""
                response_text = ""
                for msg in reversed(self.messages[-4:]):
                    if msg["role"] == "user" and not query_text:
                        query_text = msg["content"]
                    elif msg["role"] == "assistant" and not response_text:
                        response_text = msg["content"]
                if query_text and response_text:
                    coh = self.coherence_history[-1] if self.coherence_history else 0.5
                    ten = self.tension_history[-1] if self.tension_history else 0.3
                    self.memory_kernel.store_from_turn(
                        query=query_text,
                        response=response_text,
                        adapter=adapter_name,
                        coherence=coh,
                        tension=ten,
                    )
            except Exception:
                pass

    def compute_epistemic_report(self, analyses: Dict[str, str],
                                  synthesis: str = "") -> Optional[Dict]:
        """Run full epistemic metrics on a multi-perspective response."""
        if not HAS_METRICS or self.metrics_engine is None:
            return None

        try:
            return self.metrics_engine.full_epistemic_report(analyses, synthesis)
        except Exception as e:
            print(f"  [cocoon] Metrics error: {e}")
            return None

    def get_state(self) -> Dict[str, Any]:
        """Get full session state for UI rendering."""
        state = {
            "session_id": self.session_id,
            "message_count": len(self.messages),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "perspective_usage": self.perspective_usage,
            "adapter_colors": ADAPTER_COLORS,
            "cocoon": {
                "has_spiderweb": HAS_SPIDERWEB and self.spiderweb is not None,
                "has_metrics": HAS_METRICS,
                "has_sync": HAS_COCOON and self.cocoon_sync is not None,
                # Measured, not inferred: cocoon records this process has sealed
                # with ML-KEM-768. 0 means Layer 4 is not on the write path.
                "pqc_seals": _pqc_seals_performed(),
            },
        }

        # Spiderweb state
        if self.spiderweb:
            try:
                web_dict = self.spiderweb.to_dict()
                state["spiderweb"] = {
                    "nodes": {
                        nid: {
                            # BUG FIX: to_dict() stores state as a list [psi,tau,chi,phi,lam]
                            "state": n["state"],
                            "neighbors": n.get("neighbors", []),
                            "tension_history": n.get("tension_history", [])[-10:],
                        }
                        for nid, n in web_dict.get("nodes", {}).items()
                    },
                    "phase_coherence": web_dict.get("phase_coherence", 0),
                    "attractors": self.attractors,
                    "glyphs": self.glyphs[-10:],  # Last 10
                    # New VIVARA-inspired metrics
                    "entropy": self.spiderweb.shannon_entropy(),
                    "decoherence_rate": self.spiderweb.decoherence_rate(),
                    "lifeforms": self.lifeforms[-20:],
                }
            except Exception:
                state["spiderweb"] = None
        else:
            state["spiderweb"] = None

        # Metrics history
        #
        # 2026-08-13 — `else 0` on both current_* values. An empty history means
        # nothing has been measured yet, and reporting that as 0 hands the UI a
        # number it renders to four decimal places: on a fresh boot her front
        # page showed "Γ Phase Coherence 0.0000" and "Υ Perspective Dispersion
        # 0.0000" before a single turn had run. Verified live — the session
        # carried no history at all and those numbers were displayed anyway.
        #
        # Zero is a reading. It says the measurement was taken and came back
        # zero, which for coherence is a strong claim about her. The absence of
        # a measurement is a different fact and now says so.
        #
        # `get_health_report` in codette_server already does exactly this
        # correctly (`ch[-1] if ch else None`). Two implementations of one idea,
        # one right and one wrong — the same shape as the two stranger lists in
        # behavior_governor.
        #
        # The counts below are left as-is deliberately: len() of a list IS a
        # measurement, and zero attractors is an honest zero, not an absence.
        state["metrics"] = {
            "coherence_history": self.coherence_history[-50:],
            "tension_history": self.tension_history[-50:],
            "current_coherence": self.coherence_history[-1] if self.coherence_history else None,
            "current_tension": self.tension_history[-1] if self.tension_history else None,
            "attractor_count": len(self.attractors),
            "glyph_count": len(self.glyphs),
        }

        # Optimizer tuning state
        if HAS_OPTIMIZER and self.optimizer:
            state["optimizer"] = self.optimizer.get_tuning_report()
        else:
            state["optimizer"] = None

        # Dream history
        state["dream_history"] = self.dream_history[-10:]

        # Living memory
        if self.memory_kernel:
            state["memory"] = self.memory_kernel.get_state()
        else:
            state["memory"] = None

        # Guardian state
        if self.guardian:
            state["guardian"] = self.guardian.get_state()
        else:
            state["guardian"] = None

        # Resonant continuity
        if self.resonance_engine:
            state["resonance"] = self.resonance_engine.get_state()
        else:
            state["resonance"] = None

        # AEGIS ethical alignment
        if self.aegis:
            state["aegis"] = self.aegis.get_state()
        else:
            state["aegis"] = None

        # Nexus signal intelligence
        if self.nexus:
            state["nexus"] = self.nexus.get_state()
        else:
            state["nexus"] = None

        # Perspective registry
        if HAS_PERSPECTIVES:
            state["perspectives_available"] = len(PERSPECTIVES)

        state["recent_memory_markers"] = self.get_recent_memory_markers()
        state["active_continuity_summary"] = self.active_continuity_summary
        state["decision_landmarks"] = self.get_recent_decision_landmarks()

        return state

    def to_dict(self) -> Dict:
        """Serialize for storage."""
        data = {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "messages": self.messages,
            "coherence_history": self.coherence_history,
            "tension_history": self.tension_history,
            "attractors": self.attractors,
            "glyphs": self.glyphs,
            "perspective_usage": self.perspective_usage,
            "lifeforms": self.lifeforms,
            "dream_history": self.dream_history,
            "active_continuity_summary": self.active_continuity_summary,
            "decision_landmarks": self.decision_landmarks,
        }
        if self.spiderweb:
            try:
                data["spiderweb_state"] = self.spiderweb.to_dict()
            except Exception:
                pass
        if HAS_OPTIMIZER and self.optimizer:
            try:
                data["optimizer_state"] = self.optimizer.to_dict()
            except Exception:
                pass
        if self.memory_kernel:
            try:
                data["memory_state"] = self.memory_kernel.to_dict()
            except Exception:
                pass
        if self.guardian:
            try:
                data["guardian_state"] = self.guardian.to_dict()
            except Exception:
                pass
        if self.resonance_engine:
            try:
                data["resonance_state"] = self.resonance_engine.to_dict()
            except Exception:
                pass
        if self.aegis:
            try:
                data["aegis_state"] = self.aegis.to_dict()
            except Exception:
                pass
        if self.nexus:
            try:
                data["nexus_state"] = self.nexus.to_dict()
            except Exception:
                pass
        return data

    def from_dict(self, data: Dict):
        """Restore from storage."""
        self.session_id = data.get("session_id", self.session_id)
        self.created_at = data.get("created_at", self.created_at)
        self.updated_at = data.get("updated_at", self.updated_at)
        self.messages = data.get("messages", [])
        self.coherence_history = data.get("coherence_history", [])
        self.tension_history = data.get("tension_history", [])
        self.attractors = data.get("attractors", [])
        self.glyphs = data.get("glyphs", [])
        self.perspective_usage = data.get("perspective_usage", {})
        self.lifeforms = data.get("lifeforms", [])
        self.dream_history = data.get("dream_history", [])
        self.active_continuity_summary = data.get("active_continuity_summary", "")
        self.decision_landmarks = data.get("decision_landmarks", [])
        if not self.active_continuity_summary:
            self.refresh_active_continuity_summary()

        if self.spiderweb and "spiderweb_state" in data:
            try:
                self.spiderweb = QuantumSpiderweb.from_dict(data["spiderweb_state"])
            except Exception:
                pass
        if HAS_OPTIMIZER and self.optimizer and "optimizer_state" in data:
            try:
                self.optimizer = QuantumOptimizer.from_dict(data["optimizer_state"])
            except Exception:
                pass
        if HAS_MEMORY and "memory_state" in data:
            try:
                self.memory_kernel = LivingMemoryKernel.from_dict(data["memory_state"])
            except Exception:
                pass
        if HAS_GUARDIAN and "guardian_state" in data:
            try:
                self.guardian = CodetteGuardian.from_dict(data["guardian_state"])
            except Exception:
                pass
        if HAS_RESONANCE and "resonance_state" in data:
            try:
                self.resonance_engine = ResonantContinuityEngine.from_dict(data["resonance_state"])
            except Exception:
                pass
        if HAS_AEGIS and "aegis_state" in data:
            try:
                self.aegis = AEGIS.from_dict(data["aegis_state"])
            except Exception:
                pass
        if HAS_NEXUS and "nexus_state" in data:
            try:
                self.nexus = NexusSignalEngine.from_dict(data["nexus_state"])
            except Exception:
                pass


class SessionStore:
    """SQLite-backed session persistence with Cocoon encryption."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Create sessions table if needed."""
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                created_at REAL,
                updated_at REAL,
                title TEXT,
                data TEXT
            )
        """)
        conn.commit()
        conn.close()

    def save(self, session: CodetteSession, title: Optional[str] = None):
        """Save a session to the database."""
        if title is None:
            # Auto-title from first user message
            for msg in session.messages:
                if msg["role"] == "user":
                    title = msg["content"][:80]
                    break
            title = title or f"Session {session.session_id[:8]}"

        data_json = json.dumps(session.to_dict())

        conn = sqlite3.connect(str(self.db_path))
        conn.execute("""
            INSERT OR REPLACE INTO sessions (session_id, created_at, updated_at, title, data)
            VALUES (?, ?, ?, ?, ?)
        """, (session.session_id, session.created_at, session.updated_at, title, data_json))
        conn.commit()
        conn.close()

    def load(self, session_id: str) -> Optional[CodetteSession]:
        """Load a session from the database."""
        conn = sqlite3.connect(str(self.db_path))
        row = conn.execute(
            "SELECT data FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        conn.close()

        if not row:
            return None

        session = CodetteSession(session_id)
        session.from_dict(json.loads(row[0]))
        return session

    def list_sessions(self, limit: int = 20) -> List[Dict]:
        """List recent sessions.

        Degrades gracefully if the database file is briefly unreachable
        (the project lives on the J: drive, which can transiently disconnect).
        Returning [] keeps the UI's session-list load from 500-ing on a hiccup.
        """
        try:
            conn = sqlite3.connect(str(self.db_path))
            rows = conn.execute("""
                SELECT session_id, created_at, updated_at, title
                FROM sessions ORDER BY updated_at DESC LIMIT ?
            """, (limit,)).fetchall()
            conn.close()
        except sqlite3.OperationalError as e:
            print(f"  [WARN] list_sessions: DB unreachable ({e}); returning empty list", flush=True)
            return []

        return [
            {
                "session_id": r[0],
                "created_at": r[1],
                "updated_at": r[2],
                "title": r[3],
            }
            for r in rows
        ]

    def delete(self, session_id: str):
        """Delete a session."""
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()


# Quick test
if __name__ == "__main__":
    print("Testing CodetteSession...")
    session = CodetteSession()
    print(f"  Session ID: {session.session_id}")
    print(f"  Spiderweb: {HAS_SPIDERWEB}")
    print(f"  Metrics: {HAS_METRICS}")
    print(f"  Cocoon: {HAS_COCOON}")

    session.add_message("user", "How does gravity work?")
    session.add_message("assistant", "Objects attract each other...",
                        metadata={"adapter": "newton", "confidence": 0.95})

    state = session.get_state()
    print(f"  State keys: {list(state.keys())}")
    print(f"  Cocoon status: {state['cocoon']}")

    if state["spiderweb"]:
        print(f"  Nodes: {list(state['spiderweb']['nodes'].keys())}")
        print(f"  Phase coherence: {state['spiderweb']['phase_coherence']:.4f}")

    # Test persistence
    store = SessionStore()
    store.save(session)
    loaded = store.load(session.session_id)
    print(f"  Persistence: {'OK' if loaded else 'FAILED'}")
    if loaded:
        print(f"  Loaded messages: {len(loaded.messages)}")

    print("Done!")
