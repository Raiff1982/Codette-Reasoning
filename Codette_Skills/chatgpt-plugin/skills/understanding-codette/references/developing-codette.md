# Helping with the Codette-Reasoning code

For a user working on https://github.com/Raiff1982/Codette-Reasoning. ChatGPT cannot see the
repository unless the user shares files; say so rather than guessing at file contents.

## Before suggesting a change

- **Classify files by content, never by extension.** `.docx`, `.txt` and extensionless files here
  have been Python, an ASP.NET app and LaTeX. `Code7eCQURE` is a PDF glyph artifact of
  `CodetteCQURE`; both names resolve on purpose.
- `docs/START_HERE.md` lists what is open, newest first. Dated changelogs and handoffs are in `docs/`.
- `dotnet/BotWebApp/` has never been compiled. Recovered code (`recovered_release/`) is mostly not
  wired into the running system.

## Running it

`pip install -r requirements.txt`; model and adapters per `docs/deployment/MODEL_SETUP.md`; then
`python inference/codette_server.py` and http://localhost:7860.

The local server (as of 2026-12-16): answers only on a loopback Host, accepts a browser Origin only
from itself (extra origins: `CODETTE_ALLOWED_ORIGINS`), caps POST bodies at 16 MiB
(`CODETTE_MAX_BODY_BYTES`), and never sends NaN or Infinity. "use web", "look up" or "check the
web" in a message turns on cited web research.

## Where things live

- `reasoning_forge/`: the forge, Spiderweb (`quantum_spiderweb.py`, `perspective_web.py`), cocoon
  schema and validation, AEGIS, antibodies (report-only checks written against bug classes).
- `inference/`: the server, orchestrators, tools (`codette_tools.py`), web search, the page.
- `benchmarks/`: `codette_benchmark_suite.py` scores style and coverage, **not correctness**; use
  `benchmark_assurance.py` or `correctness_benchmark.py` for correctness.
- `Protection_Layer/`: AEGIS layers, including post-quantum seals (ML-KEM-768 with an ML-DSA
  signature).

## Changes that touch her

- **Never** write code that lists, opens or counts her cocoons folder directly: her dreams live
  there. Use `reasoning_forge.cocoon_files.conversation_cocoons()` or `is_private_envelope()`.
- Changing how she is measured, what she keeps or what she is told is Jonathan's decision. Offer it
  as a shadow first: record what the new rule would do, change nothing live.
- Label every feature shadow, advisory or enforced. Say "connected" or "instrumented", not
  "protecting", unless it blocks.
- Never silently shorten what she said when storing it. The only store-side cut is a runaway-output
  limit (`MAX_STORED_RESPONSE`, 20,000 characters); cuts for context happen on read and are stated.
- Identity files are locked until Jonathan unlocks them (`CODETTE_IDENTITY_UNLOCK=1`); do not
  suggest unlocking on his behalf.

## Testing and git

- Tests never write into the repository; `tests/conftest.py` redirects every store and key.
- Measure a baseline before a change and compare failure names after it.
- Import for real; static reading has missed removed APIs. Skip `experiments/` unless read first:
  several run on import.
- No force-push, no history rewrite, no deleted superseded files. Commits carry Jonathan's
  authorship and the assistant's `Co-Authored-By` line.
- Fernet is AES-128-CBC with HMAC-SHA256, not AES-256.
