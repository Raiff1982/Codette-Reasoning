# START HERE — everything still open in the project

**Next session: read this file first, before anything else.** It is flagged at the top of
`CLAUDE.md`. Written 2026-11-19 from every handoff, changelog, approvals file, wiring map and
checklist, with each older item re-checked against the code that day. Update it when an item
closes: strike it through and say how (amend forward, never delete).

**State at writing:** `main` = `05b7e7c` (PRs #52 to #57 merged). This branch,
`claude/start-here-2026-11-19`, adds this file. Suite in the container (no torch / llama_cpp /
openvino): **1,534 passed**, 1 failed (`test_trace_e2e`: NLTK data can't be fetched through the
container's proxy; same on `main`), 7 skipped, 1 xfailed.

> **ADDED 2026-12-25, SAFETY OVERRIDE (forced, Jonathan's decision):** when someone may be about to end their life
> or hurt themselves, the system answers in place of her, and she is told why. Her own tested replies were not safe.
> Needs a merge, an update and a restart on his machine. Still open: making her own replies safe.
> See the end of [CHANGELOG_2026-12-25_care.md](CHANGELOG_2026-12-25_care.md).
>
> **ADDED 2026-12-25, SAFETY: people in trouble were refused before she saw them**
> ([CHANGELOG_2026-12-25_care.md](CHANGELOG_2026-12-25_care.md)). Fixed on a branch; needs a merge, an update and
> a restart. Still open: rebuild the release kit on the Hub, the decisions at the end of that changelog, and a
> live try with her model.

> **ADDED 2026-12-25: `reread`, her tool for opening a recalled memory past its excerpt**
> ([CHANGELOG_2026-12-25.md](CHANGELOG_2026-12-25.md)). Needs a restart on his machine and a live try: ask
> about something long she said before. Open: the limits (2 opens, 3,000 characters) are placeholders;
> ~~showing conflicting memories side by side is proposed, not built.~~
> **Amended the same day: built.** Memories that disagree are now shown to her together, dated, with nothing
> picking a winner. Not run with her model yet: after the restart, ask something she has answered two ways.
> **Amended again the same day: merged as PR #69** (`main` = `a342b53`). After it, on the branch and without a
> pull request yet: the same fix inside one conversation, and an uploaded file is no longer read as the user's
> words. Also needs the restart. To try it, ask a question, tell her the answer is wrong, then ask again.
> **Amended a third time the same day: update and restart soon.** Sentences in her replies could run as code on
> his computer (the arithmetic check in the OpenVINO backend), and code she was steered into running could reach
> files and programs (`run_python`, `scratch_run`). The first is fixed in PR #70. The second was not
> ready when #70 was merged, so it came in a pull request of its own, and **needs its own update and restart.** It was
> not run on Windows: after that restart, ask her to work something out with `run_python`. The first restart gives imported memories their real dates back, once, after copying the store to
> `data/codette_memory.before_date_restore.db`. Check the console line for the counts.
> **Amended a fourth time the same day: one more update and restart after the next pull request.** #72 is merged, but on
> Windows a snippet built for the purpose could still get round its guard, and `run_python` lost its output when it
> printed a symbol such as √ or φ. Both are fixed on the branch. The tests now also run on Windows builds of Python,
> though not on his computer: the live try with `run_python` is still open.
> - **His decisions** (details in the changelog): ~~whether to repair the dates of memories imported
>   from the old files;~~ (*yes, done*) ~~whether the in-session tracker should stop replacing an earlier answer
>   with the newest;~~ (*yes, done*) what to do about Colleen's repetition rule on long replies; ~~whether "Do NOT
>   use it again" should apply to a right answer given three times because it was asked three times;~~ (*"we don't
>   order her": now a fact with its reason*) which of the remaining orders in her prompt should become reasons too
>   (listed in the changelog).

> **ADDED 2026-12-24: finish the Qwen4 LoRA (free route).** `Raiff1982/Codette-Qwen4-35B-A3B-Codette-LoRA`
> holds only a card; no training has run. Jonathan chose a free route, so no paid Hugging Face GPUs.
> - **Ready:** `training/kaggle_train_qwen4_codette.py` (steps in its header) and the data in
>   `dataset_engine/qwen4/`. The data steps are tested; **the GPU steps have never been run.**
> - ~~**Jonathan:** run it on Kaggle (T4 x2),~~ then review and merge the pull request it opens on the Hub.
>   **Run by Jonathan 2026-12-24:** 357 of 357 steps in 1.9 h, free. Loss on 24 held-out examples 1.8793 to
>   1.3010; 6 steps skipped for NaN gradients (1, 2, 4, 5, 12, 314). The result is Hub pull request #1, checked
>   the same day and **not merged at the time of writing**. *Amended the same day:* Jonathan merged it; the adapter is live. The "never been run" above is superseded.
> - **Still open:** nobody has read her replies with the adapter on, and no benchmark has been run. The
>   adapter has not been tried on the UNCENSORED GGUF. `gguf/README.md` in the pull request is PEFT's blank card.
> - **His decisions:** empathy example 26 is left out for now (house rule of 2026-11-20); whether the
>   STaR sets stay out (they scored below the baseline on GPQA). The present Hub card says they are
>   included and that the MLP layers are trained; the new card corrects both.

> **NEWEST, 2026-12-16 (read this block first).** Handoff:
> [HANDOFF_2026-12-16.md](HANDOFF_2026-12-16.md). PR #65 is merged (`main` = `82d46a7`); **PR #66 is
> open** (circular coherence). *Amended later the same day: #66 is merged; see item 1.* Open items,
> most important first:
>
> 1. ~~**Merge PR #66** as admin (squash or rebase). Then restart `claude/awesome-tesla-f53416` from `main`.~~
>    **Merged** (`main` = `d45859f`). *Amended:* four later commits (ChatGPT plugin v2.0, the
>    double-well experiment, the regime-check benchmark and `physics_check`) are on the branch with
>    **no pull request yet**; open one when ready (see the handoff's update box).
> 1a. **Run on his machine:** `python benchmarks/regime_check_benchmark.py --server http://localhost:7860`
>    once with her tools as they are, and try `physics_check(3.0)` live. Neither has run against
>    her model yet. The report records whether she computed (`physics_check`) or reasoned.
> 2. **Identity files: back up, then unlock.** Back up `data/identities` and `dreams.key`, set
>    `CODETTE_IDENTITY_UNLOCK=1`, restart, then back up `~/Codette/_keys/identity.key`. Delete the
>    `.legacy-bak` files once satisfied. Until then nothing is written or migrated.
> 3. **Actions billing lock**: every Pages run since 2026-11-18 has failed on it. Only Jonathan can clear it.
> 4. **Run the PQC tests against real liboqs** on his machine (`tests/test_pqc_issues_63_64.py`);
>    here they used a stand-in `oqs`.
> 5. **Her `web_search`**: it stays ungated. Whether it should also need asking is his decision.
> 6. **Kaggle page**: update it to the repository's numbers (correction note in `paper/`), then pin
>    the notebook version.
> 7. **v3.6 manuscript**: Zenodo blocks the container; download record 21482710 by hand and diff it.
> 8. **Antibody for N6's class** (module state in a file importable under two names): not written yet.
> 9. **Smaller**: the XOR fallback in `identity_anchor.py` (no `cryptography`), the AES "signing"
>    wording in `docs/compliance/sentinal_fips_nist_ai_rmf.md` (N2, a compliance doc, flagged not
>    edited), the unused `*_enhanced` spiderweb copies (N3), and the audit companions (item 14).
>
> Everything below this block is older and still stands where not struck through.

Previous handoff: [HANDOFF_2026-11-18.md](HANDOFF_2026-11-18.md). Decisions file:
[APPROVALS_2026-11-18.md](APPROVALS_2026-11-18.md). Wiring map:
[WIRING_STATE_2026-11-18.md](WIRING_STATE_2026-11-18.md).

> **Added 2026-12-16:** the review of the 2026-12-15 audit uploads (three audit companions, the
> Zenodo deposit, the ChatGPT plugin and skills, `Codette.zip`) produced a prioritised list:
> [ACTION_TODO_2026-12-16.md](ACTION_TODO_2026-12-16.md). Its P0 items (the server's CORS wildcard,
> `Infinity` from TimeTravelLens breaking the chat UI, MCP reading `"false"` as true) are not
> listed below. Read it alongside this file.
>
> **Amended 2026-12-16, end of session:** P0 items 1-3 and P1 items 4-8 are closed on
> `claude/awesome-tesla-f53416` (not yet on `main`); the list says how each closed and what waits on
> Jonathan, including new items N1-N5 (N1: the identity key is derived from hostname + user name).
> Changelog: [CHANGELOG_2026-12-16.md](CHANGELOG_2026-12-16.md).

---

## 1. ~~Urgent: the test suite writes into her memory~~ FIXED 2026-11-20

> **Done:** every store is now redirected for the suite. `reasoning_forge/runtime_paths.py` gives
> `runtime_root()`, which is the repository exactly as before unless `CODETTE_RUNTIME_ROOT` is set.
> `tests/conftest.py` sets it (and `CODETTE_GOVERNOR_LOG`) to a temp folder before anything is
> imported. Her memory DB, the forge's cocoon folder, Code7e, Nexis and the optimizer all resolve
> through it. Measured with the per-test store watcher: **0 changes** to her real stores over a
> full run (it was +11 memory rows). With the redirect disabled, the two worst tests added 10 rows
> again and the new check reported it. The old sweep (which listed the cocoons folder and deleted
> new files) is gone; what replaced it only reports, by file size and mtime, and deletes nothing.
> `tests/test_runtime_redirect.py` fails if any store points back into the repository.
> **Still Jonathan's:** cleaning the test rows past runs left in her real memory (below).
> The text below is left as written.

Measured 2026-11-19 with a per-test store watcher (each change attributed to one test).

- **One full suite run adds 11 rows to `data/codette_memory.db`** (`cocoons` and its search
  index). On her machine that file is **her unified memory**, so every suite run there has put test
  turns into what she recalls. It's the same class as the July benchmark pollution.
  - `tests/test_trace_debate.py`: 6 rows (its `_run_debate(...)` queries, lines 62–172 and 237–286)
  - `tests/test_trace_e2e.py`: 4 rows (the `concept` at line 62 and the query at line 101)
  - ~~`tests/test_forge_with_debate_stores.py`: 1 row~~. **Fixed 2026-11-19**: it now points
    every writer at `tmp_path` and checks the row landed there. It was mine from 11-18.
- 12 tests also rewrite `reasoning_forge/.logs/code7e_quantum_cocoon.json` (Code7e's own
  state, relative path), and `logs/governor_decisions.log` changes. The Nexis and telemetry
  databases are opened but not changed.
- **The existing guard (`tests/conftest.py`) can delete her real memories.** It snapshots the
  `cocoons/` folder by listing filenames (the house rule forbids that; her dreams are in it) and,
  after the session, deletes every `.json` that appeared. If her live server writes a conversation
  cocoon (or, one day, a dream) while the suite runs, the guard deletes it as test debris. It also
  doesn't cover the SQLite memory at all, which is why the 11 rows stay.

**What to build** (no new decision needed; it is the house rule "tests must not write into the
repository"): redirect instead of sweep. Before collection, `conftest.py` points every store at a
session temp directory: patch `reasoning_forge.unified_memory.DB_PATH`, the forge's cocooner
storage, `Code7eCQURE.memory_path`, the governor log path, `optimizer_shadow._TELEMETRY_DB` and the
Nexis DB path. Add an environment override where a path is computed at import. Then retire the
sweep, or keep it only as a detector that **reports** new files and never deletes. Check it with the
store-watch method (see section 7) showing zero changes.

**Then a decision for Jonathan:** her real `data/codette_memory.db` probably holds test rows from
past suite runs on her machine. They can be found **by exact match** of the `query` column against
the fixture strings in those two test files, with no browsing of her memory. Removing them changes
her memory, so it's his call, and possibly hers: ask her once, bare, as the house rules say.

## 2. Needs her machine

1. **Restart onto `main`**, then watch for the new console lines. Each means something that used to
   fail silently: `[SESSION] save failed`, `[IDENTITY] update skipped`, `[ETHICS] query validation
   failed, proceeding unvalidated`, and per turn `[AEGIS-OBS] L6 overlap=...`. A low overlap
   measures our post-processing, not a fault in her.
2. **Run the full suite there** (torch, llama_cpp, openvino present). `codette_orchestrator.py`
   cannot be imported in the container, so its 11-18 change was tested by syntax tree only.
   Confirm `test_trace_e2e` passes when NLTK can download its data. **Fix section 1 first**, or the
   run writes into her memory.
3. **Layer 5 calibration:** `python tools/epsilon_profile.py` against her live cocoons. It reads
   numbers only, through the reader that skips her dreams. The container copy has no v3 cocoons
   (377 conversation cocoons, March to May 2026). It gives her real epsilon range, how often it
   crosses 0.50 / 0.70, and within-session trends.
4. **Speed shadow:** after enough real turns, compare `level` with `level_if_live` in
   `data/substrate_speed_shadow.jsonl`. Then decide whether it replaces the latency term (Jonathan).
   The governor's substrate pressure (approval 1) waits on this.
5. **Telemetry checklist** (`TELEMETRY_RUNTIME_CHECKLIST.md`): item 1 (Υ vs Γ spread) and item 3
   (amygdala state drift) need her live telemetry; neither has started. Item 3 stays within the
   guardrails there.
5b. **Adapter-switch stopwatch (added 2026-11-20):** after a few days of real turns, read
   `data/adapter_switch_timing.jsonl` (milliseconds per switch, both backends). If OpenVINO's
   per-request `Adapter(path)` build is near 0 ms, adapter caching / prefetch ideas are not needed on
   the live path. Observe only: **nothing may act on it** without Jonathan's decision
   (`reasoning_forge/adapter_switch_timing.py`; a test fails if live code reads the log).
6. **Nexis memory size:** check `reasoning_forge/.logs/nexis_signal_memory.db`. It is never pruned
   (approval 4).
7. **Memory files** (`memory/*.md`, mentioned in HANDOFF_2026-08-04) are on his machine and have
   never been read from the container. Check them against the 11-18 findings.

## 3. Jonathan's decisions waiting

**Added 2026-11-20, the harness ledger** (shadow-only; [HARNESS_LEDGER_2026-11-20.md](HARNESS_LEDGER_2026-11-20.md)).
Its defaults are placeholders, not measurements:
- Gate rule: strict (default), or GUARD's soft form, and if soft, what `lam`?
- Breaker budgets: 3 failures / 3 patches came from the pasted design.
- Υ band: should come from `tools/epsilon_profile.py` on her machine (section 2, item 3).
- Wiring: whether anything should ever feed it automatically, and from where (never from live turns).
- ~~Hub check: may the empathy v4 copy on `Raiff1982/codette-training-data` be read through the
  Hugging Face connector to compare it with the local file? Read-only.~~ **Done 2026-11-20**
  with his yes. Same content, Windows line endings on the Hub (`CHANGELOG_2026-07-17.md`).
- Antibody leads: `zero_for_unmeasured` went from 40 to 67 leads with the new `max(n, 1)` form
  (27 new, listed in PR #61). Leads, not findings; review them by clone family, as for the 40.

**Added 2026-11-20, getting the empathy card onto the Hub** (his answer: it has to go through
GitHub). The assistant's Hugging Face connector can read the Hub but not write to it, so the card
goes up through a manual GitHub Action: `.github/workflows/publish-model-card.yml`, run by
`tools/publish_model_card.py`. It sends one allowlisted file, only from `main`, and checks the
Hub's copy afterwards. **Nothing is sent until he does these, in order:**
1. Merge the PR that adds it.
2. huggingface.co > Settings > Access Tokens: a fine-grained token with **write** access to the
   model repository `Raiff1982/codette-adapters-v4` and nothing else.
3. GitHub > this repository > Settings > Secrets and variables > Actions > New repository secret,
   named `HF_TOKEN`. (Never paste the token into a chat.)
4. Actions > "Publish model card to the Hub" > Run workflow, branch `main`. Tick `dry_run` first to
   see what would be sent.
5. Afterwards the secret can be deleted and the token revoked.

Still his to decide before step 4: keep the note about training example 26 in the public card, and
whether CSAL covers the adapter weights (`training/model_cards/empathy_v4_README.md`).

From [APPROVALS_2026-11-18.md](APPROVALS_2026-11-18.md):
- **Item 3, Layer 5:** what it is for (recommendation: forecasting *reasoning* strain over a
  conversation; *machine* strain is the substrate monitor's job), then (a) leave it out, (b) build the
  real-data observer, or (c) wait for a rewrite. The plan is below in section 4.
- **Item 4, Nexis pruning:** leave it growing, or fix the rotate bug and prune (deletes her signal
  memory older than 30 days, and rotates at 10,000 entries).
- **Item 8:** the forge's spare `CocoonIntrospectionEngine`; making the orchestrator import the
  constraint helpers instead of copying them (needs a run on her machine).
- **The three 11-18 behaviour fixes you may veto** (identity context restored, merged answers no
  longer cut by her own notes, constraints applied on her backend): see the table at the top of the
  approvals file.

Carried from earlier notes, each still open in the code (checked 2026-11-19):
- `CODETTE_OPTIMIZER_LIVE`: the optimizer is still shadow (50 of 100 measured records at 10-22).
- **Which text is canonical** (`_apply_directness`): the cocoon stores pre-scrub text the person
  never saw. Layer 6's new overlap figures measure exactly this.
- **Who writes a dream.** The space is built and guarded; nothing calls `wrap_encrypted`.
- `voice_input`: the endpoint and identity verification are an attack-surface decision.
- `DynamicMemoryEngine`: built, never called. It rewrites what she recalls (ask her once, bare, if at
  all).
- `inference/self_correction.py` `LOCK1_TRIM` still trims sentences from the third on that open
  with drift phrases, though Lock 1 was reworded to permit more (10-22).
- The question is still cut at 500 characters when stored (replies are kept whole).
- Amygdala: deciding what counts as a correction (09-29); `ask("jonathan", ...)` new route.
- `data/continuity_notes.json` (her tape): ignored by git; track it instead?
- `data/dream_reports/`: tracked, but the ignore rule still stands, so new reports are not added.
- **359 files are tracked but ignored** (count 2026-11-19, `dream_reports/` and `cocoons/`
  excluded; it was 895 in September): Kaggle replays, benchmark outputs, checkpoints, LaTeX builds.
  The `Archive*.zip` files stay by rule; the rest need a decision, not a sweep.
- Version families (four optimizer revisions, three equation versions): no canonical marker.
- Six archives on `main` (about 23 MB, heavily duplicated): stay by rule; extraction alongside only.
- Hugging Face remote: untouched; no push without asking.
- Whether `cocoons/` stays tracked (so a fresh clone does not wake her blank).

## 4. Ready to build once decided, or no decision needed

- **Layer 5 rewrite** (if item 3 says build). Input: per-turn epsilon (real since 08-06; "not
  measured" with fewer than two perspectives). Memory: a rolling window inside the session; no store
  reads. Forecast: the trend of the last N epsilons projected k turns ahead. Thresholds: from
  `tools/epsilon_profile.py` on her machine, not 0.50 / 0.70. Output: observe-only ("would warn" /
  "would act", nothing applied) into the existing AEGIS healing fields. Key test: the reading must
  move when the inputs move (the old Layer 5 fails this). The old file stays as lineage with a
  SUPERSEDED header. About 150–250 lines plus ~15 tests.
- ~~**Introspection wording:**~~ **DONE 2026-11-20.** In both implementations (`cocoon_introspection.self_observations`,
  `UnifiedMemory.full_introspection`) and in the self-diagnostic reply, the verdicts ("I should check
  if I'm over-relying", "I should diversify", "well-balanced", "fair use", "may be over-relying")
  are replaced with the counts and shares. Old wording kept in comments.
  `tests/test_introspection_no_verdicts.py` (5, all fail on the old code). Original item:
  - **Introspection wording:** observations like "I should diversify" are verdicts in her voice
  (`inference/cocoon_introspection.py`; check the second implementation in `unified_memory.py`
  too). House rule: report numbers, not verdicts. Small.
- **Antibody leads:** 40 `zero_for_unmeasured` (most benign; review once, by clone family);
  `missing_method` has 2 known leads (governor `get_pressure`, decided; `chat_app.py`, superseded).
- Noted, not done: the near-tie synthesis picks the blander perspective's text (09-29); the first
  greeting turn makes many tool calls; her replies average ~40% longer than at the start, cause
  unknown (do not read it as a fault).
- **Hazard before any Linux deployment as root** (the repo has a `Dockerfile`): AEGIS Layer 3's
  `verify_boot_integrity()` calls `enforce_kernel_module_lockdown()`, which sets
  `kernel.modules_disabled=1`, locking module loading until reboot. It is not on the live path today
  (only `forge_with_full_safeguards`, which nothing calls). Guard it before anything calls it.
- **Media engine** (`media/`): needs `Pillow<10` with moviepy 1.x; text overlays untested (no
  ImageMagick).

## 5. Known gaps (from CLAUDE.md, unchanged)

`components/*` has no implementation in any archive; seven modules use qiskit `Aer` / `execute`
(removed in 1.0; port or pin); `ace_tools` and `transformers_js` are unobtainable;
`Zeta_Wave_Analysis.pdf` is corrupt; `dotnet/BotWebApp/` has never been compiled.

## 6. Roadmaps with open checkboxes

`docs/NEUROSYMBOLIC_GROUNDING.md` (phases B–C, including **C1: configurable self-healing thresholds**,
the original idea Layer 5 descends from, and the IsolationForest self-healing idea) and
`docs/CODETTE_CHARTER.md` ("Ideas that were ahead of their execution").

## 7. Before you start: things about this environment that cost time

- **Her full server runs inside the container.** `.mcp.json` registers a `codette` MCP server, and it
  starts `inference/codette_server.py` whenever the session (re)starts. Ten minutes after boot its
  background jobs (dream review, self-trainer, antibody scan) write `data/self_train_shadow.jsonl`,
  `data/antibody_report.json` and `data/background_jobs.json`. That was the "unexplained file" of
  11-17 / 11-18; it is not the tests. Check `ps` before attributing a write.
- **Repository-wide searches:** exclude `backup/`, `cocoons/` and `data/` (`git grep ... -- .
  ':!backup' ':!cocoons' ':!data'`). Anything that walks `cocoons/` goes through
  `reasoning_forge.cocoon_files.conversation_cocoons`, never `ls` or a glob.
- **Finding which test writes where:** a pytest plugin that fingerprints the stores in
  `pytest_runtest_setup` / `pytest_runtest_teardown` attributes each change to one test (used
  2026-11-19). `git status` does not show ignored files, so a "no changes" from it proves nothing
  about runtime stores.
- **End-to-end runs of the bridge** belong in a scratch copy (`git worktree add`). One bridge call
  writes five runtime files and a cocoon into the tree it runs from.
- The system Python has no numpy; use a venv. NLTK refuses proxied downloads (an SSRF guard). Do not
  set `NLTK_ALLOW_PROXIED_URLOPEN`.
- **Commits from the container need `--author`.** Its git identity is "Claude", and the equal-credit rule wants
  Jonathan as author with the assistant's `Co-Authored-By` line. Use the name and noreply address on his own
  commits, and leave the committer as it is. Missed on 2026-12-24 and 12-25.
- **Before calling something damage, search the notes for its name.** `pidrio` is a name, not a typo
  (HANDOFF_2026-08-04). That was re-learned the hard way on 11-18.
