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

**From the same critique, not built:** showing conflicting memories side by side, dated, instead of
letting recency pick. No writer passes a `confidence`, so every v3 cocoon holds the 0.75 default and
a confidence threshold would tie every time.
