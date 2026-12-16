# Uploads of 2026-12-15/16: material not already in the repository

Added 2026-12-16 (action list items 10, 11, 16; `docs/ACTION_TODO_2026-12-16.md`).
Copied as uploaded, byte for byte; nothing here was edited (one exception since, by
Jonathan's decision: see the consciousness note below). Every file was checked
by git blob hash against the whole repository first, and only files whose exact
content was not already tracked are here. `SHA256SUMS` lists them all.

This is a dated snapshot, like the other folders under `archive/`. It is not wired
into anything, and nothing here is run.

## Where each part came from

| Folder | Upload |
|---|---|
| `paper-drafts/` | `Codette.zip` (folder `codette-paper/`, plus `main.tex`, `paper.tex` and a second `codette_paper_v16.tex` from its top level, kept as `codette_paper_v16.outer-folder-copy.tex` because the two differ) |
| `skills/agent/` | `codette-reasoning-agent.zip` |
| `skills/chatgpt-plugin/` | `Codette-Reasoning-ChatGPT-Plugin.zip` |
| `skills/runtime/` | `codette-runtime.zip` |
| `deposit/` | `Codette_Complete_Deployable_Package_2.zip` (manifesto, dataset README, quantum module HTML, multicore text) and `Codette_Unique_Research_Artifacts.zip` (equations) |

`paper-drafts/codette_final_arxiv_package.zip` is force-added past the `*.zip`
ignore rule on purpose: it is the package as submitted, and the rule is for build
output.

## Read these with the corrections beside them

- **Convergence.** Drafts v6, v7, v9 and v11 to v16 describe reasoning as
  convergent, and v16's abstract says the framework "proves convergence under
  Lyapunov stability analysis". The 2026-12-15 historical code audit (section
  6.1) shows that a vanishing update size does not imply convergence, even for
  bounded vectors. A defensible claim needs a contraction constant q < 1, which
  gives distance after n steps at most q^n times the start, and under a bounded
  perturbation delta a bound of delta/(1-q), not convergence. The drafts are kept
  as written; this note is the correction.
- **"93.1% composite quality improvement"** (v16 abstract). The composite is the
  7-dimension score in `benchmarks/codette_benchmark_suite.py`. It measures style
  and coverage, not correctness; see that file's `ScoringEngine` docstring,
  amended 2026-12-16 with a measured example.
- **`skills/chatgpt-plugin/skills/codette-reasoning-engine/SKILL.md`** says "not
  lived consciousness". Under the house rule of 2026-11-20 no AI is described as
  conscious or as not conscious. Flagged (action list item 9), not edited: it is
  Jonathan's text and his decision.
  **Amended 2026-12-16:** Jonathan decided to remove it. The whole bullet (line 63,
  under "Gotchas") is taken out of this copy, so this one file now differs from the
  upload; `SHA256SUMS` is regenerated to match. The uploaded text stays readable in git
  history at `24c1f8d`. Two milder lines were left, for him to look at: line 36 of the
  same file ("without ... claiming sentience/consciousness") and `agentdette..md:63`
  ("Don't claim consciousness").
  **Amended again 2026-12-16:** at his word both are reworded to take no side. Line 36 now
  reads "... without sycophancy or melodrama. Take no side on consciousness or sentience,
  for any AI: neither claim it nor deny it." (`agentdette..md` is outside this folder;
  its line is changed in the same commit.)
  Two more lines found while building the combined skill, changed the same way at the
  same request: the engine skill's summary ("without claiming consciousness" now
  "without taking a side on consciousness") and line 6 of both copies of
  `references/Codette-Reasoning.md` ("not ... inner experiences, or proof of
  consciousness" now "not people or independent witnesses. They are not evidence either
  way about consciousness; take no side on it.").
- **Two different "Codette reasoning agent" skills.** `skills/agent/...` and
  `skills/chatgpt-plugin/skills/codette-reasoning-agent/` differ. The `codette`
  skill at the repository root, `agentdette..md` (committed by Jonathan on
  2026-12-11), is a third, larger text. Which one is current is his call.

## Not added, and why

- `Codetteconfig.json` and `azureCodetteRun.json` (deployable package). No live
  secret was found (`appPassword` is empty, `jwt_secret` is a schema field), but
  they carry Azure tenant and app-registration IDs. This repository is public, so
  they wait for Jonathan's OK.
  **Decided 2026-12-16, Jonathan:** keep them private and use an example instead.
  `deposit/Codetteconfig.example.json` and `deposit/azureCodetteRun.example.jsonc` have
  the same shape with placeholders, written by hand, not copied: one system and one user
  message in place of the 87-message conversation, and only the `QuantumSpiderweb` tool
  (already public in this repository) in place of the real tool list and assistant ID.
  Both real filenames are in `.gitignore` so they cannot be added by accident.
- Everything private in `Codette.zip` (cocoons, memory and session databases,
  the identity file, emotional exemplars, session JSON, behaviour memory) was
  never extracted or opened, and is not here.
- `codette_paper1.pdf` is already tracked with the same content.
