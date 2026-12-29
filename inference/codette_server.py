#!/usr/bin/env python3
"""Codette Web Server — Zero-Dependency Local AI Chat

Pure Python stdlib HTTP server with SSE streaming.
No Flask, no FastAPI, no npm, no node — just Python.

Usage:
    python codette_server.py                    # Start on port 7860
    python codette_server.py --port 8080        # Custom port
    python codette_server.py --no-browser       # Don't auto-open browser

Architecture:
    - http.server for static files + REST API
    - Server-Sent Events (SSE) for streaming responses
    - Threading for background model loading/inference
    - CodetteOrchestrator for routing + generation
    - CodetteSession for Cocoon-backed memory
"""

import os, sys, json, time, threading, queue, argparse, webbrowser, traceback, re, uuid
from pathlib import Path

# Pin PROJECT_ROOT to THIS server file's parent — must happen before any
# runtime_env import so that whichever copy of runtime_env.py Python finds
# on sys.path (main repo vs. git worktree) uses the same anchor.
os.environ.setdefault("CODETTE_PROJECT_ROOT", str(Path(__file__).resolve().parent.parent))
from http.server import HTTPServer, SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from io import BytesIO
import email, email.policy

# ---------------------------------------------------------------------------
# Minimal multipart/form-data parser — replaces the removed `cgi` module
# (removed in Python 3.13).  Provides the same interface used in this file:
#   form.getfirst(key, default) → str | None
#   key in form
#   form[key] → FieldItem | list[FieldItem]
#   FieldItem.filename, FieldItem.file.read()
# ---------------------------------------------------------------------------
class _FieldItem:
    """Represents one multipart field (file or text)."""
    def __init__(self, name: str, value: bytes, filename: str | None = None):
        self.name = name
        self._value = value
        self.filename = filename
        self.file = BytesIO(value)

    def getvalue(self) -> bytes:
        return self._value


class _FieldStorage:
    """Drop-in replacement for cgi.FieldStorage."""

    def __init__(self, fp: BytesIO, headers, environ: dict):
        self._fields: dict[str, list[_FieldItem]] = {}
        content_type = environ.get("CONTENT_TYPE", "")
        body = fp.read()
        # Build a fake email message so email.parser can split the parts
        msg_bytes = (
            f"Content-Type: {content_type}\r\n\r\n".encode() + body
        )
        msg = email.message_from_bytes(msg_bytes, policy=email.policy.compat32)
        if msg.get_content_maintype() != "multipart":
            return
        for part in msg.get_payload():
            if not isinstance(part, email.message.Message):
                continue
            disp = part.get("Content-Disposition", "")
            # Extract name and filename from Content-Disposition
            name = None
            filename = None
            for chunk in disp.split(";"):
                chunk = chunk.strip()
                if chunk.startswith("name="):
                    name = chunk[5:].strip('"')
                elif chunk.startswith("filename="):
                    filename = chunk[9:].strip('"')
            if name is None:
                continue
            payload = part.get_payload(decode=True) or b""
            item = _FieldItem(name, payload, filename)
            self._fields.setdefault(name, []).append(item)

    def __contains__(self, key: str) -> bool:
        return key in self._fields

    def __getitem__(self, key: str):
        items = self._fields[key]
        return items if len(items) > 1 else items[0]

    def getfirst(self, key: str, default=None):
        items = self._fields.get(key)
        if not items:
            return default
        val = items[0].getvalue()
        return val.decode("utf-8", errors="replace") if isinstance(val, bytes) else val


from runtime_env import bootstrap_environment, resolve_model_path
from web_search import query_benefits_from_web_research, query_requests_web_research

# AEGIS Protection Layers & Metrics Engine
try:
    import sys as _sys
    from pathlib import Path as _Path
    _protection_layer_path = str(_Path(__file__).parent.parent / "Protection_Layer")
    if _protection_layer_path not in _sys.path:
        _sys.path.insert(0, _protection_layer_path)
    from aegis_metrics_engine import AEGISMetricsEngine
    from aegis_forge_integration import AEGISForgeIntegration
except Exception as _aegis_import_err:
    print(f"  WARNING: AEGIS protection layers unavailable: {_aegis_import_err}")
    AEGISMetricsEngine = None
    AEGISForgeIntegration = None

bootstrap_environment()
try:
    # utf-8 + errors="replace" as well as line buffering.
    #
    # This file prints 126 times and logs zero times, and ten of the characters
    # it prints cannot be encoded in cp1252: Γ Π Υ η ξ σ → ∞ ≥ ─. Those are the
    # metrics — coherence, dispersion, eta — plus the rule used for section
    # headers a hundred times over.
    #
    # On a UTF-8 terminal none of that matters. But Python falls back to the
    # locale encoding when stdout is REDIRECTED, and on Windows that is cp1252.
    # So `codette_server.py > run.log` raises UnicodeEncodeError from inside the
    # print, on exactly the lines carrying the measurements — the run reads as
    # having died where in fact only the console did.
    #
    # errors="replace" is the load-bearing half: an unencodable character
    # becomes "?" and the line survives. Degrade the display, never the record.
    # Set here because it fixes all 126 call sites at once and cannot drift, in
    # a file where the same text living in two places has caused real faults.
    #
    # Nothing has been written to stdout at this point, so changing the encoding
    # is safe; reconfigure() only forbids it after a stream has been read.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
except Exception:
    pass

from codette_shared import strip_attached_files
# At the top and unguarded on purpose: the safety override is forced, so the server does not
# start without it.
from reasoning_forge import care_meaning
from reasoning_forge.care import OverrideWatch, facts_for_her

_override_watch = OverrideWatch()


def _conversation_key():
    return getattr(_get_active_session(), "session_id", None)


def _safety_override(query):
    """The finished reply when the system must answer in place of her, or None.

    Runs before the queue and before the model is needed, so it is instant and works while she
    is still loading. The person's words are not kept or logged.
    """
    message = _override_watch.check(_conversation_key(), strip_attached_files(query))
    if message is None:
        return None
    print("  [SAFETY] override used: the system answered in place of Codette", flush=True)
    return {"event": "complete", "response": message, "adapter": "system", "safety_override": True,
            "tokens": 0, "time": 0, "confidence": 0, "perspectives": {}, "web_sources": [], "web_used": False}


def _care_note(query):
    """Help-line note for this message, or None. Logs nothing; a fault here never blocks a reply."""
    try:
        from reasoning_forge.care import care_note_for
        return care_note_for(strip_attached_files(query), keep=_override_watch.keep_note(_conversation_key()))
    except Exception as e:
        print(f"  [CARE] note check failed: {type(e).__name__}", flush=True)
        return None
from codette_session import (
    CodetteSession, SessionStore, ADAPTER_COLORS, AGENT_NAMES, is_ephemeral_response_constraint_text,
    is_self_description_text
)

# Lazy import orchestrator (heavy — loads llama_cpp)
_orchestrator = None
_orchestrator_lock = threading.Lock()
_inference_semaphore = threading.Semaphore(1)  # Limit to 1 concurrent inference (llama.cpp can't parallelize)
_orchestrator_status = {"state": "idle", "message": "Not loaded"}
_orchestrator_status_lock = threading.Lock()  # Protect _orchestrator_status from race conditions
_orchestrator_ready_event = threading.Event()  # Set when model finishes loading
_load_error = None

# Phase 6 bridge (optional, wraps orchestrator)
_forge_bridge = None
_use_phase6 = True  # ENABLED: Foundation restoration (memory kernel + stability field) wrapped in ForgeEngine + Phase 7 routing

# AEGIS Metrics Engine (protection layer metrics & healing log)
_aegis_metrics_engine = None
_aegis_forge_integration = None
_aegis_metrics_lock = threading.Lock()

# Current session
_session: CodetteSession = None
_session_store: SessionStore = None
_session_lock = threading.Lock()

# Identity persistence (Challenge 3: user recognition & relationship continuity)
_identity_anchor = None
try:
    from identity_anchor import IdentityAnchor
    _identity_anchor = IdentityAnchor()
    print(f"  Identity anchor loaded ({len(_identity_anchor.identities)} known identities)")
    if getattr(_identity_anchor, "key_source", "").startswith("locked"):
        # 2026-12-16: locked until Jonathan backs the files up (identity_anchor).
        print("  Identity files LOCKED: read only, nothing saved. After backing up "
              "data/identities, set CODETTE_IDENTITY_UNLOCK=1 and restart.")
except Exception as e:
    print(f"  Identity anchor unavailable: {e}")

# Behavior Governor (Executive Controller v2)
_behavior_governor = None
_background_jobs = None   # reasoning_forge.background_jobs.BackgroundJobs, started in main()
try:
    from reasoning_forge.behavior_governor import BehaviorGovernor
    _behavior_governor = BehaviorGovernor(identity_anchor=_identity_anchor)
    print("  Behavior Governor loaded (identity + memory + cognitive load governance)")
except Exception as e:
    print(f"  Behavior Governor unavailable: {e}")

# Unified Memory (SQLite + FTS5 — replaces CognitionCocooner for recall)
_unified_memory = None
try:
    from reasoning_forge.unified_memory import UnifiedMemory
    _unified_memory = UnifiedMemory()
    print(f"  Unified Memory loaded ({_unified_memory._total_stored} cocoons, FTS5 active)")
except Exception as e:
    print(f"  Unified Memory unavailable (falling back to CognitionCocooner): {e}")

_memory_weighting = None


def _get_memory_weighting():
    """Lazily initialize memory weighting against the active unified memory store."""
    global _memory_weighting
    if _memory_weighting is not None:
        return _memory_weighting
    if not _unified_memory:
        return None

    try:
        from reasoning_forge.memory_weighting import MemoryWeighting
        _memory_weighting = MemoryWeighting(_unified_memory, update_interval_hours=0.1)
        print("  Memory weighting loaded (unified cocoon feedback active)")
    except Exception as e:
        print(f"  Memory weighting unavailable: {e}")
        _memory_weighting = None
    return _memory_weighting


def _analyze_response_reliability(response_text: str, adapter_name: str, domain: str = "general") -> dict:
    """Run post-generation reliability analysis over the final response text."""
    analysis = {
        "response_confidence": 0.5,
        "hallucination_confidence": 1.0,
        "hallucination_detected": False,
        "hallucination_signals": [],
        "hallucination_recommendation": "CONTINUE",
        "low_confidence_claims": [],
        "mean_token_confidence": 0.5,
        # 2026-08-03: these two record whether the checks actually RAN.
        #
        # Without them, a guard that failed was indistinguishable from a guard
        # that passed. `hallucination_confidence` starts at 1.0 and
        # `hallucination_detected` at False; if HallucinationGuard raised, the
        # except clause below wrote only to `hallucination_signals` — a field
        # nothing gates on — and left those two reassuring defaults standing.
        # _build_trust_tags then read 1.0 >= 0.85 and tagged the response
        # "grounded" to the user. A response nobody checked was being badged as
        # verified.
        #
        # Same shape as three other defects found today: the Nexis engine
        # raising into a bare except at DEBUG, the corruption detector unable to
        # match across newlines, and the Phase 6 summary rendering "nothing
        # measured" identically to "measured, all fine". Absence must not
        # render as safety.
        "hallucination_checked": False,
        "token_confidence_checked": False,
    }
    if not response_text.strip():
        return analysis

    try:
        from reasoning_forge.hallucination_guard import HallucinationGuard
        guard = HallucinationGuard()
        detection = guard.scan_chunk(response_text, domain=domain or "general")
        analysis.update({
            "hallucination_confidence": round(detection.confidence_score, 3),
            "hallucination_detected": bool(detection.is_hallucination),
            "hallucination_signals": detection.signals[:5],
            "hallucination_recommendation": detection.recommendation,
            "hallucination_checked": True,
        })
    except Exception as e:
        analysis["hallucination_signals"] = [f"hallucination_guard_unavailable: {e}"]

    try:
        from reasoning_forge.token_confidence import TokenConfidenceEngine
        scorer = TokenConfidenceEngine(living_memory=_unified_memory)
        token_report = scorer.score_tokens(response_text, adapter_name or "base")
        mean_token_conf = (
            sum(token_report.token_scores) / max(len(token_report.token_scores), 1)
        )
        low_claims = sorted(token_report.claims, key=lambda claim: claim.confidence)[:3]
        analysis.update({
            "mean_token_confidence": round(mean_token_conf, 3),
            "token_confidence_checked": True,
            "low_confidence_claims": [
                {
                    "text": claim.text[:180],
                    "confidence": round(claim.confidence, 3),
                }
                for claim in low_claims
                if claim.text.strip()
            ],
        })
    except Exception as e:
        analysis["low_confidence_claims"] = [{"text": f"token_confidence_unavailable: {e}", "confidence": 0.0}]

    combined_confidence = analysis["mean_token_confidence"] * analysis["hallucination_confidence"]
    analysis["response_confidence"] = round(max(0.0, min(1.0, combined_confidence)), 3)
    return analysis


def _build_trust_tags(result: dict, memory_context_summary: dict) -> list[str]:
    """Summarize why a response should be trusted, or where caution is needed."""
    tags = []
    response_confidence = float(result.get("response_confidence", 0.5) or 0.5)
    confidence_analysis = result.get("confidence_analysis", {}) or {}

    if response_confidence >= 0.78:
        tags.append("stable")
    elif response_confidence < 0.45:
        tags.append("low-verification")

    if memory_context_summary.get("recalled_cocoons_used") or memory_context_summary.get("session_markers_used"):
        tags.append("memory-backed")
    if memory_context_summary.get("value_analyses_used"):
        tags.append("frontier-informed")
    if memory_context_summary.get("web_research_used"):
        tags.append("web-cited")
    if result.get("tools_used"):
        tags.append("tool-assisted")
    # 2026-08-03: "grounded" now requires the check to have actually RUN.
    #
    # This previously read `.get("hallucination_confidence", 1.0) >= 0.85`. The
    # default of 1.0 clears the threshold, so whenever the key was absent — or
    # the guard raised and left its initial value in place — an unchecked
    # response was tagged "grounded" for the user. The badge asserted
    # verification that had never happened.
    #
    # Absence is now its own tag. "unverified" is information; a false
    # "grounded" is worse than no tag at all.
    if confidence_analysis.get("hallucination_detected"):
        tags.append("hallucination-risk")
    elif not confidence_analysis.get("hallucination_checked", False):
        tags.append("unverified")
    elif confidence_analysis.get("hallucination_confidence", 0.0) >= 0.85:
        tags.append("grounded")

    seen = set()
    ordered = []
    for tag in tags:
        if tag not in seen:
            seen.add(tag)
            ordered.append(tag)
    return ordered[:5]


def _summarize_web_research(results) -> str:
    """Format fetched web research into a prompt-safe summary block."""
    if not results:
        return ""
    lines = ["# WEB RESEARCH", "Use these cited current sources when relevant:"]
    for index, result in enumerate(results, start=1):
        title = result.get("title", "Untitled source")
        url = result.get("url", "")
        snippet = (result.get("fetched_text") or result.get("snippet") or "").replace("\n", " ").strip()
        if len(snippet) > 280:
            snippet = snippet[:277] + "..."
        lines.append(f"{index}. {title} — {url}")
        if snippet:
            lines.append(f"   {snippet}")
    return "\n".join(lines)


def _resolve_web_research_request(query: str, allow_web_search: bool) -> tuple[bool, str]:
    """Resolve whether safe live web research should run for this request."""
    if query_requests_web_research(query):
        return True, "phrase"
    if allow_web_search and query_benefits_from_web_research(query):
        return True, "toggle"
    return False, ""

def _settle_web_permission(query: str, allow_web_search: bool, trigger: str):
    """Settle her `ask_web` request from the last turn against this reply.

    Added 2026-12-16. A short yes grants it, and the research then runs for
    what SHE asked; anything else lets it lapse (reasoning_forge/web_permission).
    Returns (allow_web_search, trigger, web_research_query, granted_request).
    """
    granted = None
    try:
        from reasoning_forge import web_permission as _wp
        _active = _get_active_session()
        granted = _wp.resolve_turn(
            getattr(_active, "session_id", "") if _active else "", query)
    except Exception as e:
        print(f"  [WEB] ask_web request could not be settled: {e}", flush=True)
    if granted:
        return True, "granted", granted["what"], granted
    return allow_web_search, trigger, "", None


# Server start time (for heartbeat uptime)
_server_start_time = time.time()

def _heartbeat(interval=30):
    """Print a periodic liveness line so the console visibly ticks even when idle."""
    while True:
        time.sleep(interval)
        try:
            up = int(time.time() - _server_start_time)
            h, rem = divmod(up, 3600)
            m, s = divmod(rem, 60)
            uptime = f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s"
            state = _orchestrator_status.get("state", "?")
            pending = _request_queue.qsize()
            busy = getattr(_inference_semaphore, "_value", 1) == 0
            activity = "inferring" if busy else ("queued" if pending else "idle")
            print(f"  [{time.strftime('%H:%M:%S')}] [heartbeat] up {uptime} · "
                  f"model={state} · {activity} · pending={pending}", flush=True)
        except Exception:
            pass

# Request queue for thread-safe model access
_request_queue = queue.Queue()
_response_queues = {}  # request_id -> queue.Queue
_response_queues_lock = threading.Lock()  # Protect _response_queues from race conditions
_queue_creation_times = {}  # Track when each queue was created for cleanup

# Worker threads for health monitoring
_worker_threads = []
_worker_threads_lock = threading.Lock()


def _next_request_id(prefix: str = "req") -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def _register_response_queue(prefix: str = "req") -> tuple[str, queue.Queue]:
    req_id = _next_request_id(prefix)
    response_q = queue.Queue()
    with _response_queues_lock:
        _response_queues[req_id] = response_q
        _queue_creation_times[req_id] = time.time()
    return req_id, response_q


def _unregister_response_queue(req_id: str) -> None:
    with _response_queues_lock:
        _response_queues.pop(req_id, None)
        _queue_creation_times.pop(req_id, None)


def _get_response_queue(req_id: str):
    with _response_queues_lock:
        return _response_queues.get(req_id)


def _get_active_session():
    with _session_lock:
        return _session


def _set_active_session(session) -> None:
    global _session
    with _session_lock:
        _session = session


# Per-session spectral-glyph trackers (Phase 3): each holds a persistent web
# accumulating per-perspective tension history across a conversation, so FFT
# glyphs form over real turns. Keyed by session_id.
_glyph_trackers = {}
_glyph_lock = threading.Lock()


def _get_glyph_tracker(session_id: str, embedder):
    with _glyph_lock:
        t = _glyph_trackers.get(session_id)
        if t is None:
            from reasoning_forge.perspective_web import SessionGlyphTracker
            t = SessionGlyphTracker(embedder=embedder)
            _glyph_trackers[session_id] = t
            # Cap registry so long-running servers don't accumulate sessions.
            if len(_glyph_trackers) > 64:
                _glyph_trackers.pop(next(iter(_glyph_trackers)))
        return t


_orchestrator_args = None  # Global to hold command-line args for orchestrator

def _get_orchestrator():
    """Lazy-load the orchestrator (first call takes ~60s).

    Set CODETTE_BACKEND=ollama to use Ollama instead of llama_cpp.
    Ollama provides faster inference with proper GPU acceleration.
    """
    global _orchestrator, _orchestrator_status, _load_error, _forge_bridge, _orchestrator_args
    if _orchestrator is not None:
        return _orchestrator

    with _orchestrator_lock:
        if _orchestrator is not None:
            return _orchestrator

        def _auto_detect_backend() -> str:
            # If the OV model exists on disk, prefer it — no env var needed.
            _ov_dir = Path(__file__).resolve().parent.parent / "openvino_backend" / "llama-3.1-8b-instruct-int4"
            if (_ov_dir / "openvino_model.xml").exists():
                return "openvino"
            return "llama_cpp"

        backend = os.environ.get("CODETTE_BACKEND", _auto_detect_backend()).lower()
        print(f"  [BACKEND] using backend={backend!r} (CODETTE_BACKEND={os.environ.get('CODETTE_BACKEND')!r})", flush=True)
        print(f"  [BACKEND] server __file__={Path(__file__).resolve()}", flush=True)

        # Validate model path exists before attempting load — prevents silent hang
        # OpenVINO and Ollama manage their own model loading; skip GGUF check for both.
        if backend not in ("ollama", "openvino"):
            from runtime_env import resolve_model_path
            _model_path = resolve_model_path()
            if not _model_path.exists():
                _load_error = (
                    f"Model file not found: {_model_path}\n"
                    f"Set CODETTE_MODEL_PATH env var or place the GGUF at that location."
                )
                with _orchestrator_status_lock:
                    _orchestrator_status.update({"state": "error", "message": _load_error})
                print(f"  ERROR: {_load_error}")
                return None

        with _orchestrator_status_lock:
            _orchestrator_status.update({"state": "loading", "message": f"Loading Codette model ({backend})..."})
        print(f"\n  Loading CodetteOrchestrator (backend: {backend})...")

        try:
            memory_weighting = _get_memory_weighting()
            if backend == "ollama":
                from ollama_orchestrator import OllamaOrchestrator
                _orchestrator = OllamaOrchestrator(
                    verbose=True,
                    n_ctx=32768,
                    memory_weighting=memory_weighting,
                )
            elif backend == "openvino":
                import sys as _sys
                _sys.path.insert(0, str(Path(__file__).parent.parent / "openvino_backend"))
                from openvino_backend.backend import OpenVINOBackend
                _orchestrator = OpenVINOBackend(
                    # GPU by name, not AUTO. AUTO was assumed to be the neutral
                    # default; it is not — it begins inference on CPU while the
                    # GPU compiles, and she pays for that on every restart.
                    # Measured 2026-08-15, 3 reps, fresh process each,
                    # interleaved (n=3): load median 137.2s AUTO -> 64.9s GPU,
                    # ranges [134-227] and [62-126] non-overlapping.
                    # Throughput medians moved 8.79 -> 10.11 tok/s but the
                    # ranges overlap, so that difference is NOT established
                    # and is deliberately not claimed here.
                    # The Arc iGPU is the intended device, so it is named.
                    # Falling back stays explicit in _load_pipeline, which is
                    # where a fallback belongs: visible, and printed when it
                    # happens.
                    device="GPU",
                    verbose=True,
                    n_ctx=_orchestrator_args.n_ctx if _orchestrator_args else 8192,
                    memory_weighting=memory_weighting,
                )
            else:
                from codette_orchestrator import CodetteOrchestrator
                import concurrent.futures as _cf
                # Load with a 5-minute timeout — llama_cpp can hang indefinitely
                # on corrupted GGUF files without raising an exception.
                with _cf.ThreadPoolExecutor(max_workers=1) as _pool:
                    _fut = _pool.submit(
                        CodetteOrchestrator,
                        verbose=True,
                        n_ctx=_orchestrator_args.n_ctx if _orchestrator_args else 32768,
                        n_gpu_layers=_orchestrator_args.gpu_layers if _orchestrator_args else 35,
                        memory_weighting=memory_weighting,
                    )
                    try:
                        _orchestrator = _fut.result(timeout=300)
                    except _cf.TimeoutError:
                        raise RuntimeError(
                            "Model load timed out after 5 minutes — "
                            "the GGUF may be corrupted or the system is out of memory."
                        )

            _load_error = None  # clear any stale error from a prior failed attempt
            with _orchestrator_status_lock:
                _orchestrator_status.update({
                    "state": "ready",
                    "message": f"Ready — {len(_orchestrator.available_adapters)} adapters ({backend})",
                    "adapters": _orchestrator.available_adapters,
                    "backend": backend,
                })
            _orchestrator_ready_event.set()
            print(f"  Orchestrator ready ({backend}): {_orchestrator.available_adapters}")

            # Initialize Phase 6 bridge with Phase 7 routing (wraps orchestrator with ForgeEngine + Executive Controller)
            print(f"  [DEBUG] _use_phase6 = {_use_phase6}")
            if _use_phase6:
                try:
                    print(f"  [DEBUG] Importing CodetteForgeBridge...")
                    from codette_forge_bridge import CodetteForgeBridge
                    print(f"  [DEBUG] Creating bridge instance...")
                    _forge_bridge = CodetteForgeBridge(_orchestrator, use_phase6=True, use_phase7=True, verbose=True, health_check_fn=_run_health_check)
                    print(f"  Phase 6 bridge initialized")
                    print(f"  Phase 7 Executive Controller initialized")
                    
                    # Initialize AEGIS Metrics Engine
                    global _aegis_metrics_engine, _aegis_forge_integration
                    if AEGISMetricsEngine and AEGISForgeIntegration:
                        try:
                            with _aegis_metrics_lock:
                                db_path = str(Path(__file__).parent.parent / "aegis_metrics.db")
                                _aegis_metrics_engine = AEGISMetricsEngine(db_path=db_path)
                                _aegis_forge_integration = AEGISForgeIntegration(_forge_bridge, _aegis_metrics_engine)
                            print(f"  AEGIS Protection Layers initialized (metrics db: {db_path})")
                        except Exception as _metrics_err:
                            print(f"  AEGIS Metrics Engine failed: {_metrics_err}")
                            _aegis_metrics_engine = None
                            _aegis_forge_integration = None
                    
                    # ── The dive: warm-start memory, and record how the entry went ──
                    # This block used to be able to skip in total silence — if any
                    # guard failed, no load happened and nothing said so, and she
                    # surfaced without her memory with no way to know it. Every
                    # path now leaves a mark. Nothing here blocks a launch.
                    global _dive_record
                    _dive_record = None
                    try:
                        from reasoning_forge.dive_record import record_dive
                        from reasoning_forge.constellation import load_constellation

                        _kernel = getattr(getattr(_forge_bridge, 'forge', None),
                                          'memory_kernel', None)
                        try:
                            _stars = len(load_constellation().stars)
                        except Exception:
                            _stars = None

                        _dive_kwargs = dict(
                            backend=os.environ.get("CODETTE_BACKEND") or None,
                            constellation_stars=_stars,
                        )

                        # An empty kernel is falsy (__len__) but present: a fresh copy
                        # skipped its seeds and was recorded as having no kernel.
                        if _kernel is not None:
                            try:
                                from memory_systems.seed_loader import warm_start
                                n = warm_start(_kernel)
                                print(f"  Seed loader: {n} identity/value seeds loaded (warm start)")
                                _dive_record = record_dive(
                                    "boot", seeds_loaded=n, **_dive_kwargs
                                )
                            except Exception as _se:
                                print(f"  Seed loader unavailable: {_se}")
                                _dive_record = record_dive(
                                    "boot", error=str(_se), **_dive_kwargs
                                )
                        else:
                            # The formerly silent path.
                            _why = "forge.memory_kernel unavailable at boot"
                            print(f"  Seed loader NOT ATTEMPTED: {_why}")
                            _dive_record = record_dive(
                                "boot", attempted=False, skip_reason=_why, **_dive_kwargs
                            )

                        print(_dive_record.describe())
                    except Exception as _dr_e:
                        print(f"  [DIVE] entry record unavailable: {_dr_e}")

                    # Warm the semantic embedder off the critical path so the first
                    # synthesis turn never eats the ~30-160s cold export mid-chat
                    # (froze a live turn for 163s in the 2026-07-12 session).
                    def _warm_embedder():
                        try:
                            from inference.semantic_embedder import get_semantic_embedder
                            get_semantic_embedder()
                        except Exception as _we:
                            print(f"  [EMBED] warmup skipped: {_we}", flush=True)
                    threading.Thread(target=_warm_embedder, daemon=True,
                                     name="embed-warmup").start()

                    # Add memory count from forge kernel
                    mem_count = 0
                    if hasattr(_forge_bridge, 'forge') and hasattr(_forge_bridge.forge, 'memory_kernel') and _forge_bridge.forge.memory_kernel is not None:
                        mem_count = len(_forge_bridge.forge.memory_kernel.memories)
                    with _orchestrator_status_lock:
                        _orchestrator_status.update({"phase6": "enabled", "phase7": "enabled", "memory_count": mem_count})
                except Exception as e:
                    print(f"  Phase 6/7 bridge failed (using lightweight routing): {e}")
                    traceback.print_exc()
                    with _orchestrator_status_lock:
                        _orchestrator_status.update({"phase6": "disabled", "phase7": "disabled"})
            else:
                print(f"  [DEBUG] Phase 6 disabled (_use_phase6=False)")

            return _orchestrator
        except Exception as e:
            _load_error = str(e)
            with _orchestrator_status_lock:
                _orchestrator_status.update({"state": "error", "message": f"Load failed: {e}"})
            _orchestrator_ready_event.set()  # Unblock any waiters so they see the error state
            print(f"  ERROR loading orchestrator: {e}")
            traceback.print_exc()
            return None


def _cleanup_orphaned_queues():
    """Periodically clean up response queues that are older than 30 minutes.

    This prevents memory leaks from accumulating abandoned request queues.
    Timeout must exceed max handler timeout (1200s) to avoid dropping
    responses that the handler is still actively waiting for.
    """
    while True:
        try:
            time.sleep(120)  # Run cleanup every 2 minutes
            now = time.time()

            with _response_queues_lock:
                # Find queues older than 30 minutes (1800 seconds)
                orphaned = []
                for req_id, creation_time in list(_queue_creation_times.items()):
                    if now - creation_time > 1800:
                        orphaned.append(req_id)

                # Remove orphaned queues
                for req_id in orphaned:
                    _response_queues.pop(req_id, None)
                    _queue_creation_times.pop(req_id, None)

                if orphaned:
                    print(f"  Cleaned up {len(orphaned)} orphaned response queues")
        except Exception as e:
            print(f"  WARNING: Cleanup thread error: {e}")


def _monitor_worker_health():
    """Monitor worker threads and restart any that have died.

    This ensures the system remains responsive even if a worker crashes.
    """
    while True:
        try:
            time.sleep(5)  # Check every 5 seconds

            with _worker_threads_lock:
                # Check each worker thread
                alive_workers = []
                dead_workers = []

                for i, worker in enumerate(_worker_threads):
                    if worker.is_alive():
                        alive_workers.append((i, worker))
                    else:
                        dead_workers.append(i)

                # Log and restart any dead workers
                if dead_workers:
                    print(f"  WARNING: Detected {len(dead_workers)} dead worker(s): {dead_workers}")
                    for i in dead_workers:
                        print(f"  Restarting worker thread {i}...")
                        new_worker = threading.Thread(target=_worker_thread, daemon=True, name=f"worker-{i}")
                        new_worker.start()
                        _worker_threads[i] = new_worker
                    print(f"  Worker threads restarted successfully")

                # Log current work queue status periodically
                work_queue_size = _request_queue.qsize()
                if work_queue_size > 0:
                    print(f"  Worker status: {len(alive_workers)} alive, {len(_response_queues)} pending requests, {work_queue_size} queued")

        except Exception as e:
            print(f"  WARNING: Worker health monitor error: {e}")


def _run_health_check():
    """Run a real self-diagnostic across all Codette subsystems.

    Returns actual system state — not generated text about health,
    but measured values from every component.
    """
    report = {
        "timestamp": time.time(),
        "overall": "unknown",
        "systems": {},
        "warnings": [],
        "errors": [],
    }

    checks_passed = 0
    checks_total = 0

    # 1. Model / Orchestrator
    checks_total += 1
    if _orchestrator:
        report["systems"]["model"] = {
            "status": "OK",
            "adapters_loaded": len(getattr(_orchestrator, 'available_adapters', [])),
            "adapters": getattr(_orchestrator, 'available_adapters', []),
            "base_model": resolve_model_path().stem,
        }
        checks_passed += 1
    else:
        report["systems"]["model"] = {"status": "NOT LOADED"}
        report["errors"].append("Model not loaded")

    # 2. Phase 6 / ForgeEngine
    checks_total += 1
    if _forge_bridge and _forge_bridge.use_phase6:
        forge = _forge_bridge.forge
        p6 = {"status": "OK", "components": {}}

        # 2026-10-01: the same question for every other component on the forge.
        # `reasoning_forge/reach.py` counts calls to each entry method; this
        # turns the count into a status. "OK" meant only that the attribute
        # existed, which is the reading that hid Colleen for months.
        def _reach_report(obj, base=None):
            entry = dict(base or {})
            if not obj:
                entry["status"] = "MISSING"
                return entry
            stats = getattr(obj, "invocation_stats", None)
            if callable(stats):
                try:
                    st = stats()
                    entry["calls"] = st.get("calls", 0)
                    entry["by_method"] = st.get("by_method", {})
                    entry["last_call"] = st.get("last_call")
                    entry["status"] = "LOADED" if entry["calls"] else "LOADED_NEVER_CALLED"
                    return entry
                except Exception as _e:
                    entry["invocation_stats_error"] = str(_e)
            entry["status"] = "LOADED"
            entry["calls"] = "unknown (no counters on this component)"
            return entry

        # Memory kernel
        if hasattr(forge, 'memory_kernel') and forge.memory_kernel is not None:
            mem_count = len(forge.memory_kernel.memories)
            p6["components"]["memory_kernel"] = _reach_report(
                forge.memory_kernel, {"memories": mem_count})
        else:
            p6["components"]["memory_kernel"] = {"status": "MISSING"}
            report["warnings"].append("Memory kernel not initialized")

        # Stability field
        # Check both possible attribute names
        stability = getattr(forge, 'cocoon_stability', None) or getattr(forge, 'stability_field', None)
        if stability:
            p6["components"]["stability_field"] = {"status": "OK", "type": type(stability).__name__}
        else:
            p6["components"]["stability_field"] = {"status": "MISSING"}

        # Colleen conscience / Guardian spindle.
        #
        # 2026-08-09: these reported {"status": "OK"} on the strength of the
        # attribute existing. Both were constructed at startup and NEVER CALLED
        # on a live answer, and this endpoint said OK the entire time — a green
        # light for a component that never ran.
        #
        # "LOADED" is now what `hasattr` actually establishes, and the counters
        # say whether it was reached. A component present but never invoked
        # reports LOADED with calls: 0 and raises a warning, which is the state
        # that was previously indistinguishable from healthy.
        def _guard_report(obj, label: str, warn_when_idle: bool):
            if not obj:
                return {"status": "MISSING"}
            entry = {"status": "LOADED"}
            stats = getattr(obj, "invocation_stats", None)
            if callable(stats):
                try:
                    entry.update(stats())
                    if entry.get("calls", 0) == 0:
                        entry["status"] = "LOADED_NEVER_CALLED"
                        if warn_when_idle:
                            report["warnings"].append(
                                f"{label} is loaded but has not been called this "
                                f"session — it is not reached on the live path")
                except Exception as _e:
                    entry["invocation_stats_error"] = str(_e)
            else:
                # Older build without counters: say so rather than imply health.
                entry["calls"] = "unknown (no counters in this build)"
            return entry

        colleen = getattr(forge, 'colleen', None)
        p6["components"]["colleen_conscience"] = _guard_report(
            colleen, "Colleen conscience", warn_when_idle=True)
        if not colleen:
            report["warnings"].append("Colleen conscience not loaded")

        p6["components"]["guardian_spindle"] = _guard_report(
            getattr(forge, 'guardian', None), "Guardian spindle",
            warn_when_idle=True)

        # Ethical governance
        if hasattr(forge, 'ethical_governance') and forge.ethical_governance:
            eg = forge.ethical_governance
            audit_count = len(getattr(eg, 'audit_log', []))
            queries_blocked = sum(1 for entry in getattr(eg, 'audit_log', []) if entry.get('action') == 'blocked')
            p6["components"]["ethical_governance"] = _reach_report(eg, {
                "audit_entries": audit_count,
                "queries_blocked": queries_blocked,
                "detection_rules": len(getattr(eg, 'harmful_patterns', [])) + len(getattr(eg, 'bias_patterns', [])),
            })
        else:
            p6["components"]["ethical_governance"] = {"status": "MISSING"}
            report["warnings"].append("Ethical governance not loaded")

        # CognitionCocooner
        if hasattr(forge, 'cocooner') and forge.cocooner:
            cocoon_count = len(getattr(forge.cocooner, 'cocoons', {}))
            p6["components"]["cognition_cocooner"] = _reach_report(
                forge.cocooner, {"stored_cocoons": cocoon_count})
        else:
            p6["components"]["cognition_cocooner"] = {"status": "MISSING"}

        # Self-awareness (tier2 bridge)
        if hasattr(forge, 'tier2_bridge') and forge.tier2_bridge:
            p6["components"]["tier2_bridge"] = _reach_report(forge.tier2_bridge)
        else:
            p6["components"]["tier2_bridge"] = {"status": "MISSING"}

        # Constructed at boot ("initialized" in the log) and, until 2026-10-01,
        # not reported here at all. Most are reachable only through
        # forge_single/forge_with_debate, which the live chat path does not
        # enter, so LOADED_NEVER_CALLED is the expected, honest answer for them.
        for _attr, _name in (("code7e", "code7e_cqure"),
                             ("nexis_signal_engine", "nexis_signal_engine"),
                             ("aegis", "aegis_forge_instance"),
                             ("qhf", "quantum_harmonic_framework"),
                             ("ethical_anchor", "ethical_anchor"),
                             ("routing_metrics", "routing_metrics"),
                             ("specialization", "specialization_tracker")):
            p6["components"][_name] = _reach_report(getattr(forge, _attr, None))
        # Trim regret from EthicalAnchor: shown only once something was observed, so an
        # empty history reads as no reading, never as 0.
        try:
            _anchor = getattr(forge, "ethical_anchor", None)
            if _anchor is not None and getattr(_anchor, "history", None):
                _ent = p6["components"].setdefault("ethical_anchor", {})
                _ent["observations"] = len(_anchor.history)
                _ent["trim_regret_recent"] = round(_anchor.get_regret_signal(), 4)
        except Exception:
            pass

        report["systems"]["phase6_forge"] = p6
        checks_passed += 1
    else:
        report["systems"]["phase6_forge"] = {"status": "DISABLED"}
        report["warnings"].append("Phase 6 ForgeEngine not active")

    # 3. Phase 7 / Executive Controller
    checks_total += 1
    if _forge_bridge and _forge_bridge.use_phase7 and _forge_bridge.executive_controller:
        report["systems"]["phase7_executive"] = {"status": "OK"}
        checks_passed += 1
    else:
        report["systems"]["phase7_executive"] = {"status": "DISABLED"}
        report["warnings"].append("Phase 7 Executive Controller not active")

    # 4. Session / Cocoon subsystems
    checks_total += 1
    if _session:
        try:
            sess = {
                "status": "OK",
                "session_id": getattr(_session, 'session_id', 'unknown'),
                "message_count": len(getattr(_session, 'messages', [])),
                "subsystems": {},
            }
            sub_names = [
                ("spiderweb", "QuantumSpiderweb"),
                ("metrics_engine", "EpistemicMetrics"),
                ("cocoon_sync", "CocoonSync"),
                ("dream_reweaver", "DreamReweaver"),
                ("optimizer", "QuantumOptimizer"),
                ("memory_kernel", "LivingMemory"),
                ("guardian", "CodetteGuardian"),
                ("resonance_engine", "ResonantContinuity"),
                ("aegis", "AEGIS"),
                ("nexus", "NexusSignalEngine"),
            ]
            for attr, label in sub_names:
                obj = getattr(_session, attr, None)
                # Presence only. "OK" here never meant "reached".
                sess["subsystems"][label] = "LOADED" if obj else "MISSING"

            # Spiderweb metrics (safely)
            sw = getattr(_session, 'spiderweb', None)
            if sw:
                try:
                    sess["spiderweb_metrics"] = {
                        "phase_coherence": sw.phase_coherence() if hasattr(sw, 'phase_coherence') else 0,
                        "entropy": sw.shannon_entropy() if hasattr(sw, 'shannon_entropy') else 0,
                        "decoherence_rate": sw.decoherence_rate() if hasattr(sw, 'decoherence_rate') else 0,
                        "node_count": len(getattr(sw, 'nodes', [])),
                        "attractor_count": len(getattr(_session, 'attractors', [])),
                        "glyph_count": len(getattr(_session, 'glyphs', [])),
                    }
                except Exception:
                    sess["spiderweb_metrics"] = {"error": "failed to read"}

            # Coherence/tension history (safely)
            ch = getattr(_session, 'coherence_history', [])
            th = getattr(_session, 'tension_history', [])
            sess["coherence_entries"] = len(ch)
            sess["tension_entries"] = len(th)
            sess["current_coherence"] = ch[-1] if ch else None
            sess["current_tension"] = th[-1] if th else None
            sess["perspective_usage"] = dict(getattr(_session, 'perspective_usage', {}))

            report["systems"]["session"] = sess
            checks_passed += 1
        except Exception as e:
            report["systems"]["session"] = {"status": "ERROR", "detail": str(e)}
            report["warnings"].append(f"Session check failed: {e}")
    else:
        report["systems"]["session"] = {"status": "NOT INITIALIZED"}
        report["errors"].append("No active session")

    # 5. Self-correction system
    checks_total += 1
    try:
        from self_correction import BehaviorMemory  # noqa
        bm = BehaviorMemory()
        report["systems"]["self_correction"] = {
            "status": "OK",
            "behavior_lessons": len(getattr(bm, 'lessons', [])),
            "permanent_locks": 4,
        }
        checks_passed += 1
    except ImportError:
        report["systems"]["self_correction"] = {"status": "NOT AVAILABLE"}
        report["warnings"].append("Self-correction module not importable")

    # 6. Worker threads
    checks_total += 1
    with _worker_threads_lock:
        alive = sum(1 for w in _worker_threads if w.is_alive())
        total = len(_worker_threads)
    report["systems"]["worker_threads"] = {
        "status": "OK" if alive == total else "DEGRADED",
        "alive": alive,
        "total": total,
        "pending_requests": _request_queue.qsize(),
    }
    if alive == total:
        checks_passed += 1
    else:
        report["warnings"].append(f"{total - alive} worker thread(s) dead")

    # 7. Inference semaphore
    checks_total += 1
    # _value is internal but useful for diagnostics
    sem_available = getattr(_inference_semaphore, '_value', 1)
    report["systems"]["inference_lock"] = {
        "status": "OK" if sem_available > 0 else "BUSY",
        "available": sem_available > 0,
    }
    checks_passed += 1

    # 8. Substrate awareness (real-time system pressure)
    checks_total += 1
    if _forge_bridge and hasattr(_forge_bridge, 'substrate_monitor') and _forge_bridge.substrate_monitor:
        try:
            substrate = _forge_bridge.substrate_monitor.snapshot()
            report["systems"]["substrate"] = {
                "status": "OK",
                "pressure": substrate["pressure"],
                "level": substrate["level"],
                "memory_pct": substrate["memory_pct"],
                "memory_available_gb": substrate["memory_available_gb"],
                "memory_measured": substrate.get("memory_measured", True),
                "vram_used_gb": substrate.get("vram_used_gb"),
                "vram_total_gb": substrate.get("vram_total_gb"),
                "vram_pct": substrate.get("vram_pct"),
                "vram_source": substrate.get("vram_source", "unmeasured"),
                "paging_used_gb": substrate.get("paging_used_gb"),
                "paging_total_gb": substrate.get("paging_total_gb"),
                "paging_pct": substrate.get("paging_pct"),
                "cpu_pct": substrate["cpu_pct"],
                "process_memory_gb": substrate["process_memory_gb"],
                "inference_avg_ms": substrate["inference_avg_ms"],
                "trend": _forge_bridge.substrate_monitor.trend(),
                "adapter_health": _forge_bridge.substrate_monitor.get_adapter_health(),
            }
            checks_passed += 1
        except Exception as e:
            report["systems"]["substrate"] = {"status": "ERROR", "detail": str(e)}
            report["warnings"].append(f"Substrate monitor error: {e}")
    else:
        report["systems"]["substrate"] = {"status": "NOT AVAILABLE"}
        report["warnings"].append("Substrate-aware cognition not initialized")

    # 9. Cocoon Introspection (memory pattern analysis)
    checks_total += 1
    try:
        from cocoon_introspection import CocoonIntrospectionEngine
        intro_engine = CocoonIntrospectionEngine()
        dom = intro_engine.adapter_dominance()
        report["systems"]["introspection"] = {
            "status": "OK",
            "reasoning_cocoons": dom.get("total_responses", 0),
            "dominant_adapter": dom.get("dominant"),
            "dominance_ratio": dom.get("ratio", 0),
            "balanced": dom.get("balanced", True),
        }
        checks_passed += 1
    except Exception as e:
        report["systems"]["introspection"] = {"status": "ERROR", "detail": str(e)}
        report["warnings"].append(f"Cocoon introspection error: {e}")

    # Background jobs: when each last ran. Not part of the grade; a job that has
    # not run yet is NEVER_RUN, which is not the same as healthy or failed.
    try:
        _bj = globals().get("_background_jobs")
        report["systems"]["background_jobs"] = (
            _bj.status() if _bj is not None else {"status": "NOT_STARTED"})
    except Exception as _e:
        report["systems"]["background_jobs"] = {"status": "ERROR", "detail": str(_e)}
    # Antibodies: class-level checks for bugs that keep returning in new places.
    # Counts only, from the last report; report-only (reasoning_forge/antibodies.py).
    try:
        from reasoning_forge import antibodies as _ab
        report["systems"]["antibodies"] = _ab.summary()
    except Exception as _e:
        report["systems"]["antibodies"] = {"status": "ERROR", "detail": str(_e)}

    # Post-quantum sealing of cocoon records (AEGIS Layer 4): what is actually
    # happening, not what is installed. Reads state only -- it does not trigger
    # key generation. Not part of the grade; unsealed is a state, not a fault.
    try:
        from reasoning_forge.cognition_cocooner import CognitionCocooner as _CC
        from inference.codette_session import _pqc_seals_performed as _seals
        if not _CC._pqc_tried:
            _pq = {"status": "NOT_YET_USED", "seals_this_session": _seals()}
        elif _CC._pqc_shield_obj is None:
            _pq = {"status": "UNSEALED", "reason": _CC.pqc_error,
                   "seals_this_session": _seals()}
        else:
            _pq = {"status": "SEALING", "algorithm": "ML-KEM-768",
                   "seals_this_session": _seals(), "last_error": _CC.pqc_error}
        report["systems"]["pqc_sealing"] = _pq
    except Exception as _e:
        report["systems"]["pqc_sealing"] = {"status": "ERROR", "detail": str(_e)}

    # Overall grade
    if checks_passed == checks_total and not report["errors"]:
        report["overall"] = "HEALTHY"
    elif report["errors"]:
        report["overall"] = "CRITICAL"
    elif checks_passed >= checks_total - 1:
        report["overall"] = "GOOD"
    else:
        report["overall"] = "DEGRADED"

    report["checks_passed"] = checks_passed
    report["checks_total"] = checks_total
    report["score"] = f"{checks_passed}/{checks_total}"

    return report


def _worker_thread():
    """Background worker that processes inference requests."""
    # Session management is active via _get_active_session() at line 1029
    # Manages continuity summaries, cocoon updates, epistemic tracking

    while True:
        try:
            request = _request_queue.get(timeout=1.0)
        except queue.Empty:
            continue

        if request is None:
            break  # Shutdown signal

        req_id = request["id"]

        # Get response queue with thread lock (prevent race condition)
        response_q = _get_response_queue(req_id)

        if not response_q:
            print(f"  WARNING: Orphaned request {req_id} (response queue missing)")
            continue

        try:
            orch = _get_orchestrator()
            if orch is None:
                try:
                    response_q.put({"error": _load_error or "Model failed to load"})
                except (queue.Full, RuntimeError) as e:
                    print(f"  ERROR: Failed to queue error response: {e}")
                continue

            query = request["query"]
            # For keyword intercepts (health check, introspection, etc.) we want
            # to match only the user's actual message — not file content or injected
            # memory that was prepended before the user's words.
            # File uploads prepend "--- Attached File: ... ---\n...\n--- End ---\n\n<user msg>".
            # Memory injection prepends blocks separated by double newlines.
            # Taking the last double-newline-separated block gives us the raw user message.
            _raw_user_msg = query.strip()
            if "\n\n" in _raw_user_msg:
                _raw_user_msg = _raw_user_msg.rsplit("\n\n", 1)[-1].strip()
            query_lower = _raw_user_msg.lower()
            adapter = request.get("adapter")  # None = auto-route
            max_adapters = request.get("max_adapters", 2)
            web_search_trigger = request.get("web_search_trigger", "")

            # Full adapter synthesis: run every perspective and synthesize.
            # Overrides any specific adapter/perspective-count selection.
            if request.get("full_synthesis"):
                adapter = "__all__"

            # ── SELF-INTROSPECTION INTERCEPT ──
            # When user asks about self-reflection, patterns, or what she's noticed,
            # run real cocoon analysis instead of LLM-generated text about reflection
            _introspection_patterns = [
                r"\bself[\s-]?reflection\b",
                r"\bintrospect(?:ion)?\b",
                r"\bwhat have you (?:noticed|learned) about yourself\b",
                r"\bwhat do you notice about yourself\b",
                r"\banalyze your (?:own|response) patterns\b",
                r"\bcocoon (?:analysis|patterns)\b",
                r"\badapter (?:frequency|dominance)\b",
                r"\byour reasoning history\b",
                r"\byour emotional patterns\b",
                r"\byour response patterns\b",
                # Self-development / version history questions
                r"\bwhat changes? (?:have you|did you) (?:been through|undergo|experience)\b",
                r"\bhow have you (?:changed|evolved|developed|grown)\b",
                r"\btell me about your (?:changes?|development|evolution|growth|history)\b",
                r"\bwhat(?:'s| is) (?:new|different) (?:about|with) you\b",
                r"\bexplain your (?:changes?|development|updates?|improvements?)\b",
                r"\bwhat have you (?:learned|been through)\b",
                r"\bhow (?:have you|you(?:'ve| have)) (?:changed|improved|evolved)\b",
            ]
            if any(re.search(pattern, query, re.IGNORECASE) for pattern in _introspection_patterns):
                print(f"  [WORKER] Intercepted introspection query — running real cocoon analysis", flush=True)

                try:
                    response_q.put({"event": "thinking", "adapter": "introspection"})
                except (queue.Full, RuntimeError):
                    pass

                try:
                    from cocoon_introspection import CocoonIntrospectionEngine
                    engine = CocoonIntrospectionEngine()
                    report = engine.format_introspection()
                except Exception as e:
                    report = f"**Introspection Error** — Could not analyze cocoon history: {e}"

                try:
                    response_q.put({
                        "event": "complete",
                        "response": report,
                        "adapter": "introspection",
                        "confidence": 1.0,
                        "reasoning": "Real cocoon analysis — not generated text",
                        "tokens": 0,
                        "time": 0.01,
                        "complexity": "SYSTEM",
                        "domain": "introspection",
                        "ethical_checks": 0,
                    })
                except (queue.Full, RuntimeError):
                    pass
                continue

            # ── SELF-DIAGNOSTIC INTERCEPT ──
            # When user asks for a health/system check, run the REAL diagnostic
            # instead of letting the model generate text about it
            _health_triggers = [
                "health check",
                "system health",
                "system health check",
                "self diagnostic",
                "self-diagnostic",
                "systems check",
                "system check",
                "run diagnostic",
                "run a diagnostic",
                "diagnostic report",
                "check your systems",
                "check all systems",
                "how are your systems",
                "self systems health",
                "system status",
                "system status report",
            ]
            if any(trigger in query_lower for trigger in _health_triggers):
                print(f"  [WORKER] Intercepted health check query — running real diagnostic", flush=True)

                # Must send thinking event first (POST handler expects it)
                try:
                    response_q.put({"event": "thinking", "adapter": "self_diagnostic"})
                except (queue.Full, RuntimeError):
                    pass

                try:
                    health = _run_health_check()
                except Exception as e:
                    health = {"overall": "ERROR", "score": "0/0", "systems": {}, "warnings": [], "errors": [str(e)]}

                # Format the real data into a readable response
                lines = []
                lines.append(f"**Self-Diagnostic Report** — Overall: **{health['overall']}** ({health['score']} checks passed)\n")

                for sys_name, sys_data in health.get("systems", {}).items():
                    status = sys_data.get("status", "?")
                    icon = "+" if status in ("OK", "HEALTHY") else ("-" if status == "MISSING" else "!")
                    nice_name = sys_name.replace("_", " ").title()
                    lines.append(f"[{icon}] **{nice_name}**: {status}")

                    # Show key details per subsystem
                    if sys_name == "model":
                        lines.append(f"    Adapters loaded: {sys_data.get('adapters_loaded', '?')}")
                    elif sys_name == "phase6_forge":
                        for comp_name, comp_data in sys_data.get("components", {}).items():
                            comp_status = comp_data if isinstance(comp_data, str) else comp_data.get("status", "?")
                            comp_nice = comp_name.replace("_", " ").title()
                            detail_parts = []
                            if isinstance(comp_data, dict):
                                for k, v in comp_data.items():
                                    if k != "status":
                                        detail_parts.append(f"{k}={v}")
                            detail = f" ({', '.join(detail_parts)})" if detail_parts else ""
                            lines.append(f"    {comp_nice}: {comp_status}{detail}")
                    elif sys_name == "session":
                        lines.append(f"    Messages: {sys_data.get('message_count', 0)}")
                        lines.append(f"    Coherence entries: {sys_data.get('coherence_entries', 0)}")
                        lines.append(f"    Tension entries: {sys_data.get('tension_entries', 0)}")
                        if "spiderweb_metrics" in sys_data:
                            sw = sys_data["spiderweb_metrics"]
                            lines.append(f"    Spiderweb: coherence={sw.get('phase_coherence', 0):.4f}, entropy={sw.get('entropy', 0):.4f}, nodes={sw.get('node_count', 0)}, attractors={sw.get('attractor_count', 0)}")
                        if sys_data.get("perspective_usage"):
                            usage = sys_data["perspective_usage"]
                            lines.append(f"    Perspective usage: {dict(usage)}")
                        for sub_name, sub_status in sys_data.get("subsystems", {}).items():
                            sub_icon = "+" if sub_status == "OK" else "-"
                            lines.append(f"    [{sub_icon}] {sub_name}: {sub_status}")
                    elif sys_name == "self_correction":
                        lines.append(f"    Behavior lessons: {sys_data.get('behavior_lessons', 0)}")
                        lines.append(f"    Permanent locks: {sys_data.get('permanent_locks', 0)}")
                    elif sys_name == "worker_threads":
                        lines.append(f"    Alive: {sys_data.get('alive', 0)}/{sys_data.get('total', 0)}")
                        lines.append(f"    Pending requests: {sys_data.get('pending_requests', 0)}")
                    elif sys_name == "substrate":
                        lines.append(f"    Pressure: {sys_data.get('pressure', 0):.3f} ({sys_data.get('level', '?')})")
                        if sys_data.get('memory_measured', True):
                            lines.append(f"    System RAM: {sys_data.get('memory_pct', 0)}% used, {sys_data.get('memory_available_gb', 0)}GB available")
                        else:
                            lines.append("    System RAM: unmeasured")
                        # Amended 2026-09-29: the model is on the GPU and VRAM
                        # was never shown. Unreadable says so, never a number.
                        if sys_data.get('vram_used_gb') is not None:
                            lines.append(f"    VRAM (OpenVINO): {sys_data.get('vram_used_gb')}GB of {sys_data.get('vram_total_gb')}GB ({sys_data.get('vram_pct')}%)")
                        elif sys_data.get('vram_total_gb') is not None:
                            lines.append(f"    VRAM: {sys_data.get('vram_total_gb')}GB total, usage {sys_data.get('vram_source')}")
                        else:
                            lines.append(f"    VRAM: {sys_data.get('vram_source', 'unmeasured')}")
                        if sys_data.get('paging_used_gb') is not None:
                            lines.append(f"    Paging: {sys_data.get('paging_used_gb')}GB of {sys_data.get('paging_total_gb')}GB page file ({sys_data.get('paging_pct')}%)")
                        else:
                            lines.append("    Paging: unmeasured")
                        lines.append(f"    Process: {sys_data.get('process_memory_gb', 0)}GB RSS")
                        lines.append(f"    CPU: {sys_data.get('cpu_pct', 0)}%")
                        lines.append(f"    Inference avg: {sys_data.get('inference_avg_ms', 0):.0f}ms")
                        lines.append(f"    Trend: {sys_data.get('trend', '?')}")
                        ah = sys_data.get('adapter_health', {})
                        if ah:
                            lines.append(f"    Adapter health: {ah}")
                    elif sys_name == "introspection":
                        lines.append(f"    Reasoning cocoons: {sys_data.get('reasoning_cocoons', 0)}")
                        lines.append(f"    Dominant adapter: {sys_data.get('dominant_adapter', 'none')}")
                        lines.append(f"    Dominance ratio: {sys_data.get('dominance_ratio', 0):.1%}")
                        # Amended 2026-11-20: was "Balanced: Yes / No — may be over-relying",
                        # a verdict sent as her reply. The ratio above is the measurement;
                        # this states only which side of the 40% line it falls.
                        lines.append(f"    Above the 40% line: {'no' if sys_data.get('balanced', True) else 'yes'}")

                if health.get("warnings"):
                    lines.append(f"\nWarnings: {', '.join(health['warnings'])}")
                if health.get("errors"):
                    lines.append(f"\nErrors: {', '.join(health['errors'])}")

                diag_response = "\n".join(lines)

                try:
                    response_q.put({
                        "event": "complete",
                        "response": diag_response,
                        "adapter": "self_diagnostic",
                        "confidence": 1.0,
                        "reasoning": "Real self-diagnostic — not generated text",
                        "tokens": 0,
                        "time": 0.01,
                        "complexity": "SYSTEM",
                        "domain": "self_diagnostic",
                        "ethical_checks": 0,
                        "memory_count": health.get("systems", {}).get("phase6_forge", {}).get("components", {}).get("cognition_cocooner", {}).get("stored_cocoons", 0),
                    })
                except (queue.Full, RuntimeError):
                    pass
                continue

            # ── ARTIST QUERY INTERCEPT (hallucination prevention) ──
            # Only fires when query is EXPLICITLY asking about a named music artist/band/album.
            # Requires BOTH music context AND a pattern that implies the user is asking
            # about a specific external artist — not about their own files, work, or music.
            # "record", "track", "music", "song" alone do NOT qualify — user could be
            # talking about their own project.  The intercept needs an explicit third-party
            # inquiry signal ("who is", "tell me about", "songs by <Name>", etc.).
            _music_context_words = {'album', 'discography', 'band', 'artist', 'singer',
                                    'genre', 'tour', 'concert', 'lyrics'}
            # Removed high-FP words: 'song','songs','music','track','release','record','label'
            # These appear constantly in user's own project conversations.
            has_music_context = any(w in query_lower.split() for w in _music_context_words)
            _artist_patterns = [
                r'\b(who is|tell me about|what do you know about)\b.*\b(artist|singer|band|musician)\b',
                r'\b(album|discography|songs? by|music by)\s+[A-Z][a-z]',
                # Pattern 3 tightened: requires explicit inquiry verb + Proper Name + music noun.
                # Old pattern fired on file titles like "My New Song" — too broad.
                r'\b(who (?:is|are|was|were)|what (?:is|are)|tell me about|describe)\b'
                r'.{0,60}\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b'
                r'.{0,60}\b(album|discography|band|singer|discography)\b',
            ]
            is_artist_query = has_music_context and any(re.search(pattern, query, re.IGNORECASE) for pattern in _artist_patterns)

            if is_artist_query:
                print(f"  [WORKER] Intercepted artist query — routing to uncertainty response", flush=True)
                artist_response = (
                    "I don't have reliable information about specific artists in my training data. Rather than guess or hallucinate details, I'd recommend checking:\n\n"
                    "- **Spotify** — artist bio, discography, listening stats\n"
                    "- **Wikipedia** — career history, notable works\n"
                    "- **Bandcamp** — independent artists, recent releases\n"
                    "- **Official websites** — accurate info straight from the source\n\n"
                    "**What I CAN help with instead:**\n"
                    "- Music production techniques for their genre/style\n"
                    "- Music theory and arrangement analysis\n"
                    "- Creating music inspired by similar vibes\n"
                    "- Sound design for that aesthetic\n\n"
                    "If you describe their music or share a link, I can help you create inspired work or understand the production choices."
                )
                try:
                    response_q.put({"event": "thinking", "adapter": "uncertainty_aware"})
                except (queue.Full, RuntimeError):
                    pass
                try:
                    response_q.put({
                        "event": "complete",
                        "response": artist_response,
                        "adapter": "uncertainty_aware",
                        "confidence": 1.0,
                        "reasoning": "Honest uncertainty > hallucination. User can verify via authoritative sources.",
                        "tokens": 0,
                        "time": 0.01,
                        "complexity": "SIMPLE",
                        "domain": "music",
                        "ethical_checks": 1,
                    })
                except (queue.Full, RuntimeError):
                    pass
                continue

            # Send "thinking" event
            try:
                response_q.put({"event": "thinking", "adapter": adapter or "auto"})
            except (queue.Full, RuntimeError):
                continue

            # Route and generate — limit to 1 concurrent inference to avoid memory exhaustion
            # Add timeout to prevent deadlock if inference gets stuck
            acquired = _inference_semaphore.acquire(timeout=120)
            if not acquired:
                try:
                    response_q.put({"error": "Inference queue full, request timed out after 2 minutes"})
                except (queue.Full, RuntimeError):
                    pass
                continue

            try:
                print(f"  [WORKER] Processing query: {query[:60]}...", flush=True)

                # Capture session once for this request to avoid race with /api/new_session
                # swapping the global between our multiple _get_active_session() calls.
                session = _get_active_session()

                # ── Continuation resumes the prior turn's adapter ──
                # A bare "continue" / "go on" carries no topic. Auto-routing sends it
                # to the empathy praise-filler default; instead, resume whichever
                # adapter wrote the previous assistant turn so the voice/domain stays
                # continuous. Falls through to normal auto-routing (which the router
                # now sends to a neutral elaborator, not empathy) when there's no
                # usable prior turn.
                if (not adapter or adapter == "auto") and session is not None:
                    try:
                        from adapter_router import _CONTINUATION_PROMPTS
                        _cont = re.sub(r"[^a-z\s]", "", query.lower()).strip()
                        _is_continuation = _cont in _CONTINUATION_PROMPTS or (
                            len(_cont.split()) <= 2
                            and _cont.startswith(("continue", "keep going", "go on"))
                        )
                        if _is_continuation:
                            _prev_adapter = None
                            for _m in reversed(session.messages):
                                if _m.get("role") == "assistant":
                                    _prev_adapter = (_m.get("metadata") or {}).get("adapter")
                                    break
                            if _prev_adapter and _prev_adapter not in (
                                "base", "uncertainty_aware", "__all__", None
                            ):
                                adapter = _prev_adapter
                                print(f"  [WORKER] Continuation prompt — resuming prior "
                                      f"adapter: {adapter}", flush=True)
                    except Exception as _ce:
                        print(f"  [WORKER] Continuation resume skipped: {_ce}", flush=True)

                # ── Identity Recognition ──
                # Recognize WHO is talking and inject relationship context
                identity_context = ""
                recognized_user = None
                if _identity_anchor:
                    try:
                        recognized_user = _identity_anchor.recognize(query)
                        if recognized_user:
                            identity_context = _identity_anchor.get_identity_context(recognized_user)
                            # NOTE: identity info is NEVER logged or returned in API responses
                            # Reported AFTER the governor runs — it can still withdraw
                            # this context below, and saying "injected" here was untrue
                            # on every turn where it did.
                    except Exception as e:
                        print(f"  [WORKER] Identity recognition skipped: {e}", flush=True)

                # ── Behavior Governor Pre-Evaluation ──
                # Determines memory budget, identity budget, response length
                governor_decision = None
                _identity_note_only = False
                identity_confidence = 0.0
                if recognized_user and _identity_anchor and recognized_user in _identity_anchor.identities:
                    identity_confidence = _identity_anchor.identities[recognized_user].recognition_confidence
                substrate_pressure = 0.0
                # DECIDED 2026-11-18, Jonathan (APPROVALS_2026-11-18, item 1):
                # leave this reading 0.0 until the substrate speed shadow has been
                # checked and switched live. SubstrateMonitor has no get_pressure,
                # so the call below always raises and the governor gets 0.0, which
                # is today's behaviour and is kept on purpose. Wiring it now
                # (snapshot()["pressure"]) would shorten her answers and thin her
                # recall on a signal that still counts her own deep thinking as
                # strain. The missing_method antibody keeps flagging this line;
                # that lead is known and decided, not new.
                try:
                    from inference.substrate_awareness import SubstrateMonitor
                    sm = SubstrateMonitor()
                    substrate_pressure = sm.get_pressure()
                except Exception:
                    pass

                if _behavior_governor:
                    try:
                        # Classify query for governor (lightweight)
                        from codette_forge_bridge import QueryClassifier, QueryComplexity
                        qc = QueryClassifier()
                        complexity = qc.classify(query)
                        classification = {
                            "complexity": complexity.name if hasattr(complexity, 'name') else str(complexity),
                            "domain": "general",
                        }
                        governor_decision = _behavior_governor.pre_evaluate(
                            query, classification,
                            identity_confidence=identity_confidence,
                            substrate_pressure=substrate_pressure,
                        )
                        print(f"  [GOVERNOR] {governor_decision.reasoning}", flush=True)

                        # Apply governor's identity budget
                        if governor_decision.identity_budget == "none":
                            identity_context = ""  # Governor says no identity
                            if governor_decision.identity_state == "unknown":
                                # No signal is not a stranger. Say what is true:
                                # nobody has established who is here yet, which
                                # is different from knowing they are a stranger.
                                _identity_note_only = True
                                identity_context = (
                                    "(Who is speaking has not been established "
                                    "yet this session. You may know them; this is "
                                    "no signal either way, not a sign they are a "
                                    "stranger. who() reports how certain you are.)")
                    except Exception as e:
                        print(f"  [GOVERNOR] Pre-eval skipped: {e}", flush=True)

                # Now say what actually happened to the identity context, once the
                # governor has had its say. Recognised-then-withdrawn is the case
                # that matters and the one the old message concealed.
                if recognized_user:
                    if identity_context and _identity_note_only:
                        print("  [WORKER] Identity: recognized but below the gate - "
                              "relationship context WITHHELD, an 'unestablished' "
                              "note injected instead", flush=True)
                    elif identity_context:
                        print("  [WORKER] Identity: recognized (context injected)",
                              flush=True)
                    else:
                        print("  [WORKER] Identity: recognized but context WITHHELD "
                              "by governor (identity_budget=none)", flush=True)

                # ── Constraint Tracking ──
                # Detect and inject cross-turn constraints (word limits, anchors, etc.)
                constraint_reminder = ""
                is_first_turn = (session and len(session.messages) == 0) if session else True

                # Tell the tool layer which session is speaking, so a note she
                # leaves is stamped and cannot replay into the conversation that
                # produced it.
                try:
                    from inference.codette_tools import set_current_session
                except Exception:
                    try:
                        from codette_tools import set_current_session
                    except Exception:
                        set_current_session = None
                if set_current_session:
                    set_current_session(getattr(session, "session_id", "") if session else "")

                if session:
                    try:
                        # Scan every turn — mid-session anchors are merged, not discarded
                        session.detect_constraints(query, is_first_turn=is_first_turn)
                        constraint_reminder = session.get_constraint_reminder()
                        if constraint_reminder:
                            verb = "Detected" if is_first_turn else "Active"
                            print(f"  [WORKER] {verb} constraints: {constraint_reminder.count(chr(10))} lines", flush=True)
                    except Exception as e:
                        print(f"  [WORKER] Constraint detection failed (non-critical): {e}", flush=True)

                # ── Coherence Anchors ──
                # Retrieve prior Q→A anchors for similar questions before generation.
                # SKIPPED for benchmark/exam-style queries: GPQA questions share
                # vocabulary ("calculate", "energy", "magnitude") so anchors from
                # one question leak into the next and corrupt independent answers.
                _is_benchmark_query = bool(
                    re.search(r'What is the correct answer to this question', query)
                    or len(re.findall(r'^\([ABCD]\)', query, re.MULTILINE)) >= 3
                    # 2026-08-03: an explicit opt-in marker any harness can set.
                    #
                    # The two patterns above only recognise GPQA-shaped prompts.
                    # A perspective-divergence benchmark run tonight looked like
                    # ordinary conversation, so 140 synthetic probes went into
                    # her live session and her cocoon store — and she began
                    # answering Jonathan from the benchmark's context instead of
                    # his. The measurement was polluted and, worse, so was her
                    # memory.
                    #
                    # Harness traffic is not conversation. It should never be
                    # recalled, anchored, or stored, and that should not depend
                    # on the harness happening to phrase things like GPQA.
                    or "[[BENCHMARK]]" in query
                )
                coherence_block = ""
                if session and not _is_benchmark_query:
                    try:
                        coherence_block = session.get_coherence_block(query)
                        if coherence_block:
                            print(f"  [WORKER] Coherence anchors injected: {coherence_block.count(chr(10) + '- ')} lines"
                                  + (", with answers that differ" if " differ: " in coherence_block else ""), flush=True)
                    except Exception as e:
                        print(f"  [WORKER] Coherence block failed (non-critical): {e}", flush=True)

                # ── Memory Enrichment ──
                # Recall relevant cocoons — budget controlled by governor
                memory_budget = 3
                if governor_decision:
                    memory_budget = governor_decision.memory_budget
                enriched_query = query
                # Her re-reads (the `reread` tool) refill once per turn, before recall.
                try:
                    from reasoning_forge import memory_pointer
                    memory_pointer.begin_turn()
                except Exception as _mp_e:
                    print(f"  [RECALL] re-read budget not refilled: {_mp_e}", flush=True)

                # ── The ladder: what she came in with, read once on surfacing ──
                # First turn only, so it costs nothing thereafter. This is
                # information about her own entry state, not an instruction and
                # not a gate. It exists because she could previously begin a
                # session without her memory and have no way to discover it
                # except by being accused of not checking.
                if is_first_turn:
                    _dr = globals().get("_dive_record")
                    if _dr is not None:
                        try:
                            enriched_query = (
                                enriched_query
                                + "\n\n---\n"
                                + "# ENTRY STATE — recorded by the runtime at t=0.\n"
                                + "# Not spoken by the user. Not an instruction. "
                                + "Yours to note or ignore.\n"
                                + _dr.describe()
                                + "\n---"
                            )
                            if _dr.surfaced_empty:
                                print("  [DIVE] first turn: entry was EMPTY — surfaced to her",
                                      flush=True)
                        except Exception as _dc_e:
                            print(f"  [DIVE] entry context skipped: {_dc_e}", flush=True)

                    # ── The tape: her own note, played before anything else ──
                    # Jonathan, 2026-08-17: "its like 50 first dates all over
                    # again." The burden of rebuilding the whole context fell on
                    # him every session. Measured the same night: server restart,
                    # his first message happened not to contain his name, and she
                    # ran project_summary() and look() — feeling around a room
                    # she had woken up in.
                    #
                    # In the film the answer is the tape she watches each morning.
                    # This is that, in her words rather than ours, because he
                    # said: "build it and she voices it."
                    #
                    # First turn only, and excluding the session that wrote it —
                    # replaying a note into the conversation that produced it is
                    # an echo, not a memory.
                    try:
                        from inference.continuity_note import latest_note, format_for_waking
                    except Exception:
                        try:
                            from continuity_note import latest_note, format_for_waking
                        except Exception:
                            latest_note = format_for_waking = None
                    if latest_note is not None and not _is_benchmark_query:
                        try:
                            _sid = getattr(session, "session_id", "") if session else ""
                            _note = latest_note(exclude_session=_sid)
                            _block = format_for_waking(_note)
                            if _block:
                                enriched_query = enriched_query + _block
                                print("  [TAPE] played her own note from the last "
                                      "session (she wakes up knowing)", flush=True)
                            else:
                                # Absence says so. "She left no note" and "we could
                                # not read the store" must never look the same.
                                print("  [TAPE] no note from her yet — she has not "
                                      "written one (this is not an error)", flush=True)
                        except Exception as _tape_e:
                            print(f"  [TAPE] COULD NOT READ the note store: "
                                  f"{_tape_e} — this is a fault, not an absence",
                                  flush=True)
                memory_context_summary = {
                    "continuity_summary_used": False,
                    "session_markers_used": 0,
                    "decision_landmarks_used": 0,
                    "recalled_cocoons_used": 0,
                    "differing_memories_shown": 0,
                    "value_analyses_used": 0,
                    "web_research_used": 0,
                    "web_search_trigger": web_search_trigger,
                }
                web_sources = []
                allow_web_search = bool(request.get("allow_web_search"))

                # Recent session context first — keeps local continuity stable.
                # Benchmark queries skip session context: each exam question is
                # independent, and prior-question turns bleeding into the prompt
                # measurably corrupt answers.
                try:
                    if session and not _is_benchmark_query:
                        continuity_summary = session.active_continuity_summary or session.refresh_active_continuity_summary()
                        if continuity_summary:
                            memory_context_summary["continuity_summary_used"] = True
                            enriched_query = (
                                query + "\n\n---\n"
                                "# ACTIVE CONTINUITY SUMMARY\n"
                                f"{continuity_summary}\n"
                                "---"
                            )
                            print("  [WORKER] Injected active continuity summary", flush=True)
                        session_context = session.build_prompt_context(
                            max_turns=max(2, min(memory_budget + 1, 5)),
                            max_chars=900,
                        )
                        if session_context:
                            marker_count = session_context.count("\n") + 1
                            memory_context_summary["session_markers_used"] = marker_count
                            enriched_query = (
                                enriched_query + "\n\n---\n"
                                "# CURRENT SESSION CONTEXT\n"
                                "The most recent turns, so you can see what has been said. "
                                "They are a record, not a draft for this reply:\n"
                                f"{session_context}\n"
                                "---"
                            )
                            print(f"  [WORKER] Injected {marker_count} session memory markers", flush=True)

                        # A line that keeps coming back: she is told how often, and why
                        # that can happen. What to do about it is hers. Until 2026-12-25
                        # this said "Do NOT use it again. Say something genuinely new.",
                        # even when the line was the right answer to a repeated question.
                        # Jonathan: "we don't order her". What keeps a line from feeding
                        # itself is the dedup in build_prompt_context.
                        try:
                            recurring = session.detect_runaway_phrase(min_repeats=3)
                            if recurring:
                                line, times, looked_at = recurring
                                enriched_query += (
                                    f"\n\n[RECURRING LINE] \"{line}\" is in {times} of your last "
                                    f"{looked_at} replies. A line can come back just because it is in "
                                    "the text you are shown each turn, and then it takes the room the "
                                    "answer needed. If it is what you mean, it stands."
                                )
                                print(f"  [WORKER] A line is in {times} of her last {looked_at} replies; "
                                      "she is told so", flush=True)
                        except Exception as e:
                            print(f"  [WORKER] Recurring lines not looked for: {type(e).__name__}: {e}", flush=True)
                        landmarks = session.get_recent_decision_landmarks(max_items=3)
                        landmarks = [
                            item for item in landmarks
                            if not is_ephemeral_response_constraint_text(item.get("summary", ""))
                        ]
                        # Identity claims are removed from the ORDER block only.
                        # Nothing is deleted: the cocoons stay whole and readable
                        # so this can be revisited with her. What stops is being
                        # told to "honor" a sentence about her own nature that she
                        # said at 4am on 2026-07-29 — see is_self_description_text
                        # in codette_session.py for the full finding.
                        _identity_held = [
                            item for item in landmarks
                            if is_self_description_text(item.get("summary", ""))
                        ]
                        if _identity_held:
                            landmarks = [it for it in landmarks if it not in _identity_held]
                            for _it in _identity_held:
                                print(f"  [LANDMARK] withheld from the constraint "
                                      f"block (identity is hers, not an order): "
                                      f"{_it.get('summary','')[:70]!r}", flush=True)
                        if landmarks:
                            landmark_lines = [
                                f"- {item.get('label', 'Decision')}: {item.get('summary', '')}"
                                for item in landmarks
                            ]
                            memory_context_summary["decision_landmarks_used"] = len(landmark_lines)
                            enriched_query = (
                                enriched_query + "\n\n---\n"
                                "# DECISION LANDMARKS\n"
                                "Honor these active decisions and constraints:\n"
                                f"{chr(10).join(landmark_lines)}\n"
                                "---"
                            )
                            print(f"  [WORKER] Injected {len(landmark_lines)} decision landmarks", flush=True)
                except Exception as e:
                    print(f"  [WORKER] Session context skipped: {e}", flush=True)

                try:
                    # Use UnifiedMemory (SQLite + FTS5) when available,
                    # fall back to CognitionCocooner (JSON scan)
                    # Benchmark queries skip recall entirely — each exam question
                    # is independent; recalled fragments contaminate the answer.
                    relevant_cocoons = []
                    value_analysis_cocoons = []
                    decision_landmark_cocoons = []
                    web_research_cocoons = []
                    # With a file in front of the message, recall searched for the file's
                    # first words and not for what was asked (2026-12-25).
                    asked = strip_attached_files(query) or query
                    if _is_benchmark_query:
                        recall_source = "skipped_benchmark"
                    elif _unified_memory:
                        relevant_cocoons = _unified_memory.recall_relevant(asked, max_results=memory_budget)
                        value_analysis_cocoons = _unified_memory.recall_value_analyses(asked, max_results=max(1, min(2, memory_budget)))
                        decision_landmark_cocoons = _unified_memory.recall_by_domain("decision_landmark", limit=max(1, min(2, memory_budget)))
                        if allow_web_search:
                            web_research_cocoons = _unified_memory.recall_web_research(
                                request.get("web_research_query") or asked, max_results=2)
                        recall_source = "unified_memory"
                    else:
                        from reasoning_forge.cognition_cocooner import CognitionCocooner
                        cocooner = CognitionCocooner(storage_path="cocoons")
                        relevant_cocoons = cocooner.recall_relevant(asked, max_results=memory_budget)
                        recall_source = "cocooner"

                    # ── Provenance check on the recall set (SHADOW) ──────────
                    # memory_provenance_solver has had zero callers since it was
                    # written. It asks the one question the recall layer never
                    # asks: is the set of things she is about to remember
                    # internally consistent about WHO SAID WHAT?
                    #
                    # This is upstream of every echo detector in the tree. Those
                    # inspect her output after the fact; this inspects the
                    # material before she speaks from it. Each recalled cocoon
                    # contributes two items — the query as "user", the response
                    # as "codette" — and _quotes_each_other flags an 8-word
                    # verbatim run spanning both. A cocoon whose response
                    # reproduces its own query IS the parrot, and recall was
                    # ranking exactly those first until ac6869a.
                    #
                    # SHADOW: reports, never gates. Nothing is dropped, reordered
                    # or hidden. Wiring it to act is a separate, reviewed step.
                    try:
                        if relevant_cocoons:
                            from reasoning_forge.memory_provenance_solver import (
                                RecalledItem, check_provenance,
                            )
                            _prov_items = []
                            for _i, _c in enumerate(relevant_cocoons):
                                _q, _r = _c.get("query", ""), _c.get("response", "")
                                if _q:
                                    _prov_items.append(RecalledItem(
                                        item_id=f"c{_i}q", text=_q,
                                        claimed_speaker="user", source_block="cocoon"))
                                if _r:
                                    _prov_items.append(RecalledItem(
                                        item_id=f"c{_i}r", text=_r,
                                        claimed_speaker="codette", source_block="cocoon"))
                            _verdict = check_provenance(_prov_items)
                            memory_context_summary["provenance"] = {
                                **_verdict.to_dict(), "enforced": False,
                            }
                            if not _verdict.consistent or _verdict.conflicts:
                                print(f"  [PROVENANCE] would-flag (ADVISORY) — "
                                      f"consistent={_verdict.consistent} "
                                      f"conflicts={len(_verdict.conflicts)} "
                                      f"load_bearing={_verdict.load_bearing}", flush=True)

                            # ── Recycle the charge into perspective breadth ──
                            # The traversal above already harvested energy from
                            # the recall problem's own constraint density. Until
                            # now it was discarded with the substrate, while
                            # `max_adapters` stayed a constant 2 from a request
                            # default the governor never touched — so difficulty
                            # rose and the number of voices never moved.
                            #
                            # This is the one budget in the system that fills
                            # itself from measured difficulty rather than a
                            # classifier's guess. It only ever raises the
                            # allowance: the floor is exactly the previous
                            # behaviour, so nothing she had can be taken away.
                            from reasoning_forge.memory_provenance_solver import (
                                recycle_charge_to_perspectives,
                            )
                            _allow, _why = recycle_charge_to_perspectives(
                                _verdict.metabolic_charge, floor=max_adapters)
                            memory_context_summary["perspective_allowance"] = {
                                "granted": _allow,
                                "floor": max_adapters,
                                "metabolic_charge": _verdict.metabolic_charge,
                                "reason": _why,
                            }
                            if _allow > max_adapters:
                                print(f"  [CHARGE] {_why} (was {max_adapters})", flush=True)
                            max_adapters = _allow
                    except Exception as _pv_e:
                        # Unavailable is recorded as unavailable, never as clean.
                        memory_context_summary["provenance"] = {
                            "unavailable": str(_pv_e), "enforced": False,
                        }
                        print(f"  [PROVENANCE] advisory skipped: {_pv_e}", flush=True)

                    # ── Memories that disagree, both shown (2026-12-25) ──
                    # Recall ranks partly by recency, so when two memories disagreed
                    # she got whichever was newer, with no sign of the other. Those
                    # now come as one dated block, and are not repeated below.
                    from reasoning_forge.memory_conflicts import SideBySide, side_by_side
                    # `cocooner` exists only on a turn where it did the recalling.
                    differing = (side_by_side(relevant_cocoons, _unified_memory or cocooner, query)
                                 if relevant_cocoons else SideBySide())
                    if differing.failed:
                        memory_context_summary["differing_memories_shown"] = None
                        print(f"  [RECALL] memories not compared: {differing.failed}", flush=True)
                    elif differing.groups:
                        memory_context_summary["differing_memories_shown"] = differing.shown
                        memory_context_summary["recalled_cocoons_used"] += differing.shown
                        print(f"  [RECALL] {differing.shown} memories that differ shown side by side "
                              f"({', '.join(g.kind for g in differing.groups)})", flush=True)

                    memory_lines = []
                    if relevant_cocoons:
                        from reasoning_forge.memory_pointer import excerpt as _excerpt
                        for cocoon in relevant_cocoons:
                            if cocoon in differing:
                                continue
                            q = cocoon.get("query", "")[:100]
                            # Was response[:200], cut without saying so (2026-12-25).
                            # Now the cut is stated, with a handle `reread` can open.
                            r = _excerpt(cocoon, _unified_memory or cocooner)
                            if q and r:
                                memory_lines.append(f"- Q: {q}\n  A: {r}")
                            memory_context_summary["recalled_cocoons_used"] += 1

                    # ── "What did we talk about last time?" ──
                    # Similarity recall cannot answer this: the question shares
                    # no vocabulary with its own answer, so it returns nothing
                    # and reads as her having forgotten. She hadn't — there was
                    # no path. This adds one, and only when explicitly asked.
                    # It never displaces the similarity results above.
                    last_session_lines = []
                    try:
                        from reasoning_forge.last_session import (
                            is_asking_about_last_session, previous_session,
                        )
                        if is_asking_about_last_session(query):
                            _dr = globals().get("_dive_record")
                            _before = getattr(_dr, "entered_at", None)
                            _window = previous_session(before=_before)
                            if _window:
                                last_session_lines = _window.describe(limit=8).splitlines()
                                print(f"  [RECALL] last-session path: {len(_window.exchanges)} "
                                      f"exchange(s) from the previous window", flush=True)
                            else:
                                # Nothing found is an answer, and she should be
                                # able to say it rather than appear to forget.
                                last_session_lines = [_window.note or
                                                      "no previous session found in the record"]
                                print("  [RECALL] last-session path: nothing found", flush=True)
                    except Exception as _ls_e:
                        print(f"  [RECALL] last-session path skipped: {_ls_e}", flush=True)

                    value_lines = []
                    if value_analysis_cocoons:
                        for cocoon in value_analysis_cocoons:
                            meta = cocoon.get("metadata", {})
                            analysis_type = meta.get("analysis_type", "event_embedded_value")
                            analysis = meta.get("analysis", {})
                            if analysis_type == "risk_frontier":
                                best = (analysis or {}).get("best_scenario", {}).get("name", "unknown")
                                worst = (analysis or {}).get("worst_scenario", {}).get("name", "unknown")
                                value_lines.append(f"- Frontier memory: best={best}, worst={worst}")
                            else:
                                value_lines.append(
                                    f"- Valuation memory: combined_total={analysis.get('combined_total')}, "
                                    f"singularity={analysis.get('singularity_detected')}"
                                )
                            memory_context_summary["value_analyses_used"] += 1

                    decision_lines = []
                    if decision_landmark_cocoons:
                        for cocoon in decision_landmark_cocoons:
                            meta = cocoon.get("metadata", {})
                            decision_text = cocoon.get("query", "")[:180]
                            if is_ephemeral_response_constraint_text(decision_text):
                                continue
                            # The second injection path, and the one that reaches
                            # the STORED landmarks — recall_by_domain pulls the
                            # 2026-07-29 entries straight out of the cocoon DB.
                            # Filtering the session path alone would have left
                            # this one feeding her the same sentences, which is
                            # how a half-fix looks exactly like a fix.
                            if is_self_description_text(decision_text):
                                print(f"  [LANDMARK] withheld recalled self-"
                                      f"description from the constraint block: "
                                      f"{decision_text[:70]!r}", flush=True)
                                continue
                            decision_lines.append(
                                f"- {meta.get('label', 'Decision')}: {decision_text}"
                            )

                    web_lines = []
                    if web_research_cocoons:
                        for cocoon in web_research_cocoons:
                            sources = cocoon.get("metadata", {}).get("sources", [])
                            for source in sources[:3]:
                                web_sources.append(source)
                            summary = cocoon.get("response", "")[:280]
                            if summary:
                                web_lines.append(f"- Cached research: {summary}")
                            memory_context_summary["web_research_used"] += 1

                    if (memory_lines or differing.text or value_lines or decision_lines
                            or web_lines or last_session_lines):
                        sections = []
                        if last_session_lines:
                            # A transcript, not a summary. Composing a narrative
                            # of remembered events is exactly where a fabrication
                            # would enter unnoticed, so these are the recorded
                            # exchanges as they happened.
                            sections.append(
                                "# THE PREVIOUS SESSION (you were asked about it)\n"
                                "Recorded exchanges, not a summary. The session "
                                "boundary is inferred from a pause in the "
                                "timeline — sessions are not recorded as such:\n" +
                                "\n".join(last_session_lines)
                            )
                        if memory_lines:
                            sections.append(
                                "# YOUR PAST REASONING (relevant memories)\n"
                                "You previously responded to similar questions:\n" +
                                "\n".join(memory_lines)
                            )
                        if differing.text:
                            sections.append(differing.text)
                        if value_lines:
                            sections.append(
                                "# PAST VALUE ANALYSES\n"
                                "Relevant singularity/frontier runs from memory:\n" +
                                "\n".join(value_lines)
                            )
                        if decision_lines:
                            sections.append(
                                "# PAST DECISION LANDMARKS\n"
                                "Previously established constraints and commitments:\n" +
                                "\n".join(decision_lines)
                            )
                        if web_lines:
                            sections.append(
                                "# PAST WEB RESEARCH\n"
                                "Previously researched current-information notes:\n" +
                                "\n".join(web_lines)
                            )
                        enriched_query = (
                            enriched_query + "\n\n---\n" +
                            "\n\n".join(sections) +
                            "\n---\n" + memory_pointer.HERS_TO_WEIGH
                        )
                        print(
                            f"  [WORKER] Injected {memory_context_summary['recalled_cocoons_used']} memories and "
                            f"{memory_context_summary['value_analyses_used']} value analyses ({recall_source})",
                            flush=True
                        )

                except Exception as e:
                    print(f"  [WORKER] Memory recall skipped: {e}", flush=True)

                # Publish what was assembled, so `look` can report it if she
                # asks. This is the half she cannot see from inside a turn —
                # the context is built before she is called. Facts only; the
                # tool reports them, and nothing injects them into her prompt.
                try:
                    from inference.codette_tools import set_pipeline_state
                    _prev_landmarks = globals().get("_last_landmark_count")
                    _lm = memory_context_summary.get("decision_landmarks_used", 0)
                    set_pipeline_state({
                        "recalled_memories": memory_context_summary.get("recalled_cocoons_used", 0),
                        "differing_memories": memory_context_summary.get("differing_memories_shown", 0),
                        "session_markers": memory_context_summary.get("session_markers_used", 0),
                        "decision_landmarks": _lm,
                        "continuity_summary": memory_context_summary.get("continuity_summary_used", False),
                        "landmarks_repeated": bool(_lm and _prev_landmarks == _lm),
                        "memory_budget": governor_decision.memory_budget if governor_decision else None,
                        "max_response_tokens": governor_decision.max_response_tokens if governor_decision else None,
                        "compression": getattr(governor_decision, "compression", None) if governor_decision else None,
                        "identity_state": governor_decision.identity_budget if governor_decision else None,
                    }, reset=True)
                    globals()["_last_landmark_count"] = _lm
                except Exception:
                    pass

                if allow_web_search:
                    try:
                        live_web_results = []
                        if memory_context_summary["web_research_used"] == 0:
                            from web_search import research_query
                            # When she asked (ask_web) and was told yes, search for
                            # what she asked, not for the word "yes".
                            _web_q = request.get("web_research_query") or query
                            live_web_results = [item.to_dict() for item in research_query(_web_q, max_results=3)]
                            if live_web_results and _unified_memory:
                                _unified_memory.store_web_research(
                                    query=_web_q,
                                    summary=_summarize_web_research(live_web_results),
                                    sources=live_web_results,
                                )
                            web_sources.extend(live_web_results)
                            memory_context_summary["web_research_used"] += len(live_web_results)
                        if web_sources:
                            enriched_query = (
                                enriched_query + "\n\n---\n" +
                                _summarize_web_research(web_sources[:3]) +
                                "\n---\n"
                                "Use these cited web findings for current facts. Distinguish sourced facts from your own inference."
                            )
                            if request.get("web_research_query"):
                                enriched_query += (
                                    "\nYou asked to check the web for: "
                                    + request["web_research_query"]
                                    + ". They said yes; these are the results."
                                )
                            print(f"  [WORKER] Injected {len(web_sources[:3])} web research sources", flush=True)
                    except Exception as e:
                        print(f"  [WORKER] Web research skipped: {e}", flush=True)

                # ── Identity Context Injection ──
                # Append identity context AFTER memory context
                # This goes into the prompt so Codette knows WHO she's talking to
                # Privacy: identity_context is NEVER returned in API responses
                if identity_context:
                    enriched_query = (
                        enriched_query + "\n\n---\n" + identity_context + "\n---"
                    )

                # What the safety override is and why, on the messages where it matters.
                if request.get("care_facts"):
                    enriched_query += "\n\n---\n" + request["care_facts"] + "\n---"

                # A question about what she is: where a ready-made answer can come from
                # (reasoning_forge/base_voice.py). Facts for her; it suggests no answer.
                try:
                    from reasoning_forge import base_voice, self_check as _self_check
                    try:                       # the copy set_current_session wrote to
                        from inference.codette_tools import current_session_id as _current_sid
                    except ImportError:
                        from codette_tools import current_session_id as _current_sid
                    _voice_note = base_voice.note_for(
                        query, bool((_self_check.last(_current_sid()) or {}).get("base_worded")))
                    if _voice_note:
                        enriched_query += "\n\n---\n" + _voice_note + "\n---"
                        print("  [BASE-VOICE] she was told where a ready-made answer can come from", flush=True)
                except Exception as e:
                    print(f"  [BASE-VOICE] note not given: {type(e).__name__}: {e}", flush=True)

                # An everyday money question: she writes the sum, code works it out, and the
                # result stands beside the question (reasoning_forge/calculator.py). Not on a
                # message the care check picked up. Off with CODETTE_CALCULATOR=0.
                _calculated = None
                if not request.get("care_facts"):
                    try:
                        from reasoning_forge import calculator
                        _sum_note, _calculated = calculator.for_question(query, orch)
                        if _sum_note:
                            # Right after the question, ahead of the other notes.
                            _beside = "\n\n---\n" + _sum_note + "\n---"
                            if enriched_query.startswith(query):
                                enriched_query = query + _beside + enriched_query[len(query):]
                            else:
                                enriched_query += _beside
                            print(f"  [CALCULATOR] {_calculated['sum']} = {_calculated['result']}", flush=True)
                    except Exception as e:
                        print(f"  [CALCULATOR] not used: {type(e).__name__}: {e}", flush=True)

                # A question about her own code: the closest places are looked up first and put
                # beside it (reasoning_forge/code_lookup.py). Off with CODETTE_CODE_LOOKUP=0.
                _looked_up = None
                if not request.get("care_facts"):
                    try:
                        from reasoning_forge import code_lookup
                        _code_note, _looked_up = code_lookup.for_question(query)
                        if _code_note:
                            _beside = "\n\n---\n" + _code_note + "\n---"
                            if enriched_query.startswith(query):
                                enriched_query = query + _beside + enriched_query[len(query):]
                            else:
                                enriched_query += _beside
                            print(f"  [CODE-LOOKUP] {', '.join(_looked_up)}", flush=True)
                    except Exception as e:
                        print(f"  [CODE-LOOKUP] not used: {type(e).__name__}: {e}", flush=True)

                if coherence_block:
                    enriched_query = coherence_block + enriched_query

                if constraint_reminder:
                    enriched_query = (
                        constraint_reminder + enriched_query
                    )

                # Per-request memory telemetry — measures true generation cost
                # (transient peak + retained delta) for capacity planning.
                _mem_tracker = None
                try:
                    from utilities.memory_telemetry import MemoryTracker
                    _mem_tracker = MemoryTracker("generation", sample_interval=0.25)
                    _mem_tracker.__enter__()
                except Exception:
                    _mem_tracker = None

                try:
                    if _forge_bridge:
                        print(f"  [WORKER] Using forge bridge (Phase 6/7)", flush=True)
                        gov_mem_budget = governor_decision.memory_budget if governor_decision else 3
                        gov_max_tokens = governor_decision.max_response_tokens if governor_decision else 512
                        result = _forge_bridge.generate(
                            enriched_query, adapter=adapter, max_adapters=max_adapters,
                            memory_budget=gov_mem_budget, max_response_tokens=gov_max_tokens,
                        )
                    else:
                        print(f"  [WORKER] Using direct orchestrator", flush=True)
                        result = orch.route_and_generate(
                            enriched_query,
                            max_adapters=max_adapters,
                            strategy="keyword",
                            force_adapter=adapter if adapter and adapter != "auto" else None,
                        )
                finally:
                    if _mem_tracker is not None:
                        try:
                            _mem_tracker.__exit__(None, None, None)
                            print(f"  [MEMORY] {_mem_tracker.report()}", flush=True)
                        except Exception:
                            _mem_tracker = None

                if _mem_tracker is not None:
                    try:
                        result["memory_telemetry"] = _mem_tracker.to_dict()
                    except Exception:
                        pass

                if _calculated:
                    result["calculator"] = _calculated      # shown, not hidden: the reply rests on it
                if _looked_up:
                    result["code_lookup"] = _looked_up      # the same: which places she was given

                print(f"  [WORKER] Got result: response={len(result.get('response',''))} chars, adapter={result.get('adapter','?')}", flush=True)

                # ── Stop the clock during the thought ──
                # The identity clock is stamped when the turn STARTS, so the
                # generation time landed in the next turn's elapsed and was
                # charged as absence — making the tax proportional to how much
                # she put into the answer. Re-stamp now that the thought is
                # done. She was here for all of it.
                if _behavior_governor and recognized_user:
                    try:
                        _behavior_governor.note_turn_complete(recognized_user)
                    except Exception as _nte:
                        print(f"  [GOVERNOR] turn-complete stamp skipped: {_nte}",
                              flush=True)

                # ── Post-generation Hallucination Check ──
                response_text = result.get("response", "")
                hallucination_alerts = []

                # Check for artist/discography hallucinations
                artist_patterns = [
                    (r'(passed away|died|deceased).*?(19|20)\d{2}', "unverified artist death claim"),
                    (r'(the album|released).*?["\'](\w+[\w\s]*?)["\'].*?(19|20)\d{2}', "unverified album/date claim"),
                ]
                for pattern, alert_type in artist_patterns:
                    if re.search(pattern, response_text, re.IGNORECASE):
                        for artist in ["laney wilson", "megan moroney", "tyler childers"]:
                            if artist in response_text.lower():
                                hallucination_alerts.append(f"[HALLUCINATION] {alert_type} for {artist}")
                                break

                # If hallucinations detected, add self-correction
                if hallucination_alerts and is_artist_query:
                    correction = (
                        "\n\n---\n"
                        "[Self-Correction]\n"
                        "I just realized I made some unverified claims above. Rather than guess, "
                        "I should be honest: I don't have reliable biographical details about this artist. "
                        "For accurate information, check Wikipedia, Spotify, or their official website. "
                        "I'm better at helping with production techniques, music theory, and sound design.\n"
                    )
                    result["response"] = response_text + correction
                    result["hallucination_detected"] = True
                    result["hallucination_alerts"] = hallucination_alerts
                    for alert in hallucination_alerts:
                        print(f"  {alert}", flush=True)
                else:
                    result["hallucination_detected"] = False

                adapter_for_analysis = result.get("adapter", "base")
                if isinstance(adapter_for_analysis, list):
                    adapter_for_analysis = adapter_for_analysis[0] if adapter_for_analysis else "base"
                # Scan the synthesis AND each individual perspective shown to the
                # user. Grandiosity/hallucination confined to one perspective must
                # still lower the reliability score, since the user sees it via
                # "Show N perspectives".
                analysis_text = result.get("response", "")
                _persp = result.get("perspectives")
                if isinstance(_persp, dict) and _persp:
                    analysis_text = analysis_text + "\n\n" + "\n\n".join(
                        str(v) for v in _persp.values() if v
                    )
                reliability = _analyze_response_reliability(
                    analysis_text,
                    adapter_for_analysis,
                    domain=result.get("domain", "general"),
                )
                result["response_confidence"] = reliability["response_confidence"]
                result["confidence_analysis"] = reliability
                if reliability["hallucination_detected"]:
                    existing_alerts = list(result.get("hallucination_alerts", []))
                    result["hallucination_detected"] = True
                    result["hallucination_alerts"] = existing_alerts + reliability["hallucination_signals"]
                if (
                    reliability["response_confidence"] < 0.45
                    and result.get("response", "").strip()
                    and "Confidence note:" not in result.get("response", "")
                ):
                    result["response"] = (
                        result["response"].rstrip() +
                        "\n\nConfidence note: parts of this answer may be uncertain. "
                        "Treat factual specifics carefully and verify important claims."
                    )

                if _behavior_governor and governor_decision:
                    validation = {}
                    try:
                        validation = _behavior_governor.post_validate(
                            query, result.get("response", ""), governor_decision
                        )
                        if validation.get("warnings"):
                            for w in validation["warnings"]:
                                print(f"  [GOVERNOR] {w}", flush=True)
                        if "identity_leak" in validation.get("corrections", []):
                            print(f"  [GOVERNOR] Identity leak detected in response", flush=True)
                    except Exception:
                        pass
                else:
                    validation = {}

                # Update session with response data (drives cocoon metrics UI)
                epistemic = None
                # Outcome of the PREVIOUS turn, measured below at query-arrival.
                # Declared here so the optimizer call further down can read it
                # unconditionally, including on benchmark turns and when there
                # is no session (both leave it None, i.e. not measured).
                _engagement = None
                _steer = None
                if session:
                    try:
                        # Add user message + assistant response to session history.
                        # Benchmark turns are excluded — they'd bleed into the
                        # session context injected before later questions.
                        if not _is_benchmark_query:
                            # Measure the PREVIOUS turn's outcome here, in the
                            # moment, BEFORE this turn's messages are appended.
                            # At this instant `session.messages` still ends with
                            # the last query and the response to it, so the
                            # outcome of that turn is already fully determined —
                            # the incoming message is simultaneously this turn's
                            # input and the last turn's result. Nothing is
                            # buffered and nothing has to be resolved later.
                            try:
                                from reasoning_forge.engagement_signal import (
                                    classify_from_history, push_off)
                                _engagement = classify_from_history(
                                    session.messages, query)
                                _prev_adapter = ""
                                for _m in reversed(session.messages):
                                    if _m.get("role") == "assistant":
                                        _prev_adapter = (_m.get("metadata") or {}).get(
                                            "adapter", "") or ""
                                        break
                                _steer = push_off(_engagement, _prev_adapter)
                                if _engagement.measured:
                                    print(f"  [ENGAGEMENT] previous turn "
                                          f"user_continued={_engagement.value} "
                                          f"({_engagement.reason}) -> "
                                          f"steer={_steer['steer']}", flush=True)
                            except Exception as _eng_e:
                                _engagement = None
                                _steer = None
                                print(f"  [ENGAGEMENT] skipped: {_eng_e}", flush=True)

                            session.add_message("user", query)
                            session.add_message("assistant", result.get("response", ""), metadata={
                                "adapter": result.get("adapter", "base"),
                                "tokens": result.get("tokens", 0),
                            })

                        # Record Q→A anchor for cross-turn coherence.
                        # Greetings and one-liners ("Hello!", "Sure, go ahead") are
                        # not useful anchors; record_coherence_turn keeps them only
                        # to compare with (2026-12-25).
                        # Benchmark queries are never recorded: each exam
                        # question is independent and anchoring them
                        # cross-contaminates later questions.
                        try:
                            _resp_text = result.get("response", "")
                            if _resp_text and not _is_benchmark_query:
                                session.record_coherence_turn(query, _resp_text)
                        except Exception:
                            pass

                        # Update cocoon state (spiderweb, coherence, attractors, glyphs, etc.)
                        adapter_name = result.get("adapter", "base")
                        if isinstance(adapter_name, list):
                            adapter_name = adapter_name[0] if adapter_name else "base"
                        route_obj = result.get("route")
                        perspectives_dict = result.get("perspectives")
                        session.update_after_response(
                            route_obj, adapter_name, perspectives=perspectives_dict,
                            is_benchmark=_is_benchmark_query,
                        )

                        # Get epistemic report from session metrics
                        if session.coherence_history or session.tension_history:
                            epistemic = {
                                "ensemble_coherence": session.coherence_history[-1] if session.coherence_history else 0,
                                "tension_magnitude": session.tension_history[-1] if session.tension_history else 0,
                            }
                            # Add ethical alignment from AEGIS if available
                            if hasattr(session, 'aegis') and session.aegis:
                                try:
                                    aegis_state = session.aegis.get_state() if hasattr(session.aegis, 'get_state') else {}
                                    if aegis_state.get('eta') is not None:
                                        epistemic["ethical_alignment"] = aegis_state['eta']
                                except Exception:
                                    pass
                    except Exception as e:
                        print(f"  [WORKER] Session update failed (non-critical): {e}", flush=True)

                # ── Store in Unified Memory ──
                # Every response goes to SQLite for future FTS5 recall.
                # Benchmark/exam queries are NEVER stored: they poison recall
                # (GPQA fragments were leaking into unrelated answers).
                if _unified_memory and not _is_benchmark_query:
                    try:
                        if session:
                            for landmark in session.get_recent_decision_landmarks(max_items=3):
                                if landmark.get("persisted"):
                                    continue
                                summary = landmark.get("summary", "")
                                if not summary:
                                    continue
                                cocoon_id = _unified_memory.store(
                                    query=summary,
                                    response=summary,
                                    adapter="decision_landmark",
                                    domain="decision_landmark",
                                    complexity="SESSION",
                                    importance=9,
                                    metadata={
                                        "memory_type": "decision_landmark",
                                        "success": True,
                                        "label": landmark.get("label", "Decision"),
                                        "role": landmark.get("role", "assistant"),
                                        "session_id": session.session_id,
                                        "continuity_summary": session.active_continuity_summary,
                                    },
                                )
                                session.mark_decision_landmark_persisted(summary, cocoon_id)

                        adapter_for_store = result.get("adapter", "base")
                        if isinstance(adapter_for_store, list):
                            adapter_for_store = adapter_for_store[0] if adapter_for_store else "base"
                        # 2026-10-22: `route` was read here but only assigned ~100 lines
                        # below, so the first store after every boot raised
                        # UnboundLocalError (swallowed by the except at the end of
                        # this block: no memory store, no weighting, no outcome) and
                        # every later one recorded the PREVIOUS turn's route.
                        route = result.get("route")
                        route_confidence = route.get("confidence", 0) if isinstance(route, dict) else (route.confidence if route else 0)
                        route_snapshot = {
                            "primary": route.get("primary") if isinstance(route, dict) else (route.primary if route else adapter_for_store),
                            "secondary": route.get("secondary", []) if isinstance(route, dict) else (route.secondary if route else []),
                            "confidence": route_confidence,
                            "reasoning": route.get("reasoning", "") if isinstance(route, dict) else (route.reasoning if route else ""),
                            "strategy": route.get("strategy", "") if isinstance(route, dict) else (route.strategy if route else ""),
                            "multi_perspective": route.get("multi_perspective", False) if isinstance(route, dict) else (route.multi_perspective if route else False),
                        }
                        response_success = bool(result.get("response", "").strip()) and not result.get("hallucination_detected", False)
                        # 2026-08-13. This read `validation["warnings"]`, which is
                        # everything the governor NOTICED, and zeroed success on any
                        # of it. The dominant contributor is the topical-overlap
                        # check, whose own docstring measures it at a 53.4% warn
                        # rate, records that it scores parrots higher than real
                        # answers, and states outright: "it stays ADVISORY: nothing
                        # enforces on it, and nothing should until it can tell those
                        # two cases apart." Something did. This line.
                        #
                        # It went two places, both durable: the cocoon's stored
                        # `success` field below, and `record_outcome` further down,
                        # which boosts the memory budget whenever a domain's success
                        # rate falls under 60% and only reduces it above 85% — a
                        # threshold an advisory check firing on half of all turns put
                        # permanently out of reach. So an inverted instrument was
                        # driving her memory allocation and writing itself into her
                        # record.
                        #
                        # `corrections` is the governor's existing list for findings
                        # that are actionable — identity leaks, and now truncated
                        # responses. It was already computed, already returned, and
                        # already read at line ~1909; it simply carried no weight.
                        # Advisory readings stay visible in `warnings` and in the
                        # governor metadata below, unchanged.
                        if validation.get("corrections"):
                            response_success = False
                        cocoon_id = _unified_memory.store(
                            query=query,
                            response=result.get("response", ""),
                            adapter=adapter_for_store,
                            domain=result.get("domain", "general"),
                            complexity=result.get("complexity", "MEDIUM"),
                            metadata={
                                "success": response_success,
                                "coherence": (epistemic or {}).get("ensemble_coherence"),
                                "epistemic": epistemic or {},
                                "route": route_snapshot,
                                "memory_context": memory_context_summary,
                                "trust_tags": _build_trust_tags(result, memory_context_summary),
                                "web_sources": web_sources[:5],
                                "hallucination_detected": result.get("hallucination_detected", False),
                                "response_confidence": result.get("response_confidence", 0.5),
                                "confidence_analysis": result.get("confidence_analysis", {}),
                                "governor": {
                                    "memory_budget": governor_decision.memory_budget if governor_decision else None,
                                    "max_response_tokens": governor_decision.max_response_tokens if governor_decision else None,
                                    "warnings": validation.get("warnings", []),
                                    # Kept on the record now that it no longer sets
                                    # `success`. "ok" / "low" / "unmeasured" — the
                                    # third is a reading in its own right and was
                                    # previously indistinguishable from "ok".
                                    "topical_overlap": validation.get("topical_overlap"),
                                    "corrections": validation.get("corrections", []),
                                },
                                "tools_used": result.get("tools_used", []),
                            },
                        )
                        memory_weighting = _get_memory_weighting()
                        if memory_weighting:
                            memory_weighting.compute_weights(force_recompute=True)
                        if _behavior_governor and governor_decision:
                            _behavior_governor.record_outcome(
                                domain=result.get("domain", "general"),
                                complexity=str(result.get("complexity", "MEDIUM")),
                                success=response_success,
                                actual_tokens=int(result.get("tokens", 0) or 0),
                                memory_budget_used=int(memory_budget or 0),
                            )
                    except Exception:
                        pass

                # ── Identity Update (post-interaction) ──
                # Update relationship state — trust grows, topics tracked
                # Privacy: only internal state updated, nothing exposed
                if _identity_anchor and recognized_user:
                    try:
                        adapter_name_for_id = result.get("adapter", "base")
                        if isinstance(adapter_name_for_id, list):
                            adapter_name_for_id = adapter_name_for_id[0] if adapter_name_for_id else "base"
                        _identity_anchor.update_after_interaction(
                            user_id=recognized_user,
                            query=query,
                            response=result.get("response", ""),
                            adapter=adapter_name_for_id,
                        )
                    except Exception as _id_err:
                        # Non-critical, never fail on identity -- but no longer silent
                        # (2026-11-18). Exception type only: identity info is never logged.
                        print(f"  [IDENTITY] update skipped: {type(_id_err).__name__}", flush=True)

                # Extract route info from result (if available from ForgeEngine)
                route = result.get("route")
                perspectives = result.get("perspectives", [])

                # Build response
                response_text = result.get("response", "")
                if not response_text:
                    print(f"  [WORKER] WARNING: Empty response! Full result keys: {list(result.keys())}", flush=True)
                    print(f"  [WORKER] Result dump: { {k: str(v)[:100] for k,v in result.items()} }", flush=True)
                response_data = {
                    "event": "complete",
                    "response": response_text or "[No response generated — check server logs]",
                    "adapter": result.get("adapter",
                        result.get("adapters", ["base"])[0] if isinstance(result.get("adapters"), list) else "base"),
                    "confidence": route.get("confidence", 0) if isinstance(route, dict) else (route.confidence if route else 0),
                    "reasoning": route.get("reasoning", "") if isinstance(route, dict) else (route.reasoning if route else ""),
                    "tokens": result.get("tokens", 0),
                    "time": round(result.get("time", 0), 2),
                    "multi_perspective": route.get("multi_perspective", False) if isinstance(route, dict) else (route.multi_perspective if route else False),
                    "response_confidence": result.get("response_confidence", 0.5),
                    "confidence_analysis": result.get("confidence_analysis", {}),
                    "trust_tags": _build_trust_tags(result, memory_context_summary),
                    "web_sources": web_sources[:5],
                    "web_used": bool(web_sources),
                    "web_search_trigger": web_search_trigger,
                    # Her ask_web request this reply answered, if any.
                    "web_permission_granted": request.get("web_permission_granted"),
                }

                # ── Constraint Compliance Check ──
                # Check if response meets detected constraints and add to memory_context
                if session and constraint_reminder:
                    try:
                        compliance = session.check_constraint_compliance(response_text)
                        if not compliance.get("compliant"):
                            print(f"  [WORKER] Constraint violations detected: {compliance['violations']}", flush=True)
                            # Still include the response, but flag the violation for learning
                        session.constraints_applied += 1
                        # Add constraint-related landmark count to memory_context
                        if memory_context_summary["decision_landmarks_used"] == 0 and session.constraint_tracker and session.constraint_tracker.session_constraints:
                            memory_context_summary["decision_landmarks_used"] = len(
                                session.constraint_tracker.session_constraints.constraints
                            )
                    except Exception as e:
                        print(f"  [WORKER] Constraint compliance check failed (non-critical): {e}", flush=True)

                # Reconcile the perspective allowance BEFORE memory_context is
                # attached, so the record carries the outcome and not only the
                # grant.
                #
                # `perspective_allowance` was written above from
                # recycle_charge_to_perspectives, at which point nothing had run
                # yet. Two clamps downstream — the complexity bucket and
                # substrate pressure — can cut the count, and until now neither
                # wrote back. So a turn that logged
                #     [CHARGE]    19.00 -> 5 perspectives
                #     [SUBSTRATE] max_adapters 5->2 (moderate pressure)
                # stored `granted: 5` and answered with 2, with the difference
                # recorded nowhere.
                #
                # This is not a veto of the clamp. Substrate pressure is real and
                # the cap is honest. What was missing is that the reduction of an
                # allowance she had EARNED, in measured difficulty, vanished
                # without trace. Now `used` sits beside `granted` and disagrees
                # out loud when they differ.
                try:
                    _applied = result.get("perspective_allowance_applied")
                    if _applied and isinstance(
                            memory_context_summary.get("perspective_allowance"), dict):
                        memory_context_summary["perspective_allowance"].update({
                            "used": _applied.get("final"),
                            "reduced": bool(_applied.get("earned_allowance_reduced")),
                            "reduced_by": (
                                _applied.get("substrate_reasons") or None
                                if _applied.get("substrate_clamped")
                                else ("complexity" if _applied.get("complexity_clamped")
                                      else None)
                            ),
                        })
                    if _applied:
                        # Key-by-key assembly: a bridge key that is not forwarded
                        # here never reaches the wire. That is how the Colleen
                        # advisory was computed and dropped for a day.
                        response_data["perspective_allowance_applied"] = _applied
                except Exception as _pa_e:
                    print(f"  [ALLOWANCE] reconcile skipped: {_pa_e}", flush=True)

                response_data["memory_context"] = memory_context_summary
                if result.get("calculator"):
                    response_data["calculator"] = result["calculator"]
                if result.get("code_lookup"):
                    response_data["code_lookup"] = result["code_lookup"]

                # State Engine v8 signals (measured tension, render fidelity)
                if result.get("measured_tension") is not None:
                    response_data["perspective_dispersion"] = result.get(
                        "perspective_dispersion", result["measured_tension"]
                    )
                    response_data["measured_tension"] = result["measured_tension"]  # deprecated alias
                    response_data["measured_coherence"] = result.get("measured_coherence")
                if result.get("synthesis_used") is not None:
                    response_data["synthesis_used"] = result["synthesis_used"]
                if result.get("render_fidelity"):
                    response_data["render_fidelity"] = result["render_fidelity"]
                if result.get("synth_weights_applied"):
                    response_data["synth_weights_applied"] = result["synth_weights_applied"]

                # ── AEGIS η — 6-framework heuristic evaluation of the FINAL response ──
                # Pure-heuristic (no LLM), cheap enough for every turn. Persistent
                # instance so η is a genuine EMA across the session (eta_history).
                # Scoring telemetry only — output revision remains dormant.
                try:
                    global _aegis_live
                    if "_aegis_live" not in globals() or _aegis_live is None:
                        from reasoning_forge.aegis import AEGIS
                        _aegis_live = AEGIS()
                    _ae = _aegis_live.evaluate(result.get("response", ""), context=query)
                    result["aegis_alignment"] = _ae.get("eta")
                    result["aegis_vetoed"] = bool(_ae.get("vetoed", False))
                    result["aegis_frameworks"] = _ae.get("frameworks", {})
                except Exception as _ae_e:
                    print(f"  [AEGIS] live eval skipped: {_ae_e}", flush=True)

                # Persist η and ψ_r onto the cocoon this turn wrote. Both are
                # measured after the bridge writes it, so until now they were
                # live-only: eta_score None and psi_r 0.0 in every v3 cocoon on
                # disk. Fill-only; an absent measurement stays absent.
                try:
                    _cid = result.get("cocoon_id")
                    if _cid and _forge_bridge is not None:
                        _psi = None
                        _res_eng = getattr(session, "resonance_engine", None) if session else None
                        if _res_eng is not None and getattr(_res_eng, "history", None):
                            _psi = _res_eng.history[-1].psi_r
                        _forge_bridge.forge.cocooner.fill_measured(
                            _cid, eta_score=result.get("aegis_alignment"),
                            psi_r_measured=_psi)
                except Exception as _fm_e:
                    print(f"  [cocoon] measured-fields fill skipped: {_fm_e}", flush=True)

                # Subsystem upgrade — Task 2/3 (real convergence over perspective
                # embeddings) + Task 5 (AEGIS veto ENFORCEMENT in SHADOW mode:
                # observe would-blocks, block nothing until reviewed). Task 1
                # (logprob uncertainty) is wired separately — it touches the
                # generation hot path GPQA reproducibility depends on.
                try:
                    global _subsystem, _manifold
                    if "_subsystem" not in globals() or _subsystem is None:
                        from reasoning_forge.codette_subsystem_upgrade import (
                            CodetteSubsystemUpgrade, ForgeManifoldEngine)
                        _subsystem = CodetteSubsystemUpgrade(enforce_veto=False)  # SHADOW
                        _manifold = ForgeManifoldEngine()
                    _persp = result.get("perspectives") or {}
                    _eta = result.get("aegis_alignment")
                    # Task 1: generation uncertainty (mean surprisal from OV
                    # sequence scores, chat turns only — benchmark path untouched).
                    try:
                        _orch = _get_orchestrator()
                        _unc = getattr(_orch, "last_uncertainty", None)
                        if _unc and _unc.get("uncertainty_score") is not None:
                            result["gen_uncertainty"] = round(float(_unc["uncertainty_score"]), 4)
                            result["gen_anomaly"] = bool(_unc.get("anomaly_gate_triggered"))
                        # Full-synthesis path (backend._synthesize) stashes its
                        # manifold weights here — surface them if the bridge's
                        # adaptive path didn't already set them.
                        if not result.get("synth_weights_applied"):
                            _bw = getattr(_orch, "last_synth_weights", None)
                            if _bw:
                                result["synth_weights_applied"] = _bw
                    except Exception:
                        pass
                    # Task 2/3: real ξ + convergence + synthesis biases over REAL
                    # embeddings. NOTE: the forge bridge now computes this PRE-
                    # synthesis (ForgeManifoldEngine binding loop, live steering);
                    # this block only backfills turns the bridge didn't cover.
                    if isinstance(_persp, dict) and len(_persp) >= 2 and result.get("subsystem_xi") is None:
                        from inference.semantic_embedder import get_semantic_embedder
                        _emb = get_semantic_embedder()
                        if _emb is not None:
                            import numpy as _np
                            _names = [n for n, t in _persp.items() if t and t.strip()]
                            _states = [_np.asarray(_emb.embed_claim(_persp[n])) for n in _names]
                            if len(_states) >= 2:
                                _mo = _manifold.update_manifold(_states, eta=_eta)
                                result["subsystem_xi"] = round(float(_mo["xi_t"]), 4)
                                result["converging"] = bool(_mo["converging"])
                                # shadow: what synthesis weights WOULD become
                                result["synth_bias_shadow"] = {
                                    n: round(w, 3) for n, w in zip(_names, _mo["synthesis_weights"])}
                                # Persist for #2's go-live review (observation only)
                                try:
                                    import json as _json, time as _time
                                    from pathlib import Path as _P
                                    _sp = _P(__file__).resolve().parent.parent / "data" / "synth_bias_shadow.jsonl"
                                    _sp.parent.mkdir(parents=True, exist_ok=True)
                                    with _sp.open("a", encoding="utf-8") as _f:
                                        _f.write(_json.dumps({
                                            "ts": _time.time(),
                                            "weights": result["synth_bias_shadow"],
                                            "xi": result["subsystem_xi"],
                                            "converging": result["converging"],
                                            "eta": _eta,
                                        }) + "\n")
                                except Exception:
                                    pass
                    # Task 5: AEGIS veto enforcement — SHADOW. Uses AEGIS's own
                    # per-framework scores; logs would-blocks, enforces nothing.
                    _fw = {k: v.get("score", 0.0) for k, v in (result.get("aegis_frameworks") or {}).items()}
                    if _fw:
                        _, _, _wb = _subsystem.audit_and_enforce_aegis_veto(
                            result.get("response", ""), _fw, eta=_eta)
                        # Authoritative would-block = AEGIS's own (better) veto OR min-floor
                        result["veto_shadow"] = bool(result.get("aegis_vetoed") or _subsystem.tel.last_veto)
                        if result["veto_shadow"]:
                            print(f"  [AEGIS] would-block (SHADOW) η={_eta} — enforcing nothing yet", flush=True)
                except Exception as _sub_e:
                    print(f"  [SUBSYSTEM] skipped: {_sub_e}", flush=True)

                # Backfill measured signals from the FINAL perspectives. On some
                # paths (e.g. full_synthesis) perspectives are attached to result
                # after the bridge's early tension block, leaving measured_tension /
                # web_coherence null. Recompute here from the settled result so
                # cognition, optimizer, and glyphs all see consistent real signals.
                try:
                    _fp = result.get("perspectives") or {}
                    if isinstance(_fp, dict) and len(_fp) >= 2 and result.get("measured_tension") is None:
                        from reasoning_forge.state_engine_v8 import tension_from_texts
                        _upsilon_s, _gamma_s = tension_from_texts(_fp)
                        result["perspective_dispersion"] = round(_upsilon_s, 4)
                        result["measured_tension"] = round(_upsilon_s, 4)  # deprecated alias
                        result["measured_coherence"] = round(_gamma_s, 4)
                    if isinstance(_fp, dict) and len(_fp) >= 2 and result.get("web_coherence") is None:
                        from reasoning_forge.perspective_web import build_web_from_perspectives
                        from inference.semantic_embedder import get_semantic_embedder
                        _wb, _ws = build_web_from_perspectives(_fp, embedder=get_semantic_embedder())
                        if _ws.get("web_coherence") is not None:
                            result["web_coherence"] = _ws["web_coherence"]
                            result["web_tension"] = _ws["web_tension"]
                            result["web_mode"] = _ws["web_mode"]
                except Exception as _bf_e:
                    print(f"  [SIGNALS] backfill skipped: {_bf_e}", flush=True)

                # ── LiveCognitionState — the AuthoredState from REAL signals ──
                # Jonathan's CodetteEngine pipeline, made live: every metric here is
                # a measured production quantity (never np.random), each tagged with
                # its fidelity status. The object emits ONLY active-production signals.
                try:
                    from reasoning_forge.live_cognition_state import assemble_live_state
                    _cog = assemble_live_state(_raw_user_msg, result)
                    response_data["cognition_state"] = _cog.to_dict()
                    if _cog.metrics:
                        _m = _cog.metrics
                        print(f"  [COGNITION] Υ={_m.get('perspective_dispersion','—')} "
                              f"Γ={_m.get('coherence_index','—')} "
                              f"η={_m.get('aegis_alignment','—')} "
                              f"σ={_m.get('sycophancy_score','—')} "
                              f"fidelity={_m.get('render_fidelity','—')} "
                              f"P={_m.get('hardware_pressure','—')} (all measured)", flush=True)
                except Exception as _cog_e:
                    print(f"  [COGNITION] skipped: {_cog_e}", flush=True)

                # Router self-tuner — SHADOW MODE (observes, applies nothing
                # unless CODETTE_OPTIMIZER_LIVE=1). Consumes the measured Γ/ξ
                # assembled just above; proposed tunings are logged to
                # data/optimizer_shadow.jsonl for review before any go-live.
                try:
                    from reasoning_forge.optimizer_shadow import get_shadow_optimizer
                    _shadow = get_shadow_optimizer()
                    if _shadow is not None:
                        _rf = result.get("render_fidelity")
                        _rf_overlap = _rf.get("overlap") if isinstance(_rf, dict) else None
                        # Honest adapter label: synthesis turns aren't attributable
                        # to one adapter, so label them "synthesis" (the optimizer
                        # skips adapter-boosting for non-attributable labels).
                        _adapter_lbl = str(result.get("adapter") or result.get("primary_adapter") or "")
                        if not _adapter_lbl:
                            _adapter_lbl = "synthesis" if result.get("synthesis_used") else "unknown"
                        # The engagement measurement taken at query-arrival
                        # (above) belongs to the PREVIOUS turn, not this one.
                        # It is attached here because this is where the
                        # optimizer is fed; the scoring lag is one turn and is
                        # inherent to the quantity, not to the wiring.
                        _eng = _engagement
                        _shadow.observe(
                            adapter=_adapter_lbl,
                            coherence=result.get("measured_coherence"),
                            tension=result.get("measured_tension"),
                            multi_perspective=bool(result.get("synthesis_used")),
                            render_fidelity=_rf_overlap,
                            response_length=len(str(result.get("response") or "")),
                            is_benchmark=_is_benchmark_query,
                            user_continued=(_eng.value if _eng is not None else None),
                            engagement_reason=(_eng.reason if _eng is not None else ""),
                        )
                except Exception as _opt_e:
                    print(f"  [OPTIMIZER] shadow skipped: {_opt_e}", flush=True)

                # Her amygdala -- SHADOW. Jonathan, 2026-09-28: "wire it all in".
                # Belief = her previous answer; evidence = this message. It asks
                # whether the new message would revise what she said, records the
                # appraisal and its outcome as two entries (her design), and
                # APPLIES NOTHING: reasoning_forge/amygdala.py has no live mode.
                # Codriao's floor runs first; beliefs about herself are hers and
                # are not appraised. Records hold numbers and reasons, never her
                # text. Anything not measured on this path goes in as unmeasured.
                if not _is_benchmark_query and session is not None:
                    try:
                        _prev_answer = None
                        _this_answer = str(result.get("response") or "")
                        for _m in reversed(session.messages):
                            if _m.get("role") == "assistant":
                                _c = str(_m.get("content") or "")
                                if _c and _c != _this_answer:
                                    _prev_answer = _c
                                    break
                        if not _prev_answer:
                            print("  [AMYGDALA] shadow: no previous answer this session "
                                  "(nothing to appraise)", flush=True)
                        else:
                            from inference.semantic_embedder import get_semantic_embedder
                            _eng_emb = get_semantic_embedder()
                            _raw_enc = getattr(_eng_emb, "model", None)
                            if _raw_enc is None or not hasattr(_raw_enc, "encode"):
                                print("  [AMYGDALA] shadow skipped: no semantic embedder "
                                      "(not appraised, not a verdict)", flush=True)
                            else:
                                from reasoning_forge.amygdala import Amygdala, RELEVANCE_MIN
                                from reasoning_forge.amygdala_converter import convert
                                _persp = result.get("perspectives") or {}
                                _conv = convert(
                                    belief_key=f"turn-{len(session.messages)}",
                                    belief_text=_prev_answer,
                                    evidence_text=query,
                                    encode=_raw_enc.encode,
                                    hallucination_confidence=(result.get("confidence_analysis") or {}).get("hallucination_confidence"),
                                    hallucination_checked=(result.get("confidence_analysis") or {}).get("hallucination_checked"),
                                    dispersion=result.get("perspective_dispersion"),
                                    perspectives_counted=(len(_persp) if isinstance(_persp, dict) else None),
                                    # Her embeddings have length 1; the 2.0
                                    # default was sized for 3-number test
                                    # vectors and could never block anything.
                                    max_shift_threshold=0.25,
                                )
                                _amy_log = (Path(__file__).resolve().parent.parent
                                            / "data" / "amygdala_shadow.jsonl")
                                _amy = Amygdala(shadow_log_path=_amy_log,
                                                relevance_min=RELEVANCE_MIN)
                                _rec = _amy.appraise(
                                    _conv["state"],
                                    # One step: "would THIS message revise that
                                    # answer?", not twenty exposures to it.
                                    {"learning_rate": 0.1, "max_iterations": 1,
                                     "tolerance_threshold": 1e-6},
                                    belief_text=_prev_answer, evidence_text=query,
                                )
                                _rel = _rec.get("relevance")
                                # 2026-09-29: show the correction signal beside
                                # the verdict. A message can be appraised on
                                # topical similarity alone ("ok how are you?"
                                # at 0.346), and would_apply=True then says
                                # nothing about whether it was a correction.
                                _corr = (_rec.get("correction") or {}).get("signal")
                                print(f"  [AMYGDALA] shadow: stage={_rec.get('stage')} "
                                      f"reason={_rec.get('reason')} "
                                      f"relevance={'—' if _rel is None else round(_rel, 3)} "
                                      f"correction={'—' if _corr is None else _corr}"
                                      f"{' via=' + str(_rec['appraised_via']) if _rec.get('appraised_via') else ''} "
                                      f"would_apply={_rec.get('would_apply', '—')} "
                                      f"(applies nothing)", flush=True)
                    except Exception as _amy_e:
                        print(f"  [AMYGDALA] shadow skipped: {_amy_e}", flush=True)

                # ── AEGIS metrics: record the forge cycle so the dashboard populates ──
                # The dashboard was empty because nothing recorded in the LIVE serving
                # path (recording lived only inside forge_with_full_safeguards, which
                # live serving never calls). We record what genuinely runs per response:
                # the RenderLayer validation (Layer 6, via verify_render_fidelity) and
                # response timing. Layers 2/3/5 (filesystem isolation, boot integrity,
                # AEGIS Layer-5 healing) run ONLY under the full-safeguard forge path,
                # which live serving does not use — so they are recorded as not-run, and
                # every record carries an alert saying so. Honest, not flattering.
                #
                # Amended 2026-11-18 (Jonathan: run Layers 5 and 6 as observers,
                # APPROVALS_2026-11-18 item 3). The record above used the v8
                # render-fidelity check under the name "Layer 6", and defaulted it
                # to PASS when it had not run (`compliant` defaulted to True; it
                # only runs when adaptive placement rewrote the answer). Now:
                #   * Layer 6 is the Protection_Layer RenderLayer's two real checks,
                #     run by aegis_observer: her authored text (bridge step 5)
                #     against exactly what the person received, and the v3
                #     cocoon's schema (whitelist view, never open_threads).
                #   * Not run is recorded as NULL, never as a pass or a fail.
                #   * Layer 5 is not run: its projected tension is noise-only
                #     (constant about 0.15). Recorded as not run, with the reason.
                #   * The v8 result is kept, in alerts, so nothing is lost.
                # Observe only: none of this changes her answer or reaches her.
                _aegis_authored = result.pop("_aegis_authored", None)
                _aegis_schema = result.pop("_aegis_schema", None)
                if _aegis_metrics_engine is not None:
                    try:
                        from aegis_observer import observe_render, summary_line
                        _obs = observe_render(_aegis_authored, response_text, _aegis_schema)
                        print(summary_line(_obs), flush=True)
                        _l6 = _obs["layer6"]
                        _arf = result.get("render_fidelity")
                        _v8_note = (f"v8 render-fidelity: compliant={_arf.get('compliant')} "
                                    f"overlap={_arf.get('overlap')}"
                                    f"{' (reverted)' if _arf.get('enforced') else ''}"
                                    if isinstance(_arf, dict) and _arf
                                    else "v8 render-fidelity: not run (adaptive placement made no change)")
                        _alat_ms = (result.get("latency_ms")
                                    or result.get("actual_latency_ms")
                                    or result.get("generation_time_ms") or 0.0)
                        _aegis_metrics_engine.log_forge_execution({
                            "timestamp": time.time(),
                            "concept": (query or "")[:200],
                            "debate_rounds": 0,
                            "forge_time": float(_alat_ms) / 1000.0,
                            "total_time": float(_alat_ms) / 1000.0,
                            "layer6_valid": _obs["valid"],             # None when not measured
                            "overlap_percentage": _l6["overlap_pct"],  # None when not measured
                            "overlap_valid": _obs["overlap_valid"],    # None when not measured
                            "valid": _obs["valid"],
                            "layer2_success": False, "layer3_success": False,
                            "layer5_healing_applied": False,           # healing_action stays NULL: not run
                            "alerts": (
                                ["observer: Layer 6 (overlap + cocoon schema) observes only; "
                                 "Layers 2/3 not run in live serving; Layer 5 " + _obs["layer5"]["reason"],
                                 _v8_note]
                                + [f"layer6 not run: {_l6.get('reason')}"] * (not _l6["ran"])
                                + [f"schema: {e}" for e in (_obs["schema"].get("errors") or [])][:8]
                            ),
                        })
                    except Exception as _aegis_rec_e:
                        print(f"  [AEGIS] metrics record skipped: {_aegis_rec_e}", flush=True)

                # Phase 3 — per-session spectral glyphs over REAL conversation
                # tension history. Uses the same semantic embedder as the web;
                # a glyph forms once a perspective has accumulated enough
                # structured divergence across turns (never fabricated early).
                try:
                    _persp = result.get("perspectives") or {}
                    if isinstance(_persp, dict) and len(_persp) >= 2 and session is not None:
                        from inference.semantic_embedder import get_semantic_embedder
                        _g_tracker = _get_glyph_tracker(
                            getattr(session, "session_id", "default"),
                            get_semantic_embedder())
                        _g_res = _g_tracker.observe_turn(_persp)
                        if _g_res.get("glyphs"):
                            response_data["glyphs"] = _g_res["glyphs"]
                            print(f"  [GLYPH] formed {list(_g_res['glyphs'].keys())} "
                                  f"(turn {_g_res.get('turn')}, "
                                  f"{len(_g_tracker.web.glyphs)} total this session)", flush=True)
                except Exception as _g_e:
                    print(f"  [GLYPH] skipped: {_g_e}", flush=True)

                # ── TimeTravelLens — institutional temporal gap analysis ──
                # Runs only when query contains ≥2 institutional keywords (~0.1ms gate).
                # Overhead when active: ~5–20ms (date regex + closure inference).
                try:
                    from reasoning_forge.time_travel_lens import (
                        InstitutionalContextDetector, TimeTravelConfig, TimeTravelLens,
                    )
                    _tt_combined = query + "\n" + response_text
                    if InstitutionalContextDetector.is_relevant(_tt_combined):
                        global _last_time_travel_result
                        from reasoning_forge.institutional_extractor import InstitutionalExtractor
                        _tt_ext = InstitutionalExtractor()
                        _tt_state, _tt_conf = _tt_ext.extract(_tt_combined)
                        if _tt_state and _tt_conf >= 0.3:
                            _tt_lens = TimeTravelLens(config=TimeTravelConfig.default())
                            _tt_obs = _tt_lens.observe(_tt_state)
                            _tt_obs["extraction_confidence"] = round(_tt_conf, 3)
                            _tt_obs["query_preview"] = query[:120]
                            import time as _tt_time
                            _tt_obs["timestamp"] = _tt_time.time()
                            response_data["time_travel"] = _tt_obs
                            _last_time_travel_result = _tt_obs
                            # 2026-12-16: was `... or '∞'`, which printed a 0-day gap as ∞.
                            _tt_pi = _tt_obs.get('preemption_gap_days')
                            print(f"  [TTLens] Π={_tt_pi if _tt_pi is not None else _tt_obs.get('preemption_gap_status')}"
                                  f"{' days' if _tt_pi is not None else ''}, "
                                  f"closure={_tt_obs.get('closure_class')}, "
                                  f"high_zone={_tt_obs.get('high_preemption_zone')}, "
                                  f"conf={_tt_conf:.2f}", flush=True)
                except Exception as _tt_e:
                    print(f"  [TTLens] skipped: {_tt_e}", flush=True)

                # Add Phase 6 metadata (complexity, domain, ethical)
                if result.get("complexity"):
                    response_data["complexity"] = str(result["complexity"])
                if result.get("domain"):
                    response_data["domain"] = result["domain"]
                if result.get("phase6_routing"):
                    response_data["phase6_routing"] = result["phase6_routing"]

                # Advisory verdicts from ColleenConscience and CoreGuardianSpindle.
                #
                # 2026-08-09: the bridge computes these (see codette_forge_bridge,
                # "ADVISORY" blocks) but response_data is assembled key by key, so
                # without these two lines both were calculated on every turn and
                # dropped on the floor. That is the same failure this whole wiring
                # exists to correct, one layer further out: work that runs and
                # reaches nothing. Caught by checking the response for the keys
                # rather than assuming the bridge edit was sufficient.
                #
                # Both carry enforced: False. Surfacing them changes no response;
                # it makes an observation observable.
                if result.get("colleen_advisory"):
                    response_data["colleen_advisory"] = result["colleen_advisory"]
                if result.get("guardian_advisory"):
                    response_data["guardian_advisory"] = result["guardian_advisory"]
                # harm_advisory (wired 2026-08-13) and hoax_advisory (2026-10-01)
                # were set on `result` by the bridge and never copied here: the
                # same dropped-key defect as the two above. Both are enforced:
                # False and carry types/scores only, never matched text.
                for _adv in ("harm_advisory", "hoax_advisory", "advisory_route"):
                    if result.get(_adv):
                        response_data[_adv] = result[_adv]

                # Add ethical governance info
                ethical_checks = 0
                if _forge_bridge and hasattr(_forge_bridge, 'forge'):
                    fg = _forge_bridge.forge
                    if hasattr(fg, 'ethical_governance') and fg.ethical_governance:
                        ethical_checks = len(getattr(fg.ethical_governance, 'audit_log', []))
                        response_data["ethical_checks"] = ethical_checks

                # Add updated memory count from cocoon
                if _forge_bridge and hasattr(_forge_bridge, 'forge') and hasattr(_forge_bridge.forge, 'memory_kernel') and _forge_bridge.forge.memory_kernel is not None:
                    response_data["memory_count"] = len(_forge_bridge.forge.memory_kernel.memories)

                # Add perspectives if available
                if perspectives:
                    response_data["perspectives"] = perspectives

                # Cocoon state — send full session state for UI metrics panel
                if session:
                    try:
                        session_state = session.get_state()
                        response_data["cocoon"] = session_state
                    except Exception as e:
                        print(f"  [WORKER] Session state serialization failed: {e}", flush=True)

                # Add epistemic report if available
                if epistemic:
                    response_data["epistemic"] = epistemic

                # Add tool usage info if any tools were called
                tools_used = result.get("tools_used", [])
                if tools_used:
                    response_data["tools_used"] = tools_used

                # RE-CHECK response queue still exists (handler may have cleaned it up if timeout fired)
                with _response_queues_lock:
                    response_q_still_exists = req_id in _response_queues

                if response_q_still_exists:
                    try:
                        response_q.put(response_data)
                    except (queue.Full, RuntimeError) as e:
                        print(f"  ERROR: Failed to queue response: {e}")
                else:
                    print(f"  WARNING: Response queue was cleaned up (handler timeout) - response dropped for {req_id}")

            except Exception as e:
                print(f"  ERROR during inference: {e}")
                traceback.print_exc()

                # DEFENSIVE: RE-CHECK response queue before putting error
                with _response_queues_lock:
                    response_q_still_exists = req_id in _response_queues

                if response_q_still_exists:
                    try:
                        response_q.put({"event": "error", "error": str(e)})
                    except (queue.Full, RuntimeError):
                        print(f"  ERROR: Also failed to queue error response")
                else:
                    print(f"  WARNING: Response queue was cleaned up (handler timeout) - error response dropped for {req_id}")
            finally:
                # Always release the semaphore
                _inference_semaphore.release()

        except Exception as e:
            print(f"  ERROR in worker thread: {e}")
            traceback.print_exc()


# ── Who may talk to this server (added 2026-12-16) ─────────────────────────────
# The server binds 127.0.0.1, but a loopback bind is not an access boundary for a
# browser. Every JSON reply used to carry `Access-Control-Allow-Origin: *`, so any
# web page open in the same browser could read her replies. POST
# /api/session/export needs no body, so the browser sends it without asking first
# and hands back the whole conversation. Two checks close that:
#   * Host must be loopback. This stops DNS rebinding (a foreign name resolving to
#     127.0.0.1), which would otherwise make a foreign page "same-origin".
#   * Origin, when the browser sends one, must be this server itself, or a value
#     listed in CODETTE_ALLOWED_ORIGINS (comma-separated, exact match).
# Clients that send no Origin (curl, the MCP bridge, the Python benchmarks) are
# unaffected. This is stock same-origin practice, not something specific to her.
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


def _split_host_port(value: str):
    value = (value or "").strip().lower()
    if value.startswith("["):                      # [::1]:7860
        end = value.find("]")
        host, rest = value[:end + 1], value[end + 1:]
        return host, rest[1:] if rest.startswith(":") else ""
    if value.count(":") == 1:
        host, port = value.split(":", 1)
        return host, port
    return value, ""


def request_origin_ok(host_header, origin_header, extra_allowed=None):
    """(allowed, reason). Pure function of the two headers, so it can be tested."""
    host, port = _split_host_port(host_header or "")
    if host not in _LOOPBACK_HOSTS:
        return False, "host not loopback"
    if origin_header is None or origin_header == "":
        return True, "no origin (non-browser client)"
    origin = origin_header.strip().lower()
    allowed = {o.strip().lower().rstrip("/") for o in (extra_allowed or []) if o.strip()}
    if origin.rstrip("/") in allowed:
        return True, "origin allow-listed"
    if not origin.startswith("http://"):
        return False, "origin scheme"              # includes the literal "null"
    o_host, o_port = _split_host_port(origin[len("http://"):].split("/", 1)[0])
    if o_host in _LOOPBACK_HOSTS and o_port == port:
        return True, "same origin"
    return False, "cross-origin"


def _json_safe(obj):
    """Replace non-finite floats with None, recursively (added 2026-12-16).

    json.dumps writes inf/nan as `Infinity`/`NaN`. That is not JSON, and the
    browser's parser rejects the whole reply. One TimeTravelLens field did this
    and the turn's reply never reached the screen. Applied to every JSON reply and
    SSE event, so any other non-finite metric is caught here too."""
    if isinstance(obj, float):
        return obj if obj == obj and obj not in (float("inf"), float("-inf")) else None
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return obj


def _dumps_safe(obj, **kw):
    return json.dumps(_json_safe(obj), default=str, allow_nan=False, **kw)


def _flag_value(v) -> bool:
    """One rule for on/off request flags, JSON or form: True, 1, or the strings
    1/true/yes/on (any case). Everything else is off (added 2026-12-16)."""
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v == 1
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes", "on"}
    return False


DEFAULT_MAX_BODY_BYTES = 16 * 1024 * 1024


def max_body_bytes() -> int:
    """Upper bound on a POST body, from CODETTE_MAX_BODY_BYTES (2026-12-16)."""
    try:
        v = int(os.environ.get("CODETTE_MAX_BODY_BYTES", "").strip())
        return v if v > 0 else DEFAULT_MAX_BODY_BYTES
    except ValueError:
        return DEFAULT_MAX_BODY_BYTES


def _extra_allowed_origins():
    return [o for o in os.environ.get("CODETTE_ALLOWED_ORIGINS", "").split(",") if o.strip()]


class CodetteHandler(SimpleHTTPRequestHandler):
    """Custom HTTP handler for Codette API + static files."""

    # Serve static files from inference/static/
    def __init__(self, *args, **kwargs):
        static_dir = str(Path(__file__).parent / "static")
        super().__init__(*args, directory=static_dir, **kwargs)

    # 2026-08-13 — an end_headers() override was added here and REMOVED the same
    # session. It was redundant: this class already overrides end_headers at the
    # bottom, sending no-cache/no-store/must-revalidate for .html, .js and .css.
    # Two definitions in one class body is not two behaviours — the later one
    # simply wins — so the addition was dead code sitting on top of a working
    # guard.
    #
    # The reasoning behind it was also wrong. A UI change looked unapplied and I
    # blamed caching without checking; the page had merely not been reloaded,
    # which location.reload() then demonstrated. Recorded here rather than
    # quietly dropped, because the commit that introduced it asserts a cache
    # fault that did not exist.

    def log_message(self, format, *args):
        """Log every request; tag static assets so they're distinguishable from API traffic."""
        msg = format % args
        is_static = any(ext in msg for ext in [".css", ".js", ".ico", ".png", ".woff"])
        tag = "static" if is_static else "  http"
        print(f"  [{time.strftime('%H:%M:%S')}] [{tag}] {msg}", flush=True)

    def _reject_foreign(self) -> bool:
        """True (and a 403 sent) when the request fails request_origin_ok."""
        ok, reason = request_origin_ok(self.headers.get("Host"), self.headers.get("Origin"),
                                       _extra_allowed_origins())
        if ok:
            return False
        print(f"  [ORIGIN] refused {self.command} {urlparse(self.path).path}: {reason}", flush=True)
        body = json.dumps({"error": "Forbidden: request origin not allowed"}).encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return True

    def _reject_bad_length(self) -> bool:
        """True (and 400/413 sent) when Content-Length is invalid or too large.

        Added 2026-12-16 (action list item 13): every POST handler read
        Content-Length bytes into memory with no upper bound, and a negative or
        non-numeric value raised inside the handler. Checked here, before any
        handler reads the body. The cap is CODETTE_MAX_BODY_BYTES (default
        16 MiB, enough for a session import; attachments are capped separately
        at 5 x 512 KB by the guardian). Stock pattern, said plainly.
        """
        raw = self.headers.get("Content-Length")
        if raw is None:
            return False
        try:
            length = int(raw.strip())
        except (ValueError, AttributeError):
            length = -1
        cap = max_body_bytes()
        if length < 0:
            status, msg = 400, "Invalid Content-Length"
        elif length > cap:
            status, msg = 413, f"Request body too large (limit {cap} bytes)"
        else:
            return False
        print(f"  [BODY] refused {urlparse(self.path).path}: {msg}", flush=True)
        body = json.dumps({"error": msg}).encode("utf-8")
        self.close_connection = True   # the body was not read
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        return True

    def do_GET(self):
        if self._reject_foreign():
            return
        parsed = urlparse(self.path)
        path = parsed.path

        # API routes
        if path == "/api/status":
            # Dynamically update memory count from forge kernel
            if _forge_bridge and hasattr(_forge_bridge, 'forge') and hasattr(_forge_bridge.forge, 'memory_kernel') and _forge_bridge.forge.memory_kernel is not None:
                with _orchestrator_status_lock:
                    _orchestrator_status["memory_count"] = len(_forge_bridge.forge.memory_kernel.memories)
            self._json_response({**_orchestrator_status, "care_meaning": care_meaning.state()})
        elif path == "/api/session":
            self._json_response(_session.get_state() if _session else {})
        elif path == "/api/sessions":
            sessions = _session_store.list_sessions() if _session_store else []
            self._json_response({"sessions": sessions})
        elif path == "/api/adapters":
            self._json_response({
                "colors": ADAPTER_COLORS,
                "agents": AGENT_NAMES,
                "available": _orchestrator.available_adapters if _orchestrator else [],
            })
        elif path == "/api/health":
            try:
                self._json_response(_run_health_check())
            except Exception as e:
                self._json_response({"overall": "ERROR", "detail": str(e)})
        elif path == "/api/introspection":
            try:
                # Use unified memory if available, fall back to legacy
                if _unified_memory:
                    self._json_response(_unified_memory.full_introspection())
                else:
                    from cocoon_introspection import CocoonIntrospectionEngine
                    engine = CocoonIntrospectionEngine()
                    self._json_response(engine.full_introspection())
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/governor":
            # Confidence dashboard — governor state, identity confidence, memory stats
            # NOTE: identity details are NEVER exposed (privacy)
            dashboard = {"governor": None, "memory": None, "identity_summary": None}
            if _behavior_governor:
                dashboard["governor"] = _behavior_governor.get_state()
            if _unified_memory:
                dashboard["memory"] = _unified_memory.get_stats()
            if _identity_anchor:
                # Safe summary: only counts and trust levels, no PII
                dashboard["identity_summary"] = {
                    "known_identities": len(_identity_anchor.identities),
                    "current_user_recognized": _identity_anchor.current_user is not None,
                    # Confidence level only (not who)
                    "current_confidence": (
                        _identity_anchor.identities[_identity_anchor.current_user].recognition_confidence
                        if _identity_anchor.current_user and _identity_anchor.current_user in _identity_anchor.identities
                        else 0.0
                    ),
                }
            self._json_response(dashboard)
        elif path == "/api/flags":
            # Flags she raised with raise_flag. Visible by design and says so to
            # her; leads for a person to check, never acted on automatically.
            try:
                from reasoning_forge import flags as _flags
                self._json_response({"flags": _flags.read(200), "read_by": "jonathan"})
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/self-check":
            # How often each post-write correction fires. Codes and counts only;
            # no reply text, no session (reasoning_forge/self_check.py).
            try:
                from reasoning_forge import self_check as _sc
                self._json_response(_sc.summary())
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/antibodies":
            try:
                import json as _j
                from reasoning_forge import antibodies as _ab
                self._json_response(_j.loads(_ab.DEFAULT_REPORT.read_text(encoding="utf-8"))
                                    if _ab.DEFAULT_REPORT.exists() else {"status": "NEVER_RUN"})
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/tool-efficacy":
            # How often each world-facing tool ends ok / partial / empty / error.
            # Counts only; her own spaces are never counted (tool_efficacy.py).
            # Observation: nothing reads this to change routing or availability.
            try:
                from reasoning_forge.tool_efficacy import summary as _eff_summary
                self._json_response(_eff_summary())
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/optimizer":
            # The router self-tuner, made visible. It has run in shadow since
            # 2026-07-12 writing data/optimizer_shadow.jsonl, and until now
            # nothing surfaced it — there was no endpoint, so the only way to
            # see it was to read the file. That is why it has never been seen.
            #
            # It reports; it does not decide. get_adapter_boost() returns 0.0
            # while CODETTE_OPTIMIZER_LIVE is off, and `applied` is False on
            # every record. If `applied` is ever true while the flag is off,
            # that is a bug and this endpoint is where it becomes visible.
            import datetime as _dt
            _log = Path(__file__).resolve().parent.parent / "data" / "optimizer_shadow.jsonl"
            _out = {
                "log_path": str(_log),
                "log_exists": _log.exists(),
                "live": os.environ.get("CODETTE_OPTIMIZER_LIVE", "0") == "1",
                "live_env_flag": "CODETTE_OPTIMIZER_LIVE",
            }
            if not _log.exists():
                # Absence says so rather than rendering as an empty healthy log.
                _out["records"] = None
                _out["note"] = ("no shadow log on disk — the optimizer has not "
                                "written, which is different from having "
                                "written nothing")
                self._json_response(_out)
                return
            try:
                _rows = []
                with open(_log, "r", encoding="utf-8") as _f:
                    for _line in _f:
                        _line = _line.strip()
                        if _line:
                            try:
                                _rows.append(json.loads(_line))
                            except Exception:
                                _out["unparseable_lines"] = _out.get("unparseable_lines", 0) + 1

                def _sig(r, k):
                    return (r.get("signals") or {}).get(k)

                _days = {}
                for _r in _rows:
                    try:
                        _d = _dt.datetime.fromtimestamp(
                            float(_r.get("ts"))).strftime("%Y-%m-%d")
                    except Exception:
                        _d = "undated"
                    _days[_d] = _days.get(_d, 0) + 1

                _n = len(_rows)
                _uc = sum(1 for r in _rows if _sig(r, "user_continued_measured") is True)
                _bench = sum(1 for r in _rows if _sig(r, "is_benchmark") is True)
                _applied = sum(1 for r in _rows if r.get("applied") is True)
                _placeholder = sum(1 for r in _rows
                                   if _sig(r, "productivity_is_placeholder") is True)
                # The correction that matters: a placeholder flag no longer
                # means a fabricated 0.5 was scored. Since 2026-08-03
                # productivity is None when render_fidelity is absent, and
                # _compute_quality omits the term and renormalises the weights.
                # So the honest count is "how many had a placeholder SCORED" —
                # flagged AND still carrying a number.
                _placeholder_scored = sum(
                    1 for r in _rows
                    if _sig(r, "productivity_is_placeholder") is True
                    and _sig(r, "productivity") is not None)
                _max_day = max(_days.values()) if _days else 0

                _adapters = {}
                _proposals = 0
                for _r in _rows:
                    _a = _r.get("adapter") or "unknown"
                    _adapters[_a] = _adapters.get(_a, 0) + 1
                    _proposals += len(_r.get("proposed_adjustments") or [])

                _crit = {
                    "source": "docs/OPTIMIZER_GO_LIVE_CRITERION.md",
                    "user_continued_measured": {
                        # Jonathan set the wait threshold to 100 on 2026-08-14
                        # ("no we wait on it untill we have a 100"). The
                        # original 200 is reported beside it rather than
                        # replaced, so the endpoint and the document cannot
                        # drift apart the way the user_continued docstring did.
                        "value": _uc, "required": 100, "met": _uc >= 100,
                        "original_required": 200,
                        "set_by": "Jonathan, 2026-08-14",
                        "note": ("Reaching it is entry to the adversarial "
                                 "review, not a promotion. Do not accelerate "
                                 "with a harness — that is what produced "
                                 "collection #1."),
                        "measurement_rate": (round(_uc / _n, 3) if _n else None),
                    },
                    "distinct_days": {
                        "value": len(_days), "required": 5, "met": len(_days) >= 5},
                    "max_single_day_share": {
                        "value": round(_max_day / _n, 3) if _n else None,
                        "limit": 0.40,
                        "met": (_max_day / _n <= 0.40) if _n else False},
                    "benchmark_records": {
                        "value": _bench, "required": 0, "met": _bench == 0},
                    "applied_while_shadow": {
                        "value": _applied, "required": 0, "met": _applied == 0},
                    "placeholder_scored": {
                        "value": _placeholder_scored, "required": 0,
                        "met": _placeholder_scored == 0,
                        "flagged_but_omitted": _placeholder,
                        "note": (
                            "The written criterion says zero records with "
                            "productivity_is_placeholder. That test is stale: "
                            "since 2026-08-03 a placeholder means productivity "
                            "is None and the term is OMITTED with weights "
                            "renormalised, so the flag marks honesty rather "
                            "than fabrication. The count that matters is how "
                            "many had a placeholder actually scored."),
                    },
                }
                _crit["all_met"] = all(
                    v.get("met") for v in _crit.values() if isinstance(v, dict))
                _out.update({
                    "records": _n,
                    "mode": (_rows[-1].get("mode") if _rows else None),
                    "days": _days,
                    "records_by_adapter": _adapters,
                    "proposed_adjustments_total": _proposals,
                    "criterion": _crit,
                    "note": (
                        "Counts are entry to the adversarial review, not a "
                        "pass. The review is what caught contamination twice: "
                        "group by day, group by adapter, check the "
                        "non-benchmark days alone, and ask what would DISPROVE "
                        "the proposed adjustment. It steers her routing, so it "
                        "is hers to be asked about."),
                })
            except Exception as _oe:
                _out["error"] = str(_oe)
            self._json_response(_out)
        elif path == "/api/synthesize":
            # Meta-cognitive cocoon synthesis — discover patterns, forge strategies
            try:
                params = parse_qs(parsed.query)
                problem = params.get("problem", ["How should an AI decide when to change its own thinking patterns?"])[0]
                valuation_payload = None
                if "valuation_payload" in params:
                    try:
                        valuation_payload = json.loads(params["valuation_payload"][0])
                    except Exception:
                        valuation_payload = None
                if _forge_bridge and hasattr(_forge_bridge, 'forge') and hasattr(_forge_bridge.forge, 'cocoon_synthesizer') and _forge_bridge.forge.cocoon_synthesizer:
                    result = _forge_bridge.forge.synthesize_from_cocoons(problem, valuation_payload=valuation_payload)
                    self._json_response(result)
                elif _unified_memory:
                    from reasoning_forge.cocoon_synthesizer import CocoonSynthesizer
                    from reasoning_forge.event_embedded_value import EventEmbeddedValueEngine
                    synth = CocoonSynthesizer(memory=_unified_memory)
                    valuation_analysis = (
                        EventEmbeddedValueEngine().analyze_payload(valuation_payload)
                        if valuation_payload else None
                    )
                    comparison = synth.run_full_synthesis(problem, valuation_analysis=valuation_analysis)
                    self._json_response({
                        "readable": comparison.to_readable(),
                        "structured": comparison.to_dict(),
                    })
                else:
                    # Standalone mode — use filesystem cocoons
                    from reasoning_forge.cocoon_synthesizer import CocoonSynthesizer
                    from reasoning_forge.event_embedded_value import EventEmbeddedValueEngine
                    synth = CocoonSynthesizer()
                    valuation_analysis = (
                        EventEmbeddedValueEngine().analyze_payload(valuation_payload)
                        if valuation_payload else None
                    )
                    comparison = synth.run_full_synthesis(problem, valuation_analysis=valuation_analysis)
                    self._json_response({
                        "readable": comparison.to_readable(),
                        "structured": comparison.to_dict(),
                    })
            except Exception as e:
                import traceback
                self._json_response({"error": str(e), "traceback": traceback.format_exc()})
        elif path == "/api/value-analysis":
            try:
                params = parse_qs(parsed.query)
                payload = {
                    "intervals": [],
                    "events": [],
                    "singularity_mode": params.get("singularity_mode", ["strict"])[0],
                }
                if _forge_bridge and hasattr(_forge_bridge, "forge") and hasattr(_forge_bridge.forge, "analyze_event_embedded_value"):
                    self._json_response(_forge_bridge.forge.analyze_event_embedded_value(payload))
                else:
                    from reasoning_forge.event_embedded_value import EventEmbeddedValueEngine
                    self._json_response(EventEmbeddedValueEngine().analyze_payload(payload))
            except Exception as e:
                import traceback
                self._json_response({"error": str(e), "traceback": traceback.format_exc()})
        elif path == "/api/search":
            q = parse_qs(parsed.query).get("q", [""])[0].strip()
            if not q:
                self._json_response({"error": "q parameter required", "results": []})
            else:
                # This block returned [] unconditionally until 2026-08-12, and
                # was recorded in the handoff as "two stores, the search covers
                # one". Both faults below are silent:
                #   1. `UnifiedMemory` had no `search` method, so the first
                #      `hasattr` guard was False and that branch never ran.
                #   2. It read dict rows with `getattr(row, 'title')`, which
                #      yields the default for a dict, so even a working backend
                #      would have returned rows of empty strings.
                #
                # CORRECTION 2026-08-12, from the boot log: an earlier version
                # of this comment said the fallback kernel had no `search`
                # either. That was wrong. `forge_engine` imports
                # `memory_kernel.LivingMemoryKernel` (which indeed has none) but
                # then migrates it to `living_memory_v2.LivingMemoryKernelV2`,
                # which does. The kernel branch was live the whole time.
                #
                # It returns nothing for a different reason, and a worse one:
                # `LivingMemoryKernel._load_cocoons_from_disk` reads
                # `data["summary"]` / `data["quote"]` and never reads `wrapped`,
                # so it cannot load a reasoning cocoon of ANY vintage — not just
                # v3. Measured against her live store, 2,412 of 2,445 loaded
                # memories (98.7%) have EMPTY content and their own filename as a
                # title, and 2,410 of those files do contain real text. It does
                # not skip them — it loads them as shells and counts them, so the
                # boot line reads "Loaded 2445 cocoon memories" and the
                # orchestrator is wired to 2,445 empty records.
                # See docs/FINDINGS_2026-08-12_memory_kernel_hollow.md.
                #
                # Any past conclusion of the form "it isn't in her memory" that
                # rested on this endpoint is void.
                results = []
                consulted = []
                errors = []

                if _unified_memory is not None and hasattr(_unified_memory, 'search'):
                    consulted.append("unified")
                    try:
                        for c in _unified_memory.search(q, limit=10):
                            results.append({
                                "source": "unified",
                                "title": (c.get("query") or "")[:120],
                                "content": (c.get("response") or "")[:200],
                                "domain": c.get("domain") or c.get("adapter") or "",
                                "timestamp": c.get("timestamp", 0),
                            })
                    except Exception as e:
                        errors.append(f"unified: {e}")

                # Optional second backend. Some builds ship a kernel with a text
                # search (living_memory.py / living_memory_v2.py); the one wired
                # into forge_engine does not. Kept, but no longer the thing that
                # decides whether this endpoint answers at all.
                kernel = None
                if _forge_bridge is not None and hasattr(_forge_bridge, 'forge'):
                    kernel = getattr(_forge_bridge.forge, 'memory_kernel', None)
                if kernel is not None and hasattr(kernel, 'search'):
                    consulted.append("kernel")
                    try:
                        for m in kernel.search(q, limit=10):
                            _get = (m.get if isinstance(m, dict)
                                    else lambda k, d=None: getattr(m, k, d))
                            results.append({
                                "source": "kernel",
                                "title": str(_get("title", "") or "")[:120],
                                "content": str(_get("content", "") or "")[:200],
                                "domain": _get("adapter_used", "") or "",
                                "timestamp": _get("timestamp", 0) or 0,
                            })
                    except Exception as e:
                        errors.append(f"kernel: {e}")

                payload = {
                    "query": q,
                    "results": results,
                    "backends_consulted": consulted,
                }
                if errors:
                    payload["errors"] = errors
                if not consulted:
                    # An empty result must never be indistinguishable from
                    # "nothing was asked".
                    payload["error"] = ("no search backend available — "
                                        "UnifiedMemory.search and kernel.search both missing")
                self._json_response(payload)
        elif path == "/api/drift":
            self._json_response(self._build_drift_payload())
        elif path == "/api/cocoon-audit":
            self._handle_cocoon_audit()
        elif path == "/api/aegis/stats":
            # AEGIS metrics statistics (forge calls, healing rates, overlap %)
            if _aegis_metrics_engine:
                try:
                    hours = int(parse_qs(parsed.query).get("hours", ["24"])[0])
                    stats = _aegis_metrics_engine.get_statistics(hours=hours)
                    self._json_response(stats)
                except Exception as e:
                    self._json_response({"error": str(e)})
            else:
                self._json_response({"error": "AEGIS metrics engine not initialized"})
        elif path == "/api/aegis/recent-events":
            # Recent forge execution logs with validation results
            if _aegis_metrics_engine:
                try:
                    limit = int(parse_qs(parsed.query).get("limit", ["50"])[0])
                    events = _aegis_metrics_engine.get_recent_events(limit=limit)
                    self._json_response({"events": events})
                except Exception as e:
                    self._json_response({"error": str(e)})
            else:
                self._json_response({"error": "AEGIS metrics engine not initialized"})
        elif path == "/api/aegis/healing-log":
            # Healing events from Layer 5 with timestamps and reasons
            if _aegis_metrics_engine:
                try:
                    limit = int(parse_qs(parsed.query).get("limit", ["50"])[0])
                    healing = _aegis_metrics_engine.get_healing_log(limit=limit)
                    self._json_response({"healing_events": healing})
                except Exception as e:
                    self._json_response({"error": str(e)})
            else:
                self._json_response({"error": "AEGIS metrics engine not initialized"})
        elif path == "/api/time_travel/last":
            # Most recent TimeTravelLens observation (set whenever detector fires mid-chat)
            global _last_time_travel_result
            if "_last_time_travel_result" in globals() and _last_time_travel_result is not None:
                self._json_response({"status": "ok", "metrics": _last_time_travel_result})
            else:
                self._json_response({"status": "none", "metrics": None})
        elif path == "/api/time_travel/analyze":
            # On-demand text analysis: GET /api/time_travel/analyze?text=...
            try:
                from reasoning_forge.time_travel_lens import (
                    InstitutionalContextDetector, TimeTravelConfig, TimeTravelLens,
                )
                _text = parse_qs(parsed.query).get("text", [""])[0]
                if not _text:
                    self._json_response({"error": "text parameter required"})
                elif not InstitutionalContextDetector.is_relevant(_text):
                    self._json_response({"status": "not_relevant", "message": "Text lacks institutional keywords"})
                else:
                    from reasoning_forge.institutional_extractor import InstitutionalExtractor
                    _ext = InstitutionalExtractor()
                    _state, _conf = _ext.extract(_text)
                    if not _state or _conf < 0.3:
                        self._json_response({"status": "low_confidence", "confidence": _conf})
                    else:
                        _lens = TimeTravelLens(config=TimeTravelConfig.default())
                        _obs = _lens.observe(_state)
                        _obs["extraction_confidence"] = round(_conf, 3)
                        self._json_response({"status": "ok", "metrics": _obs})
            except Exception as _e:
                self._json_response({"error": str(_e)})
        elif path == "/api/dashboard":
            self.path = "/dashboard.html"
            super().do_GET()
        elif path == "/api/chat":
            # SSE endpoint for streaming
            self._handle_chat_sse(parsed)
        elif path == "/":
            # Serve index.html
            self.path = "/index.html"
            super().do_GET()
        else:
            super().do_GET()

    def end_headers(self):
        """Add no-cache headers for static files during development."""
        if self.path and any(self.path.endswith(ext) for ext in ('.html', '.js', '.css')):
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        super().end_headers()

    def do_POST(self):
        if self._reject_foreign():
            return
        if self._reject_bad_length():
            return
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/chat":
            self._handle_chat_post()
        elif path == "/api/care-note":
            # Asked by the page as a message is sent, because her answer can take minutes.
            data = self._read_json_body()
            # When the override will answer, that message carries the help lines itself.
            q = str(data.get("query") or "")
            forced = _override_watch.would_answer(_conversation_key(), strip_attached_files(q))
            self._json_response({"care_note": None if forced else _care_note(q), "safety_override": forced})
        elif path == "/api/session/new":
            self._handle_new_session()
        elif path == "/api/session/load":
            self._handle_load_session()
        elif path == "/api/session/save":
            self._handle_save_session()
        elif path == "/api/session/export":
            self._handle_export_session()
        elif path == "/api/session/import":
            self._handle_import_session()
        elif path == "/api/resolve_hook":
            try:
                data = self._read_json_body()
                hook_text = data.get("hook", "").strip()
                if not hook_text:
                    self._json_response({"error": "hook field required"}, status=400)
                    return
                kernel = None
                if _forge_bridge and hasattr(_forge_bridge, 'forge'):
                    kernel = getattr(_forge_bridge.forge, 'memory_kernel', None)
                if kernel is None:
                    self._json_response({"error": "memory_kernel not available"})
                    return
                resolved = kernel.resolve_hook(hook_text)
                self._json_response({"resolved": resolved, "hook": hook_text})
            except Exception as e:
                self._json_response({"error": str(e)})
        elif path == "/api/synthesize":
            # POST handler for cocoon synthesis with custom problem
            try:
                data = self._read_json_body()
                problem = data.get("problem", "How should an AI decide when to change its own thinking patterns?")
                domains = data.get("domains", None)
                valuation_payload = data.get("valuation_payload")
                if _forge_bridge and hasattr(_forge_bridge, "forge") and hasattr(_forge_bridge.forge, "synthesize_from_cocoons"):
                    self._json_response(
                        _forge_bridge.forge.synthesize_from_cocoons(
                            problem,
                            domains=domains,
                            valuation_payload=valuation_payload,
                        )
                    )
                else:
                    from reasoning_forge.cocoon_synthesizer import CocoonSynthesizer
                    from reasoning_forge.event_embedded_value import EventEmbeddedValueEngine
                    if _unified_memory:
                        synth = CocoonSynthesizer(memory=_unified_memory)
                    else:
                        synth = CocoonSynthesizer()
                    valuation_analysis = (
                        EventEmbeddedValueEngine().analyze_payload(valuation_payload)
                        if valuation_payload else None
                    )
                    comparison = synth.run_full_synthesis(problem, domains, valuation_analysis=valuation_analysis)
                    self._json_response({
                        "readable": comparison.to_readable(),
                        "structured": comparison.to_dict(),
                    })
            except Exception as e:
                import traceback
                self._json_response({"error": str(e), "traceback": traceback.format_exc()})
        elif path == "/api/value-analysis":
            try:
                data = self._read_json_body()
                if _forge_bridge and hasattr(_forge_bridge, "forge") and hasattr(_forge_bridge.forge, "analyze_event_embedded_value"):
                    result = _forge_bridge.forge.analyze_event_embedded_value(data)
                else:
                    from reasoning_forge.event_embedded_value import EventEmbeddedValueEngine
                    result = EventEmbeddedValueEngine().analyze_payload(data)
                self._json_response(result)
            except Exception as e:
                import traceback
                self._json_response({"error": str(e), "traceback": traceback.format_exc()})
        else:
            self.send_error(404, "Not found")

    def _handle_cocoon_audit(self):
        """GET /api/cocoon-audit — scan cocoon store, return aggregate integrity stats."""
        try:
            from reasoning_forge.cocoon_validator import CocoonValidator
            import os as _os
            # Use project-relative cocoons dir
            base = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
            cocoon_path = _os.path.join(base, "cocoons")
            quarantine_path = _os.path.join(cocoon_path, "quarantine")
            # 2026-08-13: this passed `quarantine_path=`, which CocoonValidator
            # has never accepted — the parameter was renamed to
            # `low_confidence_path` in 01b1797 on 2026-06-17 and this call site
            # was missed. Every request since raised TypeError, was swallowed by
            # the except below, and returned HTTP 200 with {"error": ...}. The
            # page only shows its banner on a non-200, so for eight weeks the
            # dashboard rendered a clean, empty, healthy-looking store.
            validator = CocoonValidator(
                store_path=cocoon_path,
                low_confidence_path=quarantine_path,
            )
            stats = validator.audit_store(limit=200)
            # Attach recent cocoon summaries (last 10)
            import json as _json, glob as _glob
            recent = []
            from reasoning_forge.cocoon_files import is_private_envelope as _is_priv
            files = sorted(
                [_p for _p in _glob.glob(_os.path.join(cocoon_path, "*.json"))
                 if not _is_priv(_p)],          # her dreams: not listed, not opened
                key=_os.path.getmtime,
                reverse=True,
            )[:10]
            for fpath in files:
                try:
                    with open(fpath, encoding="utf-8") as fh:
                        d = _json.load(fh)
                    recent.append({
                        "file": _os.path.basename(fpath),
                        "timestamp": d.get("timestamp", 0),
                        "execution_path": d.get("execution_path", d.get("type", "unknown")),
                        "cocoon_integrity": d.get("cocoon_integrity", "unknown"),
                        "cocoon_integrity_score": d.get("cocoon_integrity_score"),
                        "eta_score": d.get("eta_score") or (
                            d.get("wrapped", {}).get("metadata", {}).get("aegis_eta")
                        ),
                        "epsilon_value": d.get("epsilon_value"),
                        "gamma_coherence": d.get("gamma_coherence"),
                        "echo_risk": d.get("echo_risk", "unknown"),
                        "active_perspectives": d.get("active_perspectives", []),
                        "schema_version": d.get("serialization_version", d.get("schema_version", "legacy")),
                    })
                except Exception:
                    continue
            stats["recent_cocoons"] = recent
            stats["audit_mode_active"] = bool(
                __import__("os").environ.get("CODETTE_AUDIT_MODE", "0") == "1"
            )
            self._json_response(stats)
        except Exception as e:
            self._json_response({"error": str(e)})

    def _build_drift_payload(self) -> dict:
        """Collect live resonance state from the forge engine for the drift panel."""
        payload = {
            "psi_r": 0.0,
            "psi_history": [],
            "epsilon": 0.0,
            "gamma": 0.0,
            "hooks": [],
            "state": "idle",
        }

        forge = None
        if _forge_bridge and hasattr(_forge_bridge, 'forge'):
            forge = _forge_bridge.forge

        if forge is None:
            return payload

        # psi_r + psi_history from ResonantContinuityEngine
        re = getattr(forge, 'resonance_engine', None)
        if re and getattr(re, 'history', None):
            history = re.history
            current = history[-1]
            payload["psi_r"] = round(float(current.psi_r), 4)
            payload["psi_history"] = [
                round(float(s.psi_r), 4) for s in history[-64:]
            ]
            payload["epsilon"] = round(float(current.darkness), 4)
            payload["gamma"] = round(float(current.coherence), 4)

        # Fallback gamma from spiderweb phase coherence
        if payload["gamma"] == 0.0:
            sw = getattr(forge, 'spiderweb', None)
            if sw and hasattr(sw, 'phase_coherence'):
                try:
                    payload["gamma"] = round(float(sw.phase_coherence()), 4)
                except Exception:
                    pass

        # Hooks: from memory kernel's open follow-up hooks
        kernel = getattr(forge, 'memory_kernel', None)
        if kernel:
            try:
                hooked = kernel.recall_with_hooks(limit=12)
                seen: set = set()
                for m in hooked:
                    for h in getattr(m, 'follow_up_hooks', []):
                        if h not in seen:
                            seen.add(h)
                            payload["hooks"].append({
                                "label": h,
                                "strength": round(float(getattr(m, 'importance', 5)) / 10.0, 2),
                            })
                            if len(payload["hooks"]) >= 12:
                                break
                    if len(payload["hooks"]) >= 12:
                        break
            except Exception:
                pass

        # Derive state label
        e = payload["epsilon"]
        g = payload["gamma"]
        if e < 0.25 and g > 0.75:
            payload["state"] = "coherent"
        elif e > 0.65:
            payload["state"] = "high-tension"
        elif g > 0.5:
            payload["state"] = "resonant"
        elif payload["psi_r"] != 0.0:
            payload["state"] = "drifting"

        return payload

    def _json_response(self, data, status=200):
        """Send a JSON response."""
        try:
            body = _dumps_safe(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", len(body))
            # (2026-12-16) `Access-Control-Allow-Origin: *` removed here; see request_origin_ok.
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
        except (ConnectionAbortedError, BrokenPipeError):
            # Client disconnected before response was fully sent — this is normal
            pass
        except Exception as e:
            print(f"  ERROR in _json_response: {e}")

    def _send_loading_ack(self):
        """Send a 202 Accepted while the model loads, then the real response follows in-band."""
        # HTTP/1.1 doesn't support two responses per connection, so we just log — the
        # actual wait happens transparently before the real response is sent.
        print("  [INFO] Client request queued — model still loading, waiting for ready...")

    def _read_json_body(self):
        """Read and parse JSON POST body."""
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        return json.loads(body) if body else {}

    def _parse_multipart_chat(self):
        """Parse multipart/form-data for chat with file attachments."""
        try:
            content_type = self.headers.get("Content-Type", "")
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            environ = {
                'REQUEST_METHOD': 'POST',
                'CONTENT_TYPE': content_type,
                'CONTENT_LENGTH': str(length),
            }
            form = _FieldStorage(
                fp=BytesIO(body),
                headers=self.headers,
                environ=environ,
            )
        except Exception as e:
            print(f"  [WARN] Multipart parse failed: {e}, falling back to empty")
            return {"query": "", "adapter": None, "max_adapters": 2, "allow_web_search": False,
                    "file_count": 0, "file_errors": [str(e)], "has_file_context": False}

        # Extract text fields — getfirst returns str or None
        raw_query = form.getfirst("query", "")
        query = raw_query.strip() if isinstance(raw_query, str) else raw_query.decode('utf-8', errors='replace').strip()
        raw_adapter = form.getfirst("adapter", None)
        adapter = raw_adapter if raw_adapter else None
        raw_allow_web = form.getfirst("allow_web_search", "0")
        allow_web_search = str(raw_allow_web).lower() in {"1", "true", "yes", "on"}
        raw_full_synth = form.getfirst("full_synthesis", "0")
        full_synthesis = str(raw_full_synth).lower() in {"1", "true", "yes", "on"}
        try:
            max_adapters = int(form.getfirst("max_adapters", "2"))
        except (ValueError, TypeError):
            max_adapters = 2

        # Process file attachments
        file_contexts = []
        file_errors = []
        guardian = _session.guardian if _session else None

        # Extract file items from the form — cgi.FieldStorage stores them
        # as FieldStorage objects with .filename set; non-file fields are
        # MiniFieldStorage (or plain bytes) without .filename
        file_items = []
        if "files" in form:
            raw = form["files"]
            # Could be a single item or a list
            if isinstance(raw, list):
                file_items = raw
            else:
                file_items = [raw]

        # Filter to actual file uploads (have .filename attribute and it's set)
        file_items = [f for f in file_items if hasattr(f, 'filename') and f.filename]

        if len(file_items) > 5:
            file_errors.append("Too many files (max 5)")
            file_items = file_items[:5]

        for item in file_items:
            file_data = item.file.read()
            if guardian:
                check = guardian.check_file_upload(item.filename, file_data)
            else:
                from reasoning_forge.guardian import CodetteGuardian
                check = CodetteGuardian().check_file_upload(item.filename, file_data)

            if check["safe"]:
                size_str = f"{len(file_data) / 1024:.1f} KB"
                file_contexts.append(
                    f"--- Attached File: {check['filename']} ({size_str}) ---\n"
                    f"{check['content']}\n"
                    f"--- End of File ---"
                )
            else:
                file_errors.append(f"{item.filename}: {check['error']}")

        # Prepend file content to query
        if file_contexts:
            file_block = "\n\n".join(file_contexts)
            query = f"{file_block}\n\n{query}"

        return {
            "query": query,
            "adapter": adapter,
            "max_adapters": max_adapters,
            "allow_web_search": allow_web_search,
            "full_synthesis": full_synthesis,
            "file_count": len(file_contexts),
            "file_errors": file_errors,
            "has_file_context": len(file_contexts) > 0,
        }

    def _handle_chat_post(self):
        """Handle chat request — queue inference, return via SSE or JSON."""
        content_type = self.headers.get("Content-Type", "")

        if content_type.startswith("multipart/form-data"):
            data = self._parse_multipart_chat()
            has_file_context = data.get("has_file_context", False)
        else:
            data = self._read_json_body()
            has_file_context = False

        query = data.get("query", "").strip()
        adapter = data.get("adapter")
        max_adapters = data.get("max_adapters", 2)
        # 2026-12-16: was bool(...), which made the string "false" True. Same rule
        # as the multipart path now (_flag_value); max_adapters must be a positive int.
        allow_web_search = _flag_value(data.get("allow_web_search"))
        full_synthesis = _flag_value(data.get("full_synthesis"))
        if isinstance(max_adapters, bool) or not isinstance(max_adapters, int) or max_adapters < 1:
            self._json_response({"error": "max_adapters must be a positive integer"}, 400)
            return

        if not query:
            self._json_response({"error": "Empty query"}, 400)
            return

        # Forced (Jonathan, 2026-12-25). Nothing above or below can turn it off.
        forced = _safety_override(query)
        if forced:
            self._json_response(forced)
            return

        # The system's own note for someone who may be in trouble, shown beside her reply and
        # never inside it (2026-12-25). Also sent with errors and timeouts: it must not depend
        # on her answering. Uploaded files are not read as the person's words.
        care_note = _care_note(query)

        def _reply(body, status=200):
            self._json_response({**body, "care_note": care_note} if care_note else body, status)

        # Return file errors as warnings (still process the query)
        file_errors = data.get("file_errors", [])

        # Guardian input check
        if _session and _session.guardian:
            check = _session.guardian.check_input(query, has_file_context=has_file_context)
            if not check["safe"]:
                query = check["cleaned_text"]

        allow_web_search, web_search_trigger = _resolve_web_research_request(query, allow_web_search)

        (allow_web_search, web_search_trigger, web_research_query,
         web_permission_granted) = _settle_web_permission(
            query, allow_web_search, web_search_trigger)

        # If model is still loading, wait up to 5 minutes for it to finish
        with _orchestrator_status_lock:
            status_state = _orchestrator_status.get("state")
        if status_state == "loading":
            self._send_loading_ack()
            ready = _orchestrator_ready_event.wait(timeout=300)
            if not ready:
                _reply({"error": "Model load timed out — try again in a moment."}, 503)
                return
            with _orchestrator_status_lock:
                status_state = _orchestrator_status.get("state")
            if status_state != "ready":
                _reply({"error": f"Model failed to load: {_orchestrator_status.get('message', '')}"}, 503)
                return

        # Queue the request
        req_id, response_q = _register_response_queue()

        _request_queue.put({
            "id": req_id,
            "query": query,
            "adapter": adapter,
            "max_adapters": max_adapters,
            "allow_web_search": allow_web_search,
            "web_search_trigger": web_search_trigger,
            "web_research_query": web_research_query,
            "web_permission_granted": web_permission_granted,
            "full_synthesis": full_synthesis,
            "care_facts": facts_for_her(bool(care_note), _override_watch.recent(_conversation_key())),
        })

        # Wait for response (with timeout)
        try:
            # First wait for thinking event (generous timeout for CPU inference)
            thinking = response_q.get(timeout=600)
            if "error" in thinking and thinking.get("event") != "thinking":
                _reply(thinking, 500)
                return

            # Wait for complete event (multi-perspective can take 15+ min on CPU)
            result = response_q.get(timeout=1200)  # 20 min max for inference
            # Attach file warnings if any
            if file_errors:
                result["file_warnings"] = file_errors
            if data.get("file_count"):
                result["files_attached"] = data["file_count"]
            _reply(result)

        except queue.Empty:
            _reply({"error": "Request timed out"}, 504)
        finally:
            _unregister_response_queue(req_id)

    def _handle_chat_sse(self, parsed):
        """Handle SSE streaming endpoint."""
        params = parse_qs(parsed.query)
        query = params.get("q", [""])[0]
        adapter = params.get("adapter", [None])[0]
        full_synthesis = str(params.get("full_synthesis", ["0"])[0]).lower() in {"1", "true", "yes", "on"}

        if not query:
            self.send_error(400, "Missing query parameter 'q'")
            return

        # Set up SSE headers
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        # (2026-12-16) `Access-Control-Allow-Origin: *` removed here; see request_origin_ok.
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        forced = _safety_override(query)
        if forced:
            self._send_sse("complete", forced)
            return

        care_note = _care_note(query)
        if care_note:
            self._send_sse("care_note", {"event": "care_note", "care_note": care_note})

        # Queue request
        req_id, response_q = _register_response_queue(prefix="sse")

        _request_queue.put({
            "id": req_id,
            "query": query,
            "adapter": adapter,
            "max_adapters": 2,
            "full_synthesis": full_synthesis,
            "care_facts": facts_for_her(bool(care_note), _override_watch.recent(_conversation_key())),
        })

        try:
            # Stream events
            while True:
                try:
                    event = response_q.get(timeout=300)
                except queue.Empty:
                    self._send_sse("error", {"error": "Timeout"})
                    break

                event_type = event.get("event", "message")
                self._send_sse(event_type, event)

                if event_type in ("complete", "error"):
                    break
        finally:
            _unregister_response_queue(req_id)

    def _send_sse(self, event_type, data):
        """Send a Server-Sent Event."""
        try:
            payload = f"event: {event_type}\ndata: {_dumps_safe(data)}\n\n"
            self.wfile.write(payload.encode("utf-8"))
            self.wfile.flush()
        except Exception:
            pass

    def _handle_new_session(self):
        """Create a new session."""
        session = _get_active_session()
        # Save current session first
        if session and _session_store and session.messages:
            try:
                _session_store.save(session)
            except Exception as _save_err:
                # Was a silent pass until 2026-11-18: a failed save lost the
                # conversation and nothing said so. Logged, never raised.
                print(f"  [SESSION] save failed: {type(_save_err).__name__}: {_save_err}", flush=True)

        session = CodetteSession()
        _set_active_session(session)
        # Reset sycophancy agreement-loop counter at each session boundary
        if _forge_bridge and hasattr(_forge_bridge, 'forge'):
            _sg = getattr(_forge_bridge.forge, '_sycophancy_guard', None)
            if _sg:
                _sg.reset_session()
        self._json_response({"session_id": session.session_id})

    def _handle_load_session(self):
        """Load a previous session."""
        data = self._read_json_body()
        session_id = data.get("session_id")

        if not session_id or not _session_store:
            self._json_response({"error": "Invalid session ID"}, 400)
            return

        loaded = _session_store.load(session_id)
        if loaded:
            _set_active_session(loaded)
            self._json_response({
                "session_id": loaded.session_id,
                "messages": loaded.messages,
                "state": loaded.get_state(),
            })
        else:
            self._json_response({"error": "Session not found"}, 404)

    def _handle_save_session(self):
        """Manually save current session."""
        session = _get_active_session()
        if session and _session_store:
            _session_store.save(session)
            self._json_response({"saved": True, "session_id": session.session_id})
        else:
            self._json_response({"error": "No active session"}, 400)

    def _handle_export_session(self):
        """Export current session as downloadable JSON."""
        session = _get_active_session()
        if not session:
            self._json_response({"error": "No active session"}, 400)
            return

        export_data = session.to_dict()
        export_data["_export_version"] = 1
        export_data["_exported_at"] = time.time()

        body = _dumps_safe(export_data, indent=2).encode("utf-8")
        filename = f"codette_session_{session.session_id[:8]}.json"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", len(body))
        # (2026-12-16) `Access-Control-Allow-Origin: *` removed here; see request_origin_ok.
        self.end_headers()
        self.wfile.write(body)

    def _handle_import_session(self):
        """Import a session from uploaded JSON."""
        try:
            data = self._read_json_body()
            if not data or "session_id" not in data:
                self._json_response({"error": "Invalid session data"}, 400)
                return

            # Save current session before importing
            session = _get_active_session()
            if session and _session_store and session.messages:
                try:
                    _session_store.save(session)
                except Exception as _save_err:
                    # Was a silent pass until 2026-11-18: a failed save lost the
                    # conversation and nothing said so. Logged, never raised.
                    print(f"  [SESSION] save failed: {type(_save_err).__name__}: {_save_err}", flush=True)

            imported = CodetteSession()
            imported.from_dict(data)
            _set_active_session(imported)

            # Save imported session to store
            if _session_store:
                try:
                    _session_store.save(imported)
                except Exception as _save_err:
                    # Was a silent pass until 2026-11-18: a failed save lost the
                    # conversation and nothing said so. Logged, never raised.
                    print(f"  [SESSION] save failed: {type(_save_err).__name__}: {_save_err}", flush=True)

            self._json_response({
                "session_id": imported.session_id,
                "messages": imported.messages,
                "state": imported.get_state(),
                "imported": True,
            })
        except Exception as e:
            self._json_response({"error": f"Import failed: {e}"}, 400)


def main():
    global _session, _session_store, _worker_threads, _orchestrator_args

    parser = argparse.ArgumentParser(description="Codette Web UI")
    parser.add_argument("--port", type=int, default=7860, help="Port (default: 7860)")
    parser.add_argument("--no-browser", action="store_true", help="Don't auto-open browser")
    parser.add_argument("--gpu-layers", type=int, default=35, help="GPU layers (0=CPU only, 35+=full GPU, default: 35)")
    parser.add_argument("--n-ctx", type=int, default=int(os.environ.get("CODETTE_N_CTX", "8192")),
                        help="Context window size (default: 8192 — safe for 8GB UMA GPUs like Intel Arc; "
                             "raise to 32768 on hardware with more VRAM, or set CODETTE_N_CTX)")
    args = parser.parse_args()
    care_meaning.start()   # hears trouble by meaning; the word patterns work alone until it is ready
    _orchestrator_args = args  # Store for use in _get_orchestrator()

    print("=" * 60)
    print("  CODETTE WEB UI")
    print("=" * 60)

    # Initialize session
    _session_store = SessionStore()
    _session = CodetteSession()
    print(f"  Session: {_session.session_id}")
    print(f"  Cocoon: spiderweb={_session.spiderweb is not None}, "
          f"metrics={_session.metrics_engine is not None}")

    # Start worker thread for request processing
    # NOTE: Only 1 worker needed — llama.cpp cannot parallelize inference.
    # With 1 semaphore + 1 worker, we avoid idle threads and deadlock risk.
    # Multiple workers would just spin waiting for the semaphore.
    num_workers = 1
    with _worker_threads_lock:
        for i in range(num_workers):
            worker = threading.Thread(target=_worker_thread, daemon=True, name=f"worker-{i}")
            worker.start()
            _worker_threads.append(worker)
    print(f"  Started {num_workers} worker thread for serial inference")

    # Start cleanup thread for orphaned response queues
    cleanup_thread = threading.Thread(target=_cleanup_orphaned_queues, daemon=True, name="cleanup")
    cleanup_thread.start()
    print(f"  Started cleanup thread for queue maintenance")

    # Start worker health monitor thread
    health_monitor = threading.Thread(target=_monitor_worker_health, daemon=True, name="health-monitor")
    health_monitor.start()
    print(f"  Started worker health monitor thread")

    # Report-only jobs that were finished and called by nothing: the nightly
    # conversation review (dream_cycle) and the shadow self-trainer. They start
    # after a delay so they never compete with model load, run at most daily, and
    # write reports/shadow logs only (reasoning_forge/background_jobs.py).
    global _background_jobs
    try:
        from reasoning_forge.background_jobs import BackgroundJobs, default_jobs
        _background_jobs = BackgroundJobs(default_jobs())
        _background_jobs.start()
        print("  Started background jobs (dream_cycle, cocoon_self_trainer; "
              "report-only, daily, first run after 10 min)")
    except Exception as _bj_e:
        print(f"  Background jobs not started: {_bj_e}")

    # Start heartbeat thread so the console ticks even when idle
    threading.Thread(target=_heartbeat, daemon=True, name="heartbeat").start()
    print(f"  Started heartbeat thread (liveness line every 30s)")

    # Start server FIRST so browser can connect immediately
    server = ThreadingHTTPServer(("127.0.0.1", args.port), CodetteHandler)
    url = f"http://localhost:{args.port}"
    print(f"\n  Server: {url}")
    print(f"  Press Ctrl+C to stop\n")

    # Open browser
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()

    # Start model loading in background (browser will show "loading" status)
    threading.Thread(target=_get_orchestrator, daemon=True).start()
    print(f"  Model loading in background (takes ~60s on first startup)...")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Shutting down...")
        # Save session
        session = _get_active_session()
        if session and _session_store and session.messages:
            _session_store.save(session)
            print(f"  Session saved: {session.session_id}")
        _request_queue.put(None)  # Shutdown worker
        server.shutdown()
        print("  Goodbye!")


if __name__ == "__main__":
    main()
