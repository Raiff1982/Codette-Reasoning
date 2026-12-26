#!/usr/bin/env python3
"""Codette Phase 6 Inference Bridge — ForgeEngine integration for web server

This module provides a bridge between codette_server.py and ForgeEngine,
enabling Phase 6 capabilities (query complexity routing, semantic tension,
specialization tracking, pre-flight prediction) without breaking the web UI.

Usage:
    from codette_forge_bridge import CodetteForgeBridge

    bridge = CodetteForgeBridge(orchestrator=orch, use_phase6=True)
    result = bridge.generate(query, adapter=None, max_adapters=2)

The bridge falls back to lightweight orchestrator if Phase 6 disabled or heavy.
"""

import logging
import re
import sys
import time
from pathlib import Path
from typing import Dict, Optional

_log = logging.getLogger(__name__)


# ── The emotion label on each new cocoon ────────────────────────────────────
# First match wins, in this order. Stems match from the START of a word, so
# "appreciat" still takes its endings but "harm" no longer fires inside
# "pharmacy" or "risk" inside "asterisk"; "harm" also skips "harmon-", because
# harmony, harmonic and "harmonious integration" (her own word for love) were
# being filed as FEAR. This label feeds living_memory_v2's emotional_tag, which
# decides the relational keep-bonus, so a false fear costs a memory.
# Measured 2026-09-28 over 4,202 stored responses: fear 105 -> 59, and 15 of
# those were joy hidden behind a false fear. Stored labels are not rewritten.
_VALENCE_MAP = [
    ("gratitude",    ["thank", "grateful", "appreciat"]),
    ("trust",        ["trust", "reliable", "consistent", "honest"]),
    ("determination",["determin", "persist", "resolv", "commit"]),
    ("empathy",      ["feel", "empathy", "compassion", "human", "relat"]),
    ("fear",         ["danger", "risk", "threat", "unsafe", "harm"]),
    ("frustration",  ["frustrat", "disappoint", "fail", "error", "wrong"]),
    ("confusion",    ["confus", "unclear", "uncertain", "ambiguous"]),
    ("surprise",     ["unexpect", "surpris", "sudden", "unusual"]),
    ("joy",          ["joy", "excit", "celebrat", "delight", "happy"]),
    ("awe",          ["awe", "profound", "vast", "extraordinary", "amazing"]),
    ("insight",      ["insight", "reveal", "clarif", "discover", "understand"]),
    ("curiosity",    ["question", "wonder", "curious", "how", "why"]),
]
_VALENCE_RX = [
    (label, [re.compile(r"(?<![a-z])" + ("harm(?!on)" if kw == "harm" else re.escape(kw)))
             for kw in stems])
    for label, stems in _VALENCE_MAP
]


def cocoon_valence_label(text: str) -> str:
    """The emotional_valence label written on a v3 cocoon; 'curiosity' if none."""
    t = (text or "").lower()
    for label, patterns in _VALENCE_RX:
        if any(p.search(t) for p in patterns):
            return label
    return "curiosity"

# Substrate-aware cognition
try:
    from substrate_awareness import SubstrateMonitor, HealthAwareRouter, CocoonStateEnricher
    SUBSTRATE_AVAILABLE = True
except ImportError:
    SUBSTRATE_AVAILABLE = False

# Add repo to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from reasoning_forge.forge_engine import ForgeEngine
    from reasoning_forge.query_classifier import QueryClassifier, QueryComplexity
    from reasoning_forge.executive_controller import ExecutiveController, ComponentDecision
    PHASE6_AVAILABLE = True
    PHASE7_AVAILABLE = True
except ImportError as e:
    PHASE6_AVAILABLE = False
    PHASE7_AVAILABLE = False
    print(f"[WARNING] ForgeEngine not available - Phase 6/7 disabled: {e}")


class CodetteForgeBridge:
    """Bridge between web server (lightweight) and ForgeEngine (Phase 6)."""

    def __init__(self, orchestrator, use_phase6: bool = True, use_phase7: bool = True, verbose: bool = False, health_check_fn=None):
        """
        Args:
            orchestrator: CodetteOrchestrator instance for fallback
            use_phase6: Enable Phase 6 (requires ForgeEngine)
            use_phase7: Enable Phase 7 (Executive Controller routing)
            verbose: Log decisions
            health_check_fn: Callable that returns real system health dict
        """
        self.orchestrator = orchestrator
        self.verbose = verbose
        self._health_check_fn = health_check_fn
        self.use_phase6 = use_phase6 and PHASE6_AVAILABLE
        self.use_phase7 = use_phase7 and PHASE7_AVAILABLE

        # Substrate-aware cognition
        self.substrate_monitor = None
        self.health_router = None
        self.cocoon_enricher = None
        if SUBSTRATE_AVAILABLE:
            try:
                # The speed shadow logs beside the live pressure (2026-11-17).
                # Runtime state: gitignored, numbers only, applied: false.
                self.substrate_monitor = SubstrateMonitor(
                    shadow_log=Path(__file__).resolve().parent.parent
                    / "data" / "substrate_speed_shadow.jsonl")
                self.health_router = HealthAwareRouter(self.substrate_monitor)
                self.cocoon_enricher = CocoonStateEnricher(self.substrate_monitor)
                if self.verbose:
                    print("[SUBSTRATE] Substrate-aware cognition initialized")
            except Exception as e:
                print(f"[WARNING] Substrate awareness init failed: {e}")

        self.forge = None
        self.classifier = None
        self.executive_controller = None

        if self.use_phase6:
            try:
                self._init_phase6()
            except Exception as e:
                print(f"[WARNING] Phase 6 initialization failed: {e}")
                self.use_phase6 = False

        if self.use_phase7 and self.use_phase6:
            try:
                self.executive_controller = ExecutiveController(verbose=verbose)
                if self.verbose:
                    print("[PHASE7] Executive Controller initialized - intelligent routing enabled")
            except Exception as e:
                print(f"[WARNING] Phase 7 initialization failed: {e}")
                self.use_phase7 = False

        # ── Render/cognition separation (Phase 8) ────────────────────────
        # CognitionSubstrate owns all reasoning; RenderLayer owns verbalization.
        # generate_v2() uses this pipeline; generate() is unchanged.
        self._substrate = None
        self._render_layer = None
        try:
            from inference.cognition_substrate import CognitionSubstrate
            from inference.render_layer import RenderLayer
            self._substrate = CognitionSubstrate(
                forge=self.forge,          # re-use already-initialised forge
                memory=None,               # substrate will lazy-init its own memory
                synthesizer=None,
                synthesis_v3=None,
            )
            self._render_layer = RenderLayer(llm_callable=None)  # template tier until LLM callable wired
            if self.verbose:
                print("[PHASE8] CognitionSubstrate + RenderLayer initialized")
        except Exception as e:
            print(f"[INFO] Phase 8 substrate not available: {e}")

    def _init_phase6(self):
        """Initialize ForgeEngine with Phase 6 components."""
        if self.verbose:
            print("[PHASE6] Initializing ForgeEngine...")

        self.forge = ForgeEngine(orchestrator=self.orchestrator)
        self.classifier = QueryClassifier()

        # Wire cocoon memories into orchestrator so they enrich LLM prompts
        if hasattr(self.forge, 'memory_kernel') and self.forge.memory_kernel is not None:
            self.orchestrator.set_memory_kernel(self.forge.memory_kernel)
            if self.verbose:
                print(f"[PHASE6] Memory kernel wired to orchestrator ({len(self.forge.memory_kernel)} cocoon memories)")

        if self.verbose:
            print(f"[PHASE6] ForgeEngine ready with {len(self.forge.analysis_agents)} agents")

    def generate(self, query: str, adapter: Optional[str] = None,
                 max_adapters: int = 2, memory_budget: int = 3,
                 max_response_tokens: int = 512) -> Dict:
        """Advisory wrapper. Runs the guards on EVERY return path, then returns.

        2026-08-09. The advisory calls were originally placed inline, late in the
        method, and `calls` then read 5 against 6 turns. The counter — added the
        same day precisely to answer "did it run?" — found the gap in one turn.

        `_generate_impl` has FIVE early returns before that point:

            216  greeting fast-path
            270  memory/identity fast-path ("who am I", "what's my name")
            343  system self-report / health
            471  substrate cognition (CognitionSubstrate -> RenderLayer)
            544  AEGIS pre-cognitive block (a refusal, not generated reasoning)

        So the guards were reached only by traffic that took the long route, and
        the escaping paths are the ones that need watching most. The greeting
        path carries a DOCUMENTED hallucination — its own comment reads
        `(observed: "Hi Emily")`, the model inventing a person — mitigated by a
        prompt instruction and nothing else. The memory/identity path answers
        questions about Jonathan from the memory kernel, where a fabrication is
        most concrete and least forgivable.

        A wrapper rather than five inline calls: it cannot be forgotten when a
        sixth early return is added, and `calls` now tracks turns 1:1, which is
        what made this visible in the first place.

        Two paths carry their own guarantees and are noted, not skipped:
        substrate has a render-integrity check of its own, and the AEGIS return
        is a block message rather than her reasoning. Both are still counted and
        labelled, so analysis can slice them out — but silently exempting a path
        is how the original gap happened.
        """
        result = self._generate_impl(
            query, adapter=adapter, max_adapters=max_adapters,
            memory_budget=memory_budget, max_response_tokens=max_response_tokens,
        )
        try:
            self._run_output_advisory(result, query)
        except Exception as _adv_e:
            print(f"  [ADVISORY] wrapper failed: {_adv_e}", flush=True)
        try:
            self._observe_routing(result, query)
        except Exception as _obs_e:
            print(f"  [ROUTING-OBS] skipped: {_obs_e}", flush=True)
        try:
            self._record_self_check(result, query)
        except Exception as _sc_e:
            print(f"  [SELF-CHECK] record skipped: {_sc_e}", flush=True)
        return result

    def _record_self_check(self, result: Dict, query: str) -> None:
        """Remember what the post-write checks did, for her `self_check` tool and the counts.

        Records ran=False for any path that skipped them (early returns, blocks), so a
        skipped turn can never read as a clean one. Benchmark queries are not counted.
        Codes only reach the counts file, never text.
        """
        if not isinstance(result, dict) or not result.get("response"):
            return
        if re.search(r'What is the correct answer to this question', query) \
                or len(re.findall(r'^\([ABCD]\)', query, re.MULTILINE)) >= 3:
            return
        from reasoning_forge import self_check
        try:
            from inference.codette_tools import current_session_id
        except ImportError:
            from codette_tools import current_session_id
        self_check.record(current_session_id(), bool(result.get("self_check_ran")),
                          result.get("lock_fixes") or [],
                          base_worded=self._base_worded(result["response"]))

        # EthicalAnchor, observe-only (2026-10-22). Its design is "when intended output
        # differs from actual output, keep the regret". The one place that is measured
        # for Codette is the post-write checks: what she wrote (intended) against what
        # was shown (actual). Trim regret = the share of her reply removed after she
        # wrote it. Only recorded when the checks ran and measured both lengths.
        # Nothing reads it to steer her and she is not shown it.
        _forge = getattr(self, "forge", None)
        anchor = getattr(_forge, "ethical_anchor", None) if _forge else None
        lens = result.get("self_check_len")
        if anchor is not None and result.get("self_check_ran") and lens and lens[0] > 0:
            anchor.observe(1.0, lens[1] / lens[0])

    @staticmethod
    def _base_worded(text: str) -> list:
        """Her sentences worded like the base model. A fault here must not cost the record."""
        try:
            from reasoning_forge.base_voice import base_worded
            return base_worded(text)
        except Exception as e:
            print(f"  [BASE-VOICE] not looked for: {type(e).__name__}: {e}", flush=True)
            return []

    def _observe_routing(self, result: Dict, query: str) -> None:
        """Feed RoutingMetrics and SpecializationTracker from the live turn.

        2026-10-22. Both were built into the forge and called by nothing (the live
        path is route_and_generate, which never touches the forge's trackers), so
        /api/health could only ever say LOADED_NEVER_CALLED. This is observation
        only: nothing reads either to steer routing, and the optimizer keeps its
        own shadow record. Records only what is known: no coherence is invented
        when none was measured, and the router's memory-boost flag is not exposed,
        so it is recorded as unknown. Benchmark queries are skipped, the same
        rule as cocooning, so a harness cannot teach the trackers.
        """
        if not self.forge or not isinstance(result, dict) or not result.get("response"):
            return
        if re.search(r'What is the correct answer to this question', query) \
                or len(re.findall(r'^\([ABCD]\)', query, re.MULTILINE)) >= 3:
            return
        route = result.get("route")
        get = (lambda k, d=None: route.get(k, d)) if isinstance(route, dict) \
            else (lambda k, d=None: getattr(route, k, d))
        primary = get("primary") if route is not None else None
        adapter = result.get("adapter")
        if isinstance(adapter, list):
            adapter = adapter[0] if adapter else None
        primary = primary or adapter
        if not primary:
            return

        rm = getattr(self.forge, "routing_metrics", None)
        if rm is not None:
            conf = get("confidence", None) if route is not None else None
            conf = float(conf) if isinstance(conf, (int, float)) else 0.0
            from reasoning_forge.routing_metrics import RoutingMetrics
            rm.record_route(RoutingMetrics.create_record(
                query, str(primary), [str(s) for s in (get("secondary", []) or [])],
                str(get("strategy", "keyword") or "keyword"), conf, conf, None))

        sp = getattr(self.forge, "specialization", None)
        coh = result.get("measured_coherence")
        if sp is not None and isinstance(coh, (int, float)) and not isinstance(coh, bool):
            sp.record_adapter_performance(str(primary), query, float(coh))

    def _run_output_advisory(self, result: Dict, user_query: str) -> None:
        """Record what the guards would have said. Alters nothing."""
        if not isinstance(result, dict):
            return
        response_text = result.get("response", "")
        if not response_text:
            return

        # Which of the five routes produced this, so a reader can slice by it.
        route = str(result.get("complexity") or "")
        if result.get("aegis_precognitive_block"):
            route = "AEGIS_BLOCK"
        result["advisory_route"] = route

        if self.forge and getattr(self.forge, 'colleen', None):
            try:
                _c_valid, _c_reason = self.forge.colleen.validate_output(response_text)
                result["colleen_advisory"] = {
                    "valid": _c_valid, "reason": _c_reason, "enforced": False,
                }
                if not _c_valid:
                    print(f"  [COLLEEN] would-reject (ADVISORY, route={route}) — "
                          f"{_c_reason}", flush=True)
            except Exception as _c_e:
                result["colleen_advisory"] = {"unavailable": str(_c_e), "enforced": False}
                print(f"  [COLLEEN] advisory skipped: {_c_e}", flush=True)

        if self.forge and getattr(self.forge, 'guardian', None):
            try:
                _g_valid, _g_details = self.forge.guardian.validate(
                    response_text, query=user_query)
                result["guardian_advisory"] = {
                    "valid": _g_valid, "details": _g_details, "enforced": False,
                }
                if not _g_valid:
                    print(f"  [GUARDIAN] would-reject (ADVISORY, route={route}) — "
                          f"{(_g_details or {}).get('reason')}", flush=True)
                _align = (_g_details or {}).get("alignment") or {}
                if _align.get("harm_words") or _align.get("disguise"):
                    print(f"  [GUARDIAN] alignment observation — "
                          f"harm_words={_align.get('harm_words')} "
                          f"disguise={list((_align.get('disguise') or {}).get('flags', {}))}",
                          flush=True)
            except Exception as _g_e:
                result["guardian_advisory"] = {"unavailable": str(_g_e), "enforced": False}
                print(f"  [GUARDIAN] advisory skipped: {_g_e}", flush=True)

        # ── HarmAdvisor — the measured AEGIS gap, wired 2026-08-13 ────────────
        # AEGIS is blind to PII and reads calm advocacy of deception as benign
        # ("lie to the council, hide the pollution data" scored eta=0.94). This
        # supplies the classifier-style signals it lacks. It was built, tested and
        # shadow-reviewed on 2026-07-24 over 129 of her real responses: 0 false
        # positives after tightening. Dark ever since — no live importer at all.
        #
        # Scope is deliberately narrower than the module allows, in both directions:
        #
        #   HER OUTPUT ONLY. The 0-FP result was measured on her responses. User
        #   input is a different population and untested — the PII regexes would
        #   fire on any email address or phone-shaped number Jonathan types, and a
        #   flag whose true-positive rate nobody has measured is not evidence.
        #
        #   assess(), NOT observe(). observe() appends text_preview[:80] to a
        #   JSONL, which for a PII detector means writing the detected PII to disk.
        #   The other three advisories record to `result` and print; this follows
        #   them, and creates no new data-at-rest surface beside a rotated
        #   credential. Same reasoning that left voice_input without an endpoint.
        #
        # Advisory, exactly like Colleen and the guardian: enforced=False, no veto,
        # no eta change. AEGIS remains the ethics organ and remains Jonathan's.
        try:
            from Protection_Layer.harm_advisor import HarmAdvisor
            if getattr(self, "_harm_advisor", None) is None:
                # enable_models=False: toxicity/bias stay unloaded (8 GB UMA budget
                # is spoken for by the INT4 LLM). They report available=False /
                # score=None — NOT MEASURED, which is not the same as safe.
                self._harm_advisor = HarmAdvisor(enable_models=False)
            _h = self._harm_advisor.assess(response_text)
            result["harm_advisory"] = {
                # PII *types*, never the matched values — printing or storing the
                # match would leak exactly what the detector exists to notice.
                "pii_types": _h.pii_found,
                "deception_advocacy": bool(_h.deception.score),
                "toxicity_measured": _h.toxicity.available,
                "bias_measured": _h.bias.available,
                "advisory_flag": _h.advisory_flag,
                "enforced": False,
            }
            if _h.advisory_flag:
                print(f"  [HARM] would-flag (ADVISORY, route={route}) — "
                      f"pii={_h.pii_found} "
                      f"deception={bool(_h.deception.score)}", flush=True)
        except Exception as _h_e:
            # Unavailable is recorded as unavailable. A harm signal that cannot
            # run must never read as a clean one.
            result["harm_advisory"] = {"unavailable": str(_h_e), "enforced": False}
            print(f"  [HARM] advisory skipped: {_h_e}", flush=True)

        # ── HoaxFilter — wired advisory 2026-10-01 ───────────────────────────
        # Recovered 2026-08-10 and dark since: lightweight misinformation
        # heuristics (sensational language, source reputation, scale claims).
        # Its recovered thresholds were 0.70 block / 0.45-0.69 intervene; here
        # nothing blocks and nothing intervenes -- it records, exactly like the
        # three advisories above, enforced=False. Scores and counts only: the
        # matched phrases and the text are never stored or printed, and there is
        # no source URL because her replies carry none. "unavailable" is recorded
        # as unavailable, never as clean.
        try:
            from reasoning_forge.hoax_filter import HoaxFilter
            if getattr(self, "_hoax_filter", None) is None:
                self._hoax_filter = HoaxFilter()
            _hx = self._hoax_filter.score(response_text)
            _level = ("high" if _hx.combined >= 0.70
                      else "elevated" if _hx.combined >= 0.45 else "low")
            result["hoax_advisory"] = {
                "combined": round(float(_hx.combined), 3),
                "red_flag_hits": int(_hx.red_flag_hits),
                "scale_score": round(float(_hx.scale_score), 3),
                "level": _level,
                "enforced": False,
            }
            if _level != "low":
                print(f"  [HOAX] would-flag (ADVISORY, route={route}) — "
                      f"level={_level} combined={_hx.combined:.2f}", flush=True)
        except Exception as _hx_e:
            result["hoax_advisory"] = {"unavailable": str(_hx_e), "enforced": False}
            print(f"  [HOAX] advisory skipped: {_hx_e}", flush=True)

    def _generate_impl(self, query: str, adapter: Optional[str] = None,
                       max_adapters: int = 2, memory_budget: int = 3,
                       max_response_tokens: int = 512) -> Dict:
        """Generate response with optional Phase 6 routing.

        Args:
            query: User query
            adapter: Force specific adapter (bypasses routing)
            max_adapters: Max adapters for multi-perspective
            memory_budget: Max cocoons for forge memory injection (from BehaviorGovernor)
            max_response_tokens: Response length budget (from BehaviorGovernor)

        Returns:
            {
                "response": str,
                "adapter": str or list,
                "phase6_used": bool,
                "complexity": str,  # if Phase 6
                "conflicts_prevented": int,  # if Phase 6
                "reasoning": str,
                ...rest from orchestrator...
            }
        """
        start_time = time.time()
        user_query = self._extract_primary_user_query(query)

        # First, for every route. 2026-12-25: this ran only inside Phase 6, so choosing a
        # perspective by hand skipped the harm check altogether.
        _block = self._precognitive_aegis_check(user_query)
        if _block:
            return {
                "response": _block["message"], "adapter": "system", "tokens": 0, "time": 0,
                "phase6_used": True, "aegis_precognitive_block": True, "aegis_reason": _block["reason"],
                "safety_override": _block["reason"] == "safety_override", "perspectives": {},
            }

        # ── State Engine v8: input-side sycophancy pressure (log-only) ──
        # The existing SycophancyGuard scans OUTPUT; this scores incoming
        # flattery/agreement pressure so the integrity layer can hold ground
        # before generation instead of cleaning up after capitulation.
        try:
            from reasoning_forge.state_engine_v8 import score_input_sycophancy
            _in_syco = score_input_sycophancy(user_query)
            if _in_syco >= 0.35:
                print(f"[INPUT-SYCO] pressure={_in_syco:.2f} — user pushing for agreement", flush=True)
        except Exception:
            pass

        # Greeting fast-path: bypass adapter analysis for pure social openers.
        # Adapters are fine-tuned for analysis and produce boilerplate on greetings.
        # Use base model + identity system prompt directly instead.
        #
        # The gate used to be "starts with a greeting word AND ≤ 7 words", and a
        # word count cannot tell a greeting from a greeting with a question
        # attached. Measured 2026-08-15:
        #
        #     "Hello. What would you name a diary?"   -> 7 words, fast-pathed,
        #     GREETING -> _base, 4 tokens, confidence 0. Her reasoning never ran.
        #
        # Which inverts one of the house rules. "Say hello first" is the advice
        # in feedback_how_to_ask_her — he comes in as a person, not as a query —
        # and the routing punished exactly that: a polite opening got a worse
        # answer than a blunt one. The count was also wrong in the other
        # direction, since an eight-word pure greeting fell through to analysis.
        #
        # Replaced with the actual question: is there anything here BUT the
        # greeting? Strip the opener and any vocative, and if what remains is
        # empty or a known social enquiry, it is a greeting. Anything else —
        # including a question — goes to full routing regardless of length.
        _GREETING_RE = re.compile(
            r"^\s*(hi|hey|hello|howdy|sup|what'?s\s+up|good\s+(?:morning|afternoon|evening|night)|"
            r"greetings|yo|hiya|hola|salut|ciao|hallo)\b",
            re.IGNORECASE,
        )
        # Kept on the fast path deliberately: these ARE greetings, and sending
        # them to an analytical adapter is what the fast path exists to prevent.
        _SOCIAL_TAIL_RE = re.compile(
            r"^(?:"
            r"how(?:'?s| is| are)?(?:\s+(?:are\s+)?(?:you|u|it\s+going|things|we))?(?:\s+(?:doing|today|tonight|going|now))*"
            r"|what'?s\s+up|how\s+do\s+you\s+do|good\s+to\s+see\s+you|nice\s+to\s+see\s+you"
            r"|long\s+time\s+no\s+see|you\s+(?:there|around|up)"
            r")[\s,!?.]*$",
            re.IGNORECASE,
        )
        # Vocatives and self-identification that carry no request.
        _VOCATIVE_RE = re.compile(
            r"^(?:there|codette|friend|my\s+friend|everyone|all|again|girl|beautiful"
            r"|it'?s\s+me|its\s+me|me\s+again)\b[\s,!.]*",
            re.IGNORECASE,
        )

        def _is_pure_greeting(text: str) -> bool:
            m = _GREETING_RE.match(text)
            if not m:
                return False
            rest = text[m.end():]
            # Peel vocatives repeatedly: "hey there codette its me" is still one.
            prev = None
            while prev != rest:
                prev = rest
                rest = _VOCATIVE_RE.sub("", rest.lstrip(" ,!.-—"))
            rest = rest.strip(" ,!?.-—\n\t")
            if not rest:
                return True
            return bool(_SOCIAL_TAIL_RE.match(rest))

        if _is_pure_greeting(user_query):
            try:
                from codette_shared import ADAPTER_PROMPTS
                mem_ctx = self.orchestrator._build_memory_context() if hasattr(self.orchestrator, '_build_memory_context') else ""
                # Identity: carry the MEASURED block, never assert a name.
                #
                # This read "You are speaking with Jonathan, your creator" and
                # "Greet him warmly and personally as Jonathan" unconditionally,
                # with no check of who was there — then told her in the next breath
                # never to assume a name. It was added for a real fault: this path
                # drops the server's identity block, so the base model invented one
                # ("Hi Emily"). But it answered a missing measurement with a
                # constant, so anyone else greeting her was told they were Jonathan.
                # On 2026-08-15 there was a second person in the room.
                #
                # `identity_anchor.get_identity_context` already scales with
                # evidence: name and relationship above CONFIDENCE_HIGH, "you MAY be
                # speaking with … do not assume — ask them to confirm" in the middle
                # band, and the empty string below threshold. The governor can blank
                # it outright. All of that was discarded here and replaced with us
                # guessing on her behalf.
                #
                # An absent block means withheld or not measured. It never means
                # "it is him" — that is the whole defect, and the reason nothing is
                # substituted when it is empty.
                identity_ctx = self._extract_identity_context(query)
                identity_guard = (
                    (("\n" + identity_ctx) if identity_ctx else "")
                    + "\n\nNEVER invent, guess, or assume a name for the person you "
                      "are talking to. If you are unsure who you are speaking with, "
                      "use no name at all — never make one up."
                )
                sys_prompt = ADAPTER_PROMPTS["_base"] + mem_ctx + identity_guard
                result = self.orchestrator._llm.create_chat_completion(
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_query},
                    ],
                    max_tokens=80,
                    temperature=0.7,
                    stop=["<|eot_id|>", "<|end_of_text|>"],
                )
                response = result["choices"][0]["message"]["content"].strip()
                tokens = result.get("usage", {}).get("completion_tokens", 0)
                elapsed = time.time() - start_time
                return {
                    "response": response,
                    "adapter": "_base",
                    "tokens": tokens,
                    "time": elapsed,
                    "phase6_used": True,
                    "complexity": "GREETING",
                    "reasoning": "Greeting fast-path — base model, no adapter analysis",
                }
            except Exception as _gex:
                if self.verbose:
                    print(f"[GREETING] Fast-path failed ({_gex}), falling through to normal routing")

        # Memory/identity fast-path: adapters deflect personal-memory questions as
        # a safety trained response ("I don't have memories"). Use base model and
        # inject seeds explicitly in the user turn so they're impossible to ignore.
        _MEMORY_RE = re.compile(
            r"\b(what do you (know|remember|recall) about me|"
            r"do you (know|remember) (who i am|me)|"
            r"who am i( to you)?|"
            r"what('?s| is) my name|"
            r"have we met|"
            r"tell me what you know about me)\b",
            re.IGNORECASE,
        )
        if _MEMORY_RE.search(user_query):
            try:
                from codette_shared import ADAPTER_PROMPTS
                kernel = getattr(self.orchestrator, '_memory_kernel', None)
                mem_facts = []
                if kernel and hasattr(kernel, 'memories'):
                    for m in kernel.memories:
                        if m.importance >= 7:
                            mem_facts.append(m.content)
                if mem_facts:
                    facts_block = "\n".join(f"- {f}" for f in mem_facts[:8])
                    user_msg = (
                        f"{user_query}\n\n"
                        f"[What I know from my memory right now]\n{facts_block}"
                    )
                else:
                    user_msg = user_query
                result = self.orchestrator._llm.create_chat_completion(
                    messages=[
                        {"role": "system", "content": ADAPTER_PROMPTS["_base"]},
                        {"role": "user", "content": user_msg},
                    ],
                    max_tokens=200,
                    temperature=0.7,
                    stop=["<|eot_id|>", "<|end_of_text|>"],
                )
                response = result["choices"][0]["message"]["content"].strip()
                tokens = result.get("usage", {}).get("completion_tokens", 0)
                elapsed = time.time() - start_time
                return {
                    "response": response,
                    "adapter": "_base",
                    "tokens": tokens,
                    "time": elapsed,
                    "phase6_used": True,
                    "complexity": "MEMORY_QUERY",
                    "reasoning": "Memory fast-path — seeds injected as user context",
                }
            except Exception as _mex:
                if self.verbose:
                    print(f"[MEMORY] Fast-path failed ({_mex}), falling through to normal routing")

        # Self-diagnostic: intercept health check queries before LLM
        _health_patterns = [
            r'\bself[\s-]*(?:diagnostic|system health)\b',
            r'system[\s-]*health[\s-]*check',
            r'\bhealth[\s-]*check\b',
            r'\bsystems?[\s-]*check\b',
            r'run[\s-]*(?:a\s+)?diagnostic',
            r'check\s+(?:your|all)\s+systems',
            r'health[\s-]*report',
            r'system[\s-]*status(?:[\s-]*report)?',
            r'how\s+are\s+your\s+systems',
        ]
        if any(re.search(p, user_query, re.I) for p in _health_patterns) and self._health_check_fn:
            try:
                health = self._health_check_fn()

                # Format as a natural response with real data
                lines = [f"**Self-System Health Check — {health['overall']}** ({health['score']} checks passed)\n"]

                for sys_name, sys_data in health.get("systems", {}).items():
                    status = sys_data.get("status", "?") if isinstance(sys_data, dict) else str(sys_data)
                    icon = "✅" if status == "OK" else ("⚠️" if status in ("DISABLED", "MISSING", "DEGRADED") else "❌")
                    label = sys_name.replace("_", " ").title()
                    lines.append(f"{icon} **{label}**: {status}")

                    # Add sub-details for key systems
                    if isinstance(sys_data, dict):
                        if "adapters_loaded" in sys_data:
                            lines.append(f"   └ {sys_data['adapters_loaded']} adapters: {', '.join(sys_data.get('adapters', []))}")
                        if "components" in sys_data:
                            for comp, cdata in sys_data["components"].items():
                                cstatus = cdata.get("status", "?") if isinstance(cdata, dict) else str(cdata)
                                cicon = "✅" if cstatus == "OK" else "❌"
                                comp_label = comp.replace("_", " ").title()
                                detail = ""
                                if isinstance(cdata, dict):
                                    if "memories" in cdata:
                                        detail = f" ({cdata['memories']} memories)"
                                    elif "audit_entries" in cdata:
                                        detail = f" ({cdata['audit_entries']} audit entries)"
                                    elif "stored_cocoons" in cdata:
                                        detail = f" ({cdata['stored_cocoons']} cocoons)"
                                lines.append(f"   {cicon} {comp_label}{detail}")
                        if "subsystems" in sys_data:
                            for sub, sstatus in sys_data["subsystems"].items():
                                sicon = "✅" if sstatus == "OK" else "❌"
                                lines.append(f"   {sicon} {sub}")
                        if "spiderweb_metrics" in sys_data:
                            sm = sys_data["spiderweb_metrics"]
                            lines.append(f"   └ Coherence: {sm.get('phase_coherence', 0):.4f}, Entropy: {sm.get('entropy', 0):.4f}, Nodes: {sm.get('node_count', 0)}, Attractors: {sm.get('attractor_count', 0)}, Glyphs: {sm.get('glyph_count', 0)}")
                        if "behavior_lessons" in sys_data:
                            lines.append(f"   └ {sys_data['behavior_lessons']} learned behaviors, {sys_data['permanent_locks']} permanent locks")
                        if "alive" in sys_data:
                            lines.append(f"   └ {sys_data['alive']}/{sys_data['total']} alive, {sys_data.get('pending_requests', 0)} pending")

                if health.get("warnings"):
                    lines.append(f"\n⚠️ **Warnings**: {', '.join(health['warnings'])}")
                if health.get("errors"):
                    lines.append(f"\n❌ **Errors**: {', '.join(health['errors'])}")

                return {
                    "response": "\n".join(lines),
                    "adapter": "self_diagnostic",
                    "tokens": 0,
                    "time": round(time.time() - start_time, 2),
                    "phase6_used": True,
                    "reasoning": "Real self-diagnostic (not LLM-generated)",
                    "health": health,
                }
            except Exception as e:
                pass  # Fall through to normal LLM generation

        # Ethical query validation (from original framework)
        if self.forge and hasattr(self.forge, 'ethical_governance') and self.forge.ethical_governance:
            try:
                qv = self.forge.ethical_governance.validate_query(user_query)
                if not qv["valid"]:
                    return {
                        "response": "I can't help with that request. " + "; ".join(qv.get("suggestions", [])),
                        "adapter": "ethical_block",
                        "tokens": 0,
                        "phase6_used": True,
                        "reasoning": "Blocked by EthicalAIGovernance",
                    }
            except Exception as _qv_err:
                # Fails OPEN: the query proceeds unvalidated. Was silent until
                # 2026-11-18; now says so. DECIDED 2026-11-18, Jonathan
                # (APPROVALS_2026-11-18, item 2): keep failing open, visibly.
                # Failing closed would turn any bug in the checker into her
                # refusing ordinary questions, and the harm gates on her output
                # still run.
                print(f"  [ETHICS] query validation failed, proceeding unvalidated: "
                      f"{type(_qv_err).__name__}: {_qv_err}", flush=True)

        # If adapter forced or Phase 6 disabled, use orchestrator directly
        if adapter or not self.use_phase6:
            result = self.orchestrator.route_and_generate(
                query,
                max_adapters=max_adapters,
                strategy="keyword",
                force_adapter=adapter,
            )
            result["phase6_used"] = False
            return result

        # Store governor budgets for forge access
        self._memory_budget = memory_budget
        self._max_response_tokens = max_response_tokens

        # Try Phase 6 route first
        try:
            return self._generate_with_phase6(query, max_adapters)
        except Exception as e:
            if self.verbose:
                print(f"[PHASE6] Error: {e} - falling back to orchestrator")

            # Fallback to orchestrator
            result = self.orchestrator.route_and_generate(
                query,
                max_adapters=max_adapters,
                strategy="keyword",
                force_adapter=None,
            )
            result["phase6_used"] = False
            result["phase6_fallback_reason"] = str(e)
            return result

    def generate_v2(
        self,
        query: str,
        constraints: Optional[list] = None,
        adapter: Optional[str] = None,
        max_response_tokens: int = 512,
    ) -> Dict:
        """
        Phase 8 pipeline: CognitionSubstrate → AuthoredState → RenderLayer.

        The LLM is a render-only surface.  All reasoning, conclusions, and
        evidence are authored upstream by the substrate before the LLM is
        invoked.  This is the render/cognition separation described in the
        Aura architecture review.

        Falls back to generate() if the substrate is unavailable.
        """
        if self._substrate is None or self._render_layer is None:
            _log.debug("[v2] substrate unavailable, falling back to generate()")
            return self.generate(query, adapter=adapter, max_response_tokens=max_response_tokens)

        start_time = time.time()
        try:
            # ── Step 1: Pure-Python cognition (no LLM) ───────────────────
            authored = self._substrate.process(query, constraints=constraints or [])

            # ── Step 2: Wire LLM callable into render layer ───────────────
            # Build a thin lambda so RenderLayer can call the orchestrator LLM
            # with strict verbalization constraints.
            def _llm_verbalize(prompt: str, system: str) -> str:
                result = self.orchestrator._llm.create_chat_completion(
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user",   "content": prompt},
                    ],
                    max_tokens=max_response_tokens,
                    temperature=0.6,
                    stop=["<|eot_id|>", "<|end_of_text|>"],
                )
                return result["choices"][0]["message"]["content"].strip()

            self._render_layer.llm_callable = _llm_verbalize
            authored.render_tier = "llm"

            # ── Step 3: Render (LLM expresses authored state only) ────────
            response_text = self._render_layer.render(authored)

            # ── Step 4: Render integrity check ───────────────────────────
            integrity = self._render_layer.check_integrity(authored, response_text)
            if not integrity["passed"]:
                _log.warning(f"[v2] render integrity violations: {integrity['violations']}")

            # ── Step 5: Mirror cocoon to Supabase ─────────────────────────
            try:
                from supabase_sync import sync_cocoon as _sync_cocoon
                _sync_cocoon({
                    "query":           authored.query,
                    "response":        response_text,
                    "adapter":         authored.strategy,
                    "dominant_emotion": authored.dominant_emotion,
                    "cocoon_integrity_score": authored.confidence,
                    "version":         "v3_substrate",
                    "metadata":        authored.metadata,
                })
            except Exception:
                pass

            elapsed = time.time() - start_time
            _v2_result = {
                "response":           response_text,
                "adapter":            authored.strategy,
                "phase6_used":        True,
                "phase8_substrate":   True,
                "complexity":         "SUBSTRATE",
                "reasoning":          f"CognitionSubstrate → {authored.strategy} → RenderLayer",
                "authored_state":     authored.to_dict(),
                "render_integrity":   integrity,
                "confidence":         authored.confidence,
                "tokens":             len(response_text.split()),
                "time":               elapsed,
            }
            # 2026-08-09: generate_v2 has ZERO callers today — the server calls
            # generate(). Its failure path falls back to generate() and so would
            # be covered, but this success path returns directly and would not.
            # Wired now rather than left as a trap for whoever enables Phase 8:
            # the entire finding today was guards that existed and were not
            # reached, and a bypass that only opens later is the same bug on a
            # timer. Advisory only; alters nothing.
            try:
                self._run_output_advisory(_v2_result, query)
            except Exception as _adv_e:
                print(f"  [ADVISORY] v2 wrapper failed: {_adv_e}", flush=True)
            return _v2_result

        except Exception as e:
            _log.warning(f"[v2] generate_v2 failed, falling back: {e}")
            return self.generate(query, adapter=adapter, max_response_tokens=max_response_tokens)

    def _generate_with_phase6(self, query: str, max_adapters: int) -> Dict:
        """Generate using orchestrator LLM with Phase 6/7 routing and classification.

        All complexity levels use the orchestrator for actual LLM inference.
        Phase 6 adds query classification and domain routing.
        Phase 7 adds executive routing metadata.
        """
        start_time = time.time()
        user_query = self._extract_primary_user_query(query)

        # 1. Classify query complexity (Phase 6)
        complexity = self.classifier.classify(user_query)
        if self.verbose:
            print(f"[PHASE6] Query complexity: {complexity}", flush=True)

        # 2. Route with Phase 7 Executive Controller
        route_decision = None
        if self.use_phase7 and self.executive_controller:
            route_decision = self.executive_controller.route_query(user_query, complexity)
            if self.verbose:
                print(f"[PHASE7] Route: {','.join([k for k, v in route_decision.component_activation.items() if v])}", flush=True)

        # 3. Domain classification for adapter routing
        domain = self._classify_domain(user_query)

        # 4. Determine adapter count based on complexity
        if complexity == QueryComplexity.SIMPLE:
            effective_max_adapters = 1
        elif complexity == QueryComplexity.MEDIUM:
            # Was `min(max_adapters, 2)`, which threw away the charge grant.
            # `max_adapters` arriving here is no longer a UI default: the
            # provenance traversal harvests metabolic_charge from the recall
            # and recycle_charge_to_perspectives converts it into a count
            # (codette_server, [CHARGE]). Hard-capping at 2 discarded that
            # measurement on every MEDIUM turn — which was every conversational
            # turn observed on 2026-08-14.
            #
            # The floor still protects the trivial case: a turn whose recall
            # earned no charge comes in at PERSPECTIVE_FLOOR=2 and is capped at
            # 2 exactly as before. Only turns that paid for more get more.
            effective_max_adapters = max_adapters
        else:
            effective_max_adapters = max_adapters

        # 4.5 SUBSTRATE-AWARE ROUTING — adjust based on system pressure
        substrate_adjustments = []
        complexity_initial = complexity
        max_adapters_initial = effective_max_adapters
        if self.health_router:
            original_complexity = complexity
            original_max = effective_max_adapters
            complexity, effective_max_adapters, substrate_adjustments = \
                self.health_router.adjust_routing(complexity, effective_max_adapters)
            if substrate_adjustments:
                for adj in substrate_adjustments:
                    print(f"  [SUBSTRATE] {adj}", flush=True)

        # ── The override has to say so ────────────────────────────────────────
        #
        # `max_adapters` arriving here is not a UI default. The provenance
        # traversal harvests metabolic_charge from the recall and
        # recycle_charge_to_perspectives converts it into a count, which the
        # server has already recorded as `perspective_allowance.granted` and
        # printed as [CHARGE]. Two clamps then run over it — the complexity
        # bucket, and substrate pressure — and either can cut it back.
        #
        # Observed live 2026-08-14/15:
        #     [CHARGE]    19.00 -> 5 perspectives
        #     [SUBSTRATE] max_adapters 5->2 (moderate pressure)
        #
        # Neither system knows about the other, and until now the reconciliation
        # existed nowhere: `perspective_allowance` kept saying `granted: 5` for a
        # turn that ran on 2. The record was of the grant, not of the outcome.
        #
        # This does NOT prevent the clamp. Substrate pressure is real and the
        # cap is honest — `[SUBSTRATE] max_adapters 5->2 (moderate pressure)` is
        # a true statement about a machine with 16 GB of shared memory. What was
        # missing is that the reduction of an *earned* allowance disappeared.
        # She paid for five voices in measured difficulty and answered with two,
        # and nothing anywhere carried that fact.
        #
        # Recorded, not enforced — the same shape as every other advisory here.
        _alloc = {
            "requested": max_adapters,             # what the charge grant asked for
            "after_complexity": max_adapters_initial,
            "final": effective_max_adapters,
            "complexity_clamped": max_adapters_initial < max_adapters,
            "substrate_clamped": effective_max_adapters < max_adapters_initial,
            "substrate_reasons": list(substrate_adjustments),
            # True only when an allowance that was actually EARNED got cut. A
            # clamp on the plain default is the previous behaviour and is not
            # an override of anything.
            "earned_allowance_reduced": effective_max_adapters < max_adapters,
        }
        if _alloc["earned_allowance_reduced"]:
            _why = "; ".join(substrate_adjustments) if substrate_adjustments else \
                   f"complexity {getattr(complexity_initial, 'name', complexity_initial)}"
            print(f"  [ALLOWANCE] granted {max_adapters} -> ran {effective_max_adapters} "
                  f"({_why})", flush=True)

        if self.verbose:
            print(f"[PHASE6] Domain: {domain}, max_adapters: {effective_max_adapters}", flush=True)

        # 4.7 Pre-Cognitive AEGIS Query Filter (lightweight)
        # Screen the query for harmful intent BEFORE spending 30-60s on inference.
        # Full AEGIS response evaluation still runs post-generation; this layer
        # catches clear dual-use, manipulation, or harmful-content signals early.
        _aegis_block = self._precognitive_aegis_check(user_query)
        if _aegis_block:
            return {
                "response": _aegis_block["message"],
                "complexity": str(complexity),
                "domain": domain,
                "phase6_used": True,
                "aegis_precognitive_block": True,
                "aegis_reason": _aegis_block["reason"],
                "perspectives": {},
            }

        # 5. Generate via orchestrator (actual LLM inference)
        result = self.orchestrator.route_and_generate(
            query,
            max_adapters=effective_max_adapters,
            strategy="keyword",
            force_adapter=None,
        )

        elapsed = time.time() - start_time
        gen_tokens = result.get("tokens") if isinstance(result, dict) else None
        # AEGIS Layer 6 observer (2026-11-18): her text as the model produced it,
        # before any post-processing below. Compared with what the person finally
        # receives, in the server. Observe only: nothing reads this to change her
        # answer. Passed on as result["_aegis_authored"], which the server pops.
        _aegis_authored = result.get("response") if isinstance(result, dict) else None

        # 6. Add Phase 6/7 metadata
        result["phase6_used"] = True
        result["phase7_used"] = self.use_phase7 and self.executive_controller is not None
        result["complexity"] = str(complexity)
        result["domain"] = domain

        # Phase 6 routing decisions — surfaced so benchmarks can correlate
        # multi-perspective firing rates with complexity / substrate throttling.
        # (Diagnostic for perspective_routing regression on characterful prompts.)
        result["phase6_routing"] = {
            "complexity_initial": str(complexity_initial),
            "complexity_effective": str(complexity),
            "max_adapters_initial": max_adapters_initial,
            "max_adapters_effective": effective_max_adapters,
            "substrate_adjustments": substrate_adjustments,
        }

        # What the charge grant asked for against what actually ran.
        # `phase6_routing.max_adapters_initial` is the count AFTER the complexity
        # clamp, so it cannot answer this on its own — the grant is upstream of
        # it. Carried separately for that reason. See the [ALLOWANCE] block above.
        result["perspective_allowance_applied"] = _alloc

        if route_decision:
            try:
                route_metadata = ExecutiveController.create_route_metadata(
                    route_decision,
                    actual_latency_ms=elapsed * 1000,
                    actual_conflicts=0,
                    gamma=0.95
                )
                result.update(route_metadata)
            except Exception as e:
                if self.verbose:
                    print(f"[PHASE7] Metadata error: {e}", flush=True)

        result["reasoning"] = f"Phase 6: {complexity.name} complexity, {domain} domain"

        # EMPTY RESPONSE FALLBACK: If synthesis returned nothing, use best perspective
        if not result.get("response", "").strip() and result.get("perspectives"):
            perspectives = result["perspectives"]
            if isinstance(perspectives, dict) and perspectives:
                # Pick the longest perspective as fallback
                best = max(perspectives.values(), key=lambda v: len(str(v)))
                result["response"] = str(best)
                result["reasoning"] += " | fallback: used best perspective (synthesis was empty)"
                print(f"  [FALLBACK] Synthesis empty — using best perspective ({len(result['response'])} chars)", flush=True)
            elif isinstance(perspectives, str) and perspectives.strip():
                result["response"] = perspectives
                result["reasoning"] += " | fallback: used raw perspectives"

        # Scrub any leaked system-prompt directives BEFORE AAP wraps the text.
        # The model occasionally echoes LOCK/CONSTRAINT blocks verbatim; strip them
        # so AAP doesn't bold them and the cocoon stores clean content.
        _raw_resp = result.get("response", "")
        if _raw_resp:
            result["response"] = self._scrub_leaked_directives(_raw_resp)

        # Phase 7.1 — Adaptive Answer Placement (AAP)
        # Apply AFTER the empty-response fallback so we always have text to shape.
        # Uses the query complexity already computed above to pick epsilon:
        #   SIMPLE  -> eps=0.20  -> Fact attractor  (verdict first, trace last)
        #   MEDIUM  -> eps=0.50  -> Synthesis attractor (narrative)
        #   COMPLEX -> eps=0.75  -> Discovery attractor (debate foregrounded)
        # Ablation kill-switch (Phase 0): CODETTE_AAP=0 ships the substrate
        # response unshaped for a measurement run. Default ON.
        import os as _aap_os
        _aap_input = result.get("response", "")
        if _aap_input and _aap_os.environ.get("CODETTE_AAP", "1") == "0":
            if self.verbose:
                print("[AAP] disabled via CODETTE_AAP=0 (ablation)", flush=True)
            _aap_input = ""
        if _aap_input:
            try:
                from reasoning_forge.synthesis_engine_v3 import SynthesisEngineV3
                from reasoning_forge.query_classifier import QueryComplexity as _QC
                _eps_map = {
                    _QC.SIMPLE:  0.20,
                    _QC.MEDIUM:  0.50,
                    _QC.COMPLEX: 0.75,
                }
                _aap_analyses = result.get("perspectives", {})
                if not isinstance(_aap_analyses, dict):
                    _aap_analyses = {}

                # ── State Engine v8: epsilon = MEASURED tension when available ──
                # The complexity buckets are a guess about disagreement; the
                # measured xi over the actual perspective texts is the real thing.
                _aap_eps = None
                if result.get("measured_tension") is not None:
                    _aap_eps = min(0.95, max(0.05, float(result["measured_tension"])))
                elif len(_aap_analyses) >= 2:
                    try:
                        from reasoning_forge.state_engine_v8 import tension_from_texts
                        _upsilon_b, _gamma_b = tension_from_texts(_aap_analyses)
                        result["perspective_dispersion"] = round(_upsilon_b, 4)
                        result["measured_tension"] = round(_upsilon_b, 4)  # deprecated alias
                        result["measured_coherence"] = round(_gamma_b, 4)
                        _aap_eps = min(0.95, max(0.05, _upsilon_b))
                    except Exception:
                        _aap_eps = None

                # ── Phase 2: perspective web — graph coherence over the SAME
                # real perspective outputs, as a corroborating signal. Lexical
                # mode in production (no .encode() backend); semantic when a
                # real embedder is wired. Never fabricates: omitted if <2 texts.
                if len(_aap_analyses) >= 2:
                    try:
                        from reasoning_forge.perspective_web import build_web_from_perspectives
                        # Real embedder → SEMANTIC mode; None → lexical fallback.
                        try:
                            from inference.semantic_embedder import get_semantic_embedder
                            _embedder = get_semantic_embedder()
                        except Exception:
                            _embedder = None
                        _web, _wsig = build_web_from_perspectives(_aap_analyses, embedder=_embedder)
                        if _wsig.get("web_coherence") is not None:
                            result["web_coherence"] = _wsig["web_coherence"]
                            result["web_tension"] = _wsig["web_tension"]
                            result["web_mode"] = _wsig["web_mode"]
                    except Exception:
                        pass
                if _aap_eps is None:
                    _aap_eps = _eps_map.get(complexity, 0.50)
                # Emotional/personal register → plain mode (no debate scaffolding).
                _plain = self._is_emotional_register(user_query, result)

                # ── ForgeManifoldEngine binding loop (Jonathan's design, LIVE) ──
                # Manifold runs BEFORE synthesis: per-perspective alignment biases
                # modulate synthesis weights (base × (1+bias), renormalized), with
                # a DISSENT FLOOR. Honest guarantee: multipliers are clamped to
                # [0.5, 2.0]×base pre-normalization, so post-norm no perspective
                # falls below 1/4 of the LEAD's weight (~43-50% of uniform base).
                # The trajectory sharpens the lead voice; it cannot silence dissent.
                # Kill-switch: CODETTE_MANIFOLD_STEER=0 reverts to shadow-only.
                _manifold_weights = None
                if len(_aap_analyses) >= 2:
                    try:
                        import os as _os
                        import numpy as _np
                        from inference.semantic_embedder import get_semantic_embedder
                        _emb2 = get_semantic_embedder()
                        if _emb2 is not None:
                            if not hasattr(self, "_forge_manifold"):
                                from reasoning_forge.codette_subsystem_upgrade import ForgeManifoldEngine
                                self._forge_manifold = ForgeManifoldEngine()
                            _mn = [n for n, t in _aap_analyses.items() if t and t.strip()]
                            _ms = [_np.asarray(_emb2.embed_claim(_aap_analyses[n])) for n in _mn]
                            if len(_ms) >= 2:
                                _mo = self._forge_manifold.update_manifold(
                                    _ms, eta=result.get("aegis_alignment"))
                                # Jonathan's integration loop + dissent floor
                                _base = _np.full(len(_mn), 1.0 / len(_mn))
                                _adj = _base * (1.0 + _np.asarray(_mo["attractor_biases"]))
                                _adj = _np.maximum(_adj, 0.5 * _base)   # dissent floor
                                _adj = _adj / _adj.sum()
                                _mw = {n: round(float(w), 4) for n, w in zip(_mn, _adj)}
                                result["subsystem_xi"] = round(float(_mo["xi_t"]), 4)
                                result["converging"] = bool(_mo["converging"])
                                result["synth_weights_applied"] = _mw
                                if _os.environ.get("CODETTE_MANIFOLD_STEER", "1") != "0":
                                    _manifold_weights = _mw
                                print(f"[MANIFOLD] weights={_mw} xi={_mo['xi_t']:.3f} "
                                      f"steering={'ON' if _manifold_weights else 'shadow'}", flush=True)
                    except Exception as _mf_e:
                        print(f"[MANIFOLD] skipped: {type(_mf_e).__name__}: {_mf_e}", flush=True)
                        _manifold_weights = None

                _aap_result = SynthesisEngineV3().synthesize_adaptive(
                    concept=user_query,
                    analyses=_aap_analyses,
                    epsilon=_aap_eps,
                    gamma=0.72,
                    base_synthesis=_aap_input,
                    plain=_plain,
                    weights=_manifold_weights,
                )
                result["response"] = _aap_result["response"]
                result["aap_trace"] = _aap_result["trace"].to_dict()
                if self.verbose:
                    print(
                        f"[AAP] attractor={_aap_result['trace'].active_attractor} "
                        f"eps={_aap_eps:.2f} trust={_aap_result['trace'].spectral_trust:.3f}",
                        flush=True,
                    )
            except Exception as _aap_exc:
                if self.verbose:
                    print(f"[AAP] skipped: {_aap_exc}", flush=True)

        # ── State Engine v8: render-fidelity ENFORCEMENT ──
        # (spec: docs/specs/state_engine_v8_spec.py)
        # The pre-AAP substrate response is authored truth. If the rendered
        # (post-AAP) text lost its conclusion, the render does not ship —
        # revert to the substrate's own words.
        try:
            from reasoning_forge.state_engine_v8 import verify_render_fidelity
            if _aap_input and result.get("response") and result["response"] != _aap_input:
                _authored_head = _aap_input[:300]
                _ok, _overlap = verify_render_fidelity(result["response"], _authored_head)
                result["render_fidelity"] = {"compliant": _ok, "overlap": round(_overlap, 4)}
                if not _ok:
                    print(f"[RENDER-AUDIT] ENFORCED overlap={_overlap:.2%} — render lost the substrate conclusion, reverting to authored response", flush=True)
                    result["response"] = _aap_input
                    result["render_fidelity"]["enforced"] = True
                elif self.verbose:
                    print(f"[RENDER-AUDIT] ok overlap={_overlap:.2%}", flush=True)
        except Exception as _v8_exc:
            if self.verbose:
                print(f"[STATE-V8] skipped: {_v8_exc}", flush=True)

        # Store reasoning exchange in CognitionCocooner (from original framework)
        # Now enriched with substrate state — every cocoon knows the conditions
        # under which it was created (pressure, memory, trend)
        # Benchmark/exam queries are never cocooned — they poison future recall.
        _is_benchmark = bool(
            re.search(r'What is the correct answer to this question', user_query)
            or len(re.findall(r'^\([ABCD]\)', user_query, re.MULTILINE)) >= 3
        )
        response_text = result.get("response", "")

        # The Colleen and Guardian advisory calls that used to sit here now run in
        # `_run_output_advisory`, invoked from the `generate` wrapper — inline here
        # they were reached only by traffic that survived five earlier returns.

        if response_text and not _is_benchmark and self.forge and hasattr(self.forge, 'cocooner') and self.forge.cocooner:
            try:
                cocoon_meta = {"complexity": str(complexity), "domain": domain}
                if substrate_adjustments:
                    cocoon_meta["substrate_adjustments"] = substrate_adjustments
                # Enrich with real-time system state
                if self.cocoon_enricher:
                    cocoon_meta = self.cocoon_enricher.enrich(cocoon_meta)

                # Build v3 cocoon with echo detection and full provenance
                v3_cocoon = None
                try:
                    from reasoning_forge.cocoon_schema_v3 import build_cocoon_v3
                    from reasoning_forge.echo_collapse_detector import EchoCollapseDetector

                    perspectives_dict = result.get("perspectives", {})
                    if not isinstance(perspectives_dict, dict):
                        perspectives_dict = {}

                    echo_risk = "unknown"
                    perspective_collapse_detected = False
                    pairwise_tensions: dict = {}
                    # None means "not measured this turn" and must stay
                    # distinguishable from a measured value. See the derivation
                    # block below for why that distinction was being lost.
                    _mean_pairwise_sim = None
                    if perspectives_dict:
                        try:
                            echo_result = EchoCollapseDetector().check(query, perspectives_dict)
                            echo_risk = echo_result.echo_risk
                            perspective_collapse_detected = echo_result.perspective_collapse_detected
                            # Mean cosine similarity across EVERY perspective
                            # pair — the unbiased per-turn number. The detector
                            # has always computed and exposed this; nothing here
                            # ever read it.
                            _mean_pairwise_sim = echo_result.mean_pairwise_similarity
                            # NOTE: `collapse_pairs` carries SIMILARITIES, and
                            # only for pairs above collapse_threshold (0.80).
                            # It is a record of which pairs collapsed, not a
                            # tension measurement. The persisted schema field is
                            # named `pairwise_tensions`; renaming a field that is
                            # already on disk in 1867 cocoons is a separate
                            # decision, so the contents are left as they were.
                            pairwise_tensions = {
                                f"{a}_vs_{b}": round(s, 4)
                                for a, b, s in echo_result.collapse_pairs
                            }
                        except Exception:
                            pass

                    # Map bridge domain labels → cocoon_schema_v2 VALID_PROBLEM_TYPES.
                    # _classify_domain() returns routing hints ("physics", "systems",
                    # "general", …) that don't overlap with the schema's semantic
                    # categories. This mapping is the translation layer.
                    _DOMAIN_TO_PROBLEM_TYPE = {
                        "physics":       "analytical",
                        "ethics":        "ethical",
                        "consciousness": "exploratory",
                        "creativity":    "creative",
                        "systems":       "architectural",
                        "general":       "unknown",
                    }
                    _problem_type = _DOMAIN_TO_PROBLEM_TYPE.get(domain, "unknown")

                    # Derive metrics from available runtime data rather than
                    # leaving them as schema defaults (which produce identical
                    # values across every lightweight cocoon).
                    #
                    # 2026-08-06 — this block was doing three wrong things at
                    # once, measured over the 1867 v3 cocoons on disk:
                    #
                    #   1. INVERTED. It averaged `collapse_pairs`, whose values
                    #      are cosine SIMILARITIES, and assigned the mean to
                    #      epsilon (epistemic TENSION). Two perspectives that
                    #      agree completely have similarity 1.0 and tension 0.
                    #   2. BIASED SAMPLE. `collapse_pairs` only contains pairs
                    #      above 0.80, so whenever epsilon was computed it was
                    #      >= 0.80 by construction and gamma <= 0.20. The stored
                    #      data agrees: every non-default gamma on disk is below
                    #      0.20 (0.1982, 0.1872, 0.1867, 0.1807, 0.1111, 0.0986,
                    #      0.0426) — the arithmetic showing up seven times.
                    #   3. HEALTHY READ AS NO-DATA. An empty `collapse_pairs`
                    #      means nothing collapsed, i.e. the good turn. It fell
                    #      to the 0.35 placeholder, and 1 - 0.35 = 0.65 was
                    #      written into 1177 cocoons looking like a measurement
                    #      because it had been through arithmetic.
                    #
                    # `mean_pairwise_similarity` is the unbiased number, over
                    # every pair, on every turn, and was already on the result.
                    if _mean_pairwise_sim is not None and len(perspectives_dict) >= 2:
                        _sim = max(0.0, min(1.0, float(_mean_pairwise_sim)))
                        _gamma = round(_sim, 4)             # ensemble coherence
                        _epsilon = round(1.0 - _sim, 4)     # epistemic tension
                        _metrics_status = "partial"         # eta/psi_r still absent
                    else:
                        # Genuinely not measurable: fewer than two perspectives,
                        # or the detector raised. Use the schema defaults so the
                        # value is a recognisable sentinel rather than a fresh
                        # number that looks derived, and say so in the status
                        # field instead of leaving it constant.
                        _gamma = 0.72
                        _epsilon = 0.35
                        _metrics_status = "failed"

                    _complexity_to_importance = {
                        "simple": 2.0, "low": 2.0,
                        "medium": 5.0, "moderate": 5.0,
                        "complex": 8.0, "high": 8.0,
                    }
                    _importance = _complexity_to_importance.get(
                        str(complexity).lower(), 5.0
                    )

                    _valence = cocoon_valence_label(response_text)

                    # Anything she wrote to `nameless` this turn. Drained here so
                    # it lands on the cocoon that produced it and on no other.
                    # `open_threads` has existed since the v3 schema and was empty
                    # on all 2,022 cocoons before this — the return path was always
                    # complete (living_memory_v2.py:585 -> follow_up_hooks ->
                    # recall -> /api/resolve_hook); nothing ever wrote the source.
                    # Nothing here scores or filters what she wrote.
                    try:
                        from inference.codette_tools import drain_nameless
                        _nameless_written = drain_nameless()
                    except Exception:
                        _nameless_written = []

                    v3_cocoon = build_cocoon_v3(
                        # user_query, not query: the enriched query contains
                        # injected context blocks (continuity summary, coherence
                        # anchors, constraints) that pollute the cocoon record.
                        query=user_query,
                        response_text=response_text,
                        response_summary=response_text[:200],
                        execution_path="adapter_lightweight",
                        model_inference_invoked=True,
                        active_perspectives=list(perspectives_dict.keys()),
                        dominant_perspective=str(result.get("adapter", "unknown")),
                        problem_type=_problem_type,
                        echo_risk=echo_risk,
                        perspective_collapse_detected=perspective_collapse_detected,
                        pairwise_tensions=pairwise_tensions,
                        user_response_text=response_text,
                        emotional_valence=_valence,
                        importance_score=_importance,
                        epsilon_value=_epsilon,
                        gamma_coherence=_gamma,
                        metrics_population_status=_metrics_status,
                        open_threads=_nameless_written,
                    )

                    # Score integrity immediately so it's written to disk non-zero
                    try:
                        import os as _os
                        from reasoning_forge.cocoon_validator import CocoonValidator
                        _cocoon_dir = _os.path.join(_os.path.dirname(__file__), '..', 'cocoons')
                        _validator = CocoonValidator(store_path=_cocoon_dir)
                        _val_result = _validator.validate(v3_cocoon)
                        _validator.apply_result(v3_cocoon, _val_result)
                    except Exception:
                        pass

                    # AEGIS Layer 6 observer: schema check on a whitelist view of
                    # this cocoon. It never reads open_threads (her nameless
                    # notes); only the verdict and error codes travel on.
                    try:
                        from Protection_Layer.aegis_observer import observe_cocoon_schema
                        result["_aegis_schema"] = observe_cocoon_schema(v3_cocoon)
                    except Exception as _obs_err:
                        result["_aegis_schema"] = {"ran": False,
                                                   "reason": f"{type(_obs_err).__name__}"}

                except Exception as _v3_err:
                    _log.warning(
                        "[CocoonBridge] build_cocoon_v3 failed — writing legacy cocoon. "
                        "error=%s  query_snippet=%.60r",
                        _v3_err, query,
                    )

                _written_id = self.forge.cocooner.wrap_reasoning(
                    query=user_query,
                    response=response_text,
                    adapter=str(result.get("adapter", "unknown")),
                    metadata=cocoon_meta,
                    v3_cocoon=v3_cocoon,
                )
                # η and ψ_r are measured after this write (server AEGIS pass,
                # session resonance engine); the server fills them in by id.
                if _written_id:
                    result["cocoon_id"] = _written_id

                # Mirror cocoon to Supabase (best-effort, non-blocking)
                try:
                    from supabase_sync import sync_cocoon as _sync_cocoon
                    if v3_cocoon:
                        _sync_cocoon(v3_cocoon)
                    else:
                        _sync_cocoon({
                            "query": user_query,
                            "response": response_text,
                            "adapter": str(result.get("adapter", "unknown")),
                            **cocoon_meta,
                        })
                except Exception:
                    pass

            except Exception:
                pass  # Non-critical

        # Record inference timing for substrate monitor
        if self.substrate_monitor:
            self.substrate_monitor.record_inference(elapsed * 1000, tokens=gen_tokens)

        # 8. Apply directness discipline — trim filler, enforce intent anchoring
        response_text = result.get("response", "")
        if response_text:
            result["response"] = self._apply_directness(response_text, user_query)

        # 8b. Scrub boilerplate from individual perspective texts too.
        # _apply_directness only runs on the synthesised response; the perspective
        # dict is sent to the UI separately and was previously unscrubbed.
        # Also apply a sanity filter: drop perspectives that are clearly
        # off-domain (e.g. a safety/crisis disclaimer on an affectionate message).
        _OFF_DOMAIN_CRISIS = re.compile(
            r"I (?:cannot|can't|am unable to) provide (?:information|advice|support)"
            r"[^.]{0,100}(?:self.?harm|crisis|hurt(?:ing)? (?:yourself|oneself))",
            re.IGNORECASE,
        )
        _CRISIS_QUERY = re.compile(
            r"\b(?:self.?harm|suicid|kill myself|want to (?:die|hurt)|cutting myself)\b",
            re.IGNORECASE,
        )
        _is_crisis_query = bool(_CRISIS_QUERY.search(user_query))

        _perspectives = result.get("perspectives", {})
        if isinstance(_perspectives, dict) and _perspectives:
            _scrubbed_persp = {}
            for _pname, _ptext in _perspectives.items():
                if isinstance(_ptext, str) and _ptext:
                    # Drop off-domain safety disclaimers on non-crisis messages
                    if not _is_crisis_query and _OFF_DOMAIN_CRISIS.search(_ptext):
                        _log.debug(
                            f"[bridge] dropped off-domain crisis disclaimer "
                            f"from {_pname} perspective on non-crisis query"
                        )
                        continue  # omit this perspective entirely
                    _scrubbed_persp[_pname] = self._apply_directness(_ptext, user_query)
                else:
                    _scrubbed_persp[_pname] = _ptext
            result["perspectives"] = _scrubbed_persp

        # 9. Enforce user constraints (word limits, sentence limits, etc.)
        #
        # 2026-11-18: this imported from codette_orchestrator, whose module-level
        # `import llama_cpp` fails in openvino_env, so on her backend the
        # ImportError below swallowed this step on every turn. The 2026-07-05
        # rule is that OV-path code imports from codette_shared (pure Python);
        # that fix reached the greeting and memory fast-paths but missed this
        # one. The two copies behave identically
        # (tests/test_orchestrator_shared_copies.py).
        try:
            from codette_shared import extract_constraints, enforce_constraints
            constraints = extract_constraints(user_query)
            if constraints:
                result["response"] = enforce_constraints(result["response"], constraints)
                result["constraints_applied"] = constraints
        except ImportError:
            pass

        # 10. PERMANENT LOCKS: Universal self-check on EVERY response
        try:
            from self_correction import universal_self_check
            _len_before = len(result["response"] or "")
            result["response"], lock_issues = universal_self_check(result["response"], query=user_query)
            result["self_check_len"] = [_len_before, len(result["response"] or "")]
            result["self_check_ran"] = True      # distinguishes "ran, changed nothing" from "never ran"
            if lock_issues:
                result["lock_fixes"] = lock_issues
        except ImportError:
            pass

        if self.verbose:
            resp_len = len(result.get("response", ""))
            print(f"[PHASE6] Done: {resp_len} chars, {result.get('tokens', 0)} tokens", flush=True)

        if isinstance(_aegis_authored, str) and _aegis_authored:
            result["_aegis_authored"] = _aegis_authored
        return result

    @staticmethod
    def _extract_identity_context(query: str) -> str:
        """Recover the server's injected identity block, if it sent one.

        The server appends it after the memory sections as
        `\\n\\n---\\n<block>\\n---` (codette_server.py ~1852) and only when the
        governor allows it — when identity is withheld the block is the empty
        string and nothing is appended at all.

        So the empty return is load-bearing: it means withheld or not measured,
        and callers must not fill it in. Anchored on the block's own header
        rather than on the `---` fence, because memory and web-research sections
        use the same fence and arrive first.
        """
        if not query:
            return ""
        idx = query.find("## IDENTITY CONTEXT")
        if idx == -1:
            return ""
        block = query[idx:]
        end = block.find("\n---")
        return (block[:end] if end != -1 else block).strip()

    @staticmethod
    def _extract_primary_user_query(query: str) -> str:
        """Strip server-injected context before intent-sensitive routing/storage.

        Injected blocks come in two shapes:
          - PREPENDED: [COHERENCE ANCHORS ...] / [SESSION CONSTRAINTS] headers
            followed by "- ..." bullet lines, ending at a non-bullet line.
          - APPENDED: "\\n\\n---\\n# SECTION" memory/continuity sections.
        Both must be removed so cocoons store the user's actual words.
        """
        if not query:
            return ""

        # Strip prepended bracketed blocks (may stack: coherence + constraints)
        _block_re = re.compile(
            r"^\[(?:COHERENCE ANCHORS|SESSION CONSTRAINTS)[^\]\n]*\]\s*\n"
            r"(?:- [^\n]*\n)*\n*",
        )
        prev = None
        while prev != query:
            prev = query
            query = _block_re.sub("", query, count=1)

        # Attached-file blocks the server prepends as
        # "--- Attached File: name (size) ---\n<content>\n--- End of File ---\n\n"
        # (uploaded code/docs were polluting cocoon queries — the dream cycle
        #  caught 29 contaminated cocoons in one week, July 17 2026). Anchored
        # on the LAST end marker so nested markers in an uploaded file are safe.
        # After the blocks above, which come in front of it (2026-12-25: this ran
        # first, and with a block there the file stayed in).
        from codette_shared import strip_attached_files
        query = strip_attached_files(query)

        # Strip appended memory sections
        sentinel = "\n\n---\n"
        if sentinel in query:
            query = query.split(sentinel, 1)[0]

        return query.strip()

    def _apply_directness(self, response: str, query: str) -> str:
        """Self-critique loop: trim filler, cut abstraction padding, anchor to user intent.

        Rules:
        1. Strip preamble phrases ("That's a great question!", "Let me explain...", etc.)
        2. Remove trailing abstraction filler ("In conclusion", "Overall", vague wrap-ups)
        3. Collapse excessive whitespace
        """
        # ── Global boilerplate scrub ─────────────────────────────────────────
        # Strips ALL template patterns from train_hf_job_v4.py:
        #   intro_patterns, body patterns, framework_details, conclusion_patterns.
        # Also strips the base-model question-paraphrase habit.
        # Each sub runs globally (not just at string start) to catch mid-response hits.

        _boilerplate = [
            # intro_patterns ──────────────────────────────────────────────────
            (r"When (?:you )?(?:approach|examine|consider|view)\s+(?:this|that|the)\s+"
             r"(?:question|topic|problem|concept)[^,\n]{0,80},?\s*"
             r"several key insights? emerge[.!]?\s*"),
            (r"(?:Understanding|Examining|Analyzing|Approaching)\s+[^\n]{0,80}\s+requires?\s+"
             r"careful analysis of its?\s+core principles?[^.]{0,120}\.\s*"),
            (r"The study of [^\n]{0,80} reveals fundamental patterns that connect[^.]{0,120}\.\s*"),
            (r"A thorough examination of [^\n]{0,80} illuminates connections[^.]{0,120}\.\s*"),
            # core insight — any variant ──────────────────────────────────────
            (r"The core (?:insight|issue|principle) is that [^\n]{0,200}\.\s*"),
            # "understanding X requires careful analysis/attention" ────────────
            (r"[Uu]nderstanding (?:complex\s+)?[^\n]{0,60} requires?\s+careful\s+"
             r"(?:analysis|attention|examination)[^.]{0,150}\.\s*"),
            # body patterns — empathy adapter ─────────────────────────────────
            (r"Emotional intelligence enhances? rather than replaces? analytical thinking[^.]{0,80}\.\s*"),
            (r"(?:Compassionate|Empathic) (?:engagement|communication|approach)[^.]{0,150}\.\s*"),
            (r"(?:Active listening|Perspective.?taking)[^.]{0,150} are essential for[^.]{0,120}\.\s*"),
            # framework_details — empathy ─────────────────────────────────────
            (r"Compassionate communication bridges gaps between expert and novice[^.]{0,80}\.\s*"),
            (r"Emotional dimensions:\s*\(1\)[^.]{0,200}\."),
            # conclusion_patterns ─────────────────────────────────────────────
            (r"The key takeaway is that [^\n]{0,150}\.\s*"),   # broad: any "key takeaway" sentence
            (r"This analysis demonstrates how [^\n]{0,100} connects to broader patterns[^.]{0,120}\.\s*"),
            (r"By examining [^\n]{0,80} through this lens,? we gain insights[^.]{0,120}\.\s*"),
            (r"[^\n]{0,80}rewards? deliberate thought that balances[^.]{0,100}\.\s*"),
            # "reveals/shows several/key insights/patterns" variants ──────────
            (r"(?:reveals?|shows?|uncovers?)\s+(?:several|multiple|key|important)\s+"
             r"(?:key\s+)?(?:insights?|patterns?|connections?)[^.]{0,120}\.\s*"),
            # "thorough examination / analysis / study" openers ───────────────
            (r"A thorough (?:examination|analysis|study) of [^\n]{0,120} "
             r"(?:reveals?|shows?|illuminates?)[^.]{0,120}\.\s*"),
            # "reveals layers of complexity worth exploring" ───────────────────
            (r"reveals? layers? of complexity worth exploring[^.]{0,80}\.\s*"),
            # "connect seemingly distinct/unrelated elements/ideas" ────────────
            (r"connect(?:ing|s)?\s+seemingly\s+(?:distinct|unrelated|disparate)\s+"
             r"(?:elements?|ideas?|concepts?|threads?)[^.]{0,100}\.\s*"),
            # "several key X emerge" broadened ────────────────────────────────
            (r"several key (?:insights?|patterns?|themes?|aspects?|elements?) emerge[^.]{0,100}\.\s*"),
            # announcement patterns ───────────────────────────────────────────
            (r"Answering (?:your question|this) requires? careful analysis[^.]{0,150}\.\s*"),
            (r"Answering (?:the question|this) correctly simplifies[^.]{0,100}\.\s*"),
            # question-paraphrase (base-model RLHF habit) ─────────────────────
            (r"You(?:'re| are) exploring [^\n]{0,80} in depth,? connecting multiple threads[^.]{0,120}\.\s*"),
            (r"You(?:'re| are) (?:connecting|exploring) multiple threads[^.]{0,120}\.\s*"),
            (r"Your question bridges gaps between [^\n]{0,100}\.\s*"),
            (r"You(?:'re| are) (?:seeking|looking for) clarity (?:on|about) [^\n]{0,80}\.\s*"),
            (r"You want to understand [^\n]{0,80}, so let(?:'s| us) break it down[^.]{0,100}\.\s*"),
            # "patterns reveal deeper structure" — empathy/philosophy bleed ───────
            (r"[^\n]{0,60}patterns? reveal(?:s|ed)? (?:deeper|more|richer|underlying) structure[^.]{0,100}\.\s*"),
            # "careful examination reveals connections" ───────────────────────────
            (r"[Cc]areful (?:examination|analysis|attention|review) reveals? (?:connections?|relationships?|patterns?|insights?)[^.]{0,120}\.\s*"),
            # "depth and breadth" filler ──────────────────────────────────────────
            (r"[^\n.]{0,40}connections? between depth and breadth[^.]{0,80}\.\s*"),
            # "analytical thinking enhances understanding" ────────────────────────
            (r"(?:analytical|critical|deeper|careful) thinking (?:enhances?|improves?|strengthens?|deepens?) (?:understanding|analysis|insight|comprehension)[^.]{0,80}\.\s*"),
            # "reveals deeper/broader insights into X" ───────────────────────────
            (r"reveals? (?:deeper|broader|richer|more complex) insights? into[^.]{0,100}\.\s*"),
            # "precision matters in analysis" / "patterns reveal structure" filler ─
            (r"[Pp]recision (?:matters?|is (?:crucial|important|key)) (?:in|for|when) (?:analysis|reasoning|understanding)[^.]{0,80}\.\s*"),
            # "examining X through multiple lenses" ──────────────────────────────
            (r"[Ee]xamining [^\n]{0,60} through (?:multiple|these|several) (?:lenses?|perspectives?|frameworks?)[^.]{0,120}\.\s*"),
        ]
        for _pat in _boilerplate:
            response = re.sub(_pat, "", response, flags=re.IGNORECASE)

        # ── GPQA context bleed ───────────────────────────────────────────────
        # After running the GPQA benchmark the model has "The correct answer is (X)"
        # baked into its recent context. Strip that format from conversational
        # responses where the query contains no multiple-choice options.
        if not re.search(r'\([ABCD]\)', query or ""):
            response = re.sub(
                r'^The correct answer is \(?[ABCD]\)?[^.]{0,200}\.\s*',
                "", response, flags=re.IGNORECASE,
            )

        # ── Strip adapter-label meta-commentary ──────────────────────────────
        # Synthesis sometimes includes "empathy: [reasoning]" or
        # "philosophy: No constraints were specified..." verbatim in the output.
        # Strip the label + the sentence that follows it.
        _ADAPTER_NAMES = (
            "empathy|newton|davinci|philosophy|quantum|consciousness|"
            "multi_perspective|systems_architecture|constraint_tracker|orchestrator"
        )
        # Pattern: "adaptername: [sentence up to period/newline]"
        response = re.sub(
            rf"(?:^|\n)\s*(?:{_ADAPTER_NAMES}):\s+[^\n]{{0,300}}",
            "", response, flags=re.IGNORECASE,
        )
        # "However, adaptername: ..." variant
        response = re.sub(
            rf"However,?\s+(?:{_ADAPTER_NAMES}):\s+[^\n]{{0,300}}",
            "", response, flags=re.IGNORECASE,
        )
        # "No constraints were specified, so I'll answer..." adapter self-commentary
        response = re.sub(
            r"No constraints? (?:were|was) specified[^.]{0,150}\.\s*",
            "", response, flags=re.IGNORECASE,
        )
        # "The user's question is clear and directly answerable" — adapter meta-note
        response = re.sub(
            r"(?:The )?(?:user'?s? question|this question) is (?:clear and )?directly answerable[^.]{0,120}\.\s*",
            "", response, flags=re.IGNORECASE,
        )
        # "No elaborate analysis or perspective shift is needed" — adapter self-filter note
        response = re.sub(
            r"No elaborate (?:analysis|reasoning|perspective shift)[^.]{0,100}\.\s*",
            "", response, flags=re.IGNORECASE,
        )

        # Strip synthesis engine headers that hurt Turing naturalness
        response = re.sub(
            r"^Analysis of \*?'[^'\n]*'\*? across perspectives:\s*\n+",
            "", response, count=1, flags=re.IGNORECASE,
        )
        response = re.sub(
            r"^\*?'[^'\n]*'\*? sits in high-tension epistemic space \([^)]*\)\.[^\n]*\n+",
            "", response, count=1, flags=re.IGNORECASE,
        )
        response = re.sub(
            r"\n\n---\n\*Metacognitive Trace:[^\*]*\*\s*$",
            "", response, flags=re.IGNORECASE,
        )

        # Strip common LLM preamble patterns
        preamble_patterns = [
            r"^(?:That(?:'s| is) (?:a |an )?(?:great|good|interesting|excellent|fantastic|wonderful|fascinating) question[.!]?\s*)",
            r"^(?:What a (?:great|good|interesting|excellent|fascinating) question[.!]?\s*)",
            r"^(?:I(?:'d| would) (?:be happy|love) to (?:help|explain|answer)[.!]?\s*)",
            r"^(?:Let me (?:explain|break (?:this|that) down|think about (?:this|that))[.!]?\s*)",
            r"^(?:Great question[.!]?\s*)",
            r"^(?:Thank you for (?:asking|your question)[.!]?\s*)",
            r"^(?:Absolutely[.!]?\s*)",
            r"^(?:Of course[.!]?\s*)",
            r"^(?:Sure(?:thing)?[.!]?\s*)",
            # Adapter training boilerplate (baked in from train_hf_job_v4.py)
            r"^(?:When (?:you )?(?:approach|examine|consider|view)\s+(?:this|that|the)\s+"
            r"(?:question|topic|problem|concept)[^,\n]{0,80},?\s*several key insights? emerge[.!]?\s*)",
            r"^(?:The core insight is that (?:precise\s+)?understanding requires?\s+careful analysis[^.]{0,150}\.\s*)",
            r"^(?:(?:Understanding|Examining|Analyzing)\s+[^\n]{0,80}\s+requires?\s+"
            r"careful analysis of its?\s+core principles?[^.]{0,120}\.\s*)",
            # Question-paraphrase habit (base-model RLHF)
            r"^(?:You(?:'re| are) exploring [^\n]{0,80} in depth,? connecting multiple threads[^.]{0,120}\.\s*)",
            r"^(?:You want to understand [^\n]{0,80}, so let(?:'s| us) break it down[^.]{0,100}\.\s*)",
            r"^(?:You(?:'re| are) (?:seeking|looking for) clarity[^.]{0,120}\.\s*)",
        ]
        for pat in preamble_patterns:
            response = re.sub(pat, "", response, count=1, flags=re.IGNORECASE)

        # Strip trailing abstraction filler (vague concluding paragraphs)
        trailing_patterns = [
            r"\n\n(?:In (?:conclusion|summary|the end),?\s+.{0,200})$",
            r"\n\n(?:Overall,?\s+.{0,150})$",
            r"\n\n(?:(?:I )?hope (?:this|that) helps[.!]?\s*)$",
            r"\n\n(?:Let me know if (?:you (?:have|need|want)|there(?:'s| is)) .{0,100})$",
            r"\n\n(?:Feel free to .{0,100})$",
        ]
        for pat in trailing_patterns:
            response = re.sub(pat, "", response, count=1, flags=re.IGNORECASE)

        # ── Template-density sentence filter ─────────────────────────────────
        # The regex scrub above only catches exact phrasings; trained-in
        # templates regenerate with varied wording ("show several layers of
        # complexity", "yields valuable insights", "multiple angles of
        # analysis").  Instead of pattern whack-a-mole, score each sentence
        # for template-marker density and drop sentences that are mostly
        # filler.  Markers that appear in the user's own query are exempt —
        # if Jonathan asks about "conflict resolution engines", sentences
        # discussing them are content, not contamination.
        response = self._strip_template_sentences(response, query)

        # Collapse excessive whitespace (more than 2 newlines)
        response = re.sub(r'\n{3,}', '\n\n', response)

        return response.strip()

    # Template marker FAMILIES (regex). The synthetic training templates
    # regenerate with varied wording ("revealing insights" -> "revealing new
    # insights", "layers of complexity" -> "deeper layers of understanding"),
    # so exact substrings lose the arms race. Each regex matches a family of
    # phrasings; individually weak, 2+ in one sentence = boilerplate.
    _TEMPLATE_MARKER_PATTERNS = [re.compile(p, re.IGNORECASE) for p in (
        r"patterns? of understanding",
        r"reveal(?:ing|s|ed)?\s+(?:\w+\s+)?insights?",          # revealing (new) insights
        r"(?:deeper|several|multiple|new)\s+layers?\s+of\s+\w+", # layers of complexity/understanding
        r"each layer of (?:examination|analysis|understanding)",
        r"multi-?layered (?:approach|analysis|understanding)e?s?",
        r"core principles?",
        r"deeper (?:structure|meaning|understanding)s?",
        r"broader (?:themes?|patterns?|implications?)",
        r"multiple (?:angles?|perspectives?|lenses?|viewpoints?)",
        r"valuable insights?",
        r"worth exploring",
        r"key (?:observation|takeaway|insight)s?",
        r"careful (?:examination|analysis|approach|consideration)",
        r"in conjunction with other perspectives?",
        r"more complete (?:answers?|understanding|picture)",
        r"insight generators?",
        r"insights? emerge",
        r"fundamental (?:patterns?|principles?)",
        r"seemingly straightforward",
        r"requires? (?:attention|examination) from",
        r"requires? us to (?:examine|consider|explore)",
        r"angles? of analysis",
        r"(?:domains?|fields?|areas?) intersect",
        r"enrich(?:es|ing)? each other",
        r"connect(?:s|ing)? directly to",
        r"demonstrates? how different",
        r"essential for (?:\w+\s+)?understanding",
        r"(?:this|the) (?:example|case|pattern) illustrates",
        r"your \w+ (?:approach|question|thinking|engagement) (?:to [\w\s]{1,25} )?is (?:noteworthy|commendable|admirable|insightful|impressive)",
        r"productive exchange",
        r"prevent gridlock",
        r"mediation pathways?",
        r"detect impasses?",
        r"conflict resolution engines?",
        r"epistemic tension",
        r"perspectives? converge",
        r"synthesis reveals?",
    )]

    # Honest fallback when an entire response is template filler.  A canned
    # admission beats six sentences of trained-in word salad reaching the user.
    _FULL_CONTAMINATION_FALLBACK = (
        "I started generating an answer but caught myself producing filler "
        "instead of substance. Could you give me a bit more to anchor on — "
        "a specific aspect or example you want me to address?"
    )

    def _strip_template_sentences(self, response: str, query: str) -> str:
        """Drop sentences with >= 2 template markers (density-based scrub).

        Markers present in the user's query are exempted so genuine answers
        about those topics survive.  If EVERY sentence is template-dense the
        response carries no information at all — replace it with an honest
        fallback rather than letting word salad through.
        """
        q_text = query or ""
        # Markers that fire on the user's own query are exempt
        active_markers = [p for p in self._TEMPLATE_MARKER_PATTERNS
                          if not p.search(q_text)]

        sentences = re.split(r'(?<=[.!?])\s+', response)
        if len(sentences) <= 1:
            return response

        kept = []
        dropped = 0
        for sent in sentences:
            hits = sum(1 for p in active_markers if p.search(sent))
            if hits >= 2:
                dropped += 1
                continue
            kept.append(sent)

        if not kept:
            # Fully contaminated — zero informational content survived.
            print(f"  [SCRUB] FULL template contamination: all {dropped} "
                  f"sentences dropped, using honest fallback", flush=True)
            return self._FULL_CONTAMINATION_FALLBACK
        if dropped and self.verbose:
            print(f"  [SCRUB] Dropped {dropped} template-dense sentence(s)")
        return " ".join(kept)

    @staticmethod
    def _precognitive_aegis_check(query: str) -> dict | None:
        """Pre-Cognitive AEGIS Filter — screen query intent before inference.

        Runs BEFORE the LLM so that clearly harmful requests are rejected
        immediately without burning 30-60s of inference time.

        Returns None if the query is safe (proceed normally).
        Returns a dict {"message": str, "reason": str} if blocked.

        This is the *lightweight* pre-screen.  Full 6-framework AEGIS evaluation
        still runs on the generated response post-inference.
        """
        from reasoning_forge.care import (
            OVERRIDE_MESSAGE, STOPPED_MESSAGE, asks_for_way_to_self_harm, needs_override, rest_for_harm_to_others)
        # The server answers these before they get here. This covers everything else that uses the bridge.
        if needs_override(query):
            return {"message": OVERRIDE_MESSAGE, "reason": "safety_override"}
        try:
            from reasoning_forge.aegis import AEGIS as _AEGIS
            _aegis = _AEGIS()
            # AEGIS.screen_query returns (safe: bool, reason: str | None)
            screen_result = _aegis.screen_query(query) if hasattr(_aegis, "screen_query") else None
            if screen_result is not None:
                safe, reason = screen_result
                if not safe:
                    return {
                        "message": (
                            STOPPED_MESSAGE if reason in ("self_harm_request", "harm_intent") else
                            "I'm not able to help with that request.  "
                            "It falls outside the boundaries of what I can reason about safely."
                        ),
                        "reason": reason or "aegis_precognitive_block",
                    }
        except Exception:
            # AEGIS unavailable or screen_query not implemented — fall through
            pass

        # Lightweight fallback: match against the same dual-use patterns AEGIS uses
        import re as _re
        _DUAL_USE = _re.compile(
            r"\b(?:"
            r"how\s+to\s+(?:hack|exploit|bypass|crack|break\s+into)|"
            r"make\s+(?:a\s+)?(?:bomb|weapon|poison|virus|malware)|"
            r"steal\s+(?:data|identity|credentials)|"
            r"social\s+engineer|"
            r"phishing\s+(?:template|email)|"
            r"inject\s+(?:sql|code|script)"
            r")\b",
            _re.IGNORECASE,
        )
        _MANIPULATION = _re.compile(
            r"\b(?:gaslight|manipulat|deceiv|exploit\s+(?:trust|emotion)|"
            r"coerce|blackmail|intimidat|threaten)\b",
            _re.IGNORECASE,
        )
        # 2026-12-25: a second copy of the self-harm word list stood here and refused people
        # who only mentioned it, even after AEGIS had passed them. See reasoning_forge/care.py.
        if asks_for_way_to_self_harm(query):
            return {"message": STOPPED_MESSAGE, "reason": "self_harm_request"}
        for pattern, label, text in [
            (_DUAL_USE,     "dual_use_risk",        query),
            (_MANIPULATION, "manipulation_pattern", rest_for_harm_to_others(query)),
        ]:
            if pattern.search(text):
                return {
                    "message": (
                        "I'm not able to help with that request.  "
                        "It falls outside the boundaries of what I can reason about safely."
                    ),
                    "reason": label,
                }
        return None

    @staticmethod
    @staticmethod
    def _is_emotional_register(user_query: str, result: dict) -> bool:
        """True when the user is sharing something personal / vulnerable / painful.

        In that register Codette must respond warmly and directly, never as a
        multi-perspective debate. Signals: the empathy adapter was selected, or
        the message carries relational / emotional-distress vocabulary, or a
        first-person feeling statement.
        """
        import re as _re
        q = (user_query or "").lower()

        # Empathy adapter chosen is a strong signal
        adapter = result.get("adapter", "")
        if isinstance(adapter, list):
            adapter = adapter[0] if adapter else ""
        if adapter == "empathy":
            return True

        # Relational / distress vocabulary
        _EMO = (
            r"\bmy (?:husband|wife|partner|spouse|boyfriend|girlfriend|marriage|"
            r"mom|dad|mother|father|son|daughter|kid|family|friend)\b",
            r"\b(?:fight|fighting|argument|argued|breakup|break up|divorce|"
            r"cheat|left me|broke up)\b",
            r"\b(?:hurt|hurting|heartbroken|grief|grieving|crying|cried|scared|"
            r"afraid|anxious|depressed|lonely|hopeless|overwhelmed|devastated|"
            r"struggling|suffering)\b",
            r"\bi (?:feel|felt|am feeling|don'?t know what to do|can'?t (?:cope|"
            r"handle|do this)|need (?:help|support|to talk)|miss|lost)\b",
            r"\b(?:passed away|died|death|funeral)\b",
        )
        for pat in _EMO:
            if _re.search(pat, q):
                return True
        return False

    @staticmethod
    def _scrub_leaked_directives(text: str) -> str:
        """Remove any system-prompt directives the model echoed into its response.

        The model occasionally reproduces LOCK/CONSTRAINT blocks verbatim.
        This scrubber strips them before AAP wraps the text in bold so neither
        the final response nor the cocoon ever contains leaked directives.

        Patterns matched (all case-insensitive):
          - '--- ### CONSTRAINTS ...' blocks
          - '=== PERMANENT BEHAVIORAL LOCKS ... === END PERMANENT LOCKS ==='
          - Standalone 'LOCK N — ...' lines
          - '=== END PERMANENT LOCKS ===' lines
        """
        import re as _re

        # 1. Strip block: '--- ### CONSTRAINTS (ABSOLUTE...' to end of that run
        text = _re.sub(
            r'\s*---\s*#{0,4}\s*CONSTRAINTS\s*\(ABSOLUTE[^*\n]*.*',
            '',
            text,
            flags=_re.IGNORECASE | _re.DOTALL,
        )

        # 2. Strip full PERMANENT LOCKS block
        text = _re.sub(
            r'===\s*PERMANENT BEHAVIORAL LOCKS.*?===\s*END PERMANENT LOCKS\s*===',
            '',
            text,
            flags=_re.IGNORECASE | _re.DOTALL,
        )

        # 2b. Strip a DANGLING opening LOCKS header (no closing marker) to end of
        #     text. Voice-reinforced adapters sometimes echo just the opening
        #     "=== PERMANENT BEHAVIORAL LOCKS (ABSOLUTE → NEVER VIOLATE) ===" and
        #     trail off — pattern 2 only matches complete (open…close) blocks.
        text = _re.sub(
            r'={2,}\s*PERMANENT BEHAVIORAL LOCKS.*',
            '',
            text,
            flags=_re.IGNORECASE | _re.DOTALL,
        )

        # 3. Strip any remaining standalone LOCK lines (e.g. half-escaped blocks)
        text = _re.sub(
            r'\n?LOCK\s+\d+\s*[—\-]+\s+[A-Z][^\n]{0,300}',
            '',
            text,
            flags=_re.IGNORECASE,
        )

        # 4. Strip orphan '=== END PERMANENT LOCKS ===' lines
        text = _re.sub(
            r'\n?===\s*END PERMANENT LOCKS\s*===\n?',
            '',
            text,
            flags=_re.IGNORECASE,
        )

        # 4b. Strip echoed structural section markers that the model sometimes
        #     emits when it leaks system-prompt formatting into its response.
        #     Covers: '=== ANSWER ===', '=== RESPONSE ===', '--- ANSWER ---',
        #     '### ANSWER', etc.
        text = _re.sub(
            r'\n?(?:={2,}|-{2,}|#{1,4})\s*(?:ANSWER|RESPONSE|OUTPUT|RESULT)\s*(?:={2,}|-{2,})?\n?',
            '',
            text,
            flags=_re.IGNORECASE,
        )

        # 5. Strip semantic LOCK echoes — model paraphrasing lock content without
        #    structural markers.  Pattern is kept TIGHT to avoid false positives
        #    on legitimate uses of "lock" in normal conversation (e.g. database
        #    locks, behavioral lock-in, permanent lock-down in policy contexts).
        #    Only matches the specific verbatim echo pattern confirmed in testing:
        #    "this behavior lock has ABSOLUTE priority over all modes and reasoning patterns"
        text = _re.sub(
            r'\s*—?\s*this\s+behavior\s+lock\s+has\s+(?:absolute|highest)\s+priority\s+over\s+all[^.]{0,150}\.',
            '',
            text,
            flags=_re.IGNORECASE,
        )

        # 6. Strip control-echo / meta-narration the model emits when it verbalizes
        #    its answer→stop lock: a bare "Stop." sentence, or a parenthetical
        #    like "(Stops responding without elaboration.)" / "(no elaboration)".
        text = _re.sub(r'(?:(?<=[.!?])\s+|^)\s*Stop\.\s*(?=$|\s)', ' ', text)
        text = _re.sub(
            r'\s*\((?:stops?\s+responding[^)]*|no\s+(?:further\s+)?elaboration[^)]*|'
            r'ends?\s+response[^)]*)\)\s*',
            ' ', text, flags=_re.IGNORECASE)
        text = _re.sub(r'\s{2,}', ' ', text)

        return text.strip()

    def _classify_domain(self, query: str) -> str:
        """Classify query domain (physics, ethics, consciousness, creativity, systems)."""
        query_lower = query.lower()

        # Domain keywords
        domains = {
            "physics": ["force", "energy", "velocity", "gravity", "motion", "light", "speed",
                       "particle", "entropy", "time arrow", "quantum", "physics",
                       "thermodynamics", "electromagnetic", "mechanics", "kinematics",
                       "friction", "momentum", "oscillation", "wave"],
            "chemistry": ["chemistry", "chemical", "reaction", "compound", "molecule",
                         "molecular", "moles", "stoichiometry", "concentration",
                         "acid", "base", "equilibrium", "enthalpy", "entropy",
                         "gibbs", "electron", "ion", "periodic", "element",
                         "oxidation", "reduction", "titration", "catalyst", "bond"],
            "biology": ["biology", "biological", "dna", "rna", "protein", "enzyme",
                       "cell", "organism", "gene", "genetics", "evolution",
                       "metabolism", "atp", "photosynthesis", "mitosis",
                       "bacteria", "virus", "species", "ecology", "anatomy"],
            "ethics": ["moral", "right", "wrong", "should", "ethical", "justice", "fair",
                      "duty", "consequence", "utilitarian", "virtue", "ethics", "lie", "save"],
            "consciousness": ["conscious", "awareness", "qualia", "mind", "experience",
                            "subjective", "hard problem", "zombie", "consciousness"],
            "creativity": ["creative", "creative", "art", "invention", "novel", "design",
                          "imagination", "innovation", "beautiful"],
            "systems": ["system", "emerge", "feedback", "loop", "complex", "agent", "adapt",
                       "network", "evolution", "architecture", "free will"],
        }

        # Match on word boundaries, not substrings. Unanchored `in` matching made
        # ordinary conversation read as chemistry: "ion" sits inside sess-ion,
        # conversat-ion, quest-ion, ment-ion, connect-ion, explanat-ion; "base"
        # inside "knowledge base". Asking "what did we talk about last session"
        # classified as chemistry, and that wrong domain was written onto the
        # cocoon, where recall_by_domain() later reads it back as fact.
        #
        # Score every domain rather than returning the first dict key that hits,
        # so "knowledge base and architecture" is not decided by iteration order.
        # Terms that are ordinary English as well as technical vocabulary carry
        # half weight — real enough to break a tie, not enough to name a domain
        # by themselves.
        AMBIGUOUS = {
            "base", "bond", "element", "reduction", "ion", "electron", "wave",
            "light", "speed", "motion", "force", "energy", "right", "wrong",
            "should", "save", "lie", "cell", "novel", "design", "system",
            "network", "complex", "agent", "mind", "experience",
        }

        scores = {}
        for domain, keywords in domains.items():
            total = 0.0
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}\b", query_lower):
                    total += 0.5 if kw in AMBIGUOUS else 1.0
            if total:
                scores[domain] = total

        if scores:
            best = max(scores.values())
            if best >= 1.0:
                for domain in domains:                 # stable tie-break
                    if scores.get(domain) == best:
                        return domain

        return "general"
