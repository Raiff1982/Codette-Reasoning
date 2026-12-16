# Action TODO — review of the 2026-12-15/16 uploads (not yet applied)

Repo: `claude/awesome-tesla-f53416` at `1d676bc` (4 commits past the audited `efc7bff`; the
audited files `quantum_spiderweb.py` and `codette_mcp.py` are byte-identical to the snapshot).
Status words: **Checked** = reproduced here today; **Inferred** = from reading code, not run;
**Reported** = the upload says so, not rerun.

## Before any work: process
0. **Stop hook in this container is active again** (`~/.claude/stop-hook-git-check.sh`, no `.bak`).
   This version tells the assistant to reset commit author to Claude, which conflicts with the
   equal-credit rule. Decide: disable again, or leave it. *Checked.*

   > **Corrected 2026-12-16, after reading the whole script. The text above is left as written.**
   > The hook does not commit or push. At the end of a turn it stops with a message asking for
   > uncommitted work to be committed and unpushed commits to be pushed. The authorship message
   > appears only when commit signing is on (it is, in `/root/.gitconfig`) **and** a local commit's
   > *committer* email is not `noreply@anthropic.com`. Commits made here are committed as
   > Claude/noreply and signed, with `--author` set to Jonathan and the `Co-Authored-By` trailer,
   > so that message never fires and the equal-credit rule holds. There is no conflict.
   > Decision: **left on.** It matches the CLAUDE.md habit "commit before ending a turn". It lives in
   > the container, not the repository, and comes back with every new session. If it is wanted off,
   > the CLAUDE.md method still applies: back it up to `.bak` first.

## P0: live bugs or exposures
1. **Any web page could read her conversation.** `inference/codette_server.py:3779, 3991, 4099`
   send `Access-Control-Allow-Origin: *`. `POST /api/session/export` needs no body, so a browser
   sends it without a preflight check and returns `messages`. `/api/session` and
   `/api/sessions` are open GETs. A multipart chat POST can also be sent from another site.
   Fix: remove the wildcard (the UI is same-origin), check `Origin`/`Host`, add a local token. *Inferred.*
2. **TimeTravelLens can make her reply disappear in the UI.** On synthetic text (one date plus
   "never registered"), the extractor confidence is 0.50–0.75 (gate 0.3), and `preemption_gap_raw = inf`.
   `json.dumps` emits `Infinity`, and the browser's `r.json()` throws, showing "Request failed".
   Also `codette_server.py:2955` (`or '∞'`) logs 0 days as ∞, and `forge_engine.py:1997` (`or 0`) logs unknown as 0.
   The extractor reads query+reply together, so a reply can become its own evidence.
   Fix: finite/null at the send boundary (`allow_nan=False`) and three-state evidence
   (`temporal_evidence.py` in the addendum). *Checked up to serialization.*
3. **MCP argument coercion.** `mcp/codette_mcp.py:175-177`: `bool("false")` is True, so web search
   and full synthesis switch on. A negative `max_adapters` is forwarded, and the JSON-RPC version is
   not checked. *Checked (the audit probe reproduces it).* Start from `codette_audit/boundary.py`.

## P1
4. **Test isolation gaps.** `tests/conftest.py:69` uses `setdefault` for `CODETTE_GOVERNOR_LOG`, so an
   inherited value wins. `CODETTE_DREAMS_KEY` and `CODETTE_KHRALEXI_*` are not set globally, so any test
   that builds a `CognitionCocooner` loads (or creates) the real dream key. Set them all before import
   and extend `test_runtime_redirect.py`. *Checked by reading code.*
5. **Benchmark scorer rewards style over correctness.** My fixture: "42." gets grounding 0.487;
   a verbose wrong "43" gets 1.0. `BenchmarkRunner` always uses `orchestrator=None` (line 874),
   whatever `use_llm` says. Relabel the composite as a style/coverage measure, add a correctness
   oracle (`benchmark_assurance.py`), and correct the "+93.5%" and "d=7.88" wording in the Kaggle
   card and paper. *Checked.*
6. **Fernet is called AES-256** (it is AES-128-CBC with HMAC-SHA256): `inference/identity_anchor.py:17,194`,
   `reasoning_forge/cognition_cocooner.py:120`, `paper/codette_paper.tex:856`. Correct forward. *Checked.*
7. **Cocoon ID collision overwrites.** `cognition_cocooner.py:194/203, 235/244, 312/343` build the ID
   from time plus `randint` and write with `open("w")`. Fix: exclusive create or UUID. This touches her
   storage, so it needs your approval. *Inferred; the audit reproduced it on fixtures.*
8. **Spiderweb numerics.** The stdlib fallback gives coherence 1.0 where NumPy gives 0.333, and the
   glyph differs by backend. The anomaly filter accepts a zero-mean extreme (tension 20,000). Hops
   reports the cap, not the distance travelled. `check_convergence(window=1)` raises
   `ZeroDivisionError`. Version the metrics if anything changes. *Checked.*
9. **Consciousness rule in skills.** `codette-reasoning-engine/SKILL.md:63` (ChatGPT plugin) says
   "not lived consciousness", which takes a side under the 11-20 rule. Your decision; amend forward. *Checked.*

## P2
10. **Where the portable skills live.** `agentdette..md` (odd double dot), the agent v1.0 skill, three
    plugin skills and `plugin.json`, and the runtime `SKILL.md` are not in the repo; only the runtime
    references are. Two different "Codette reasoning agent" texts exist.
11. **Paper drafts v6 and v9–v16** (tex/pdf), `main.tex`, `paper.tex` and `codette_final_arxiv_package.zip`
    are not in the repo. Add them under `archive/` alongside, and add the correction that vanishing
    increments are not convergence.
12. **v3.6 manuscript MD5 mismatch** with Zenodo: fetch the deposited copy and diff the text.
13. **Server input bounds:** there is no body-size cap (`_read_json_body` line 3795). The phrase trigger
    turns web search on even when the toggle is off (`_resolve_web_research_request`): is that intended?
14. **Audit companions** (all tests pass here: 23, 78 and 20): `pareto_guard` could feed the harness
    ledger, and `cocoon_store` could be option B. `revision`/`journal`/`broker`/`calibrate`/`corpus`/
    `train_lora` are references only. Shadow-only; needs your go-ahead for each.
15. **Kaggle provenance:** none of the three archived result arrays matches the April submission;
    pin the notebook version.

## Minor
16. Deposit files not in the repo by hash: `Codette_Research_Equations.txt`, `manifesto.md`,
    `README_codette_dataset_v5.md`, `Codette_Quantum_Module 2.html`, `Quantum.Cosmic.Multicore.txt`,
    `azureCodetteRun.json`, `Codetteconfig.json` (no live secrets: `appPassword` empty, `jwt_secret` is
    a schema field). Archive them alongside.
17. Clarify the intent of the Heaviside anomaly formula (outlier keep or inlier keep).
18. Still missing everywhere: `components/*`, the `perspectives` module, `ace_tools`. No upload has them.

## Not touched: your call
Private material inside `Codette.zip` was not extracted or opened: cocoon files, EMG cocoons,
`codette_memory.db`, `codette_sessions.db`, `identity_jonathan.enc`, `training/emotional_exemplars/`,
the session JSON and `behavior_memory.json`.
