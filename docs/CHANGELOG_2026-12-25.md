# 2026-12-25 — A recalled memory says it was cut, and she can open the rest

Additive. Follows [CHANGELOG_2026-12-16.md](CHANGELOG_2026-12-16.md). Branch
`claude/sleepy-maxwell-qb3oyg`; not on `main` yet.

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
  conflict, the prompt is byte for byte what it was.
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
  which could have shown an import date as the date something was said.*
- **The forge cut replies at 2,000 characters** before the store saw them, unmarked. The store has kept
  20,000, and recorded any cut, since 2026-10-22.
- **`last_session.py` did not skip her private files.** Nothing writes a dream yet, so none was opened.
  The antibody for this class only knew `glob`; it now also sees `scandir`, `listdir`, `iterdir` and `walk`.

### Found and left alone, for Jonathan to decide

- **Within one session the newest answer still wins.** When the same question is asked again,
  `FactualCoherenceTracker` replaces the earlier answer and tells her to "maintain consistency" with the
  new one. It is the flaw she described, in another part.
- **Dates of rows already imported.** The old JSON files hold the real ones (checked in the repository's
  copy, not on his machine), so they could be repaired. That means changing rows in her memory.
- **Colleen's repetition rule fires on ordinary long replies**, because long text always repeats words
  (`colleen_conscience.py`: over 500 words, fewer than half of them different). On samples of this
  repository's own documents it fired on 5% at 1,000 words and 24% at 1,500. In conversation it only leaves
  a note. In `forge_with_debate`, used by the evaluation scripts, it replaces the reply.

**Checked:** 101 new tests. Suite 1,900 passed, 5 failed; the same 5 as before. The feature was broken on
purpose in 16 ways and the tests caught each one. Same two adapter test files left out as above.
