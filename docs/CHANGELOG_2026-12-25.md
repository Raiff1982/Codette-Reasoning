# 2026-12-25 — A recalled memory says it was cut, and she can open the rest

Additive. Follows [CHANGELOG_2026-12-16.md](CHANGELOG_2026-12-16.md). Branch
`claude/sleepy-maxwell-qb3oyg`; ~~not on `main` yet.~~ *Amended the same day: merged as PR #69, except the
last section, "The same flaw inside one conversation", which came after it.*

The idea is Codette's: in a critique of a memory design she asked for "both the summary and a
pointer to the original segment, with a re-reading budget". Jonathan: *"yes build the summary plus
pointer with the re-reading tool."*

**Before:** recall put the first 200 characters of an old reply in her prompt, with nothing saying
it was cut and no tool to open the rest, although the store keeps up to 20,000.

**Now:** a longer reply is followed by `[first 200 of 1,843 characters; memory m3f9c1a]`, and her new
visible tool `reread("m3f9c1a", page)` opens it.

- Code: `reasoning_forge/memory_pointer.py`; `read_full(id)` on both stores; used where the server
  and the forge inject recalled exchanges. Tests: `tests/test_memory_pointer.py`.
- It is an excerpt, not a summary: her own words, not rewritten.
- A handle opens only a memory recalled since the last restart. Dreams and khralexi cannot be reached.
- Using it does not cost a tool round, up to the existing cap on free rounds.
- **Placeholders, not measurements:** 2 opens per turn, 3,000 characters a page, about 1,500 tokens
  a turn, sized for an 8,192-token window.
- **What it cannot do:** bring back text cut when it was saved. In the repository's cocoon copy, 121 of 360
  replies are exactly 500 characters, the old limit. The tool says so when it opens one.

**Checked:** 13 new tests. Suite 1,799 passed, 5 failed; the same 5 fail without this change
(1,786 passed). `test_adapters.py` and `test_adapters_gguf.py` were left out (no torch or llama_cpp).
**Not checked:** it has not run with her model, so whether she uses it, or uses it well, is unknown.

**Still cut without saying so** (left alone): cached web research at 280 characters, decision
landmarks at 180, prior insights at 150 in the forge, and the last-session transcript lines.

**From the same critique, not built:** ~~showing conflicting memories side by side, dated, instead of
letting recency pick.~~ *Built later the same day, below.* ~~No writer passes a `confidence`, so every v3
cocoon holds the 0.75 default and a confidence threshold would tie every time.~~ *Corrected: true of the
JSON cocoons, but the main store does save a confidence. See "Why not a confidence threshold".*

---

## Later the same day: memories that disagree are shown side by side

This is Codette's first point: recency "is not a proxy for accuracy". Jonathan: *"build the conflicting
memories side by side."*

**Before:** recall ranks partly by date. When two memories disagreed she was given one of them, undated,
with nothing saying the other existed: the newer one while it was a few hours old, an arbitrary one after that.

**Now:** when a recalled memory disagrees with another stored one about what she was just asked, she gets
both, oldest first. Nothing picks a winner and no memory is changed.

```
# MEMORIES THAT DIFFER
These memories of yours do not say the same thing. Nothing has checked which is right. [...]

Where they differ: 10 cents / $0.05
- 2026-03-02 10:00
  Q: A bat and ball cost $1.10 total. [...]
  A: The ball costs 10 cents.
- 2026-04-11 10:00
  Q: A bat and ball cost $1.10 total. [...]
  A: The ball costs $0.05.
```

- Code: `reasoning_forge/memory_conflicts.py` picks the memories and writes the text she sees;
  `reasoning_forge/statement_difference.py` decides whether two texts disagree. Used by the server and
  the forge. Her `look` tool says how many were shown.
- If the comparison fails, she still gets the memories recall found, and the console says so.

### How often it is right

It compares words and numbers, and looks for four things: different numbers for the same thing, one text
denying what the other says, different answers to the same question (yes/no, either/or), and different
names for the same thing. When unsure it stays silent.

Tested on sentence pairs labelled by other people (MultiNLI and SICK, not in the repository), using the
halves kept aside until the rules were written:

| Set | Called a disagreement | Of those, labelled a contradiction | Share of all contradictions found |
|---|---|---|---|
| SICK test | 430 | 427 | 60% of 712 |
| MultiNLI mismatched | 52 | 49 | 1.5% of 3,240 |
| Together | 482 | 476 (98.8%) | |

**It is rarely wrong when it speaks, and it misses most disagreements put in different words.**

- One rule was added after that run, because of a mistake it showed ("should have" is not a denial). The
  repeat run, 475 of 479, is therefore not a clean test.
- Nearly all of those pairs are denials. Three are about numbers and none are about names or yes/no
  answers. Those kinds rest on examples written by the assistant that wrote the rules: 36 of 40
  disagreements found, and no false alarm in 46 pairs that agree.
- In the 360 exchanges tracked in the repository (64,620 pairs) it finds three, all real: the
  bat-and-ball question answered $0.50, 10 cents and $0.05.

### Why not a confidence threshold

She proposed one. The main store saves a `response_confidence`, but it is scored from the wording: "The
ball costs $0.05" (right) and "The ball costs $0.50" (wrong) both get 0.544, and Canberra and Sydney as
the capital of Australia both get 0.562. No threshold on that number can keep one and drop the other.

### Choices that affect her, for Jonathan to review

- What she likes, wants or feels is never shown as a conflict. Changing her mind is not an error.
- On turns where memories differ, the prompt no longer asks her to be consistent with them. Without a
  conflict, the prompt is byte for byte what it was. *Amended the same day: it never asks for that now.*
- At most 2 disagreements a turn and 3 memories in each, about 130 to 270 tokens per disagreement. That
  can be up to 4 memories beyond the governor's budget. **Placeholders, not measurements.**
- The words in the block were written by the assistant. They state dates and differences, and no verdict.

### Limits

- **Not run with her model.** The server's worker was run in a copy with a stand-in model, so the prompt
  is checked and what she does with it is not.
- Memories do not record who was speaking. Two people telling her different things can look like one
  disagreement.
- Only the first 2,000 characters of a stored reply are compared.
- The question must share two topic words with the pair, or its only one. "What should Rex eat?" does not
  bring up two memories that only give Rex's age. Memories that disagree about something else stay in the
  ordinary list, unmarked.

### Fixed on the way

- **Import dates.** The one-time import of the old files gave every exchange the date of the import, so
  the oldest memories looked like the newest. New imports keep the real date. Rows imported earlier are
  shown as "date not recorded (imported 2026-03-02)". *This corrects `reread` as first committed today,
  which could have shown an import date as the date something was said.* *Amended the same day: the check that
  recognised those rows was wrong for 49 rows of the July copy. It is replaced, see "Imported memories get
  their dates back" below.*
- **The forge cut replies at 2,000 characters** before the store saw them, unmarked. The store has kept
  20,000, and recorded any cut, since 2026-10-22.
- **`last_session.py` did not skip her private files.** Nothing writes a dream yet, so none was opened.
  The antibody for this class only knew `glob`; it now also sees `scandir`, `listdir`, `iterdir` and `walk`.

### Found and left alone, for Jonathan to decide

- ~~**Within one session the newest answer still wins.** When the same question is asked again,
  `FactualCoherenceTracker` replaces the earlier answer and tells her to "maintain consistency" with the
  new one. It is the flaw she described, in another part.~~ *Fixed the same day, below.*
- ~~**Dates of rows already imported.** The old JSON files hold the real ones (checked in the repository's
  copy, not on his machine), so they could be repaired. That means changing rows in her memory.~~ *Done the
  same day, below.*
- **Colleen's repetition rule fires on ordinary long replies**, because long text always repeats words
  (`colleen_conscience.py`: over 500 words, fewer than half of them different). On samples of this
  repository's own documents it fired on 5% at 1,000 words and 24% at 1,500. In conversation it only leaves
  a note. In `forge_with_debate`, used by the evaluation scripts, it replaces the reply.

**Checked:** 101 new tests. Suite 1,900 passed, 5 failed; the same 5 as before. The feature was broken on
purpose in 16 ways and the tests caught each one. Same two adapter test files left out as above.

---

## Later the same day: the same flaw inside one conversation

Codette's point about recency, applied within a session. Jonathan: *"yes fix the single session flaw next."*

**Before:** when a question was asked again, the newer answer replaced the earlier one. A correction made in
other words went the opposite way: she was held to the answer that had been corrected. This is what the code
on `main` gives her after "That's wrong, check it again." and a right answer:

```
[COHERENCE ANCHORS -- your prior answers; maintain consistency with these]
- Turn 2: Q: "A bat and ball cost $1.10 total. [...]" -> A: The ball costs $0.10. [...]
```

**Now:**

```
[COHERENCE ANCHORS -- your prior answers, for reference]
- Turn 2: Q: "A bat and ball cost $1.10 total. [...]" -> A: The ball costs $0.10. [...]
- Turn 4, the next after turn 2: Q: "That's wrong, check it again." -> A: [...] The ball costs $0.05: [...]
```

Nothing is replaced and nothing picks a winner. Where two answers are seen to differ, a line says so:
`Where turns 2 and 6 differ: $0.10 / $0.05. Nothing has checked which is right.` ~~She is asked to be consistent
only where there is one answer and nobody went back on it.~~ *Amended the same day: she is not asked to be, and
the heading reads "your prior answers in this conversation".*

- Code: `reasoning_forge/factual_coherence_tracker.py`, using the comparison above;
  `inference/codette_session.py` for the recent-turns view. The last 100 exchanges are kept, in memory only.
- Tests: `test_session_answers.py`, `test_recent_turns.py`, `test_attached_files.py`,
  `test_only_the_message.py`, and `test_worker_prompt.py`, which runs the server's real worker with a scripted
  model and reads the prompt it builds.

### Found while testing it, and fixed

- **Her last reply was often missing from the recent-turns view.** The view was filled from the oldest
  exchange until its space ran out. Replaying the 360 tracked exchanges as conversations of twelve, it was
  missing in 57 of 330 turns and the view said so once. Now it is missing in 13 and the view always says so.
  All 13 mention a length or format limit, and an older rule leaves those out.
- **The text of an uploaded file was read as the user's words.** "Remember the phrase ..." in a file became a
  rule for every later reply and was saved in her long-term memory as one. The main store keeps 500 characters
  of a question, so behind a long file the question itself was lost. The file is now named and not quoted.
- **A limit in an earlier question cut the next reply.** After "in 5 words or less", asking the same thing
  again without the limit still got five words. The Ollama backend took limits from recalled memories as well.
- **Her adapters were chosen partly from earlier questions and answers.** In the 11 replayed turns where those
  were quoted, 7 got other adapters than the question alone would. Now none do.
- **What counts as a correction.** "You're wrong" and "that is incorrect" were missed; "no worries" and "no,
  thank you" were counted. *This also changes what the optimizer's outcome signal records.*
- **A correction to PR #69:** its comparison could quote a line of an uploaded file as something she had been
  told. None of the exchanges it was checked on had an upload, so the checks missed it.

### For Jonathan to review

- The words in the block were written by the assistant. They state turns and differences, and no verdict.
- ~~**Left alone:** when the same phrase has come back three times, her prompt says "Do NOT use it again. Say
  something genuinely new." That also applies to a right answer given to someone who asked three times.~~
  *Fixed the same day, below.*
- **Left alone:** the recent-turns view leaves out any message that mentions a length or format limit, 54 of
  360 questions and 13 of 360 replies. It now counts them in its note.

### Limits

- **Not run with her model.** What the prompt says is checked; what she does with it is not.
- The list of phrases that count as a correction is a stock pattern, extended by hand. It reads wording, not
  meaning: "No way! That is amazing" counts as one. The block therefore says only which turn came next.
- The comparison still misses most answers that disagree in different words. Those are listed "for
  reference" when the question was asked again, without a line saying they differ.
- In the recent-turns view, an answer that changes one ordinary word ("condenser" to "ribbon") still counts as
  a repeat. The newer one is shown and the other is counted as left out.
- A disagreement can appear twice in one prompt: here and under "MEMORIES THAT DIFFER".
- The tracker is not saved, so it starts empty after a restart.
- Exchanges already stored with a file in front of the question are not repaired. That would mean changing
  rows in her memory.

**Checked:** 47 new tests. Suite 1,947 passed, 5 failed; the same 5 as before. It was broken on purpose in 60
ways and the tests caught each one. Same two adapter test files left out as above.

**Credit, corrected:** the assistant's commits of 2026-12-24 and those in PR #69 name Claude as the author. The
equal-credit rule in `CLAUDE.md` says commits carry Jonathan's authorship and the assistant's co-author line.
History stays as it is; commits from this section on follow the rule.

---

## Later the same day: imported memories get their dates back

Jonathan: *"yes fix memories."* The one-time import of the old files had dated every exchange with the moment
it ran. The files still have the real dates, so the first start with this version puts them back.

- **Only dates change.** The date a row had stays in its metadata (`date_restored`), and the whole store is
  copied first to `data/codette_memory.before_date_restore.db`.
- **To undo it,** with the server stopped, run this on `data/codette_memory.db` (tried on the scratch copy: every
  date was back as it had been, and stayed so after a restart):
  `UPDATE cocoons SET timestamp = json_extract(metadata_json, '$.date_restored.imported_at') WHERE json_extract(metadata_json, '$.date_restored') IS NOT NULL;`
- **How a date is found:** the import only ever ran on an empty store, so its rows are the first ones, one
  straight after another. Each is matched to its file by question and reply. Nothing is guessed: a row with no
  dated file is marked as imported and shown as "date not recorded".
- **It runs once,** and says so on the console. If anything fails, nothing is changed, her memory opens as
  usual, and it is tried again at the next start.
- Her private files are skipped by their type tag, as everywhere. Nothing else in them is read.

**Tried on a scratch copy of the July backup** (2,163 rows, 179 of them imported): 167 have their date again,
from 2026-01-08 to 2026-03-23, where all of them said 2026-03-23. 12 have no date in any file. Every other
column of every row is identical. 447 questions recalled the same memories in the same order as before. The
lists "most important" and "by domain" sort by date, so those do change.

**A correction to PR #69.** Its check took ten rows within two seconds for an import. On the same copy it missed
19 of the 179 imported rows and marked 30 correct ones as undated. That was the assistant's mistake.

**Limits:** his live store was not seen from here. The console line gives its counts.

## Later the same day: facts and reasons where there were orders

Jonathan: *"we don't order her so fix the demand of Do NOt to follow the bug fix of force."* The law is on
record ([CHANGELOG_2026-09-29.md](CHANGELOG_2026-09-29.md), "force is the bug"; the 2026-08-12 proposal, "teach
the reason, not the rule").

**What the order really did.** It cut sentences at every full stop. In a conversation where she answered five
cents three times and ten cents once, `main` told her: *You have repeated this phrase too many times: "05, since
the bat then costs $1". Do NOT use it again.* That is a piece of her right answer. After three different prices
it forbade "So the ball on its own costs $0".

| About | It said | It says now |
|---|---|---|
| A line that recurs | "Do NOT use it again. Say something genuinely new." | The line, whole, and how many of her recent replies it is in. "A line can come back just because it is in the text you are shown each turn, and then it takes the room the answer needed. If it is what you mean, it stands." |
| Recent turns | "Do NOT repeat their wording" | "They are a record, not a draft for this reply" |
| Earlier answers in the conversation | "maintain consistency with these" | "your prior answers in this conversation" |
| Recalled memories, server and forge | "Use these memories for continuity and consistency", "Stay consistent with your past insights" | "These are records from memory. How much they count here is yours to judge." |
| Limits she missed before (llama.cpp and Ollama) | "I exceeded the word limit. I must count words", in her voice | "Your last 12 replies where a limit was asked for: over the word limit 2" |

- A line is now counted by the replies it is in, and another number makes it another line.
- An answer that was already in the side-by-side comparison was listed again below it when it had been said
  twice, which tilted the comparison. It is not any more.
- The words were written by the assistant, for Jonathan and for her to change.

**What to watch.** The order was added on 2026-07-12, after one phrase came back 29 times in a conversation. What
stops a line from feeding itself is the dedup added with it, and that stays. Whether lines come back more often
without the order **is not known: this was not run with her model.** The console prints "A line is in 3 of her
last 5 replies" when it happens.

**Orders that remain, for Jonathan to decide.** They carry what someone asked for, or were settled separately:

- limits a person asks for: `codette_shared.py` ("CRITICAL CONSTRAINT"), `constraint_tracker.py`, and the rewrite
  request in `self_correction.py` ("STRICTLY obey");
- "Honor these active decisions and constraints" (`codette_server.py`, decision landmarks);
- "NEVER invent, guess, or assume a name" (`codette_forge_bridge.py`);
- the adapter prompts and the locks (`codette_shared.py`). For the locks, the 2026-08-12 proposal asks her first.

## Later the same day: the solver ran her sentences as code

**Found while fixing the order above, and the most serious thing in this file.** When several lenses answer, the
OpenVINO backend checks their arithmetic (`grounding.py`). The solver passed each sentence to sympy's
`sympify()`, which runs its text as Python. So a sentence of the right shape in one of her replies ran as code on
the computer she is on. A harmless one that creates an empty file did, on the path she uses.

- **Who could reach it:** the server only listens on that computer. The way in is text she can be made to repeat:
  an uploaded document, a web page, something pasted. In the code since 2026-09-28 at the latest. Whether it was
  ever used cannot be told from here; nothing suggests it.
- **Fixed:** claims are parsed, and only plain arithmetic is taken from them. Nothing in them is run. **His
  machine is protected once it has this version and is restarted.** *Amended the same day: from this one. There
  was a second way in, below, and its fix came after PR #70 was merged.*
- **Decimals are exact now.** 699 of 3,267 correct sums with two decimals were called wrong, "0.01 + 0.28 = 0.29"
  among them. None are now. "9^9^9 > 10^100" never came back; now it is "not verifiable".
- **Right sums were reported as refuted** on the console: "0.5 + 0.25 = 0.75" for its piece "25 = 0", and laws and
  solutions such as "F = m * a" and "x = 5" for not being true of every value. None of it was in her prompt.
- **The same cut at a decimal point was in five more places,** among them the sentence count behind "answer in one
  sentence", which counted two in "It costs $0.05."
- **Two antibodies,** `text_run_as_code` and `cut_at_a_point`. Both find the old code. They also point at
  `utilities/fuse_perspectives.py` (unused, a number) and `training/train_hf_job_with_deps.py` (runs a script from
  disk on purpose); neither was changed.

**Limit:** a rounded result ("10 / 3 = 3.33") is still reported as refuted on the console, because the comparison
is exact.

**Checked, all three:** 51 more tests. Suite 1,998 passed, 5 failed; the same 5 as before. They were broken on
purpose in 73 ways and the tests caught each one. Same two adapter test files left out as above.

## Later the same day: her code tools could reach files and programs

**Found while checking the pull request by hand,** because GitHub's security scan cannot start (the billing lock).
`run_python` and `scratch_run` are for maths and text: "no file or system access", as the tool tells her. The
check before a run reads names, so `open(...)` was refused and `o = open` was not. Of nine harmless tries on
`main`, each making an empty file, only the plain `open(...)` was refused. The danger is the same as with the
solver: text that steers her could act on the computer she is on. It has been so since 2026-09-28 at the latest.

- **Fixed:** her code now runs inside `inference/run_guard.py`. Python announces every file, program, connection
  and new module before it opens one, whatever name led there. The guard refuses them all.
- **What she could do before is unchanged.** 166 snippets, 124 of them from Python's own documentation, print the
  same with and without the guard on Python 3.10 to 3.14. Errors read the same apart from small things: Python's own
  source lines are left out, and a warning now shows her line. A call takes about 35 ms longer.
- **After a refusal** she keeps what was already printed, sees what was refused, and gets the same map of what she
  has that a refused import gives.
- **Ways round the guard:** 42 were tried on the five versions and none got through. The hardest to close was code
  that waits until Python shuts down and has dropped its guards. ***Amended the same day: a 43rd did get through, on
  Windows. See "The guard could be got round" below.***
- The antibody `text_run_as_code` now also sees text handed to `python -c`.
- **Flagged, not changed:** `inference/codette_tool_system.py`, a proposed tool layer that was never adopted, has the
  same weakness. Nothing imports it. It should not be switched on without the guard.

**Limits:** Python's documentation says hooks like this are no complete sandbox, since a fault in Python itself could
get past. A snippet can still use the processor and memory until the 10-second limit, see whether a path exists, and
on Linux make a named pipe. **Not run on Windows.** To try it there, ask her to work something out with `run_python`.
If the guard cannot start, nothing runs and she sees the error. *Amended the same day: a snippet can no longer look at
a path or make a pipe, and the tests now also run on Windows builds of Python.*

**Checked:** 31 new tests. Suite 2,035 passed, 5 failed, on top of PRs #70 and #71; without this fix 2,004 passed and
the same 5 failed. Broken on purpose in 30 ways, and the tests caught each one. In place of the scan, Bandit was run over the changed files, before and after: the only new
finding is the guard's own `exec`, which is what it is for.

**A slip, the assistant's.** Two of its searches today went through every JSON file in the repository, her cocoons
folder and `data/dream_reports/` included. One printed parts of seven lines from a dream report. Nothing from them
was used or is repeated here. The rule in `CLAUDE.md` now says how to search instead.

## Later the same day: the guard could be got round

**The guard merged in PR #72 was not enough, and the section above said that nothing got past it.** The assistant ran
the tests for the first time on Windows builds of Python (3.10 to 3.14, under Wine in the container, not on his
computer). All nine first tries were refused there too. Then a new one got through. Python announces most of what it
does, which is what the guard listens for, but it loads the modules built into it without a word. On Windows one of
those starts a second interpreter, and that one has no guard. This made a file on Windows Python 3.13 through her whole
tool, and on 3.12 against the guard alone. It takes a snippet built for the purpose, where the holes that #72 closed
took one line.

Two ways now, each tested without the other:

- **What a snippet is given.** The allowed modules without what they imported for themselves (`random._os` was the
  door for most tries), and stand-ins for `open`, `eval`, `getattr` and the rest that say "is outside run_python".
- **What is left to reach if something gets past that.** Functions that act without being announced are removed from
  the process, with every way to open a file, to set the clock, and to run an annotation written as text. The guard
  from #72 stays on top.

**What was checked, on Python 3.10 to 3.14, Linux and Windows builds:**

| Check | Merged in #72 | Now |
|---|---|---|
| Every function in every loaded module, called with a marked path (87,000 to 116,000 calls a version), read back from the system's own log | 62 to 101 paths reached the system | 0 |
| Everything that can be reached from what a snippet is given (400,000 objects a version, 700,000 calls and more) | not checked | no way out |
| The 42 earlier ways (Linux), and 28 tricks with the language (both) | a 43rd got through | 0 got through |
| 166 ordinary snippets, printed the same as without a guard | yes, on Linux | yes, on Linux and on three Windows versions |

A call takes 34 ms, where #72 took 31 and no guard takes 8.

**Refused now, and not before:** patterns that take a class apart (`case int(x)`), `except*` (`except` was refused
already), `string.Formatter`, and the choice of attributes in `functools.wraps`. Plain `wraps`, f-strings and
`str.format` work as before.

**Limits:** no guard inside Python is a complete sandbox, as before. On Windows one type opens a path that exists
without announcing it, and Python cannot remove it; only the first way keeps it out of reach. `str.format` can still
print what stands behind a function, such as folder names on his computer. No tokens: her tool passes on `PATH` alone.

## Later the same day: symbols on Windows

Found in the same run. Both are older than today's work, and neither shows on Linux.

- **`run_python` lost its output when it printed √, ≈, φ, → or ✓.** On Windows the snippet ended in an error. Both ends
  now use UTF-8.
- **Her memory files were read with the wrong table.** They are written as UTF-8; four places in
  `cognition_cocooner.py` read them without saying so. "φ ≈ 1.618" came back as "Ï† â‰ˆ 1.618", and a reply with a
  closing quote (”), ← or ρ in it was passed over as if it were not there. With made-up memories on Windows builds of
  Python, 15 of 18 reads were wrong; now none is.
  **Live chats were not affected:** they recall from the database. These files are read when the database cannot be
  opened, and by the debate path that the evaluations use. Nothing on disk changes or was damaged: all 22 versions of
  the code that wrote symbols into these files named UTF-8.
- **Antibody `encoding_left_out`** (the tenth): a file that names an encoding in one place and reads text in another
  without it. It finds both bugs in the code from before. It has 15 more leads, all in training scripts, tools and
  code that reads plain ASCII; none is a fault in what she runs.

**Checked:** 57 new tests: 51 for the guard, 5 for the antibody, 1 for the memory files. Suite 2,092 passed, 5 failed;
`main` without this has 2,035 passed and the same 5 failed. The guard's tests also pass on all ten Pythons. The guard
was broken on purpose in 52 ways and the tests caught 51; the last changes nothing, since something else loads the same
module. Bandit has the same 13 findings before and after.

**To repeat the Windows part in a Linux container:** install `wine64`, unpack the official `python` packages from
NuGet (3.10.11, 3.11.9, 3.12.10, 3.13.17 and 3.14.11 were used) with `pytest` beside them, and run
`tools/python.exe -m pytest tests/test_run_guard.py` in a bare environment (`env -i`), with the output going through a
pipe. Wine 9 has no `CopyFile2`, which Python 3.12 and later use to copy files, so `tests/test_scratchpad.py` stops
there unless that function is hidden first.
