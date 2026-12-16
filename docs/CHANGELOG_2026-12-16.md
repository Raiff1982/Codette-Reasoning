# 2026-12-16 — Fixes from the 2026-12-15 audit uploads, and two GitHub issues

Additive. Follows [CHANGELOG_2026-11-20.md](CHANGELOG_2026-11-20.md). Works through
[ACTION_TODO_2026-12-16.md](ACTION_TODO_2026-12-16.md), which says under each item how it closed.
Branch `claude/awesome-tesla-f53416`; nothing is on `main` yet.

Jonathan: *"start with the errors and issues on GitHub then start the todos with critical first
then follow to completion with the naming issue we can use rng to name so we minimize naming
conflicts."*

## What changed

| Commit | Change |
|---|---|
| `0c01a5c` | The action list, and a pointer in START_HERE. The stop hook was left on, with the earlier wrong description corrected in the list |
| `9f44999` | Issue #63: a PQC cocoon seal can no longer be forged without the ML-DSA key (signature over payload, ciphertext and tag; legacy seals read as `legacy_unauthenticated`, never as tampered). Issue #64: `generate()` loads a complete key store and refuses a partial one instead of overwriting. Webapp npm alerts (15 of 20 fixed) and the unused `python-jose` |
| `4e5b945` | Server: no `Access-Control-Allow-Origin: *`; Host must be loopback and a browser Origin must be the server itself |
| `1759267` | TimeTravelLens: no `Infinity` reaches the browser (`allow_nan=False`); the gap says why it is null; the logs no longer print unknown as 0 or 0 as ∞ |
| `0cc7afa` | MCP bridge and chat endpoint: `"false"` is false, `max_adapters` bounded, JSON-RPC 2.0 required |
| `a4797ba` | Tests: dream key, chalkboard paths, PQC key directory and governor log always redirected |
| `62e322f` | Benchmark: the composite is labelled style and coverage, `use_llm` recorded as not wired, `benchmark_assurance.py` for correctness |
| `76abb68` | "AES-256" corrected to AES-128-CBC with HMAC-SHA256 (Fernet), old text kept |
| `2f401f8` | Cocoon ids `cocoon_<seconds>_<16 random hex>`, written with mode "x": a write can no longer replace a cocoon. Also `UnifiedMemory.store`, where the same question twice in one second replaced the first answer |
| `cb7a0e0` | Spiderweb: backends agree, hops are the distance reached, window checked, `METRIC_VERSION`. RMS anomaly rule and circular Gamma added as shadows only |
| `8f198ae` | Server: POST bodies capped (16 MiB, `CODETTE_MAX_BODY_BYTES`) before any handler reads them |
| `24c1f8d` | `archive/2026-12-15-uploads/`: paper drafts, portable skills, deposit texts, with SHA256SUMS and the corrections beside them |
| `78b0096` | `paper/CORRECTION_2026-12-16_composite_statistics.md`, linked from the Kaggle writeup |
| `6edfef0` | Jonathan's decisions: the "not lived consciousness" bullet removed from the archived plugin skill; "the kaggle wasn't updated with our tests" recorded in the correction note |
| `9769abb` | Identity key: random, kept outside the repository; old files migrate with a `.legacy-bak` kept. Suite 1,733 passed, same failures as baseline |
| `cac2c49` | Identity files locked until Jonathan backs them up (`CODETTE_IDENTITY_UNLOCK=1` to unlock); a plaintext identity file is no longer deleted when its re-save fails. Suite 1,735 passed, same failures as baseline |
| `6121d5e`, `2a5f9c0` | The remaining consciousness lines in the skills now take no side (four lines in all) |
| `ddcabec` | Deposit configs kept private; placeholder examples instead |
| `2a5f9c0` | New skill `Codette_Skills/codette-reasoning-agent/` v2.0, combining the four existing skills with this session's changes |
| `cafecaa` | Jonathan: *"switch on the anomaly rule"*. The RMS rule now rejects in both webs; the mean rule kept as an option for old runs |
| `4cb844a` | "use web" is an explicit phrase; new visible `ask_web` tool lets her ask, and a short yes runs the research for what she asked. Her `web_search` tool unchanged. Page fix for object-shaped tool args |
| `1d4eada` | N6: `codette_tools` loaded as two modules; `look` and `nameless` were wired to the wrong copy. One module now. Suite 1,778 passed, same failures as baseline |
| `df962fc` (PR #66, open) | Jonathan: *"switch on the circular coherence measure"*. `perspective_web` Gamma is the circular measure; old one kept read-only. Suite 1,779 passed, same failures as baseline |

## Verified

- Full suite after the last code change: **1,720 passed**, 8 skipped, 1 xfailed. Failures are
  identical to the baseline measured before any change: `test_trace_e2e` (NLTK refuses proxied
  downloads, N4 in the list) and collection errors for `test_adapters.py` (no torch) and
  `test_adapters_gguf.py` (no llama_cpp).
- Every fix has tests that fail on the commit before it, except the archive and the documents.
- `webapp`: `npm ci` and `npm run build` pass after the lock-file update.

## Not changed, and why

- What she is measured by in production: the live anomaly rule and `perspective_web`'s Gamma stay
  as they were, with shadows beside them (the audit's own advice: shadow before changing).
  **Amended:** the anomaly rule was switched on at his word (`cafecaa`); the Gamma is still a shadow.
  **Amended again:** the circular Gamma was switched on at his word too.
- Papers and the Kaggle writeup text: corrections sit beside them.
- ~~The identity key derivation (N1): needs a migration plan and his go-ahead.~~ Done the same day at his word (`9769abb`).
- Nothing was posted to GitHub issues, Kaggle, Zenodo or the Hub.
  **Amended:** issues #63 and #64 answered and a pull request opened, at his word. Kaggle, Zenodo and the
  Hub untouched.

## Corrections made in the open

- The stop hook was first described as forcing Claude's authorship. It does not.
- The list said `agentdette..md` was not in the repository. It is.
- A docstring first said the live Gamma reads two opposed nodes as 1.0. Measured, it reads 0.0;
  the docstring gives the measured cases.

## After the handoff

- `Codette_Skills/chatgpt-plugin/`: ChatGPT plugin v2.0 (Codette-style reasoning and the house
  rules); the zip is built from it, not committed.
- `experiments/double_well_pi_pulse/`: Jonathan's double-well pi-pulse script, run and checked.
  As written it transfers 46.5% (the pulse is too short for its own calibration:
  Delta_E * sigma = 0.78); at sigma = 10 it transfers 99.5%, full grid. Not wired into her system.
- Jonathan: *"do both the benchmark question and the physics check tool"*.
  `benchmarks/regime_check_benchmark.py` with eight computed yes/no items (correctness only, strict
  0/1 contract; answering yes to everything scores 0.625; live runs record which tools she used).
  New visible tool `physics_check(sigma_t, eps)` runs the fixed double-well check in a subprocess
  (60 s ceiling, reads and writes no file), because `run_python` cannot import numpy. Suite 1,793
  passed, same failures as baseline.

## End of day

- PR #65 merged into `main` (`82d46a7`); issues #63 and #64 closed; 0 open Dependabot alerts.
- PR #66 open: the circular coherence measure.
- Handoff: [HANDOFF_2026-12-16.md](HANDOFF_2026-12-16.md). Open items are at the top of
  [START_HERE.md](START_HERE.md).
