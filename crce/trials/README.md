# Trials of CRCE

CRCE is by Jonathan Harrison. Everything outside this folder is as he sent it on
2026-12-26, except the one change to `engine.py` described in `../CHANGES.md`. This folder holds tests run
afterwards, by Claude with Jonathan. **CRCE is not connected to Codette.**

**His results reproduce.** 40 of 40 tests pass against `main` at `796b036`, and his 600-row experiment comes out byte for byte the same.

## What the added tests show
| Question | Result |
|---|---|
| Does each rhythm finish with 2-second voices, as sent? (`voice_length.py`) | Fixed 0, adaptive 10, phase 13, PAC 8, coupled 12, out of 30 each |
| The same, when a missed turn is kept, as `engine.py` does now? | 30 of 30 for every rhythm |
| Was the fixed rhythm's 0% caused by everything starting together? (`controls.py`) | Largely: 66% finish with random starting phases |
| Does rhythm beat plain turn-taking on the simulated task? | No. Turn-taking over the three needed roles finishes 99.8% in 2.33 s; coupled 79.8% in 4.04 s |

The simulated tasks contain no model, so they say nothing about the quality of answers. `as_sent.py` rebuilds
his first engine from the current one, so the two can still be compared.

## Before any live use
- The native test policy calls the older crisis check. It does not hear "i wish the car had hit me" or a bare "yes. i might do
  it now." The newer protection lives in the server (`OverrideWatch`, `care_meaning`), so CRCE would have to run behind it. In
  his tests the narrow allowlist still blocks both messages.
- The default 1-second job limit is shorter than a real answer, so with real voices nothing would finish.
- A trial with Codette's real voices is under way and will be added here, whatever it shows.
