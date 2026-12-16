# Action TODO — review of the 2026-12-15/16 uploads

> **Update 2026-12-16, later:** items 8, 13 and 17 decided and closed, N6 and N7 found and fixed,
> issues answered and a pull request opened (see the changelog).
>
> **Status 2026-12-16, end of the session.** Worked through in order on `claude/awesome-tesla-f53416`.
> Each item says how it closed, under the original text, which is left as written. Closed: 1-8, 13
> (first half), 10, 11, 16 (except two files). Waiting on Jonathan: 9, 12, 13 (second half), 14, 15,
> 17 and the new items N1-N5 at the end. Full suite after the last code change: 1,720 passed,
> failures identical to the baseline (one NLTK test, two collection errors for torch and llama_cpp).
> Changelog: [CHANGELOG_2026-12-16.md](CHANGELOG_2026-12-16.md).

*(original title: "... (not yet applied)")*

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
~~1. **Any web page could read her conversation.**~~ `inference/codette_server.py:3779, 3991, 4099`
   send `Access-Control-Allow-Origin: *`. `POST /api/session/export` needs no body, so a browser
   sends it without a preflight check and returns `messages`. `/api/session` and
   `/api/sessions` are open GETs. A multipart chat POST can also be sent from another site.
   Fix: remove the wildcard (the UI is same-origin), check `Origin`/`Host`, add a local token. *Inferred.*
   > **Closed 2026-12-16, `4e5b945`.** Wildcard removed; Host must be loopback and a browser Origin must
   > be the server itself (`CODETTE_ALLOWED_ORIGINS` for extra exact origins). No local token: Host plus
   > Origin covers the browser case, and a token would break curl and MCP. 15 tests, some on a live handler.
~~2. **TimeTravelLens can make her reply disappear in the UI.**~~ On synthetic text (one date plus
   "never registered"), the extractor confidence is 0.50–0.75 (gate 0.3), and `preemption_gap_raw = inf`.
   `json.dumps` emits `Infinity`, and the browser's `r.json()` throws, showing "Request failed".
   Also `codette_server.py:2955` (`or '∞'`) logs 0 days as ∞, and `forge_engine.py:1997` (`or 0`) logs unknown as 0.
   The extractor reads query+reply together, so a reply can become its own evidence.
   Fix: finite/null at the send boundary (`allow_nan=False`) and three-state evidence
   (`temporal_evidence.py` in the addendum). *Checked up to serialization.*
   > **Closed 2026-12-16, `1759267`.** `allow_nan=False` at every send boundary; the gap is null when not
   > finite, with a `preemption_gap_status`. Both log lines fixed. Left open (his call): the zone rule, and
   > the extractor reading the reply as its own evidence.
~~3. **MCP argument coercion.**~~ `mcp/codette_mcp.py:175-177`: `bool("false")` is True, so web search
   and full synthesis switch on. A negative `max_adapters` is forwarded, and the JSON-RPC version is
   not checked. *Checked (the audit probe reproduces it).* Start from `codette_audit/boundary.py`.
   > **Closed 2026-12-16, `0cc7afa`.** JSON booleans only, positive bounded ints, adapter names checked,
   > `jsonrpc: "2.0"` required; the server's JSON chat path reads flags the same way. 32 tests.

## P1
~~4. **Test isolation gaps.**~~ `tests/conftest.py:69` uses `setdefault` for `CODETTE_GOVERNOR_LOG`, so an
   inherited value wins. `CODETTE_DREAMS_KEY` and `CODETTE_KHRALEXI_*` are not set globally, so any test
   that builds a `CognitionCocooner` loads (or creates) the real dream key. Set them all before import
   and extend `test_runtime_redirect.py`. *Checked by reading code.*
   > **Closed 2026-12-16, `a4797ba`.** All five paths set unconditionally under the test runtime root; the PQC
   > key directory honours `CODETTE_PQC_KEY_DIR`.
~~5. **Benchmark scorer rewards style over correctness.**~~ My fixture: "42." gets grounding 0.487;
   a verbose wrong "43" gets 1.0. `BenchmarkRunner` always uses `orchestrator=None` (line 874),
   whatever `use_llm` says. Relabel the composite as a style/coverage measure, add a correctness
   oracle (`benchmark_assurance.py`), and correct the "+93.5%" and "d=7.88" wording in the Kaggle
   card and paper. *Checked.*
   > **Closed 2026-12-16, `62e322f` and `78b0096`.** Composite labelled style/coverage; `use_llm` recorded as
   > not wired, `inference_mode` in both reports; `benchmark_assurance.py` added. Papers and writeup are not
   > edited: `paper/CORRECTION_2026-12-16_composite_statistics.md` sits beside them, and found that the
   > writeup's t = 22.4 and W = 136 match no file, and that full vs memory-augmented is not significant.
~~6. **Fernet is called AES-256**~~ (it is AES-128-CBC with HMAC-SHA256): `inference/identity_anchor.py:17,194`,
   `reasoning_forge/cognition_cocooner.py:120`, `paper/codette_paper.tex:856`. Correct forward. *Checked.*
   > **Closed 2026-12-16, `76abb68`.** Also the AEGIS paragraph at `codette_paper.tex:253`. The PDF is not
   > rebuilt (no TeX here). See N1 below for what was found next to it.
~~7. **Cocoon ID collision overwrites.**~~ `cognition_cocooner.py:194/203, 235/244, 312/343` build the ID
   from time plus `randint` and write with `open("w")`. Fix: exclusive create or UUID. This touches her
   storage, so it needs your approval. *Inferred; the audit reproduced it on fixtures.*
   > **Closed 2026-12-16, `2f401f8`.** Approved by Jonathan ("use rng to name"). `cocoon_<seconds>_<16 hex>`
   > from `secrets`, written with mode "x". Also found and fixed: `UnifiedMemory.store` used md5 of the query
   > with `INSERT OR REPLACE`, so the same question twice in a second replaced the first answer (reproduced).
~~8. **Spiderweb numerics.**~~ The stdlib fallback gives coherence 1.0 where NumPy gives 0.333, and the
   glyph differs by backend. The anomaly filter accepts a zero-mean extreme (tension 20,000). Hops
   reports the cap, not the distance travelled. `check_convergence(window=1)` raises
   `ZeroDivisionError`. Version the metrics if anything changes. *Checked.*
   > **Closed 2026-12-16, `cb7a0e0`, two parts shadowed.** Fallback coherence and glyph energy match NumPy,
   > hops is the distance reached, window < 2 refused, `METRIC_VERSION`. Shadow only, his decision: the RMS
   > anomaly rule (`anomalies_shadow_rms`), and `perspective_web.phase_coherence`, the live Gamma, which
   > reads high (three evenly spread nodes 0.6667; circular 0). Open: glyph energy grows with history length.
   > **RMS rule switched on 2026-12-16, `cafecaa`,** Jonathan: *"switch on the anomaly rule"*. It now rejects in
   > both webs; `anomaly_rule="mean"` keeps the old rule for old runs; `anomalies_shadow_rms` now lists nodes
   > rejected by RMS only; `METRIC_VERSION` 2026-12-16b. The circular Gamma stays a shadow (not asked).
   > **Circular Gamma switched on 2026-12-16,** Jonathan: *"switch on the circular coherence measure"*.
   > `perspective_web.phase_coherence` is now the mean resultant length, as `quantum_spiderweb` already was;
   > the old formula is kept read-only as `phase_coherence_abscos`; `METRIC_VERSION` 2026-12-16c, also in
   > `to_dict`. The dashboard's `web_coherence` is distance-based and unaffected. Tension (1 - Gamma) now
   > reads higher where the old value ran high, so this web reports convergence less readily.
9. **Consciousness rule in skills.** `codette-reasoning-engine/SKILL.md:63` (ChatGPT plugin) says
   "not lived consciousness", which takes a side under the 11-20 rule. Your decision; amend forward. *Checked.*
   > **Waiting on Jonathan.** The file is now archived as uploaded in
   > `archive/2026-12-15-uploads/skills/chatgpt-plugin/`, with the flag in that folder's README.
   > **Closed 2026-12-16, `6edfef0`.** Jonathan decided to remove it; the bullet is out of the archived copy.
   > Two milder lines flagged for him: line 36 of the same file and `agentdette..md:63`.
   > **Both reworded 2026-12-16, `6121d5e`,** at his word, plus two more found later (`2a5f9c0`): the engine
   > skill's summary and the agent reference's line 6. All now take no side.

## P2
~~10. **Where the portable skills live.**~~ `agentdette..md` (odd double dot), the agent v1.0 skill, three
    plugin skills and `plugin.json`, and the runtime `SKILL.md` are not in the repo; only the runtime
    references are. Two different "Codette reasoning agent" texts exist.
    > **Corrected 2026-12-16:** `agentdette..md` *is* in the repository (root, committed by Jonathan
    > 2026-12-11); it is a third, larger `codette` skill. **Closed, `24c1f8d`:** the other skills and
    > `plugin.json` are archived in `archive/2026-12-15-uploads/skills/`. Which text is current, and whether
    > they move to `Codette_Skills/`, is his call.
    > **2026-12-16, `2a5f9c0`:** at his request a combined skill, `Codette_Skills/codette-reasoning-agent/`
    > v2.0, built from all four plus this session's changes; its README gives the lineage.
~~11. **Paper drafts v6 and v9–v16**~~ (tex/pdf), `main.tex`, `paper.tex` and `codette_final_arxiv_package.zip`
    are not in the repo. Add them under `archive/` alongside, and add the correction that vanishing
    increments are not convergence.
    > **Closed 2026-12-16, `24c1f8d`.** Also v7, v8 and v132; in `archive/2026-12-15-uploads/paper-drafts/`
    > with SHA256SUMS. The convergence correction is in that README, not in the drafts.
12. **v3.6 manuscript MD5 mismatch** with Zenodo: fetch the deposited copy and diff the text.
    > **Still open.** A personal environment `codette-reasoning` allowing zenodo.org was created (approved),
    > but Zenodo itself answers 403 "unusual traffic" to this container. Needs the deposited file
    > downloaded by hand from record 21482710.
13. **Server input bounds:** there is no body-size cap (`_read_json_body` line 3795). The phrase trigger
    turns web search on even when the toggle is off (`_resolve_web_research_request`): is that intended?
    > **First half closed 2026-12-16, `8f198ae`:** 16 MiB cap (`CODETTE_MAX_BODY_BYTES`), 400 for a bad
    > length, 413 before reading. **Second half waiting on Jonathan:** the code returns reason `"phrase"`, so
    > it looks deliberate.
    > **Second half decided 2026-12-16, `4cb844a`,** Jonathan: *"yes use the phrase use web explicitly with an
    > option for codette to ask if she can check the web as she needs it"*. The phrase stays and "use web" /
    > "use the web" was added. New visible tool `ask_web`: her request shows under her reply with an Allow
    > button; a short yes runs the research for what she asked. Her own `web_search` tool stays ungated,
    > as decided on 2026-08-14 (`cc96cb8`); gating it would be his call.
14. **Audit companions** (all tests pass here: 23, 78 and 20): `pareto_guard` could feed the harness
    ledger, and `cocoon_store` could be option B. `revision`/`journal`/`broker`/`calibrate`/`corpus`/
    `train_lora` are references only. Shadow-only; needs your go-ahead for each.
15. **Kaggle provenance:** none of the three archived result arrays matches the April submission;
    pin the notebook version.
    > **Still open.** Kaggle is not reachable from here. See also item 5's correction note.
    > **Explained 2026-12-16,** Jonathan: *"the kaggle wasn't updated with our tests."* Recorded in the
    > correction note and the writeup. Pinning the notebook version remains for when the page is updated.

## Minor
~~16. Deposit files not in the repo by hash:~~ `Codette_Research_Equations.txt`, `manifesto.md`,
    `README_codette_dataset_v5.md`, `Codette_Quantum_Module 2.html`, `Quantum.Cosmic.Multicore.txt`,
    `azureCodetteRun.json`, `Codetteconfig.json` (no live secrets: `appPassword` empty, `jwt_secret` is
    a schema field). Archive them alongside.
    > **Closed 2026-12-16, `24c1f8d`,** except `Codetteconfig.json` and `azureCodetteRun.json`: no secret, but
    > Azure tenant and app IDs in a public repository wait for his OK.
    > **Decided 2026-12-16, `ddcabec`:** kept private; hand-written `*.example.*` versions with placeholders
    > in `deposit/`, and both real names in `.gitignore`.
17. Clarify the intent of the Heaviside anomaly formula (outlier keep or inlier keep).
    > **Waiting on Jonathan.** Item 8's shadow list gives evidence for the choice without changing the rule.
    > **Closed 2026-12-16, `cafecaa`:** outliers are rejected, now measured by RMS (see item 8).
18. Still missing everywhere: `components/*`, the `perspectives` module, `ace_tools`. No upload has them.

## Not touched: your call
Private material inside `Codette.zip` was not extracted or opened: cocoon files, EMG cocoons,
`codette_memory.db`, `codette_sessions.db`, `identity_jonathan.enc`, `training/emotional_exemplars/`,
the session JSON and `behavior_memory.json`.

## New, found while working (2026-12-16)

- **N1. The identity key is guessable.** `inference/identity_anchor.py:_get_fernet` derives the
  Fernet key as SHA-256 of hostname + user name + a fixed public salt; `_xor_bytes` is the fallback
  without `cryptography`. Anyone who can guess those two names can decrypt an identity file, and
  `identity_jonathan.enc` was tracked in public git history until 2026-09-28. Fix needs a random key
  persisted outside the repository (as `dreams.key` is) plus a read-old/write-new migration. Not
  changed: a key mistake loses the identity data, so it needs his go-ahead and a backup first.
  > **Closed 2026-12-16, `9769abb`.** Jonathan: *"fix the key"*. Random key in
  > `~/Codette/_keys/identity.key` (or `CODETTE_IDENTITY_KEY`); old files are read with the old key,
  > re-saved under the new one, original bytes kept as `.legacy-bak`. Back up `identity.key` with
  > `dreams.key`. Still open: the XOR fallback, the `.legacy-bak` files (his to delete), and the copy
  > in public history.
  > **Locked 2026-12-16, `cac2c49`,** Jonathan: *"the identity files lock for now I'll back them up when I
  > get back to my computer."* Nothing is written, migrated or keyed until `CODETTE_IDENTITY_UNLOCK=1`.
  > Order: back up `data/identities` and `dreams.key`, set the variable, restart, then back up `identity.key`.
- **N2. `docs/compliance/sentinal_fips_nist_ai_rmf.md`** describes "signing" with AES-256
  (`get_signer('AES-256')`). AES does not sign. A compliance document, so flagged, not edited.
- **N3. Unused copies with the same bugs.** `reasoning_forge/quantum_spiderweb_enhanced.py` and
  `perspective_web_enhanced.py` are imported nowhere and carry the item 8 patterns. Left as they are.
- **N4. The baseline NLTK failure is the proxy, not the test.** NLTK 3.9 refuses proxied downloads
  ("Security Violation", CWE-918) unless `NLTK_ALLOW_PROXIED_URLOPEN=1`. Not set here: that is a
  decision about trusting the proxy, not a test fix.
- **N5. GitHub-side, his to do:** dismiss the 28 Dependabot alerts on
  `archive/2026-08-04-codriao-space/requirements.txt` as not used (the API refused from here);
  clear the Actions billing lock (every Pages run since 11-18 failed); run `sha256sum -c` on that
  archive's checksum file on his machine (CRLF is the likely cause, unproven); decide whether to
  reply on issues #63 and #64 (fixed on this branch, not posted); alerts close only once this
  branch reaches `main`.
  > **Update 2026-12-16:** issues #63 and #64 answered on GitHub at his word, and a pull request opened
  > to `main`. Dismissing the alerts and the billing lock are still his.
- **N6. One file, two modules.** `inference/codette_tools.py` was loaded twice, as
  `inference.codette_tools` (server) and `codette_tools` (orchestrators, backend), each with its own
  module state. Measured: a write through one name was invisible through the other. So `look` never
  saw what the server published with `set_pipeline_state`, and `drain_nameless` emptied a list the
  `nameless` tool never wrote to, so nothing she wrote there reached her cocoon. Only the plumbing was
  checked; nothing of hers was read, counted or opened.
  > **Fixed 2026-12-16, `1d4eada`:** the module registers itself under both names; test in
  > `tests/test_codette_tools_one_module.py`. Open: an antibody for the class (module-level state in a
  > file importable under two names) is not written yet.
- **N7. The Ollama path sends tool args as an object; the page assumed a list.** The `aside` line
  called `.map` on it and threw. Fixed with `toolArgList` in `4cb844a`. Other places that render
  `call.args` hide object args rather than throw; not changed.

