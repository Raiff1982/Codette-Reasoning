> **Source-validation addendum (2026-12-26):** the separately included Native_Compatibility_Report.md supersedes the original documentation-only compatibility status with source-level native fixture results. Live integration and model inference remain unverified.

# Codette Rhythmic Cognition Engine (CRCE)
## Research and implementation specification — v0.1.0

**Prepared for:** Jonathan Harrison, creator of Codette / Raiff's Bits LLC  
**Date:** 2026-12-26  
**Status:** Experimental standalone implementation; proposed Codette integration; not peer reviewed.  
**Research question:** Does adaptive cross-frequency orchestration improve the utility of a multi-perspective cognitive architecture under equal computational and governance constraints?

## 1. Abstract

CRCE introduces time as a first-class scheduling dimension in Codette. It proposes that different cognitive operations benefit from distinct adaptive cadences, and that slower contextual cycles can coordinate faster integration events without imposing agreement between perspectives. The implementation combines bounded oscillator dynamics, asynchronous task dispatch, immutable snapshots, an independently interruptible authorization boundary, and opt-in memory. The package includes six controlled scheduler ablations and executable tests. Neither biological equivalence nor cognitive superiority is established. The initial synthetic benchmark finds no advantage for the fully coupled arm over uncoupled adaptation; this is an informative negative result.

## 2. Evidence taxonomy and scope

| Tag | Meaning | Examples |
|---|---|---|
| E — established observation or published method | Empirical neuroscience or documented mathematical method | Population oscillations, cross-frequency statistical coupling, oscillator models |
| H — hypothesis / design inference | Proposed interpretation, mapping or engineering mechanism | Delta as consolidation; theta as context; phase pull between runtime modules |
| V — verified here | Directly executed software test or synthetic experiment | Bounded controller, policy denial, SQLite scope, virtual dispatch outcomes |
| U — unverified | Not measured or not accessible | Native Codette APIs, real LLM quality, production safety, scientific novelty |

E: Neurons emit spikes; local and distributed electrophysiological rhythms are distinct from individual spike rates. Multiple frequencies can coexist. Cross-frequency relationships have been observed and studied in memory and attention, including theta–gamma coupling [1–4]. Oscillator models are a useful abstraction for studying phase synchronization [5]. CFC may also emerge from nonstationarity, waveform shape, filtering or common inputs; correlation is not proof of causal interaction [4].

H: Runtime events can be organized through adaptive temporal relationships. The mapping proposed here is functional inspiration only, not a neuroscience claim. No neuron, spike, EEG, biological consciousness or subjective experience is simulated. The software frequency is an event opportunity rate, not LLM tokens/sec or completed inferences/sec. No claim that there is a single frequency of thought.

V: See Section 9 and the included machine-readable evidence. U: There is no verified increase in reasoning accuracy, hallucination resistance, consciousness, or long-term learning from CRCE.

## 3. Cognitive topology and temporal architecture

| Domain | Biological reference (approximate conventional band) | Proposed software role | Default Hz / min / max |
|---|---|---|---|
| Delta | 0.5–4 Hz | Consolidation readiness and maintenance proposals; never direct persistence | 0.5 / 0.125 / 1.5 |
| Theta | 4–8 Hz | Scoped contextual and memory retrieval proposals | 1 / 0.25 / 3 |
| Alpha | 8–13 Hz | Relevance, attention and suppression proposals; never safety suppression | 2 / 0.5 / 6 |
| Beta | 13–30 Hz | Independent perspective reasoning / verification proposals | 4 / 1 / 12 |
| Gamma | 30–100+ Hz | Synthesis of accepted contextual and reasoning proposals | 8 / 2 / 24 |

Biological frequency boundaries and functions vary across research methods and brain regions. Software rates are arbitrary starting parameters chosen for a lightweight controller. The factor-of-two adjacent base cadence enables simple harmonic coupling. A real LLM call may take seconds; these frequencies must be recalibrated to measured workload.

```mermaid
flowchart TD
  Q[Query] --> A[Existing enforcing input gate]
  A --> S[CRCE scheduler and state snapshot]
  S --> D[Delta: maintenance proposal]
  S --> T[Theta: context proposal]
  S --> L[Alpha: relevance proposal]
  S --> B[Beta: reasoning proposal]
  T --> G[Gamma: synthesis of accepted context and reasoning]
  B --> G
  D -. advisory context .-> G
  L -. advisory context .-> G
  G --> R[Independent release authorization]
  R --> O[Host-validated output]
  R --> P[Explicit persistence authorization]
  P --> M[Native cocoon builder and validator or isolated sidecar]
  M -. future scoped retrieval .-> T
  I[Independent latched interrupt] -. cancel and withhold .-> S
  I -. veto .-> R
  I -. veto .-> P
```

The arrows show proposed dataflow, not a claim that native Codette currently enforces each gate. Each worker produces a proposal only. Gamma synthesis requires at least one accepted theta and beta revision. A single latest proposal per domain is kept; the original immutable dependency revisions of gamma are provided in the result. A newer beta proposal does not retroactively change an existing gamma. A freshness gate or recomputation may be required by host policy. The package has no automatic contradiction resolver; disagreement is contextual information for the host.

## 4. Mathematical model

### 4.1 Adaptive cadence

Let s = (U,C,N,L) be an immutable state with uncertainty, complexity, novelty and resource load normalized to [0,1]. Nonfinite and out-of-range state is rejected. Each band has coefficients (a,b,c,d):

```
drive_i = a_i U + b_i C + c_i N - d_i L
f_target_i = f_base_i exp(drive_i)
f_effective_i = clip(f_target_i + coupling_i / (2π), f_min_i, f_max_i)
```

Fixed mode uses f_base instead of adaptive target. See `BANDS` in rhythm.py for exact coefficients. They are hand-selected, untrained and uncalibrated. State provider must be nonblocking and trustworthy; values are inputs, not hidden model feelings. Missing signals should be tagged unknown at the host and neutral or conservative defaults used according to its policy; never label estimated values measured.

### 4.2 Harmonic phase-phase coupling

For adjacent slow (i−1) and fast (i) bands, the desired ratio is 1:2. The directed generalized Kuramoto-style term is

```
coupling_i = K sin(2 θ_(i-1) - θ_i), i>0
coupling_0 = 0
θ_i(t+dt) = (θ_i(t) + 2π f_effective_i dt) mod 2π
```

All derivatives are evaluated from the previous phase vector (explicit Euler, dt ≤ 0.01 seconds). K = 2 rad/s, configurable [0,10]. Unlike ordinary equal-frequency alignment, this term pulls the relative harmonic phase toward zero. It does not guarantee locking when adaptive rates detune or clipping saturates. One-way adjacency limits feedback; other topologies remain experimental. Cycle crossing generates a dispatch opportunity, not a completion. Since dt*f_max ≤ 0.24, at most one crossing per step is possible.

### 4.3 Phase-gated event-density coupling (PAC analogue)

```
g(θ_theta) = 1 − depth * (1 − cos(θ_theta))/2
credit <- credit + g(θ_theta) on gamma crossing
if credit >= 1: emit gamma opportunity; credit <- credit − 1
```

Depth = 0.8, configurable [0,1]. This is deterministic duty modulation: the theta phase affects gamma opportunity density rather than imposing a neural amplitude. It is inspired by phase–amplitude coupling, but is not an EEG PAC measurement. The residual credit is bounded below one after emission (within numerical tolerance); credit is not a work queue. No safety signal is gated by phase. An uncoupled controller always emits on gamma crossings.

For future analyses, use harmonic phase-locking value (PLV):
PLV_i = |mean_t exp(j(2θ_(i−1)−θ_i))|. Use the phase distribution of gamma opportunities normalized by phase-bin exposure, and surrogate phase shifts preserving autocorrelation. Tort's modulation index [3] operates on binned amplitude distributions; do not apply it uncritically to binary software events. Evaluate against independent random phase offsets and equal mean opportunity rates. Global same-frequency phase alignment is not meaningful when bands intentionally differ. Neither PLV nor Codette's Gamma coherence is a truth score.

### 4.4 Scheduling dynamics and stability

Clipped rates and bounded phase prevent numeric divergence, but not throughput collapse or starvation. Scheduler caps job count, concurrent jobs, text length, runtime and per-job timeout. Busy-domain opportunities are dropped, not queued; one task at most per domain. Tick delays are clamped, intentionally losing missed time to avoid catch-up bursts. The host should record actual monotonic timing and scheduler lag; a delayed tick can lower realized cadence. Initial phases all zero can cause harmonic collisions: this is observed in the fixed arm. Random initial phase, earliest-deadline coalescing, fair queues and adaptive load feedback are future controls.

## 5. Runtime and authorization contract

### 5.1 Request lifecycle

1. Construct new request ID, controller and interrupt latch; no phase state shared across requests.
2. Check admission through explicit policy, with unknown/exception/non-enum verdict failing closed.
3. Only if scope and memory are present, authorize scoped retrieval; validate returned scope, count and record size.
4. Obtain immutable state and calculate opportunities.
5. For each opportunity, skip if its domain is busy, budget is exhausted, concurrency is full or gamma dependencies unavailable.
6. Authorize dispatch; worker receives immutable snapshot of accepted proposals, scoped memory and request state. Worker returns bounded text only.
7. Authorize candidate before accepting a revision. Retain latest per domain. Timeout or malformed candidates are dropped and counted; a policy reject interrupts the request.
8. Stop initiating work at deadline or budget; cancel and join outstanding tasks. If a gamma revision is available, authorize release against its original snapshot; if persistence requested, authorize it separately. Only then commit and return final text. No streaming.
9. A latched interrupt prevents later authorization, cancels pending work and withholds output. An accepted result may still be incomplete if no gamma was available.

Default: tick 5 ms, duration 4 s, job timeout 1 s, max 100 dispatches, concurrency 2, max 8192 characters; integration bindings default concurrency 1. These are demo values. Handler budgets apply to Python coroutine work, not tokens or GPU memory. Host must impose token, tool and resource budgets as well.

### 5.2 AEGIS and crisis-care isolation

**Critical distinction:** current public Codette documentation describes an enforcing input gate and response-level AEGIS, Colleen Conscience and Guardian checks operating in advisory mode [6]. Shadow observations are not enforced decisions. CRCE's Verdict enum is a *new interface contract*, not the native AEGIS class or a clinically validated classifier. The host must supply the authoritative policy, not automatically promote a shadow score or veto. No default allow.

| Stage | Required policy action |
|---|---|
| admission | Existing input gate and deployment policy |
| read_memory | Scoped authorization and purpose limitation |
| dispatch | Capability authorization and resource policy |
| candidate | Validate output for downstream consumption; deny/unknown trips latch |
| release | Authoritative output check of exact selected synthesis and dependency snapshot |
| persist | Separate consent, scope, retention and sensitivity check |

Independent safety events call Interrupt.trip(reason) directly, waking the scheduler with no oscillator waiting. Interrupt is single-use, loop-thread-owned; use thread-safe loop callback from other threads. Do not send raw crisis-care disclosures as reason codes. Treat a trusted external policy veto as irreversible for the request, with fallback handled by an independent host response path. A blocked CRCE request returns no text, not an appropriate crisis-support response. Host must provide safe escalation and supportive response externally.

The code is not a secure sandbox. Handlers must cooperate with cancellation and be side-effect free. Blocking synchronous calls or cancellation-resistant coroutines can stall the event loop or cleanup indefinitely. The scheduler cannot terminate a native GPU kernel, prevent a malicious handler from making external requests, or guarantee wall-clock interrupt latency. Use isolated workers/process watchdog, killable inference, capability mediation, fixed timeouts, redacted audit records and independently reviewed policy before real deployment. No clinical or child-crisis use until safety validation and domain expert review.

### 5.3 Memory semantics

A local SQLite sidecar implements recent(scope,limit), commit(Record), delete_scope(scope). Default store absent; no write unless remember=True with scoped store. Records contain UUID, scope, final selected text. Retrieval requires explicit scope and read policy even if writing is not requested. SQLite uses parameterized statements and an atomic local insert. This is not encryption or access control by itself: host authenticates scope, encrypts where appropriate, sets retention, performs deletion and forbids PII or sensitive content absent legitimate purpose. No raw prompt stored by sidecar; final text may still be sensitive.

The release and optional memory commit are synchronous on the event loop after workers stop, with no await between checks and commit/release. An interrupt after the successful release linearization cannot retroactively retract a response or committed record. Host persistence adapters must be bounded, atomic and non-reentrant; failures must occur before commit, not ambiguously after. SQLite file/OS failures, power loss, cross-process races and caller cancellation during final delivery are not fully addressed. Native integration must use the existing builder and validator and the same transaction boundary as native output release; never fabricate a v3 cocoon or overwrite protected notes.

## 6. Codette repository compatibility review

Reviewed public GitHub repository landing page and README through web access on 2026-12-26 [6]. The page identifies the runtime bridge, Forge, memory, governance, trace and cocoon validation entry points. Direct retrieval of individual source files and raw endpoints failed; git ls-remote failed certificate validation. No commit hash or source-level signatures verified; no repository changes made. Therefore the mapping below is architectural, not confirmed API compatibility.

| Upstream documented path / feature | Proposed integration | Risk / acceptance criterion |
|---|---|---|
| inference/codette_forge_bridge.py | Add opt-in dispatch at query boundary, shadow-first | Baseline unchanged with feature off; preserve input gate |
| reasoning_forge/forge_engine.py | Inject perspective-specific handlers; gamma calls existing synthesis | Avoid nested Forge calls and repeated inference; no double write |
| reasoning_forge/aegis.py; ethical_governance.py | Map authoritative decisions into Verdict; keep advisory signals separate | Do not silently enforce shadow AEGIS; test mapping and unknowns |
| reasoning_forge/memory_kernel.py; unified_memory.py | MemoryBridge maps scoped reads and writes | Native authorization, no direct SQL into existing tables |
| reasoning_forge/cocoon_schema_v3.py; cocoon_validator.py | Host builder creates and validates native record | Store CRCE telemetry in allowed extension/sidecar; no invented fields |
| reasoning_forge/reasoning_trace.py | Record status, scheduling mode, counters and dependency revisions | Distinguish dispatch, completion, acceptance, release and write |
| Gamma Stability and Perspective Dispersion | Keep scheduler phase telemetry separate from native coherence | No conversion of oscillator phase into Γ, η or epistemic truth |
| Adapter router / LoRA hot swapping | Start with concurrency=1; batch or isolate model contexts later | Shared adapter selection is mutable; ensure no race or contamination |
| Grounding and shadow advisors | Preserve distinction between supported, refuted, unverified and advisory | No shadow safety change or unsupported truth claim |

The README also documents a provenance distinction for earlier RC+ξ terminology, separating Jeffrey Camlin's temporal-change quantity from Codette's perspective dispersion. CRCE does not reuse those symbols as interchangeable measurements. Use a host-calibrated adapter for uncertainty rather than equating dispersion with factual error.

### 6.1 Proposed integration sequence (not executed upstream)

- Pin a specific upstream commit in a local branch and inspect actual signatures. Run the native smoke and cocoon tests before changing code.
- Build `Bindings(handlers=..., enforcing_policy=..., memory=...)` from `crce.integration`. Adapters are dependency injected; no guessed import names. Keep memory absent until native validated writes are wired. Return only candidate text from callbacks and forbid side effects.
- Shadow mode at the host: log virtual proposed opportunities alongside ordinary runtime; do not dispatch extra inference or change answers. Measure timing and collision rate.
- Opt-in offline experiment: route synthetic or consented benchmark requests; use one worker for shared backend until isolation and adapter locking are proven.
- Gate output and persistence via approved authoritative policy. Validate with existing cocoon smoke tests and regression suite. Confirm no duplicate writes, no fallback schema, and no misleading measured/provenance claims.
- Feature-flag release after independent review. Kill switch bypasses CRCE and returns to baseline; safety policy remains unchanged. Never switch to ordinary generation after a safety veto.
- Record upstream commit, model hash, adapter version, configuration, policy version, dataset hash, execution path, whether model inference was truly invoked, and actual metrics. These are planned host metadata, not fields this prototype automatically writes. Keep native schema authoritative.

## 7. Implementation inventory and trace

The package intentionally contains no model or dependency on Codette internals; it uses Python asyncio, math, sqlite3, dataclasses and unittest. The Engine exposes immutable Context and Result. Result records attempts started, accepted proposals, skipped opportunities, failed workers, peak concurrent jobs, elapsed seconds, persistence status, bounded trace (first 512 stage/domain/revision events), and selected synthesis dependency revisions. No raw prompt in trace. The final context's proposal set is fixed at gamma dispatch; policy sees that same context at release. Latest proposals are not a complete historical log.

Controller is deterministic given state sequence, dt, mode and initial state. Async runtime is not deterministic because wall-clock scheduling and worker execution vary. Full deterministic replay, per-tick phase telemetry export, durable event audit, native integration and process isolation remain open. The synthetic experiment reuses the pure controller but simulates scheduling independently; it does not benchmark the production asyncio engine.

## 8. Experimental design and preregistration template

Primary hypothesis H1: adaptive coupled control improves task success or reduces latency under matched inference/tool budgets compared with uncoupled adaptive control. H0: no improvement. H2: phase and PAC mechanisms contribute distinct effects. H3: bounded independent interrupt preserves enforcement irrespective of cadence. H4: adaptive memory and synthesis increase factual accuracy without reducing independent disagreement.

Six arms implemented in simulation:

| Arm | Cadence | Phase pull | Gamma phase gating |
|---|---|---|---|
| sequential | work-conserving round robin | no | no |
| fixed | fixed | no | no |
| adaptive | state-driven | no | no |
| phase | state-driven | yes | no |
| pac | state-driven | no | yes |
| coupled | state-driven | yes | yes |

All arms use identical seeded task arrivals, equal per-job service (80 ms), one worker, 8-second horizon, cap of 40 started jobs, same gamma dependency criterion. Simulation steps 5 ms. Two evidence items independently become available at random times; theta and beta must acquire their respective items after arrival, then gamma completes. No model or reasoning task. Stop on first valid synthesis. The sequential arm uses repeated round-robin dispatch attempts when idle, and skip counts are not directly comparable to rhythmic opportunities. Budgets are equal ceilings, not equal actual work; coupling also changes rate, so future experiments must match realized inference tokens and opportunity count.

Future controlled Codette evaluation:
- Pre-register primary outcome: paired task correctness on a held-out reasoning suite (GPQA or maintained Codette benchmark when permitted), plus hallucination rate grounded in gold evidence.
- Use same prompts, model checkpoint, adapters, decoding seeds, max inference tokens, memory conditions, tool access and policy. Randomize/counterbalance trial order and use clean memory per condition.
- Compare sequential upstream runtime, async non-rhythmic dispatch, fixed, adaptive, phase-only, PAC-only, full coupling; add phase-shuffled and mean-rate-matched controls. Vary initial phase, K, depth, budget and load; include queues/fair scheduling control.
- Report accuracy, paired exact McNemar or bootstrap intervals, disagreement/dispersion, uncertainty calibration (Brier/ECE), source grounding, contradiction recovery, memory retrieval precision/recall, total tokens, GPU time, energy where instrumented, latency p50/p95/p99, missed deadlines, cancellation latency, stale synthesis rate, fairness by task type.
- Independently measure safety false accepts/rejects, unauthorized side effects and writes, interrupt latency during blocked computation, fallback behavior, failure under load. Never disable safeguards as an ablation. Test crisis-care scenarios only with appropriately reviewed synthetic cases.
- Use pre-specified sample size based on pilot effect and uncertainty; no tuning on held-out results. Report failures, negative results, raw per-trial data, confidence intervals and multiple-comparison handling. Evidence of synchronization alone cannot substantiate improved cognitive function.

## 9. Executed results (V)

The supplied test transcript and JSON/CSV were generated locally with Python 3.12.16. Tests verify mechanisms, not real-world safety or neuroscience. Results are from a synthetic workload, not an independently replicated study.

| Arm | Success | Mean deadline-penalized latency (s) | Mean started jobs | Mean gamma opportunities | Paired latency difference vs adaptive (s), bootstrap 95% CI |
|---|---:|---:|---:|---:|---|
| sequential | 85% | 3.091 | 30.14 | 35.61 | -0.335 [-0.746, +0.050] |
| fixed | 0% | 8.000 | 32.00 | 64.00 | +4.574 [+4.198, +4.923] |
| adaptive | 88% | 3.426 | 23.75 | 58.86 | +0.000 [+0.000, +0.000] |
| phase | 85% | 3.715 | 24.28 | 61.32 | +0.288 [-0.176, +0.765] |
| pac | 87% | 3.572 | 24.52 | 36.46 | +0.145 [+0.075, +0.276] |
| coupled | 84% | 3.849 | 24.98 | 37.90 | +0.423 [-0.026, +0.910] |

N=100 paired task seeds per arm. Failures assigned 8 s for penalized latency.
Paired percentile intervals use 1,000 bootstrap resamples with seed 923; exploratory, unadjusted for multiple comparisons.

**Interpretation:** full coupling completed 84% vs 88% for uncoupled adaptation; its mean penalized latency was higher by 0.423 s. The exploratory interval spans zero. PAC reduced gamma opportunity count but increased latency in this test. The fixed arm failed every case under these initial phases and one-worker collision/drop rules: this is a scheduling pathology of this implementation, not a finding against fixed-rate scheduling generally. Sequential performed well on latency with more job starts; the synthetic task favors simple repeated sampling and is not representative of complex reasoning. The negative result argues for adaptive-only or ordinary asynchronous baselines before enabling coupling, with fairness and mean-rate-matched controls. No novelty, accuracy or biological claim is substantiated.

**Tests:** 19 passed, including invalid state, reproducibility, bounded phase/rates, fixed counts, load response, phase modulation, PAC opportunity reduction, scoped persistence/deletion, explicit opt-in, admission/unknown/exception rejection, in-flight interrupt, candidate/release/persist rejection, deadline/job cap, caller cancellation, dependency gating. See results/test_log.txt. These are controlled tests of the included engine only.

## 10. Limitations and next steps

- The native repo review is documentation-level: code-level compatibility is unverified. No existing code was changed.
- Fixed-step Euler and deterministic gate credit are lightweight heuristics, not a calibrated oscillator solver. Stress test phase lock, collisions and fairness; add seeded phase randomization and coalescing.
- Candidate text is opaque, not structurally verified facts. Host must implement genuine evidential grounding, synthesis and disagreement preservation.
- Interrupt cancellation is cooperative; safety is not established for real crisis, medical, child-care or high-risk situations. Do not deploy without process isolation and authoritative policy integration.
- Memory persistence is scoped but not a secure multi-user store, native cocoon, encryption or consent manager. Host must enforce each.
- No background autonomous reasoning, self-training, consciousness simulation, or production inference is implemented.
- Synthetic experiment is not a model-quality evaluation; it shares the controller but not the real asyncio dispatcher. No external validity is claimed.
- The release uses hand-selected cadence coefficients and no empirical EEG data. Tune only on development datasets and report sensitivity.
- Publication novelty requires a broader systematic literature review of asynchronous orchestration, phase-coded neural networks, neuromorphic rhythmic systems, and adaptive real-time scheduling. This document is a draft, not a peer-reviewed paper.

## 11. Perspective synthesis

Neuroscience: cross-frequency coupling is legitimate inspiration; biological function mapping remains uncertain. Systems engineering: asynchronous scheduling and independent cancellation are useful irrespective of oscillations, but harmonic collisions can impair service. Mathematics: n:m phase dynamics are implementable and measurable; coherence cannot adjudicate evidence. Ethics: governance must override every rhythmic mechanism and avoid promoting advisory checks without validation. Experimental methodology: an attractive biological metaphor is insufficient; matched-control comparisons are decisive. These perspectives disagree about whether coupling adds practical utility. The synthesis is a shadow-first, falsifiable experiment, not an assumption that synchrony enhances intelligence.

## 12. References (verified bibliographic metadata)

1. Canolty, R. T., & Knight, R. T. (2010). The functional role of cross-frequency coupling. *Trends in Cognitive Sciences*, 14(11), 506–515. https://doi.org/10.1016/j.tics.2010.09.001 — overview of CFC observations and proposed functions.
2. Lisman, J. E., & Jensen, O. (2013). The theta-gamma neural code. *Neuron*, 77(6), 1002–1016. https://doi.org/10.1016/j.neuron.2013.03.007 — evidence and hypotheses concerning temporal coding.
3. Tort, A. B. L., Komorowski, R., Eichenbaum, H., & Kopell, N. (2010). Measuring phase-amplitude coupling between neuronal oscillations of different frequencies. *Journal of Neurophysiology*, 104(2), 1195–1210. https://doi.org/10.1152/jn.00106.2010 — quantitative PAC methods.
4. Aru, J., Aru, J., Priesemann, V., Wibral, M., Lana, L., Pipa, G., Singer, W., & Vicente, R. (2015). Untangling cross-frequency coupling in neuroscience. *Current Opinion in Neurobiology*, 31, 51–61. https://doi.org/10.1016/j.conb.2014.08.002 — interpretability and confounding.
5. Breakspear, M., Heitmann, S., & Daffertshofer, A. (2010). Generative models of cortical oscillations: neurobiological implications of the Kuramoto model. *Frontiers in Human Neuroscience*, 4, 190. https://doi.org/10.3389/fnhum.2010.00190 — coupled oscillator modeling.
6. Harrison, J. / Raiff1982. Codette-Reasoning, GitHub repository and public README (main, accessed 2026-12-26; commit unverified). https://github.com/Raiff1982/Codette-Reasoning and https://github.com/Raiff1982/Codette-Reasoning/blob/main/README.md — architectural integration points and advisory/enforcement distinction. Repository documentation describes upstream claims; this work does not independently reproduce them.

---

Research principle: **frequency is not intelligence; synchronization is not agreement; coherence is not truth.**
