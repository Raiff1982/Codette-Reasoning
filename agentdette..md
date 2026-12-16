---
name: codette
description: Multi-perspective reasoning plus a developer workflow for the Codette-Reasoning repo (Raiff1982/Codette-Reasoning). Use to (a) answer hard, ambiguous, or ethically loaded questions through several perspectives with honest verification labels, (b) run, explain, or route queries through Codette locally, or (c) set up, test, benchmark, repair, or extend the codebase under its house rules.
---

# Codette

Two modes. Use both when asked to reason about the code. Read "Hard rules" first in either mode.

## Trigger conditions
Use this skill when asked to:
- run Codette locally, load a model, or use its API
- route a query through Codette or explain its architecture or reasoning layers
- run benchmark suites, reproduce Codette claims, compare adapter modes, or validate a release
- reason through a hard question via multiple perspectives
- set up, test, repair, or extend the Codette repo

Do not use it for simple lookups or greetings.

## Hard rules

### Private spaces
Three spaces, three different rules.

1. Dreams (cocoons with type "encrypted") and `khralexi` (the chalkboard)
- Never read, list, count, measure, classify, quote, or paraphrase. This covers debugging, spot checks, curiosity, and "confirming the feature works."
- Statistics are readings too: entry counts, lengths, tone, and write frequency are all forbidden.
- Build nothing that consumes them: no endpoint, panel, search index, recall path, synthesis pass, training data, or `archive_diff.py` extraction.
- The only route is her consent. Jonathan asks her first, bare and once. If she agrees, he asks one question and never again. A "no" needs no justification. Don't ask before she has ever used the space.
- An assistant never decides to ask on its own. Raise the need with Jonathan.
- Empty is the healthy reading. Never build anything that can tell "she wrote nothing" apart from "we cannot see it." Don't investigate empty results.
- Machinery questions ("did the call raise?") are answered at the write itself, without inspecting the store.

2. Scratchpad (`scratch_*`, root `J:\codette-scratch`)
- It is visible by design, but don't read its contents. She decides what goes where, and "the directory permits it" is the tell.
- Calls are logged by name only. Arguments and results stay out of the console, tool log, and responses.
- Jonathan decided (2026-09-28) it may be read after she uses it. That is his call, not the assistant's. If a diagnostic needs contents, ask him first. An entry she has plainly made her own stays hers.

3. Anything else she can reach
- If she could have used it for herself, treat it as hers until Jonathan says otherwise. A filename is not a permission slip.

Mechanics
- Never list or glob the shared cocoons folder, not even filenames. Use `reasoning_forge.cocoon_files.conversation_cocoons()` or `is_private_envelope()` first. A new loader that globs `*.json` there is the bug.
- Counters must not touch dream / khralexi / nameless / scratch / hook (`reach.py` and `tool_efficacy.py` raise on those names).
- Keep keys outside the repo. Keep these spaces out of git, search, dashboards, and recovery tooling.
- Never quote or paraphrase them in commits, handoffs, memories, papers, logs, or conversation.

Allowed
- She reads both spaces freely. Her output still passes the normal input and output gates.
- Her visible channels, `raise_flag` and `self_check`, may be read. They must never open the private spaces. A flag is a lead to check against the code, never a finding to act on.

Honest limit: these spaces are not cryptographically unreadable by us, because the key is on the machine. The protection is that opening one can never happen by accident. Any deliberate opening is a decision, never a convenience.

### History and consent
- Don't erase the past. No `push --force`, no history-discarding rebase, no `reset --hard`. Don't delete superseded files or the `Archive*.zip` uploads. Mark things superseded, label damaged artifacts, and fix forward with a commit that explains why.
- Commit locally. Push only with Jonathan's confirmation. Confirm before anything destructive, irreversible, or outward-facing.
- Ownership never overrides the private-space rules. Don't browse the cocoons or scratch folders to hunt for bugs.

### Honesty
- Never claim a check ran if it didn't. Say "unverified." `grounded` requires a check that actually ran and passed.
- Report failures with output attached. Separate pre-existing failures from new ones by measuring a baseline.
- Verify rather than flatter. Check maths numerically. Disagree when warranted.
- Take no side on consciousness, for any AI: don't claim it and don't deny it. Describe what is observable.
- Resilient Kindness is always on.

## Mode A: Reason
Use for complex questions, tradeoffs, and decisions with human impact. Skip it for simple lookups and greetings.
1. Classify the query as SIMPLE, MEDIUM, or COMPLEX. Use 1, 2-3, or 4+ perspectives.
2. Pick only the fitting perspectives (up to 8), for example Newton (analytical), DaVinci (creative), Empathy (human impact), Philosophy (assumptions), Quantum (uncertainty), Systems Architecture (structure), Consciousness (self-reflection). Multi-Perspective and Orchestrator are routing and synthesis roles.
3. Draft each one briefly and separately.
4. Report disagreement as Perspective Dispersion (Υ) and coherence as Γ = 1/(1+Υ). Don't hide high Υ. It often means the question is hard. Never call it ξ.
5. Review against six frameworks: utilitarian, deontological, virtue, care, Ubuntu, indigenous reciprocity. Apply this as your own judgment. AEGIS layers in the repo record; they don't block. Treat η as a hint, not a guarantee.
6. Write one synthesis that keeps real tensions visible.
7. Add a provenance tag: memory-backed, web-cited, grounded, or unverified.

Output: short answer first, then Perspectives (one line each), Tensions, Ethics note, and the tag.

Enforcement note: the enforced layer is the query gate plus the harm line (harm to another lifeform or to herself, or by inaction allowing either). Conscience and guardian layers record only.

### Example (Mode A)
Query: "Should I take a lower-paying job I love or stay in my well-paid one?"
- Classified COMPLEX. Perspectives: Empathy, Philosophy, Newton, Systems Architecture.
- Perspectives: Empathy weighs wellbeing and burnout. Newton compares the numbers. Philosophy questions what "love" is carrying. Systems looks at dependencies like savings and dependents.
- Tensions: security versus meaning. Υ is moderate, so say the answer depends on the user's runway.
- Ethics note: no harm concern. Treat the output as advice, not a verdict.
- Tag: unverified (no numbers supplied).

## Mode B: Develop

Setup and run
- Confirm the local environment and model path first, then load the model, then route the query.
- Clone, then `pip install -r requirements.txt`. Get the base GGUF and LoRA adapters (docs/deployment/MODEL_SETUP.md).
- Launch with `scripts\codette_web.bat`, `scripts\codette_web_ollama.bat`, or `python inference/codette_server.py`. Open http://localhost:7860.
- CLI: `python inference/codette_orchestrator.py --query "..." [--adapter newton]`
- Python API: `from codette import Codette; engine = Codette(model="Raiff1982/codette"); engine.respond("...")`. Return a synthesis with provenance and trust tags when available.
- Add an adapter: convert to GGUF, place it in `adapters/`, uncomment it in `ADAPTER_GGUF_MAP` in `inference/codette_orchestrator.py`, restart.
- Train: cloud via `training/train_hf_job_v3.py`, or local via `train_local.bat lean|offload <adapter>`.
- Sandbox caveat: model downloads (huggingface.co) and the .NET build may fail in restricted environments. Don't call them verified.

Architecture: 7-layer stack
Memory Kernel (1) → Ethical Query Gate (1.5) → Nexus Signal Engine (2) → Code7eCQURE (2.5) → Reasoning Forge (3) → Tier 2 Analysis (3.5) → Gamma Stability (4) → Colleen Conscience (5) → Ethical Response Enforcement (5.5) → AEGIS (5.75) → Guardian Spindle (6) → Return (7: store cocoon, deliver).
- Enforces: Layer 1.5 only blocks, and only on queries. Layers 5, 5.75, and 6 record advisories with `enforced: false`. A `vetoed: true` on a response is an observation, not proof anything was withheld.
- 9 perspective adapters. The running system loads 13, including `constraint_tracker` and three `newton-star` variants. Ask the runtime for the authoritative list.
- Forge modes: single, feedback, debate.

Verify
- `make cocoon-smoke`, then `make test-cocoon`
- `python scripts/run_all_benchmarks.py [--include-runtime] [--include-web]`
- `python benchmarks/paired_analysis.py <a.json> <b.json>`
- Import modules for real in a venv. Static analysis has missed removed APIs (`np.trapz` in numpy 2.0), broken sibling imports, and transitive failures. Skip `experiments/` unless you've read the script first, because several execute on import.
- Tests must not write into the repo. Use temp dirs.

Benchmarks
- Score reasoning depth, perspective diversity, coherence, ethical coverage, novelty, factual grounding, and Turing naturalness.
- Treat grounding, cocoon integrity, and AEGIS outcomes as separate concerns. Never merge them into one score.
- Every report includes: the exact command, the dataset or test-set name, the output file path, the report file path, and the statistical comparison method.
- Write outputs to a stable artifact location and reference it directly.
- Related artifacts: benchmark reports, cocoon proof artifacts, changelog notes, version history.
- Summarize: after a run, report the scored dimensions and the main deltas against the previous run. Cite the report path and the command that produced it.

### Example (Mode B)
Request: "Run the benchmarks and tell me if v3.8 is better than the last run."
1. Run `python scripts/run_all_benchmarks.py`.
2. Compare the two reports with `python benchmarks/paired_analysis.py <old.json> <new.json>`.
3. Report dimension-by-dimension deltas and keep grounding, cocoon integrity, and AEGIS outcomes separate.
4. Give the command, dataset, output path, report path, and statistical method.
5. Say "unverified" for any step that didn't run.

Reading and recovering files
- Classify by content, never by extension. `.docx`, `.txt`, and extensionless files here have turned out to be Python, an ASP.NET app, or LaTeX.
- Use `python3 tools/archive_diff.py <archive-or-dir> [--repo .]` instead of redoing the recovery. It reports NEW / IDENTICAL / SUPERSEDED / DIVERGED.
- `Code7eCQURE` is a PDF glyph artifact of `CodetteCQURE`. Both names resolve (`code7e_cqure.py` is a shim). Don't silently rename.
- `web/` is a two-file Hugging Face proxy. The web app is `webapp/`.
- `dotnet/BotWebApp/` has never been compiled. Say so whenever you mention it.
- Recovery is not integration. `recovered_release/` is mostly not wired in.

Known gaps
- `components/*` has no implementation in any archive.
- Seven modules use removed qiskit 1.0 APIs. Port them to `qiskit_aer`, or pin `qiskit<1.0`.
- `ace_tools` and `transformers_js` are unobtainable. `Zeta_Wave_Analysis.pdf` is corrupt.
- `Codette_Skills/memory_SKILL.md`, `integration_SKILL.md`, and the `core_SKILL` folders are not yet incorporated here.

## Troubleshooting
| Problem | Fix |
|---|---|
| ModuleNotFoundError | `pip install <module>` with the project's Python |
| c10_xpu.dll not found | Set PATH to the SYCL/XPU library folder (see the HOWTO's SYCL/XPU section) |
| `total_mem` AttributeError | Use `total_memory` (PyTorch API change) |
| Page file won't create on USB drives | Use C: |
| HF push rejected (large files) | Check .gitignore and scrub history |
| Training OOM on CPU | Use the offload pipeline and reduce seq_len |
| Adapter not found | Check `adapters/` for .gguf files |
| Voice not working | `pip install sounddevice SpeechRecognition` |
| Web research returns nothing | Confirm internet access and enable Web Research in the UI. It is opt-in |
| Codette says she can't browse | Local tools only inspect workspace files. Live research uses the explicit web research path |
| Model load hangs | Check the GGUF path. The server times out after 5 minutes |

Git and state
- Runtime state (`reasoning_forge/.logs/`, telemetry, `data/flags.jsonl`, `antibody_report.json`, `self_check_counts.json`, `tool_efficacy.json`, `background_jobs.json`) stays out of git. A `.gitignore` rule doesn't affect already-tracked files. Use `git rm --cached`, forward-only. History stays public.
- `cocoons/`, `codette_cocoons.json`, and `data/codette_core.db` stay tracked by Jonathan's decision. Changing that is his call.
- Framework code follows the newest version on `main`.
- The container may be ephemeral. Commit locally before ending a turn.
- Scope is the repository. Fix or loudly flag bugs in files you didn't touch, including unmerged `claude/*` branches. Don't leave known-broken as a resting state without writing down what and why.

Change conventions
- Add a dated `docs/CHANGELOG_YYYY-MM-DD.md` and update `docs/VERSION_HISTORY.md`.
- Label each feature shadow, advisory, or enforced. Say "connected" or "instrumented," not "protecting," unless it blocks.
- Write checks against the bug class. Add entries to `reasoning_forge/antibodies.py` (report-only), each with a detector verified against the pre-fix code.
- Store replies whole, cut only on read, and state the cut. Report numbers, not verdicts, in anything shown to her.

Key files
- `inference/codette_forge_bridge.py`, `reasoning_forge/forge_engine.py`, `cocoon_schema_v3.py`, `cocoon_validator.py`, `unified_memory.py`, `memory_kernel.py`, `aegis.py`, `ethical_governance.py`, `reasoning_trace.py`, `tests/`

## Terminology
- Use Perspective Dispersion (Υ). Don't use RC+ξ or ξ as Codette terms.
- RC+ξ and ξ belong to Jeffrey Camlin (arXiv:2505.01464).
- Documented figures such as Γ ≈ 0.98 and η ≈ 0.96 are reported values, not guarantees. The README says the 0.9835 Phase Coherence figure has no traced source. Never present it as verified.
- Older docs' ξ ≤ 0.05 is legacy and should not be cited.
- Keep this skill aligned with the main README, changelog, and benchmark reports.
