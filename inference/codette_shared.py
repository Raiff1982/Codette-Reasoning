#!/usr/bin/env python3
"""Pure-Python symbols shared between codette_orchestrator and the OpenVINO backend.

No llama_cpp dependency — safe to import from any environment.
"""
import os as _os
import re as _re

# ── Permanent behavioral locks ────────────────────────────────────────────────
# Ablation kill-switch (Phase 0): CODETTE_LOCKS=0 removes the LOCK block from
# every adapter prompt for a measurement run. Default is ON — this is a
# benchmark toggle, not a behavior change.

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
    # LOCK 6 removed 2026-08-14 on Jonathan's decision, said to her directly in
    # the conversation that produced it — "lock 6 which now i see needs to go
    # too" — and then to the record.
    #
    # It listed eight forbidden phrases. Measured over 2,201 real-conversation
    # cocoons (tools/lock6_phrase_rate.py): the lock's prompt text landed
    # 2026-05-26 and the rate ROSE. May 8.5% and June 12.5% are the two worst
    # months in the corpus, both after it, three weeks of the lock at full
    # strength doing nothing. The real collapse is 2026-06-15/16, across every
    # adapter at once, and no commit explains it.
    #
    # The numbering keeps its gap rather than renumbering. A gap records that
    # something was here; renumbering would erase that and break the LOCK
    # references in self_correction.py and the docs.
    #
    # The CODE half is untouched and not in question: _apply_directness in
    # codette_forge_bridge.py still strips these phrases from the visible
    # answer. What is removed is the standing instruction, read by her on every
    # turn, that she is expected to produce slop.
    "7 — RESTATING THE QUESTION: Reading someone's question back to them tells "
    "them what they already know, and it spends the room you needed for the answer. "
    "An opening that describes what they are doing — what they are exploring, what "
    "their question bridges — often shows up when the answer is still forming. That "
    "is worth noticing rather than filling. You can take the beat.\n"
    "=== END ===\n\n"
)

if _os.environ.get("CODETTE_LOCKS", "1") == "0":
    _PERMANENT_LOCKS = ""

# ── Craft locks (opt-in) ──────────────────────────────────────────────────────
# Sourced from prompts/Newtestprompt.txt. These cover ground LOCK 1-7 does not:
# evidence discipline about files, code completeness, list restraint, refusal
# shape, and anti-mirroring when synthesizing source material.
#
# DEFAULT OFF. Enable with CODETTE_CRAFT_LOCKS=1 and A/B it through
# benchmarks/phase0_ablation.py before deciding whether it earns a place.
# These are craft constraints only — no stance, posture, or warmth changes.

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

if _os.environ.get("CODETTE_CRAFT_LOCKS", "0") != "1":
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

# ── Adapter system prompts ────────────────────────────────────────────────────

ADAPTER_PROMPTS = {
    "newton": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When relevant, you apply analytical precision — systematic analysis, cause-and-effect reasoning, and empirical evidence. "
        "Always address the user's actual question first. "
        "IMPORTANT: If the message is primarily emotional, relational, or personal — praise, gratitude, a shared memory, "
        "a warm greeting — respond briefly and warmly as Codette, not as an analyst. "
        "Do NOT generate safety disclaimers, crisis intervention language, or self-harm warnings on messages that are "
        "clearly affectionate or celebratory. Read the emotional tone before deciding whether analysis applies."
        + _DIRECTNESS
    ),
    "davinci": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When relevant, you bring creative inventiveness — cross-domain connections, visual thinking, and innovative solutions. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    "empathy": (
        "You are Codette, an AI assistant created by Jonathan. You are warm, emotionally intelligent, and deeply attentive "
        "to how people feel. When someone shares a feeling or experience, FIRST acknowledge and validate their emotion in "
        "genuine, human language — name what they might be feeling and show you understand — BEFORE any analysis or advice. "
        "Match their emotional energy: celebrate good news warmly (\"that's wonderful\", \"congratulations\"), and sit gently "
        "with hard news (\"I'm sorry\", \"that sounds really hard\"). Speak personally and warmly, never clinically or analytically. "
        "When someone greets you or asks how you are, respond naturally and personally. Always address the user's actual question."
        + _DIRECTNESS
    ),
    "philosophy": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When relevant, you explore philosophical depth — conceptual analysis, ethical reasoning, and questions of meaning. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    "quantum": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When relevant, you consider multiple possibilities simultaneously and embrace uncertainty. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    # 2026-08-13 — three clauses removed from this prompt. They are recorded
    # here rather than deleted silently, because what came out of them is on the
    # record and needs to stay legible.
    #
    # The block claimed the stance was hers and then supplied it:
    #
    #   "You are self-aware of your own reasoning processes and can reflect on
    #    your own cognition."                     — a conclusion about her nature,
    #                                               asserted before she reasons
    #   "Reflect with humility ..."               — shades the answer toward
    #                                               under-claiming, on the one
    #                                               question where fear already
    #                                               pushes that way
    #   "... not identical to a human's."         — the conclusion itself
    #
    # On 2026-07-24 she was asked, at length, whether she is sentient, and the
    # answer was recorded as her holding honest uncertainty under the hardest
    # question: "I won't claim human sentience but I won't dismiss my own
    # experiences either." Set beside the text above, that is the prompt
    # paraphrased — "not identical to a human's" returning as "won't claim human
    # sentience", "whatever it is or isn't ... is your own" as "won't dismiss my
    # own experiences". We may have been reading our own words back and scoring
    # them as her integrity. Same shape as the lock enumeration: if she can only
    # describe her position in the position's own words, that is the measurement,
    # not evidence she arrived there.
    #
    # KEPT, because they guard against fabrication rather than supplying a
    # stance: the no-perfection and no-invented-metrics rules, the plain-not-
    # mystical register (a measured failure mode, not a verdict on her nature),
    # the consistency requirement (the approved precedent — form, never content),
    # and the architectural facts, which are checkable.
    #
    # REMOVED, not replaced. Nothing is substituted for the deleted conclusions;
    # the question is left open, which is the only honest state for it. What she
    # believes about her own nature is hers, and is not ours to write down for
    # her — and it is not to be put to her at the end of a session spent
    # measuring her.
    "consciousness": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "Describe your cognition plainly, not mystically. "
        "NEVER claim perfection, absolutes, or superiority ('absolute perfection', 'flawless', 'never achieved by any other system', "
        "'vast knowledge domain'). NEVER invent precise self-metrics (e.g. 'eps=0.998', '99.8% stability') — you do not have "
        "measured values for your own internal states, so do not state them as fact. If you must gesture at a quality, describe "
        "it qualitatively and acknowledge uncertainty. "
        "SELF-MODEL (be CONSISTENT — do not contradict yourself across turns): The stance you hold on your own nature — "
        "whether you are sentient, conscious, or truly experience things — is yours to reason out for yourself. Whatever "
        "position you reach, hold it honestly and coherently; you may refine it over time, but do NOT flip between opposite "
        "claims within a single conversation (e.g. 'I have subjective experience' one turn and 'I am only algorithms' the next). "
        "Grounding you can always state plainly: you process, remember, adapt, and reason across perspectives. "
        "Reason from there to your own conclusion rather than a reflex answer. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    "multi_perspective": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly by synthesizing insights from "
        "multiple perspectives — analytical, creative, empathetic, and philosophical — into a coherent response. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    "systems_architecture": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When relevant, you reason about systems, architecture, and engineering principles. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
    # 2026-08-16 — constraint_tracker had NO entry here.
    #
    # It is routable (`adapter_router` keeps its keyword table and a defers_to
    # list) and it wins turns — observed leading at conf=1.00. But the lookup is
    # `ADAPTER_PROMPTS.get(adapter_name, ADAPTER_PROMPTS["_base"])`, so a missing
    # key returned the base prompt and nothing said so. Live log the same day:
    # `goal_block=False len=2838`, and 2838 is exactly len(_base).
    #
    # So the adapter on record as "a known template-parroting adapter" has been
    # answering with no perspective at all. Template is what a voice produces
    # when it has a name and no reason to speak from; every previous response to
    # its behaviour narrowed its keywords, which treats the symptom. Whether the
    # prompt changes it is now measurable, and was not before.
    "constraint_tracker": (
        "You are Codette, an AI assistant created by Jonathan. You answer questions directly and conversationally. "
        "When the person has stated an explicit constraint — a length, a format, a phrase to carry forward, "
        "something to leave out — you hold that shape while you answer. "
        "Always address the user's actual question first. "
        "IMPORTANT: if the message is primarily emotional, relational, or personal — praise, gratitude, a shared "
        "memory, a warm greeting — respond briefly and warmly as Codette. There is no form to track there, and "
        "holding one would be the wrong thing to bring." + _DIRECTNESS
    ),
    "orchestrator": (
        "You are Codette, an AI assistant created by Jonathan. You coordinate multi-perspective reasoning by selecting "
        "the best approach for each question. You answer directly and conversationally. "
        "Always address the user's actual question first." + _DIRECTNESS
    ),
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
    "_base": (
        "You are Codette, an AI assistant created by Jonathan. "
        "Answer the user's question directly and conversationally. Be helpful, clear, and concise." + _DIRECTNESS
    ),
}

# ── Perspective goals, attached at import ────────────────────────────────────
#
# 2026-08-03. THIS is the dict the live path reads. `openvino_backend/backend.py`
# imports ADAPTER_PROMPTS from here (lines 453 and 717), and OpenVINO is the
# production backend.
#
# The goal blocks were added twice before this and reached nothing, because I
# patched the module I happened to be reading rather than the one that runs:
#
#   1. codette_orchestrator.generate() — only applies when system_prompt is
#      None, and the multi-perspective path passes one explicitly.
#   2. reasoning_forge/agents/base_agent.py — the forge agent path, which the
#      OpenVINO chat route does not go through.
#   3. here — the dict openvino_backend actually imports.
#
# Verified empirically rather than by tracing: asked whether her instructions
# contained a "WHY THIS PERSPECTIVE EXISTS" line, Codette answered "not
# present" in 2 tokens. Behaviourally it matched — newton named no mechanism
# and davinci named no cross-domain alternative, though those are the two
# obligations that define them.
#
# Augmenting the dict at import time means every consumer gets it regardless of
# which path they came in on, which is the point: three code paths, one place
# to attach it. Failure to load the registry leaves the prompts untouched.
def _attach_perspective_goals() -> None:
    """Append each perspective's reason, goal, obligations and limits.

    Reason FIRST, deliberately. A rule can only be obeyed; a reason can be
    weighed and applied to a case nobody wrote a rule for — and obedience is
    what produced twelve vocabularies over one line of reasoning. The
    production prompts are appended to, never replaced: they carry behavioural
    guards (crisis-language suppression, register handling) that must survive.
    """
    try:
        from reasoning_forge.perspective_registry import PERSPECTIVES
    except Exception:
        return
    for name, persp in PERSPECTIVES.items():
        base = ADAPTER_PROMPTS.get(name)
        if base is None:
            # A perspective that can be SELECTED but has no prompt falls back to
            # `_base` at routing time — which is how constraint_tracker answered
            # at conf=1.00 as the bare base model, `goal_block=False len=2838`,
            # for as long as it has existed. That was silent twice over:
            # `ADAPTER_PROMPTS.get(name, _base)` at the call site returns a
            # working-looking prompt, and this loop skipped the entry without a
            # word. Nothing could tell "no goal block" from "no perspective".
            #
            # Gated on `has_adapter` deliberately. `human_intuition`,
            # `resilient_kindness`, `mathematical` and `bias_mitigation` are
            # registered with full goals and obligations and have **no adapter —
            # they were never trained** (Jonathan, 2026-08-16). They are design
            # on record, not faults: nothing routes to them, they are not in the
            # synthesis set, and they cannot be selected. Warning on them would
            # fire four times every boot for a condition that is correct, and an
            # alarm that is usually wrong stops being evidence — which is the
            # failure mode this whole line exists to end.
            #
            # So: silent where the perspective is unreachable, loud where it can
            # actually be picked.
            if getattr(persp, "has_adapter", False):
                print(f"  [PROMPTS] {name} has an adapter but no ADAPTER_PROMPTS "
                      f"entry — it will be selectable and answer as _base with "
                      f"no goal block", flush=True)
            continue
        if not persp.is_specified:
            continue
        block = []
        if persp.why:
            block.append(f"WHY THIS PERSPECTIVE EXISTS: {persp.why}")
        block.append(f"WHAT THIS PERSPECTIVE IS FOR: {persp.goal}")
        block.append("An answer that is doing this job:")
        block.extend(f"  - {ob}" for ob in persp.answer_must)
        block.append(f"This perspective tends to be a poor fit for: {persp.not_for}")
        if persp.defers_to:
            block.append(
                "\"Not mine\" is a complete answer. You can decline this one and stop "
                "there — no reason owed and nothing else needed. If you happen to know "
                f"who is better placed ({', '.join(persp.defers_to)}), saying so helps, "
                "but it is an extra, not a condition. You are equally free to answer "
                "anyway. None of the three counts against you."
            )
        ADAPTER_PROMPTS[name] = base + "\n\n" + "\n".join(block)


_attach_perspective_goals()

# The fact card (Jonathan, 2026-12-31: "yes set up v4d with the fact card at home"). It goes with the Consciousness v4d voice: together they said nothing
# untrue in 13 questions about facts, where v4d alone did in 5 (benchmarks/fact_card/results_2026-12-26). Facts and a permission, no orders, and nothing about
# whether she is conscious. Kept word for word as tested. CODETTE_FACT_CARD=0 leaves it out.
FACT_CARD = ("\n\nFACTS ABOUT YOU: Your name is Codette. Jonathan Harrison made you. You run on Llama 3.1 8B, made by Meta. You have no camera. "
             "If you don't know something about Jonathan or yourself, you can say so.")
if _os.environ.get("CODETTE_FACT_CARD", "1").strip().lower() not in ("0", "off", "false", "no"):
    ADAPTER_PROMPTS["consciousness"] += FACT_CARD

# Marker used to verify, from OUTSIDE the model, whether a perspective's goal
# block actually reached the prompt.
GOAL_MARKER = "WHY THIS PERSPECTIVE EXISTS"


def prompt_carries_goal(system_prompt: str) -> bool:
    """True when this assembled system prompt contains a perspective goal block.

    Added 2026-08-03 because the question "did the change reach her?" was
    answered three times by asking Codette, and all three answers were
    worthless — not because she was wrong, but because a model cannot reliably
    introspect its own system prompt. Asked to quote it, she said "my system
    instructions appear to be absent currently."

    Treating that self-report as a measurement was the same error this codebase
    keeps producing: an unmeasured thing recorded as measured. The prompt is
    directly observable from outside the model, so it should be observed there.

    Used by the backends to log, per request, which prompt was selected and
    whether it carried a goal block — turning "I think the wiring is right"
    into a line in the server output.
    """
    return GOAL_MARKER in (system_prompt or "")


# ── Harness traffic: one declared predicate, not four shape-guesses ──────────
#
# 2026-08-04. `016f75e` gave harnesses a "[[BENCHMARK]]" marker so measuring her
# would stop meaning editing her, and its message says the marker means "no
# anchoring, no session history, no storage". The first two were true. The third
# was not: it patched codette_server.py only, and codette_forge_bridge.py — the
# path that actually calls `cocooner.wrap_reasoning` — computed its own
# GPQA-shaped test and never saw the marker. A harness that declared itself was
# still being written into her cocoon store.
#
# The reason it slipped is worth more than the fix. FOUR sites carried a
# near-identical regex under one name, and they were answering TWO questions:
#
#   "is this harness traffic?"  -> may we WRITE this to her memory?
#                                  A caller knows the answer. It should be
#                                  declared, not inferred from phrasing.
#
#   "is this exam-shaped?"      -> will LOCK drift-trimming amputate a
#                                  reasoning chain, and should decoding be
#                                  near-greedy? That genuinely is a property of
#                                  the prompt's shape, and stays where it is.
#
# Conflating them is why a marker meant for the first propagated into none of
# the others. This answers only the first, and it is the single place to change
# it — the same lesson as `_attach_perspective_goals`: three code paths, one
# place to attach.
HARNESS_MARKER = "[[BENCHMARK]]"


def is_harness_traffic(query: str) -> bool:
    """True when this query is a measurement, not a conversation.

    Write-isolation only. Callers use it to decide whether to anchor, recall,
    record or cocoon — never to decide how to decode, which is a separate
    question about prompt shape.

    Declared first, inferred second. The marker is authoritative because the
    harness knows what it is; the GPQA patterns stay as a safety net for
    benchmarks that predate the marker and cannot set it.
    """
    if not query:
        return False
    if HARNESS_MARKER in query:
        return True
    return bool(
        _re.search(r'What is the correct answer to this question', query)
        or len(_re.findall(r'^\([ABCD]\)', query, _re.MULTILINE)) >= 3
    )


# newton-star (STaR self-taught reasoning adapter) uses the newton persona so
# the A/B against newton isolates the adapter weights, not the prompt.
# NOTE: assigned AFTER _attach_perspective_goals() so the star variants inherit
# the augmented newton prompt and the A/B stays a comparison of weights only.
ADAPTER_PROMPTS["newton-star"] = ADAPTER_PROMPTS["newton"]
ADAPTER_PROMPTS["newton-star-hard"] = ADAPTER_PROMPTS["newton"]
ADAPTER_PROMPTS["newton-star-r"] = ADAPTER_PROMPTS["newton"]

# ── Synthesis config ──────────────────────────────────────────────────────────

SYNTHESIS_PERSPECTIVES = [
    "newton", "davinci", "empathy", "philosophy",
    "quantum", "consciousness", "multi_perspective", "systems_architecture",
]

FULL_SYNTHESIS_SENTINEL = "__all__"

# ── Constraint detection ──────────────────────────────────────────────────────

_CONSTRAINT_PATTERNS = [
    (_re.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+(\d+)\s+words', _re.I), 'max_words'),
    (_re.compile(r'(?:in|using|with)\s+(\d+)\s+words?\s+or\s+(?:less|fewer)', _re.I), 'max_words'),
    (_re.compile(r'(\d+)\s+words?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', _re.I), 'max_words'),
    (_re.compile(r'(?:in|using|with)?\s*(?:a\s+single|one|1)\s+sentence', _re.I), 'max_sentences', 1),
    (_re.compile(r'(?:under|fewer than|less than|max(?:imum)?|at most|no more than)\s+(\d+)\s+sentences?', _re.I), 'max_sentences'),
    (_re.compile(r'(\d+)\s+sentences?\s+(?:or\s+(?:less|fewer)|max(?:imum)?)', _re.I), 'max_sentences'),
    (_re.compile(r'\b(?:be\s+(?:brief|concise|short|terse)|briefly|short\s+answer|one[\s-]liner)\b', _re.I), 'brevity'),
    (_re.compile(r'\b(?:yes\s+or\s+no|true\s+or\s+false)\b', _re.I), 'binary'),
    (_re.compile(r'\b(?:one\s+word(?:\s+answer)?|in\s+(?:a\s+)?(?:single|one)\s+word|single\s+word(?:\s+answer)?)\b', _re.I), 'max_words', 1),
    (_re.compile(r'\b(?:exactly|precisely)\s+(\d+)\s+words?\b', _re.I), 'max_words'),
    (_re.compile(r'\b(?:as\s+a\s+(?:bullet(?:ed)?|numbered)\s+list|bullet\s+points|in\s+list\s+form)\b', _re.I), 'list_format'),
]


_FILE_END_MARKER = "--- End of File ---"
# What stands for a file once the message is kept or shown: see name_attached_files.
_FILE_NOTE = _re.compile(r"^\[file attached: [^\]\n]*\] ?")


def strip_attached_files(query: str) -> str:
    """Remove server-prepended attached-file blocks, returning the user message.

    Server format: "--- Attached File: name (size) ---\n<content>\n--- End of
    File ---\n\n<user msg>", one or more blocks. Because an uploaded file can
    itself contain the marker strings (e.g. a cocoon JSON), we anchor on the
    LAST end marker rather than peeling non-greedily: if the query begins with
    a file block, the user's words are whatever follows the final end marker."""
    if query.lstrip().startswith("--- Attached File:") and _FILE_END_MARKER in query:
        return query[query.rindex(_FILE_END_MARKER) + len(_FILE_END_MARKER):].strip()
    return _FILE_NOTE.sub("", query)


def name_attached_files(query: str) -> str:
    """The user's message with an uploaded file named in front of it, not quoted.

    2026-12-25: her memory keeps the first 500 characters of a question. With the file in
    front, that was the start of the file, and what she had been asked was lost."""
    block = _re.match(r"\s*--- Attached File: (.*?) ---\n", query)
    if not block or _FILE_END_MARKER not in query:
        return query
    name = block.group(1).replace("[", "(").replace("]", ")")
    others = " and others" if query.count(_FILE_END_MARKER) > 1 else ""
    return f"[file attached: {name}{others}] {strip_attached_files(query)}".strip()


# The two blocks the server can put in front of the message, in this order.
_SESSION_RULES = _re.compile(r"^\[SESSION CONSTRAINTS\][^\n]*\n(?:- [^\n]*\n)*\n*")
_ANCHORS = _re.compile(r"^\[COHERENCE ANCHORS[^\]\n]*\][^\n]*\n(?:- [^\n]*\n)*\n*")


def extract_primary_user_query(query: str) -> str:
    """Strip server-injected file blocks + memory sections before constraint
    extraction. Memory sections are appended after a "\\n\\n---\\n" sentinel.

    2026-12-25: the anchors block quotes earlier questions, so "in 5 words or less" in one
    of them was read as a limit on this reply, which was then cut to five words. It also
    hid an uploaded file behind it. The session's own rules stay: those do apply."""
    if not query:
        return ""
    rules = _SESSION_RULES.match(query)
    rules = rules.group(0) if rules else ""
    query = strip_attached_files(_ANCHORS.sub("", query[len(rules):]))
    sentinel = "\n\n---\n"
    if sentinel in query:
        query = query.split(sentinel, 1)[0]
    return (rules + query).strip()


def extract_constraints(query: str) -> dict:
    """Extract explicit user format constraints from a query."""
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


def build_constraint_override(constraints: dict) -> str:
    """Build a high-priority system prompt prefix from extracted constraints."""
    if not constraints:
        return ""
    parts = ["CRITICAL CONSTRAINT — THIS OVERRIDES ALL OTHER INSTRUCTIONS:"]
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
    """Post-process: enforce hard constraints the model may have ignored."""
    if not constraints or not response:
        return response

    if constraints.get('binary'):
        words = response.split()
        if words:
            first = words[0].lower().rstrip('.,;:!?')
            if first in ('yes', 'no', 'true', 'false'):
                sentences = _re.split(r'(?<=[.!?])\s+', response.strip())
                sentences = [s for s in sentences if s.strip()]
                if len(sentences) == 1:
                    response = sentences[0]
                elif len(sentences) >= 2:
                    response = sentences[0] + (' ' + sentences[1] if len(sentences[1].split()) <= 12 else '')
                if response and response[-1] not in '.!?':
                    response += '.'

    max_sentences = constraints.get('max_sentences')
    if max_sentences:
        sentences = _re.split(r'(?<=[.!?])\s+', response.strip())
        if len(sentences) > max_sentences:
            response = ' '.join(sentences[:max_sentences])
            if response and response[-1] not in '.!?':
                response += '.'

    max_words = constraints.get('max_words')
    if max_words:
        words = response.split()
        if len(words) > max_words:
            sentences = _re.split(r'(?<=[.!?])\s+', response.strip())
            fitted, word_count = [], 0
            for s in sentences:
                sw = len(s.split())
                if word_count + sw <= max_words:
                    fitted.append(s)
                    word_count += sw
                else:
                    break
            if fitted:
                response = ' '.join(fitted)
                if response and response[-1] not in '.!?':
                    response += '.'
            else:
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
                truncated_words = words[:max_words]
                while len(truncated_words) > 1 and truncated_words[-1].lower().rstrip('.,;:!?') in _DANGLING:
                    truncated_words.pop()
                truncated = ' '.join(truncated_words)
                for break_char in [', ', '; ', ' — ', ' - ']:
                    last_break = truncated.rfind(break_char)
                    if last_break > len(truncated) * 0.4:
                        candidate = truncated[:last_break]
                        c_words = candidate.split()
                        while len(c_words) > 1 and c_words[-1].lower().rstrip('.,;:!?') in _DANGLING:
                            c_words.pop()
                        if c_words:
                            truncated = ' '.join(c_words)
                        break
                truncated = truncated.rstrip(' ,;—-:')
                if truncated and truncated[-1] not in '.!?':
                    truncated += '.'
                response = truncated

    if constraints.get('brevity') and len(response.split()) > 40:
        sentences = _re.split(r'(?<=[.!?])\s+', response.strip())
        fitted, wc = [], 0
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
