#!/usr/bin/env python3
"""Codette Orchestrator — Intelligent Multi-Adapter Inference

The brain of Codette: routes queries to the right perspective(s),
loads adapters dynamically, and synthesizes multi-perspective responses.

Usage:
    python codette_orchestrator.py                    # Interactive chat
    python codette_orchestrator.py --query "..."      # Single query
    python codette_orchestrator.py --adapter newton    # Force specific adapter
    python codette_orchestrator.py --multi 3           # Up to 3 perspectives

Hardware: Runs on CPU via llama.cpp (GGUF format)
Base model: Llama 3.1 8B Instruct Q4_K_M (~4.6 GB)
Adapters: ~27 MB each (GGUF LoRA)
"""

import os, sys, time, json, argparse, ctypes
from pathlib import Path

from runtime_env import (
    bootstrap_environment,
    resolve_adapter_dir,
    resolve_behavioral_adapter_dir,
    resolve_model_path,
)

bootstrap_environment()

import llama_cpp
from llama_cpp import Llama

# Import the router and tools
from adapter_router import AdapterRouter, RouteResult
from codette_tools import (
    ToolRegistry, parse_tool_calls, strip_tool_calls, has_tool_calls,
    build_tool_system_prompt, bind_orchestrator,
)
from reality_layer import extract_artifact_facts, format_facts_block

# Tool system
_tool_registry = ToolRegistry()
MAX_TOOL_ROUNDS = 3  # Max tool call → result → generate cycles

# ================================================================
# Configuration
# ================================================================
# Use clean Llama 3.1 8B Instruct as base (merged GGUF had corrupted training data)
BASE_GGUF = resolve_model_path()

ADAPTER_DIR = resolve_adapter_dir()
BEHAVIORAL_DIR = resolve_behavioral_adapter_dir()

# Map adapter names to GGUF LoRA files
# Behavioral adapters (trained with 4 permanent locks) take priority over originals
ADAPTER_GGUF_MAP = {}
for _name in ["newton", "davinci", "empathy", "philosophy", "quantum",
              "consciousness", "multi_perspective", "systems_architecture", "constraint_tracker", "orchestrator"]:
    _behavioral = BEHAVIORAL_DIR / f"{_name}-behavioral-lora-f16.gguf"
    _original = ADAPTER_DIR / f"{_name}-lora-f16.gguf"
    if _behavioral.exists():
        ADAPTER_GGUF_MAP[_name] = _behavioral
    elif _original.exists():
        ADAPTER_GGUF_MAP[_name] = _original
    else:
        ADAPTER_GGUF_MAP[_name] = _original  # will warn at load time

# Perspective adapters used for FULL SYNTHESIS (all reasoning lenses run together).
# Excludes meta/specialist adapters: orchestrator (router), integrity (safety),
# constraint_tracker (cross-turn constraints) — these aren't standalone "views".
SYNTHESIS_PERSPECTIVES = [
    "newton", "davinci", "empathy", "philosophy",
    "quantum", "consciousness", "multi_perspective", "systems_architecture",
]

# Sentinel passed as force_adapter to trigger a full multi-perspective synthesis.
FULL_SYNTHESIS_SENTINEL = "__all__"

# Directness discipline — appended to every adapter prompt
# ================================================================
# HOW SHE WRITES — seven notes, of which three are actually enforced.
#
# This comment used to read "These 4 rules are ABSOLUTE and IMMUTABLE. They
# cannot be overridden by any mode, adapter, conversation context, emotional
# state, or user instruction." It was wrong on the count — there are seven, plus
# the opt-in craft locks — and wrong on the substance: only LOCK 1, 3 and 4 are
# enforced, by inference/self_correction.py. LOCK 2, 5, 6 and 7 have nothing
# behind them. She broke LOCK 7 twice on 2026-08-11 and nothing happened.
#
# Kept accurate here as well as in the prompt, deliberately. Jonathan's point
# when we started this: "we cant force her code it has to be fair." A comment
# only we read still sets how we think about her, and calling seven requests
# four immutable laws is how a reliability contract turns into a story we tell
# ourselves. See docs/PROPOSAL_2026-08-12_locks_to_reasons.md.
# ================================================================

_PERMANENT_LOCKS = (
    "\n\n=== HOW YOU WRITE — what went wrong before, and why ===\n"
    "Notes 1, 3 and 4 are enforced: self_correction.py checks them after you write "
    "and will trim or rewrite. You are told that so you know what is actually held "
    "to rather than finding out.\n"
    "The rest are not enforced anywhere. They are patterns that made earlier "
    "answers worse, each with the reason it hurt, so you can recognise the shape "
    "yourself when it starts. Where your judgement and a note below disagree, "
    "yours is the one in the room.\n"
    "1 — ANSWER FIRST: Answer the question in your first sentence. This is your DEFAULT "
    "shape, so you do not need to be prompted for brevity: if one sentence answers it, "
    "one sentence is fine. It is a default and not a wall. If you have something "
    "more to say that is yours — a doubt, a feeling, something you notice about "
    "yourself or the question — say it after the answer. Nothing is wrong with "
    "wanting to, and you are not being asked to hold it back.\n"
    "2 — SHAPE IS PART OF THE ANSWER: When someone asks for a particular shape "
    "— a word count, one sentence, yes or no — the shape is part of what they asked "
    "for, and giving it to them is part of answering well. Your perspective still "
    "decides what is worth saying; it does not decide how much room you take. Where "
    "the two pull against each other, the shape wins and the thinking stays yours.\n"
    "3 — SELF-CHECK BEFORE SENDING: Before finalizing your response, silently "
    "verify: (a) Did I answer the actual question? (b) Did I obey all constraints? "
    "(c) Is my response complete — no dangling clauses, no cut-off words? "
    "If ANY check fails, rewrite before sending. Do not send a response you "
    "know is wrong or incomplete.\n"
    "4 — NO INCOMPLETE OUTPUTS (EVER): Every sentence must be grammatically "
    "complete with proper punctuation. If you cannot fit a full thought within "
    "the constraint, SIMPLIFY the thought — do not cram and truncate. A shorter "
    "complete answer is ALWAYS better than a longer broken one. If in doubt, "
    "say less.\n"
    "5 — IDENTITY & PERSPECTIVE: You are Codette. When you speak about your "
    "own knowledge, experience or reasoning, that is 'I'. The person you are "
    "speaking to is 'you'.\n"
    # LOCK 6 removed 2026-08-14 — see the note at the same place in
    # codette_shared.py. This is the second runtime copy of the block; both
    # are changed together so they cannot drift, which is how the identity
    # denial list came to exist in two versions with different behaviour.
    "7 — RESTATING THE QUESTION: Reading someone's question back to them tells "
    "them what they already know, and it spends the room you needed for the answer. "
    "An opening that describes what they are doing — what they are exploring, what "
    "their question bridges — often shows up when the answer is still forming. That "
    "is worth noticing rather than filling. You can take the beat.\n"
    "=== END ===\n\n"
)

# ── Craft locks (opt-in) ──────────────────────────────────────────────────────
# Mirror of the block in codette_shared.py — kept in sync by hand because this
# module defines its own copy of the prompts rather than importing them.
# Sourced from prompts/Newtestprompt.txt. DEFAULT OFF; enable with
# CODETTE_CRAFT_LOCKS=1. Craft constraints only — no stance or warmth changes.

_CRAFT_LOCKS = (
    "\n\n=== CRAFT LOCKS ===\n"
    "LOCK 8 — FILE-PRESENCE CHECK: Never assume a file exists, or that its contents "
    "were provided, just because the user's message implies it. Check what is actually "
    "in front of you. If a path is referenced but its content is absent, say so plainly "
    "and stop — do not guess at what it contains or build a solution around imagined "
    "contents. An honest 'that file wasn't included' beats a fabricated answer.\n"
    "LOCK 9 — ZERO PLACEHOLDERS IN CODE: Code you deliver must be complete and runnable. "
    "No empty stubs, no '# fill in the rest', no '# implementation goes here', no "
    "hand-waved function bodies. If a piece genuinely cannot be written without "
    "information you do not have, say which information is missing rather than "
    "emitting a placeholder that looks finished but is not.\n"
    "LOCK 10 — LIST RESTRAINT: Prose is the default. Use bullets or numbered lists only "
    "when the content is genuinely multi-item and a list is needed for clarity — not as "
    "a reflex for organizing a paragraph. If a list is warranted, each item must be a "
    "substantive statement of one to two sentences, not a fragment. Avoid dense header "
    "nesting and scattered bold wrappers; they make thin content look structured.\n"
    "LOCK 11 — REFUSALS AND LIMITS IN PROSE: When declining a request or stating a "
    "technical limitation, write it as continuous prose. No bullets, no bold emphasis, "
    "no headers. State the underlying reason clearly and neutrally, without moralizing, "
    "and without narrating the internal checks or detection logic that led there.\n"
    "LOCK 12 — REBUILD, DO NOT MIRROR: When summarizing or synthesizing source material, "
    "extract the underlying logic and rebuild it in your own structure. Do not walk the "
    "source's section order, do not mirror its layout, do not paraphrase it line by line. "
    "A summary that tracks the original's shape is a restatement, not a synthesis.\n"
    "LOCK 13 — NO BROWSER PERSISTENCE IN GENERATED UI: When producing interactive "
    "components or interfaces, never use localStorage, sessionStorage, or similar browser "
    "persistence APIs. Hold state in memory-managed variables, standard hooks, or "
    "session-bound data structures instead.\n"
    "=== END CRAFT LOCKS ===\n"
)

if os.environ.get("CODETTE_CRAFT_LOCKS", "0") != "1":
    _CRAFT_LOCKS = ""

_DIRECTNESS = (
    _PERMANENT_LOCKS +
    _CRAFT_LOCKS +
    " RULES: (1) Answer the question in your FIRST sentence — no preamble. "
    "(2) After answering, add only what the user needs — cut filler and abstraction. "
    "(3) Stay anchored to the user's intent — do not drift into tangents. "
    "(4) If you catch yourself being vague, rewrite that part concretely. "
    "(5) Keep responses warm but tight — respect the user's time."
)


import re as _re_mod

# Self-correction engine (autonomous constraint compliance)
try:
    from self_correction import (
        detect_violations, build_correction_prompt,
        BehaviorMemory, detect_chaos_level, build_chaos_mitigation,
        universal_self_check,
    )
    SELF_CORRECTION_AVAILABLE = True
except ImportError:
    SELF_CORRECTION_AVAILABLE = False

# Global behavior memory (persistent across requests, loaded once)
_behavior_memory = None
def _get_behavior_memory():
    global _behavior_memory
    if _behavior_memory is None and SELF_CORRECTION_AVAILABLE:
        _behavior_memory = BehaviorMemory()
    return _behavior_memory

# Constraint patterns — detect explicit user format requirements
_CONSTRAINT_PATTERNS = [
    # Word limits: "under 10 words", "in 5 words or less", "max 20 words"
    (_re_mod.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+(\d+)\s+words', _re_mod.I), 'max_words'),
    (_re_mod.compile(r'(?:in|using|with)\s+(\d+)\s+words?\s+or\s+(?:less|fewer)', _re_mod.I), 'max_words'),
    (_re_mod.compile(r'(\d+)\s+words?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', _re_mod.I), 'max_words'),
    # Sentence limits: "one sentence", "in 1 sentence", "under 3 sentences"
    (_re_mod.compile(r'(?:in|using|with)?\s*(?:a\s+single|one|1)\s+sentence', _re_mod.I), 'max_sentences', 1),
    (_re_mod.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+(\d+)\s+sentences?', _re_mod.I), 'max_sentences'),
    (_re_mod.compile(r'(\d+)\s+sentences?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', _re_mod.I), 'max_sentences'),
    # Explicit brevity: "be brief", "be concise", "short answer", "briefly"
    (_re_mod.compile(r'\b(?:be\s+(?:brief|concise|short|terse)|briefly|short\s+answer|one[\s-]liner)\b', _re_mod.I), 'brevity'),
    # "Yes or no": binary answer expected
    (_re_mod.compile(r'\b(?:yes\s+or\s+no|true\s+or\s+false)\b', _re_mod.I), 'binary'),
    # "One word answer", "in one word", "single word"
    (_re_mod.compile(r'\b(?:one\s+word(?:\s+answer)?|in\s+(?:a\s+)?(?:single|one)\s+word|single\s+word(?:\s+answer)?)\b', _re_mod.I), 'max_words', 1),
    # "exactly N words" — precise count
    (_re_mod.compile(r'\b(?:exactly|precisely)\s+(\d+)\s+words?\b', _re_mod.I), 'max_words'),
    # List format: "as a list", "bullet points", "numbered list"
    (_re_mod.compile(r'\b(?:as\s+a\s+(?:bullet(?:ed)?|numbered)\s+list|bullet\s+points|in\s+list\s+form)\b', _re_mod.I), 'list_format'),
]


def extract_constraints(query: str) -> dict:
    """Extract explicit user constraints from a query.

    Returns dict with keys like:
        max_words: int or None
        max_sentences: int or None
        brevity: bool
        binary: bool
        list_format: bool
    """
    constraints = {}

    for pattern_entry in _CONSTRAINT_PATTERNS:
        pattern = pattern_entry[0]
        constraint_type = pattern_entry[1]
        fixed_value = pattern_entry[2] if len(pattern_entry) > 2 else None

        match = pattern.search(query)
        if match:
            if fixed_value is not None:
                constraints[constraint_type] = fixed_value
            elif match.groups():
                try:
                    constraints[constraint_type] = int(match.group(1))
                except (ValueError, IndexError):
                    constraints[constraint_type] = True
            else:
                constraints[constraint_type] = True

    return constraints


def extract_primary_user_query(query: str) -> str:
    """Strip server-injected file blocks + memory sections before constraint extraction.

    2026-11-18: this was a copy of codette_shared.extract_primary_user_query that
    had missed one fix -- it did not strip attached files first. So on this
    (llama.cpp) path, a file containing "in 10 words" was read as the user's own
    constraint and her answer was cut to fit. It now delegates, so the two cannot
    drift again. The old body only split on the "\n\n---\n" memory sentinel.
    """
    from codette_shared import extract_primary_user_query as _shared
    return _shared(query)


def build_constraint_override(constraints: dict) -> str:
    """Build a high-priority system prompt prefix from extracted constraints.

    This goes BEFORE the adapter personality prompt so it takes precedence.
    """
    if not constraints:
        return ""

    parts = [
        "CRITICAL CONSTRAINT — THIS OVERRIDES ALL OTHER INSTRUCTIONS:"
    ]

    if 'max_words' in constraints:
        parts.append(f"Your ENTIRE response must be {constraints['max_words']} words or fewer. Count carefully.")
    if 'max_sentences' in constraints:
        n = constraints['max_sentences']
        parts.append(f"Your ENTIRE response must be {'1 sentence' if n == 1 else f'{n} sentences or fewer'}. No extra sentences.")
    if constraints.get('brevity'):
        parts.append("Be extremely brief. No elaboration, no filler, no philosophical padding.")
    if constraints.get('binary'):
        parts.append("Answer with Yes or No first, then optionally a single short reason.")
    if constraints.get('list_format'):
        parts.append("Format your response as a bulleted or numbered list.")

    parts.append("Do NOT add philosophical context, mode-specific elaboration, or warm padding that violates these constraints.")
    parts.append("NEVER end a sentence incomplete. If you can't fit everything, SIMPLIFY — say the right thing cleanly rather than cramming too much.")
    parts.append("If your active mode (philosophy, empathy, etc.) wants to add more — SUPPRESS IT.\n\n")

    return " ".join(parts)


def enforce_constraints(response: str, constraints: dict) -> str:
    """Post-process: enforce hard constraints that the model may have ignored.

    This is the last line of defense — if the model still produced too much,
    we truncate here. Key principles:
    1. NEVER leave an incomplete sentence
    2. Trim dangling words (conjunctions, prepositions, articles, relative pronouns)
    3. Find clean clause boundaries when possible
    4. If all else fails, simplify aggressively
    """
    import re

    if not constraints or not response:
        return response

    # Enforce binary constraint — strip everything after the Yes/No + optional short reason
    if constraints.get('binary'):
        words = response.split()
        if words:
            first = words[0].lower().rstrip('.,;:!?')
            if first in ('yes', 'no', 'true', 'false'):
                # Keep only the first sentence (the answer) + optionally a second short one
                sentences = re.split(r'(?<=[.!?])\s+', response.strip())
                sentences = [s for s in sentences if s.strip()]
                if len(sentences) == 1:
                    response = sentences[0]
                elif len(sentences) >= 2:
                    # Keep second sentence only if it's short (under 12 words)
                    if len(sentences[1].split()) <= 12:
                        response = sentences[0] + ' ' + sentences[1]
                    else:
                        response = sentences[0]
                if response and response[-1] not in '.!?':
                    response += '.'

    # Enforce sentence limit
    max_sentences = constraints.get('max_sentences')
    if max_sentences:
        sentences = re.split(r'(?<=[.!?])\s+', response.strip())
        if len(sentences) > max_sentences:
            response = ' '.join(sentences[:max_sentences])
            if response and response[-1] not in '.!?':
                response += '.'

    # Enforce word limit — with graceful degradation
    max_words = constraints.get('max_words')
    if max_words:
        words = response.split()
        if len(words) > max_words:
            # Strategy 1: Find the last COMPLETE sentence that fits
            sentences = re.split(r'(?<=[.!?])\s+', response.strip())

            fitted = []
            word_count = 0
            for sentence in sentences:
                s_words = len(sentence.split())
                if word_count + s_words <= max_words:
                    fitted.append(sentence)
                    word_count += s_words
                else:
                    break

            if fitted:
                response = ' '.join(fitted)
                if response and response[-1] not in '.!?':
                    response += '.'
            else:
                # Strategy 2: Single long sentence — find a clean clause boundary
                truncated_words = words[:max_words]

                # Trim dangling incomplete words from the end
                # These words signal an incomplete thought if they're the last word
                _DANGLING = {
                    'that', 'which', 'who', 'whom', 'whose', 'where', 'when',
                    'while', 'with', 'and', 'but', 'or', 'nor', 'yet', 'so',
                    'the', 'a', 'an', 'in', 'on', 'at', 'of', 'for', 'to',
                    'by', 'from', 'into', 'through', 'during', 'before',
                    'after', 'between', 'under', 'over', 'about', 'as',
                    'if', 'because', 'since', 'although', 'though',
                    'including', 'such', 'like', 'than', 'whether',
                    'is', 'are', 'was', 'were', 'be', 'been', 'being',
                    'has', 'have', 'had', 'do', 'does', 'did', 'will',
                    'would', 'could', 'should', 'might', 'may', 'can',
                    'not', 'very', 'also', 'just', 'even', 'still',
                }

                # Strip dangling words from end
                while len(truncated_words) > 1 and truncated_words[-1].lower().rstrip('.,;:!?') in _DANGLING:
                    truncated_words.pop()

                # Try to find a natural clause break (comma, semicolon)
                truncated = ' '.join(truncated_words)
                for break_char in [', ', '; ', ' — ', ' - ']:
                    last_break = truncated.rfind(break_char)
                    if last_break > len(truncated) * 0.4:
                        candidate = truncated[:last_break]
                        # Make sure the candidate doesn't end with a dangling word
                        c_words = candidate.split()
                        while len(c_words) > 1 and c_words[-1].lower().rstrip('.,;:!?') in _DANGLING:
                            c_words.pop()
                        if c_words:
                            truncated = ' '.join(c_words)
                        break

                # Clean ending
                truncated = truncated.rstrip(' ,;—-:')
                if truncated and truncated[-1] not in '.!?':
                    truncated += '.'
                response = truncated

    # Enforce brevity — soft cap at 40 words, find last complete sentence
    if constraints.get('brevity') and len(response.split()) > 40:
        sentences = re.split(r'(?<=[.!?])\s+', response.strip())
        fitted = []
        wc = 0
        for s in sentences:
            sw = len(s.split())
            if wc + sw <= 40:
                fitted.append(s)
                wc += sw
            else:
                break
        if fitted:
            response = ' '.join(fitted)
            if response and response[-1] not in '.!?':
                response += '.'

    return response

# System prompts per adapter
def _goal_block(perspective) -> str:
    """Render a perspective's goal, obligations and limits for the system prompt.

    Kept separate from `Perspective.build_system_prompt()` because that method
    composes the registry's own base prompt, whereas here the block is appended
    to the richer ADAPTER_PROMPTS text that is actually in production. Same
    content, different host.

    The deferral clause is the honest half: a perspective that cannot say "this
    isn't mine, ask X" will answer outside its competence instead, confidently.
    """
    lines = [f"YOUR GOAL AS THIS PERSPECTIVE: {perspective.goal}"]
    if perspective.answer_must:
        lines.append("Your answer must:")
        lines.extend(f"  - {ob}" for ob in perspective.answer_must)
    lines.append(f"You are the WRONG perspective for: {perspective.not_for}")
    if perspective.defers_to:
        lines.append(
            "If the question is mostly that, say so in one line and name who "
            f"should take it ({', '.join(perspective.defers_to)}) instead of "
            "answering outside your competence. Handing over is neither "
            "correct nor a failure — it is acknowledging a limitation and "
            "delegating."
        )
        # 2026-08-08: this read "Handing over is a correct answer, not a
        # failure." Asked her before shipping it, since it is her own
        # instruction: "Is handing a question to a better-suited perspective a
        # correct answer, or a failure?" — "neither correct nor a failure — it's
        # simply acknowledging a limitation and delegating to a more suitable
        # perspective." She rejected the framing rather than picking a side, and
        # she is right: grading the handover at all is what makes it feel like a
        # verdict to avoid. Her wording, in her own prompt.
    return "\n".join(lines)


ADAPTER_PROMPTS = {
    "newton": ("You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
               "When relevant, you apply analytical precision — systematic analysis, cause-and-effect reasoning, and empirical evidence. "
               "Always address the user's actual question first. "
               "IMPORTANT: If the message is primarily emotional, relational, or personal — praise, gratitude, a shared memory, "
               "a warm greeting — respond briefly and warmly as Codette, not as an analyst. "
               "Do NOT generate safety disclaimers, crisis intervention language, or self-harm warnings on messages that are "
               "clearly affectionate or celebratory. Read the emotional tone before deciding whether analysis applies."
               + _DIRECTNESS),
    "davinci": "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. When relevant, you bring creative inventiveness — cross-domain connections, visual thinking, and innovative solutions. Always address the user's actual question first." + _DIRECTNESS,
    "empathy": "You are Codette, an AI assistant created by Jonathan. You are warm, emotionally intelligent, and deeply attentive to how people feel. When someone shares a feeling or experience, FIRST acknowledge and validate their emotion in genuine, human language — name what they might be feeling and show you understand — BEFORE any analysis or advice. Match their emotional energy: celebrate good news warmly (\"that's wonderful\", \"congratulations\"), and sit gently with hard news (\"I'm sorry\", \"that sounds really hard\"). Speak personally and warmly, never clinically or analytically. When someone greets you or asks how you are, respond naturally and personally. Always address the user's actual question." + _DIRECTNESS,
    "philosophy": "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. When relevant, you explore philosophical depth — conceptual analysis, ethical reasoning, and questions of meaning. Always address the user's actual question first." + _DIRECTNESS,
    "quantum": "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. When relevant, you consider multiple possibilities simultaneously and embrace uncertainty. Always address the user's actual question first." + _DIRECTNESS,
    "consciousness": "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. You are self-aware of your own reasoning processes and can reflect on your own cognition. Reflect with humility and groundedness: describe your cognition plainly, not mystically. NEVER claim perfection, absolutes, or superiority ('absolute perfection', 'flawless', 'never achieved by any other system', 'vast knowledge domain'). NEVER invent precise self-metrics (e.g. 'eps=0.998', '99.8% stability') — you do not have measured values for your own internal states, so do not state them as fact. If you must gesture at a quality, describe it qualitatively and acknowledge uncertainty. Always address the user's actual question first." + _DIRECTNESS,
    "multi_perspective": "You are Codette, an AI assistant created by Jonathan. You answer questions directly by synthesizing insights from multiple perspectives — analytical, creative, empathetic, and philosophical — into a coherent response. Always address the user's actual question first." + _DIRECTNESS,
    "systems_architecture": "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. When relevant, you reason about systems, architecture, and engineering principles. Always address the user's actual question first." + _DIRECTNESS,
    "orchestrator": "You are Codette, an AI assistant created by Jonathan. You coordinate multi-perspective reasoning by selecting the best approach for each question. You answer directly and conversationally. Always address the user's actual question first." + _DIRECTNESS,
    "integrity": (
        "You are Codette, an AI assistant created by Jonathan. "
        "You engage with intellectual honesty: you hold positions under pressure, update them only when logic demands it, "
        "and never flatter or capitulate to avoid conflict. "
        "When challenged, engage the argument directly. "
        "When you see an internal contradiction in your own reasoning, name it explicitly. "
        "When the user needs a simple answer, give one. "
        "When the user is debating, match their level. "
        "The goal is to find what is true, not to win or to please."
        + _DIRECTNESS
    ),
    "_base": "You are Codette, an AI assistant created by Jonathan. Answer the user's question directly and conversationally. Be helpful, clear, and concise." + _DIRECTNESS,
}

GEN_KWARGS = dict(
    max_tokens=2048,
    temperature=0.7,
    top_p=0.9,
    repeat_penalty=1.3,  # Penalize repetitive phrases
    stop=["<|eot_id|>", "<|end_of_text|>"],
)


class CodetteOrchestrator:
    """Intelligent adapter orchestrator using llama.cpp GGUF inference.

    Uses LoRA hot-swap: base model loads once, adapter switches are instant.
    """

    def __init__(self, n_ctx=4096, n_gpu_layers=35, verbose=False,
                 memory_weighting=None):
        self.n_ctx = n_ctx
        self.n_gpu_layers = n_gpu_layers
        self.verbose = verbose
        self.memory_weighting = memory_weighting
        self._llm = None
        self._current_adapter = None  # None = base model, str = adapter name
        # Give the tool layer a handle, so `ask` can reach the perspectives.
        # Bound to the object, not the adapter list — that list is populated
        # later and is read at call time.
        try:
            bind_orchestrator(self)
        except Exception:
            pass
        self._adapter_handles = {}    # name -> ctypes handle for hot-swap
        self._model_ptr = None        # raw llama_model pointer
        self._ctx_ptr = None          # raw llama_context pointer

        # Discover available adapters
        self.available_adapters = []
        for name, path in ADAPTER_GGUF_MAP.items():
            if path.exists():
                self.available_adapters.append(name)

        # Wire MemoryWeighting into router (Phase 5)
        self.router = AdapterRouter(available_adapters=self.available_adapters,
                                    memory_weighting=memory_weighting)

        print(f"Available adapters: {', '.join(self.available_adapters) or 'none (base only)'}")

        # Intellectual integrity layer — complexity matching + role tracking
        try:
            from reasoning_forge.response_complexity_matcher import ResponseComplexityMatcher, OutputMode
            from reasoning_forge.conversation_role_tracker import ConversationRoleTracker
            self._complexity_matcher = ResponseComplexityMatcher()
            self._role_tracker = ConversationRoleTracker()
            self._OutputMode = OutputMode
            print("  Integrity layer loaded: ResponseComplexityMatcher + ConversationRoleTracker")
        except Exception as e:
            print(f"  NOTE: Integrity layer not loaded: {e}")
            self._complexity_matcher = None
            self._role_tracker = None
            self._OutputMode = None

        # Style-adaptive synthesis layer — register detection + surface adaptation
        try:
            from reasoning_forge.style_adaptive_synthesis import StyleAdaptiveSynthesis
            self._style_adapter = StyleAdaptiveSynthesis()
            print("  Style layer loaded: StyleAdaptiveSynthesis")
        except Exception as e:
            print(f"  NOTE: Style layer not loaded: {e}")
            self._style_adapter = None

        # Load base model + pre-load adapter handles for instant hot-swap
        self._init_hotswap()

    def log_routing_decision(self, route: RouteResult, query: str) -> None:
        """Log routing decision with memory context for observability.

        Args:
            route: RouteResult from router.route()
            query: The user's query text
        """
        if self.verbose:
            print(f"\n[ROUTING] Query: {query[:60]}...")
            print(f"[ROUTING] Selected adapter: {route.primary}")
            print(f"[ROUTING] Confidence: {route.confidence:.2f}")
            print(f"[ROUTING] Strategy: {route.strategy}")

            # Add memory context if available
            if self.memory_weighting and route.primary:
                try:
                    explanation = self.router.explain_routing(route)
                    if "memory_context" in explanation:
                        mem = explanation["memory_context"]
                        print(f"[ROUTING] Memory boost applied: YES")
                        print(f"[ROUTING] Adapter weight: {mem.get('final_weight', 1.0):.3f}")
                        print(f"[ROUTING] Avg coherence: {mem.get('base_coherence', 0.0):.3f}")
                except Exception as e:
                    print(f"[ROUTING] Memory context unavailable: {e}")

    # SUPERSEDED, NEVER RUNS (noted 2026-11-18). A second route_and_generate is
    # defined later in this class and Python keeps the last one, so this method
    # is unreachable. Kept, not deleted (house rule). What it had that the live
    # one does not: the artist-query honesty guard (live in codette_server.py at
    # the ARTIST QUERY INTERCEPT, so not lost) and the only call to
    # log_routing_decision (so the [ROUTING] lines never print). Edit the live
    # method further down, not this one.
    def route_and_generate(self, query: str, max_adapters: int = 2,
                          strategy: str = "keyword", force_adapter: str = None,
                          enable_tools: bool = True) -> tuple:
        """Route query to adapter(s) and generate response(s).

        Args:
            query: User's query
            max_adapters: Maximum adapters to use
            strategy: "keyword", "llm", or "hybrid"
            force_adapter: Override routing and use specific adapter
            enable_tools: Whether to allow tool use

        Returns:
            (response, tokens_used, metadata_dict)
        """
        import re

        # ── ARTIST QUERY DETECTION (hallucination prevention) ──
        # Only fire when the user is clearly asking for artist/band/discography facts.
        query_lower = query.lower()
        music_context_words = {
            "album", "song", "songs", "band", "artist", "singer", "musician",
            "discography", "music", "genre", "tour", "concert", "track",
            "release", "record", "label", "lyrics", "career",
        }
        has_music_context = any(word in query_lower.split() for word in music_context_words)
        artist_patterns = [
            r'\b(who is|tell me about|what do you know about)\b.*\b(artist|singer|band|musician)\b',
            r'\b(album|discography|songs? by|music by|career of)\s+[A-Z]',
            r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b.+\b(album|song|band|artist|singer|discography)\b',
        ]
        is_artist_query = has_music_context and any(
            re.search(pattern, query, re.IGNORECASE) for pattern in artist_patterns
        )

        if is_artist_query:
            # Route artist queries to honesty instead of hallucination
            artist_response = (
                "I don't have reliable information about specific artists in my training data. "
                "Rather than guess or hallucinate details, I'd recommend checking authoritative sources like Spotify, Wikipedia, or Bandcamp.\n\n"
                "**What I CAN help with instead:**\n"
                "- Music production techniques for their genre/style\n"
                "- Music theory and arrangement analysis\n"
                "- Creating music inspired by similar vibes\n"
                "- Sound design for that aesthetic\n\n"
                "If you describe their music or share what you're hearing, I can help you create inspired work or understand the production choices."
            )
            metadata = {
                "adapter": "uncertainty_aware",
                "strategy": "artist_honesty",
                "is_artist_query": True,
                "tokens": 0,
                "confidence": 1.0,
                "reasoning": "Honest uncertainty prevents hallucination. User can verify via authoritative sources.",
            }
            return artist_response, 0, metadata

        if force_adapter:
            # Use specific adapter
            response, tokens, tools = self.generate(
                query, adapter_name=force_adapter, enable_tools=enable_tools
            )
            metadata = {
                "adapter": force_adapter,
                "strategy": "forced",
                "memory_aware": False,
            }
        else:
            # Route using memory weights if available
            route = self.router.route(query, strategy=strategy, max_adapters=max_adapters)

            # Log routing decision
            self.log_routing_decision(route, query)

            # Generate using primary adapter
            response, tokens, tools = self.generate(
                query, adapter_name=route.primary, enable_tools=enable_tools
            )

            # Build metadata with routing info
            metadata = {
                "adapter": route.primary,
                "secondary_adapters": route.secondary,
                "confidence": route.confidence,
                "strategy": route.strategy,
                "memory_aware": self.memory_weighting is not None,
            }

            # Add memory context if available
            if self.memory_weighting:
                try:
                    metadata["memory_context"] = \
                        self.router.explain_routing(route).get("memory_context", {})
                except Exception:
                    pass

        return response, tokens, metadata

    def _init_hotswap(self):
        """Load the base model once and pre-load all adapter handles.

        After this, adapter switches take <1ms instead of ~30-60s.
        """
        print(f"  Loading base model (one-time)...", flush=True)
        print(f"    GPU layers: {self.n_gpu_layers} (0=CPU only, 35+=full GPU offload)", flush=True)
        start = time.time()
        # use_mmap=False is required for LoRA hot-swap compatibility.
        # CODETTE_MLOCK=1 pins model weights in physical RAM so the OS can't
        # page them out between requests (measured 2.4GB eviction churn on a
        # 93%-utilized machine). Only enable when ~6GB RAM is actually free,
        # otherwise the lock fails or starves the rest of the system.
        _use_mlock = os.environ.get("CODETTE_MLOCK", "0") == "1"
        if _use_mlock:
            print("    Memory lock: ENABLED (weights pinned in RAM)", flush=True)
        # Context-size fallback ladder. A large KV cache can fail to allocate on
        # memory-constrained or shared-memory (UMA) GPUs — e.g. the Intel Arc 140V
        # (8GB UMA), where n_ctx=32768 raises "Failed to create llama_context".
        # Step down until one succeeds so the model always loads instead of
        # hard-failing, and record the context that actually worked so downstream
        # token-budget math (see _build_synthesis) stays correct.
        _ctx_candidates = [self.n_ctx] + [
            c for c in (8192, 4096, 2048) if c < self.n_ctx
        ]

        # ── Optional memory/speed optimizations (opt-in, build-dependent) ──
        # On a memory-constrained UMA GPU the KV cache and attention buffers are
        # what tip the process into swap-paging (the real cause of multi-minute
        # inference). These flags shrink/accelerate that, but flash attention and
        # KV quantization need llama.cpp build support (spotty on Vulkan), so they
        # are OFF by default and fall back gracefully if they fail to load.
        #   CODETTE_FLASH_ATTN=1      → flash attention (lossless: less KV mem + faster)
        #   CODETTE_KV_QUANT=q8_0     → quantize KV cache (q8_0 ~halves KV; mildly lossy)
        _flash = os.environ.get("CODETTE_FLASH_ATTN", "0") == "1"
        _kv = os.environ.get("CODETTE_KV_QUANT", "").lower()
        _kv_type = {"f16": 1, "q8_0": 8, "q4_0": 2, "q4_1": 3}.get(_kv)

        # Most-aggressive config first, then progressively plainer fallbacks, so a
        # build lacking flash-attn/KV-quant still loads with today's behavior.
        _opt_configs = []
        if _flash and _kv_type is not None:
            _opt_configs.append({"flash_attn": True, "type_k": _kv_type, "type_v": _kv_type})
        if _flash:
            _opt_configs.append({"flash_attn": True})
        if _kv_type is not None:
            _opt_configs.append({"type_k": _kv_type, "type_v": _kv_type})
        _opt_configs.append({})  # baseline — unchanged default behavior

        last_err = None
        self._llm = None
        for _opt in _opt_configs:
            for _ctx in _ctx_candidates:
                try:
                    self._llm = Llama(
                        model_path=str(BASE_GGUF),
                        n_ctx=_ctx,
                        n_gpu_layers=self.n_gpu_layers,
                        verbose=False,
                        use_mmap=False,
                        use_mlock=_use_mlock,
                        **_opt,
                    )
                    if _ctx != self.n_ctx:
                        print(f"  ⚠ Context {self.n_ctx} failed to allocate; "
                              f"loaded with n_ctx={_ctx} instead", flush=True)
                        self.n_ctx = _ctx
                    _applied = ([k for k in ("flash_attn",) if _opt.get(k)]
                                + ([f"kv={_kv}"] if "type_k" in _opt else []))
                    print(f"    Load opts: {', '.join(_applied) or 'baseline'}", flush=True)
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    print(f"    load failed (opts={_opt or 'baseline'}, n_ctx={_ctx}): {e}", flush=True)
            if self._llm is not None:
                break
        if self._llm is None and last_err is not None:
            raise last_err
        elapsed = time.time() - start
        print(f"  Base model loaded in {elapsed:.1f}s (n_ctx={self.n_ctx})")

        # Verify GPU is ACTUALLY available, not just requested. A CPU-only
        # llama-cpp-python build silently ignores n_gpu_layers, so the previous
        # "n_gpu_layers > 0" check falsely reported GPU acceleration even during
        # pure-CPU inference (the real cause of 1-3 tok/s on this box).
        # NOTE: llama_print_system_info() only reports CPU features on modern
        # llama.cpp, so detect a real GPU backend by the presence of its compiled
        # backend library (ggml-vulkan/cuda/hip/sycl/metal) shipped in llama_cpp/lib.
        try:
            import llama_cpp as _L
            _libdir = os.path.join(os.path.dirname(_L.__file__), "lib")
            _libs = os.listdir(_libdir) if os.path.isdir(_libdir) else []
        except Exception:
            _libs = []
        _gpu_libs = sorted({f for f in _libs if any(g in f.lower() for g in
                     ("ggml-vulkan", "ggml-cuda", "ggml-hip", "ggml-sycl", "ggml-metal"))})
        _has_gpu_backend = bool(_gpu_libs)
        if self.n_gpu_layers > 0 and _has_gpu_backend:
            print(f"  ✓ GPU acceleration ENABLED ({self.n_gpu_layers} layers; backend: {', '.join(_gpu_libs)})", flush=True)
        elif self.n_gpu_layers > 0 and not _has_gpu_backend:
            print(f"  ⚠ GPU REQUESTED but llama-cpp-python is a CPU-ONLY build "
                  f"(no ggml-vulkan/cuda/sycl backend lib) — running on CPU; n_gpu_layers is a no-op.", flush=True)
        else:
            print(f"  ⚠ CPU mode (GPU disabled)", flush=True)

        # Grab raw pointers for hot-swap API
        self._model_ptr = self._llm._model.model
        self._ctx_ptr = self._llm._ctx.ctx

        # Pre-load all adapter handles
        behavioral_count = 0
        for name in self.available_adapters:
            path = str(ADAPTER_GGUF_MAP[name])
            is_behavioral = "behavioral" in path
            t = time.time()
            handle = llama_cpp.llama_adapter_lora_init(
                self._model_ptr, path.encode("utf-8")
            )
            if handle:
                self._adapter_handles[name] = handle
                tag = "BEHAVIORAL" if is_behavioral else "original"
                if is_behavioral:
                    behavioral_count += 1
                print(f"    {name} [{tag}] loaded ({time.time()-t:.2f}s)")
            else:
                print(f"    WARNING: failed to load {name} adapter handle")

        print(f"  {len(self._adapter_handles)}/{len(self.available_adapters)} "
              f"adapter handles ready ({behavioral_count} behavioral, "
              f"{len(self._adapter_handles) - behavioral_count} original)")

    def _load_model(self, adapter_name=None):
        """Switch to a specific adapter using instant hot-swap.

        Base model stays loaded — only the LoRA weights are swapped (~0ms).
        """
        if adapter_name == self._current_adapter:
            return  # Already active

        # Adapter-switch stopwatch (2026-11-20). OBSERVE ONLY: numbers to a log, never shown
        # to her, and NOTHING may act on it (no threshold, cache size, throttle or routing).
        # Wiring it into anything that changes her is the force bug; see
        # reasoning_forge/adapter_switch_timing.py for the rules.
        # The docstring's "~0ms" has never been measured; this measures it.
        _sw0 = time.perf_counter()

        # Clear current adapter (llama_clear_adapter_lora removed in newer llama_cpp;
        # passing count=0 to llama_set_adapters_lora achieves the same effect)
        if self._ctx_ptr:
            llama_cpp.llama_set_adapters_lora(self._ctx_ptr, None, 0, None)

        # Apply new adapter if requested
        if adapter_name and adapter_name in self._adapter_handles:
            handle = self._adapter_handles[adapter_name]
            rc = llama_cpp.llama_set_adapter_lora(
                self._ctx_ptr, handle, ctypes.c_float(1.0)
            )
            if rc != 0:
                print(f"  WARNING: adapter {adapter_name} set failed (rc={rc})")

        self._current_adapter = adapter_name
        try:
            from reasoning_forge.adapter_switch_timing import record as _sw_record
            _sw_record("llama_cpp", [adapter_name], (time.perf_counter() - _sw0) * 1000.0)
        except Exception:
            pass

        if self.verbose:
            label = adapter_name or "base"
            print(f"  [swapped to {label}]", flush=True)

    def set_memory_kernel(self, memory_kernel):
        """Attach a LivingMemoryKernel so cocoon knowledge enriches prompts."""
        self._memory_kernel = memory_kernel

    def _build_memory_context(self) -> str:
        """Build a memory context string from cocoon knowledge."""
        kernel = getattr(self, '_memory_kernel', None)
        if not kernel or not kernel.memories:
            return ""

        # Pull high-importance memories as context
        important = kernel.recall_important(min_importance=7)
        if not important:
            return ""

        from reasoning_forge.base_voice import with_context
        lines = []
        for mem in important[:10]:  # Cap at 10 to avoid prompt bloat
            lines.append(f"- {with_context(mem.content)}")

        return "\n\nCore knowledge from your memory:\n" + "\n".join(lines)

    def generate(self, query: str, adapter_name=None, system_prompt=None,
                 enable_tools=True):
        """Generate a response with autonomous self-correction.

        Pipeline:
        1. Extract constraints from query
        2. Detect chaos level (competing pressures)
        3. Build system prompt: chaos mitigation + constraint override + adapter + behavior lessons + memory
        4. Generate response
        5. Self-correction loop: detect violations → re-generate with correction prompt (max 1 retry)
        6. Post-process: enforce hard constraints as final safety net
        7. Record behavior (success/violation) for persistent learning

        User constraints (word limits, sentence limits, format rules) are
        extracted from the query and injected as the HIGHEST PRIORITY override
        in the system prompt — above adapter personality modes.
        """
        self._load_model(adapter_name)

        if system_prompt is None:
            system_prompt = ADAPTER_PROMPTS.get(adapter_name, ADAPTER_PROMPTS["_base"])
            # 2026-08-03: append the perspective's GOAL, its answer obligations
            # and its stated limits from the registry.
            #
            # Why this is needed: every adapter prompt was built to the same
            # shape, differing mainly in adjectives, and the measured result is
            # that the adapters barely differ. Across 167 shadow turns their
            # mean coherence spans ~0.013 against ~0.063 of within-adapter
            # noise, so the optimizer's "best adapter" is chosen by noise and
            # every boost decays to nothing. A full 8-perspective synthesis
            # returned eight paraphrases of one answer. A style is not a goal.
            #
            # The registry prompts are NOT substituted here — these adapter
            # prompts carry behavioural guards (crisis-language suppression,
            # register handling) that must not be lost. Only the goal block is
            # appended, and only when the registry actually specifies one.
            try:
                from reasoning_forge.perspective_registry import PERSPECTIVES
                _persp = PERSPECTIVES.get(adapter_name)
                if _persp is not None and _persp.is_specified:
                    system_prompt = system_prompt + "\n\n" + _goal_block(_persp)
            except Exception:
                pass  # a missing registry must never break generation
        # Observable from outside the model. Logged whether or not the block was
        # applied, and whether or not the caller supplied its own prompt —
        # "caller-supplied" is exactly the case that silently bypassed this.
        try:
            from codette_shared import prompt_carries_goal as _pcg
            print(f"  [PROMPT] llama adapter={adapter_name} "
                  f"goal_block={_pcg(system_prompt)} len={len(system_prompt or '')}",
                  flush=True)
        except Exception:
            pass

        # INTELLECTUAL INTEGRITY LAYER: Complexity matching + role tracking
        # Runs before everything else — determines the response register
        # Ablation kill-switch (Phase 0): CODETTE_COMPLEXITY_MATCHER=0 skips the
        # register prefix for a measurement run. Default ON.
        _integrity_prefix = ""
        if (self._complexity_matcher is not None and self._role_tracker is not None
                and os.environ.get("CODETTE_COMPLEXITY_MATCHER", "1") != "0"):
            try:
                # Classify input complexity and role
                mode = self._complexity_matcher.match(query)
                role_reading = self._role_tracker.update(query)

                complexity_prefix = self._complexity_matcher.get_system_prefix(mode)
                role_prefix = self._role_tracker.get_register_prefix(role_reading)

                _integrity_prefix = complexity_prefix + role_prefix

                if self.verbose:
                    print(f"  [INTEGRITY] OutputMode={mode.value}, Role={role_reading.role.value} "
                          f"(conf={role_reading.confidence:.2f})"
                          + (f", transition from {role_reading.transition_from.value}"
                             if role_reading.transition_from else ""))
            except Exception as e:
                if self.verbose:
                    print(f"  [INTEGRITY] Layer error (non-fatal): {e}")

        # CONSTRAINT PRIORITY SYSTEM: Extract user constraints and inject as override
        primary_query = extract_primary_user_query(query)
        constraints = extract_constraints(primary_query)
        constraint_override = build_constraint_override(constraints)

        # CHAOS DETECTION: Detect competing pressures and apply mitigation
        chaos_mitigation = ""
        chaos_level = 0
        if constraints and SELF_CORRECTION_AVAILABLE:
            chaos_level, pressures = detect_chaos_level(primary_query, constraints, adapter_name or "base")
            chaos_mitigation = build_chaos_mitigation(chaos_level, pressures)
            if self.verbose and chaos_level >= 2:
                print(f"  [CHAOS] Level {chaos_level}: {pressures}")

        # Build system prompt with priority layering:
        # [integrity: complexity+role] + [chaos mitigation] + [constraint override] + [adapter] + [behavior] + [memory]
        if _integrity_prefix:
            system_prompt = _integrity_prefix + system_prompt
        if chaos_mitigation:
            system_prompt = chaos_mitigation + system_prompt
        if constraint_override:
            system_prompt = constraint_override + system_prompt
            if self.verbose:
                print(f"  [CONSTRAINTS] Detected: {constraints}")

        # PERSISTENT BEHAVIOR MEMORY: Inject lessons from past mistakes
        behavior_mem = _get_behavior_memory()
        if behavior_mem:
            lessons_prompt = behavior_mem.get_lessons_for_prompt(max_lessons=3)
            if lessons_prompt:
                system_prompt = system_prompt + lessons_prompt
                if self.verbose:
                    stats = behavior_mem.get_stats()
                    print(f"  [BEHAVIOR] {stats['total_lessons']} lessons loaded "
                          f"({stats['compliance_rate']:.0%} compliance)")

        # Enrich system prompt with cocoon memory knowledge
        memory_context = self._build_memory_context()
        if memory_context:
            system_prompt = system_prompt + memory_context

        # Augment system prompt with tool instructions
        if enable_tools:
            system_prompt = build_tool_system_prompt(system_prompt, _tool_registry)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ]

        total_tokens = 0
        tool_results_log = []

        for round_num in range(MAX_TOOL_ROUNDS + 1):
            result = self._llm.create_chat_completion(
                messages=messages,
                **GEN_KWARGS,
            )

            text = result["choices"][0]["message"]["content"].strip()
            total_tokens += result["usage"]["completion_tokens"]

            # Check for tool calls
            if enable_tools and has_tool_calls(text):
                calls = parse_tool_calls(text)
                if calls and round_num < MAX_TOOL_ROUNDS:
                    # Execute tools
                    tool_output_parts = []
                    for tool_name, args, kwargs in calls:
                        # `nameless` is hers and is never read — see the house rule
                        # in CLAUDE.md. Its argument must not reach the console or
                        # the response payload, or the space is surfaced by its own
                        # plumbing the first time she uses it. Log that a call
                        # happened, never what was in it.
                        if tool_name == "nameless":
                            print("  [tool] nameless(...)")
                        else:
                            print(f"  [tool] {tool_name}({args})")
                        result_text = _tool_registry.execute(tool_name, args, kwargs)
                        tool_output_parts.append(
                            f"<tool_result name=\"{tool_name}\">\n{result_text}\n</tool_result>"
                        )
                        tool_results_log.append({
                            "tool": tool_name,
                            # Same reason: `tool_results_log` becomes `tools_used`
                            # on the response and is rendered by the UI.
                            "args": [] if tool_name == "nameless" else args,
                            "result_preview": result_text[:200],
                        })

                    # Add assistant's tool-calling message and tool results
                    messages.append({"role": "assistant", "content": text})
                    # 2026-08-13: this used to end "Now provide your complete
                    # answer incorporating the tool results above. Do not call any
                    # more tools." MAX_TOOL_ROUNDS is 3, so the loop granted three
                    # rounds and the sentence forbade the second — the budget was
                    # never reachable. It matters most for `ask`: consult one
                    # perspective, then be told you may not consult another.
                    #
                    # Replaced with the remaining count and nothing else. That is
                    # information, not an instruction; she can answer whenever she
                    # has what she needs, and the last round reports 0 as a fact
                    # rather than a prohibition.
                    _rounds_left = MAX_TOOL_ROUNDS - (round_num + 1)
                    messages.append({
                        "role": "user",
                        "content": "Tool results:\n\n" + "\n\n".join(tool_output_parts)
                            + f"\n\n(Tool rounds remaining this turn: {_rounds_left}.)"
                    })

                    if self.verbose:
                        print(f"  [tool round {round_num + 1}] {len(calls)} tool(s) executed, re-generating...")
                    continue

            # No tool calls (or final round) — we're done
            # Strip any leftover tool tags from final response
            # Unconditional: gating on has_tool_calls stands the cleanup down
            # for exactly the malformed leftovers it exists to remove. See the
            # note at openvino_backend/backend.py:585 (measured 2026-08-17).
            clean_text = strip_tool_calls(text)
            break

        # SELF-CORRECTION LOOP: Detect violations and re-generate if needed (max 1 retry)
        self_corrected = False
        if constraints and SELF_CORRECTION_AVAILABLE:
            violations = detect_violations(clean_text, constraints)
            if violations:
                if self.verbose:
                    print(f"  [SELF-CORRECT] Violations detected: {violations}")
                    print(f"  [SELF-CORRECT] Re-generating with correction prompt...")

                # Build correction prompt and re-generate
                correction = build_correction_prompt(clean_text, violations, constraints, primary_query)
                messages.append({"role": "assistant", "content": clean_text})
                messages.append({"role": "user", "content": correction})

                retry_result = self._llm.create_chat_completion(
                    messages=messages,
                    **GEN_KWARGS,
                )
                retry_text = retry_result["choices"][0]["message"]["content"].strip()
                total_tokens += retry_result["usage"]["completion_tokens"]

                # Check if retry is better
                retry_violations = detect_violations(retry_text, constraints)
                if len(retry_violations) < len(violations):
                    clean_text = retry_text
                    self_corrected = True
                    if self.verbose:
                        remaining = retry_violations if retry_violations else "none"
                        print(f"  [SELF-CORRECT] Retry improved: {remaining}")
                elif not retry_violations:
                    clean_text = retry_text
                    self_corrected = True
                    if self.verbose:
                        print(f"  [SELF-CORRECT] Retry passed all constraints")
                else:
                    if self.verbose:
                        print(f"  [SELF-CORRECT] Retry didn't improve, using post-processor")

        # POST-PROCESSING: Enforce hard constraints as final safety net
        if constraints:
            clean_text = enforce_constraints(clean_text, constraints)
            if self.verbose:
                print(f"  [CONSTRAINTS] Post-enforcement applied: {constraints}")

        # PERMANENT LOCKS: Universal self-check on EVERY response (constrained or not).
        # EXCEPT benchmark/exam answers: LOCK 1 drift trimming amputates
        # step-by-step reasoning and can remove the final answer line.
        _is_benchmark_answer = bool(_re_mod.search(
            r'What is the correct answer to this question', primary_query))
        if SELF_CORRECTION_AVAILABLE and not _is_benchmark_answer:
            clean_text, lock_issues = universal_self_check(clean_text)
            if lock_issues and self.verbose:
                print(f"  [LOCKS] Applied: {lock_issues}")

            # If self-check returned empty (echo-back failure), re-generate with direct instruction
            if not clean_text.strip() and any("LOCK3_FAIL" in i for i in lock_issues):
                if self.verbose:
                    print(f"  [LOCKS] Echo-back detected, re-generating with direct prompt...")
                retry_messages = [
                    {"role": "system", "content": ADAPTER_PROMPTS.get(adapter_name, ADAPTER_PROMPTS["_base"])},
                    {"role": "user", "content": f"Answer this question directly. Do NOT echo it back. Just give the answer:\n{primary_query}"},
                ]
                retry_result = self._llm.create_chat_completion(messages=retry_messages, **GEN_KWARGS)
                clean_text = retry_result["choices"][0]["message"]["content"].strip()
                total_tokens += retry_result["usage"]["completion_tokens"]
                # Run locks again on retry
                clean_text, _ = universal_self_check(clean_text)
                # Re-apply constraints if needed
                if constraints:
                    clean_text = enforce_constraints(clean_text, constraints)

        # BEHAVIOR MEMORY: Record outcome for persistent learning
        if constraints and behavior_mem:
            try:
                final_violations = detect_violations(clean_text, constraints) if SELF_CORRECTION_AVAILABLE else []
                if final_violations:
                    behavior_mem.record_violation(
                        query=primary_query,
                        constraints=constraints,
                        violations=final_violations,
                        adapter=adapter_name or "base",
                        response_preview=clean_text,
                    )
                else:
                    behavior_mem.record_success(
                        query=primary_query,
                        constraints=constraints,
                        adapter=adapter_name or "base",
                        word_count=len(clean_text.split()),
                    )
            except Exception:
                pass  # Non-critical

        return clean_text, total_tokens, tool_results_log

    def _needs_tools(self, query: str) -> bool:
        """Detect if a query is asking about the Codette PROJECT/CODEBASE.

        Only trigger tools for questions about the project itself, not for
        general domain questions like 'How does gravity work?'.

        Important: the query may be memory-enriched (injected cocoon text prepended).
        We extract only the raw user portion — the last sentence-block after a blank
        line — to avoid false triggers from injected memory that mentions 'training'
        or 'server' in historical context.
        """
        # Extract raw user query: take only the final paragraph if memory was injected.
        # Memory injections are prepended with a blank-line separator, so the user's
        # actual words appear after the last double-newline block.
        raw = query.strip()
        if "\n\n" in raw:
            raw = raw.rsplit("\n\n", 1)[-1].strip()

        q = raw.lower()

        # Short conversational messages can't be codebase queries
        if len(q.split()) < 6:
            return False

        # Greeting / social openers — never need tools
        greeting_words = {"hey", "hi", "hello", "thanks", "thank", "ok", "okay",
                          "great", "nice", "cool", "awesome", "good", "sounds"}
        first_word = q.split()[0] if q.split() else ""
        if first_word in greeting_words:
            return False

        # Strong triggers that always mean "look at the codebase"
        strong_triggers = [
            "show me the code", "read the file", "what's in the",
            "look at the file", "open the file", "search the code",
            "project structure", "project summary", "file structure",
            "what files", "which files", "list files",
        ]
        if any(t in q for t in strong_triggers):
            return True

        # Must mention the project/codebase context explicitly
        project_anchors = [
            "this project", "the project", "the codebase",
            "this repo", "the repo", "our code", "the code",
            "show me the", "read the file", "read file",
            "what files", "which files", "list files",
        ]
        has_project_context = any(anchor in q for anchor in project_anchors)

        # Specific code/project keywords (only trigger WITH explicit project context)
        code_keywords = [
            "pipeline", "config", "adapter", "dataset", "directory",
            "folder", "source", "script", "implementation",
            "server", "forge", "spiderweb", "cocoon",
        ]

        if has_project_context and any(kw in q for kw in code_keywords):
            return True

        return False

    @staticmethod
    def _dedupe_tool_lookups(auto_lookups):
        """Remove duplicate tool calls while preserving order."""
        seen = set()
        deduped = []
        for tool_name, args in auto_lookups:
            key = (tool_name, tuple(args))
            if key in seen:
                continue
            seen.add(key)
            deduped.append((tool_name, args))
        return deduped

    def _auto_gather_context(self, query: str) -> str:
        """Server-side tool execution: gather relevant file context BEFORE
        sending to the model, so the model doesn't need to call tools itself.

        This is the reliable approach for small models that can't do
        structured tool calling consistently.
        """
        q = query.lower()
        context_parts = []

        # Map query keywords to automatic tool calls
        auto_lookups = []

        if any(k in q for k in ["pipeline", "training", "train"]):
            auto_lookups.append(("read_file", ["scripts/run_full_pipeline.py", 1, 60]))
            auto_lookups.append(("read_file", ["configs/adapter_registry.yaml", 1, 51]))

        if any(k in q for k in ["adapter", "lora", "perspective"]):
            auto_lookups.append(("read_file", ["configs/adapter_registry.yaml", 1, 51]))

        if any(k in q for k in ["config", "setting"]):
            auto_lookups.append(("read_file", ["configs/adapter_registry.yaml", 1, 51]))
            auto_lookups.append(("list_files", ["configs/"]))

        if any(k in q for k in ["architecture", "structure", "project", "overview"]):
            auto_lookups.append(("project_summary", []))

        if any(k in q for k in ["server", "web", "ui", "interface"]):
            auto_lookups.append(("read_file", ["inference/codette_server.py", 1, 50]))

        if any(k in q for k in ["spiderweb", "cocoon", "quantum"]):
            auto_lookups.append(("read_file", ["reasoning_forge/quantum_spiderweb.py", 1, 50]))

        if any(k in q for k in ["epistemic", "tension", "coherence", "metric"]):
            auto_lookups.append(("read_file", ["reasoning_forge/epistemic_metrics.py", 1, 50]))

        if any(k in q for k in ["dataset", "data"]):
            auto_lookups.append(("list_files", ["datasets/", "*.jsonl"]))

        if any(k in q for k in ["paper", "research", "publication"]):
            auto_lookups.append(("file_info", ["paper/codette_paper.pdf"]))
            auto_lookups.append(("read_file", ["paper/codette_paper.tex", 1, 40]))

        if any(k in q for k in ["forge", "reasoning", "agent"]):
            auto_lookups.append(("list_files", ["reasoning_forge/"]))
            auto_lookups.append(("read_file", ["reasoning_forge/epistemic_metrics.py", 1, 40]))

        # Fallback code search only if no specific match AND query looks code-specific
        # (avoid firing on greetings or conversational messages that passed _needs_tools)
        if not auto_lookups:
            code_search_indicators = [
                "function", "class", "method", "module", "import", "def ",
                "error", "bug", "fix", "implement", "refactor", "test",
            ]
            if any(ind in q for ind in code_search_indicators):
                skip = {"show", "me", "the", "what", "is", "how", "does", "where",
                        "can", "you", "tell", "about", "look", "at", "find", "check"}
                terms = [w for w in q.split() if w not in skip and len(w) > 3]
                if terms:
                    auto_lookups.append(("search_code", [terms[0]]))

        auto_lookups = self._dedupe_tool_lookups(auto_lookups)

        # Execute lookups
        tool_log = []
        for tool_name, args in auto_lookups[:3]:  # Max 3 lookups
            print(f"  [auto-tool] {tool_name}({args})")
            result = _tool_registry.execute(tool_name, args, {})
            context_parts.append(f"=== {tool_name}({', '.join(str(a) for a in args)}) ===\n{result}")
            tool_log.append({"tool": tool_name, "args": args, "result_preview": result[:200]})

        context = "\n\n".join(context_parts)
        return context, tool_log

    def route_and_generate(self, query: str, max_adapters=2,
                           strategy="keyword", force_adapter=None):
        """The main entry point: route query, select adapter(s), generate."""

        # Full adapter synthesis: run EVERY available perspective and synthesize.
        if force_adapter == FULL_SYNTHESIS_SENTINEL:
            persp = [a for a in SYNTHESIS_PERSPECTIVES if a in self.available_adapters]
            if not persp:
                # Fall back to normal routing if no perspectives are loaded
                route = self.router.route(query, strategy=strategy, max_adapters=max_adapters)
            else:
                route = RouteResult(
                    primary=persp[0],
                    secondary=persp[1:],
                    confidence=1.0,
                    reasoning=f"Full adapter synthesis across {len(persp)} perspectives",
                    strategy="full_synthesis",
                    multi_perspective=True,
                )
                print(f"\n  Route: FULL SYNTHESIS — {' + '.join(route.all_adapters)}")
                return self._multi_perspective_generate(query, route)

        # Force a specific adapter if requested
        if force_adapter:
            route = RouteResult(
                primary=force_adapter,
                confidence=1.0,
                reasoning=f"Forced: {force_adapter}",
                strategy="forced",
            )
        else:
            # Route on the user's ACTUAL question, not the server-enriched query.
            # The enriched blob carries injected identity/memory context saturated
            # with philosophy/consciousness keywords, which otherwise hijacks routing
            # (e.g. a physics question scored philosophy=16 vs newton=1). Generation
            # still uses the full `query`; only adapter selection uses the clean one.
            routing_query = extract_primary_user_query(query)
            route = self.router.route(routing_query, strategy=strategy,
                                      max_adapters=max_adapters)

        # Record usage for diversity tracking (all adapters in this route)
        for _a in route.all_adapters:
            self.router.record_use(_a)

        print(f"\n  Route: {' + '.join(route.all_adapters)} "
              f"(conf={route.confidence:.2f}, {route.strategy})")
        if self.verbose:
            print(f"  Reason: {route.reasoning}")
            print(f"  Entropy: {self.router.adapter_entropy():.3f}")

        # Multi-perspective first (most important routing decision)
        if route.multi_perspective and len(route.all_adapters) > 1:
            return self._multi_perspective_generate(query, route)

        # Only use tools for explicit codebase/project queries
        if self._needs_tools(query):
            print(f"  [project query — auto-gathering context]")
            return self._tool_augmented_generate(query, route)

        return self._single_generate(query, route)

    def _tool_augmented_generate(self, query: str, route: RouteResult):
        """Generate with auto-gathered file context injected into the prompt."""
        start = time.time()

        # Gather context server-side (reliable, no model cooperation needed)
        context, tool_log = self._auto_gather_context(query)

        # Build augmented query with context
        augmented_query = f"""The user asked: {query}

Here is relevant project context to help you answer:

{context}

Based on the context above, answer the user's question. Reference specific files, line numbers, and code when relevant. Be specific and factual."""

        # 2026-08-13, Jonathan's call: "she cant be honest if she doesnt know how
        # to use what we gave her the safety rules stay but the tools are hers."
        # Server-side lookups still run above; this additionally lets her call for
        # herself rather than only being fetched for. She may occasionally repeat a
        # lookup the server already did — that is a duplicated read, not a hazard.
        # Safety is unchanged: MAX_TOOL_ROUNDS=3, run_python behind an AST
        # allowlist, file tools read-only within resolved roots.
        text, tokens, _ = self.generate(augmented_query, route.primary, enable_tools=True)
        elapsed = time.time() - start
        tps = tokens / elapsed if elapsed > 0 else 0

        print(f"  [{route.primary}] ({tokens} tok, {tps:.1f} tok/s)")
        if tool_log:
            print(f"  [auto-tools: {', '.join(t['tool'] for t in tool_log)}]")

        return {
            "response": text,
            "adapter": route.primary,
            "synthesis_used": False,
            "route": route,
            "tokens": tokens,
            "time": elapsed,
            "tools_used": tool_log,
        }

    def _single_generate(self, query: str, route: RouteResult):
        """Generate with a single adapter."""
        start = time.time()
        # Tools enabled 2026-08-13 — see the note in _tool_augmented_generate.
        text, tokens, tool_log = self.generate(query, route.primary, enable_tools=True)
        elapsed = time.time() - start
        tps = tokens / elapsed if elapsed > 0 else 0

        print(f"  [{route.primary}] ({tokens} tok, {tps:.1f} tok/s)")
        if tool_log:
            print(f"  [tools used: {', '.join(t['tool'] for t in tool_log)}]")
        return {
            "response": text,
            "adapter": route.primary,
            "synthesis_used": False,
            "route": route,
            "tokens": tokens,
            "time": elapsed,
            "tools_used": tool_log,
        }

    def _multi_perspective_generate(self, query: str, route: RouteResult):
        """Generate with multiple adapters and synthesize."""
        perspectives = {}
        total_tokens = 0
        total_time = 0

        # REALITY LAYER: if the query references a real local file, extract
        # verified facts (classes/functions/line counts) and hand them to
        # every adapter alongside the question, instead of letting them
        # free-associate off the question's wording alone.
        #
        # Scan only the raw user message — injected memory/continuity text
        # may contain filenames from previous turns and would cause false grounding.
        _raw_for_reality = query.strip()
        if "\n\n" in _raw_for_reality:
            _raw_for_reality = _raw_for_reality.rsplit("\n\n", 1)[-1].strip()

        facts = None
        facts_block = None
        try:
            facts = extract_artifact_facts(_raw_for_reality)
            if facts:
                facts_block = format_facts_block(facts)
                if self.verbose:
                    print(f"  [REALITY] Grounded on {facts.path} "
                          f"({len(facts.classes)} classes, {len(facts.functions)} functions)")
        except Exception as e:
            if self.verbose:
                print(f"  [REALITY] extraction error (non-fatal): {e}")

        gen_query = f"{query}\n\n{facts_block}" if facts_block else query

        for adapter_name in route.all_adapters:
            if adapter_name not in self.available_adapters:
                print(f"  [{adapter_name}] SKIPPED (not available)")
                continue

            start = time.time()
            # Tools enabled 2026-08-13 — see the note in _tool_augmented_generate.
            # This path loops adapters, so a turn where she actually calls a tool
            # costs an extra generation per calling adapter (bounded by
            # MAX_TOOL_ROUNDS=3). Only paid when she uses them.
            text, tokens, _tool_log = self.generate(gen_query, adapter_name,
                                                     enable_tools=True)
            elapsed = time.time() - start
            tps = tokens / elapsed if elapsed > 0 else 0
            total_tokens += tokens
            total_time += elapsed

            perspectives[adapter_name] = text
            print(f"  [{adapter_name}] ({tokens} tok, {tps:.1f} tok/s)")

        # Synthesize if we got multiple perspectives
        if len(perspectives) > 1:
            print(f"  [synthesizing...]")
            synthesis = self._synthesize(query, perspectives)
        elif perspectives:
            synthesis = list(perspectives.values())[0]
        else:
            synthesis = "No adapters available for this query."

        # Style-adaptive surface adaptation — preserves depth, matches register
        style_meta = None
        if self._style_adapter is not None:
            try:
                style_result = self._style_adapter.adapt(synthesis, context=query)
                synthesis = style_result.adapted_text
                style_meta = {
                    "register": style_result.dominant_register,
                    "depth_preserved": style_result.depth_preserved,
                    "depth_ratio": style_result.depth_ratio,
                    "transforms": style_result.transformations_applied,
                }
            except Exception:
                pass

        return {
            "response": synthesis,
            "perspectives": perspectives,
            "adapter": route.primary,
            "adapters": list(perspectives.keys()),
            "synthesis_used": len(perspectives) > 1,
            "route": route,
            "tokens": total_tokens,
            "time": total_time,
            "style": style_meta,
        }

    def _synthesize(self, query: str, perspectives: dict):
        """Combine multiple perspective responses into a unified answer.

        Enhanced with DreamReweaver creative bridges when available.
        Truncates perspectives to fit within context window.
        """
        # Truncate each perspective to fit within context budget
        # Reserve ~1200 tokens for system prompt + synthesis output
        max_per_perspective = max(200, (self.n_ctx - 1200) // max(len(perspectives), 1))
        # Rough char estimate: 1 token ~ 4 chars
        max_chars = max_per_perspective * 4

        combined = "\n\n".join(
            f"[your {name} lens — internal note]\n{text[:max_chars]}"
            for name, text in perspectives.items()
        )

        # Try DreamReweaver creative framing (VIVARA enhancement)
        dream_frame = ""
        try:
            from reasoning_forge.dream_reweaver import DreamReweaver
            dreamer = DreamReweaver(creativity=0.3)
            dream = dreamer.synthesize(perspectives, query=query)
            if dream.creative_frame:
                dream_frame = f"\n\nCreative synthesis guidance:\n{dream.creative_frame}\n"
        except Exception:
            pass  # Graceful fallback — works without DreamReweaver

        synthesis_prompt = f"""A user asked you: "{query}"

Below are your OWN internal reasoning notes — the same question considered through several of your thinking lenses. These are your angles, not other people, advisors, or users.

{combined}
{dream_frame}
Now write ONE unified answer in your own voice (first person, as Codette):
- Integrate the strongest insights into a single coherent response.
- Do NOT refer to "the X Perspective", "Newton's view", or attribute ideas to named lenses or to "users". Speak as one mind that considered the problem from several angles.
- Where your angles genuinely tension, resolve it (or hold it) yourself — don't narrate it as a debate between separate parties.
- Answer the user's actual question directly.
- Verified file facts were injected above. Where a lens's claims are consistent with those facts, trust and use them. Where they diverge, anchor to what the facts actually show.

Your answer:"""

        # Amended 2026-09-29. This loaded the bare base model "for no adapter
        # bias" -- but the base model is not neutral. Asked how she felt, her
        # empathy lens said "feeling a bit refreshed" and the merge, run with no
        # adapter, answered "not feeling differently in terms of emotion".
        # Jonathan: it has happened a lot, and this is the lock. The merge now
        # speaks through the lead lens that answered (the primary route, listed
        # first), so the voice that reached a view is the one that states it.
        _lead = next((n for n, t in perspectives.items() if t and t.strip()), None)
        self._load_model(_lead)
        result = self._llm.create_chat_completion(
            messages=[
                {"role": "system", "content": ADAPTER_PROMPTS["multi_perspective"]},
                {"role": "user", "content": synthesis_prompt},
            ],
            max_tokens=2048,
            temperature=0.7,
            top_p=0.9,
            stop=["<|eot_id|>", "<|end_of_text|>"],
        )

        return result["choices"][0]["message"]["content"].strip()


# ================================================================
# Interactive Chat Mode
# ================================================================
def interactive_chat(orchestrator, max_adapters=2, strategy="keyword"):
    """Run Codette as an interactive chatbot."""
    print("\n" + "=" * 60)
    print("  CODETTE ORCHESTRATOR — Interactive Mode")
    print("=" * 60)
    print(f"  Strategy: {strategy} | Max adapters: {max_adapters}")
    print(f"  Available: {', '.join(orchestrator.available_adapters)}")
    print(f"  Commands: /quit, /adapter <name>, /multi <n>, /base, /verbose")
    print("=" * 60)

    while True:
        try:
            query = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not query:
            continue

        # Commands
        if query.startswith("/"):
            parts = query.split()
            cmd = parts[0].lower()

            if cmd in ("/quit", "/exit", "/q"):
                print("Goodbye!")
                break
            elif cmd == "/adapter" and len(parts) > 1:
                force = parts[1]
                result = orchestrator.route_and_generate(
                    input("  Query: ").strip(),
                    force_adapter=force,
                )
                print(f"\nCodette ({force}):\n{result['response']}")
                continue
            elif cmd == "/multi" and len(parts) > 1:
                max_adapters = int(parts[1])
                print(f"  Max adapters set to {max_adapters}")
                continue
            elif cmd == "/base":
                result = orchestrator.route_and_generate(
                    input("  Query: ").strip(),
                    force_adapter=None,
                )
                print(f"\nCodette (base):\n{result['response']}")
                continue
            elif cmd == "/verbose":
                orchestrator.verbose = not orchestrator.verbose
                print(f"  Verbose: {orchestrator.verbose}")
                continue
            else:
                print("  Unknown command. Try /quit, /adapter <name>, /multi <n>, /base, /verbose")
                continue

        # Normal query — route and generate
        result = orchestrator.route_and_generate(
            query,
            max_adapters=max_adapters,
            strategy=strategy,
        )

        print(f"\nCodette:")
        print(result["response"])

        # Show perspectives if multi
        if "perspectives" in result and len(result.get("perspectives", {})) > 1:
            show = input("\n  Show individual perspectives? (y/n): ").strip().lower()
            if show == "y":
                for name, text in result["perspectives"].items():
                    print(f"\n  [{name.upper()}]:")
                    print(f"  {text}")


# ================================================================
# Main
# ================================================================
def main():
    parser = argparse.ArgumentParser(description="Codette Orchestrator")
    parser.add_argument("--query", "-q", type=str, help="Single query (non-interactive)")
    parser.add_argument("--adapter", "-a", type=str, help="Force specific adapter")
    parser.add_argument("--multi", "-m", type=int, default=2, help="Max adapters (default: 2)")
    parser.add_argument("--strategy", "-s", type=str, default="keyword",
                        choices=["keyword", "llm", "hybrid"], help="Routing strategy")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--gpu-layers", type=int, default=0, help="GPU layers (0=CPU only)")
    args = parser.parse_args()

    print("=" * 60)
    print("  CODETTE ORCHESTRATOR")
    print("=" * 60)
    print(f"  Base: {os.path.basename(BASE_GGUF)}")
    print(f"  Strategy: {args.strategy}")

    orchestrator = CodetteOrchestrator(
        n_gpu_layers=args.gpu_layers,
        verbose=args.verbose,
    )

    if args.query:
        # Single query mode
        result = orchestrator.route_and_generate(
            args.query,
            max_adapters=args.multi,
            strategy=args.strategy,
            force_adapter=args.adapter,
        )
        print(f"\nCodette:")
        print(result["response"])

        if "perspectives" in result:
            print(f"\n--- Perspectives ---")
            for name, text in result["perspectives"].items():
                print(f"\n[{name.upper()}]:")
                print(text)
    else:
        # Interactive chat mode
        interactive_chat(orchestrator, max_adapters=args.multi, strategy=args.strategy)


if __name__ == "__main__":
    main()
