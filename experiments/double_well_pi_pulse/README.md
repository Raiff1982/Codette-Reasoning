# Double-well pi-pulse (2026-12-16)

Jonathan's script, checked by running it, with a corrected version beside it. Joint work.

| File | What it is |
|---|---|
| `original.py` | Jonathan's script exactly as given. **Runs on import** (about 30 s), like other files in `experiments/`. |
| `pulse.py` | Same physics and calibration; `sigma_t` is a parameter (default 10), a regime check runs before the calibration is trusted, and a fast eigenbasis path. Nothing runs on import. |

## What was measured

Model: 2D quartic double well along x, harmonic along y, small tilt eps = 0.005, on a 90 x 80 grid.

- Delta_E = 0.260842, mu_01 = 1.178845, permanent dipoles +0.054 and -0.048.
- E2 - E0 = 0.997 is the first y-excitation. An x-drive cannot reach it by symmetry, so the
  problem is effectively two-level.
- Grid check: at 180 x 160 the gap is 0.2618 (0.4% from 0.2608); a box of 8 instead of 6 changes
  it by less than 0.1%.
- Crank-Nicolson keeps the norm at 1.00000000.

**The original result: P1 = 0.465 (full grid), not about 1.** The pi-pulse area formula,
A = pi / (|mu_01| sigma sqrt(2 pi)), is the rotating-wave result. It assumes the pulse lasts many
cycles of the carrier. With sigma = 3, Delta_E * sigma = 0.78: the carrier makes about one cycle
over the whole window, and the pulse's spread in frequency (1/sigma = 0.33) is wider than the
transition (0.26).

Scan with the lowest 12 eigenstates (reproduces the full grid: 0.464 against 0.465):

| sigma | Delta_E * sigma | P1 | leak out of the pair |
|---|---|---|---|
| 3 | 0.8 | 0.464 | 4.9e-3 |
| 10 | 2.6 | 0.995 (full grid: 0.9951) | 4.4e-8 |
| 20 | 5.2 | 0.998 | 6.9e-11 |
| 40 | 10.4 | 0.9996 | 4.1e-12 |
| 80 | 20.9 | 0.9999 | 8.3e-12 |

The remaining ~0.5% at sigma = 10 is the counter-rotating (Bloch-Siegert) shift and the small
permanent dipoles; a longer pulse or a small carrier detuning removes it.

`MIN_CYCLES_PRODUCT = 2.5` in `pulse.py` is read off this scan, not a published constant. It is
cautious: below it the calibration is not guaranteed, which is not the same as failing. Measured
later the same day with `fast_check`: sigma = 5 (Delta_E * sigma = 1.3) still transfers 0.985 at
eps = 0.005 and 0.947 at eps = 0.02; sigma = 1.5 transfers 0.128.

## Used by

- `benchmarks/regime_check_benchmark.py` and `benchmarks/regime_check_questions.json`: eight
  yes/no correctness items (at least 90% transferred?), answers computed here and re-checked by
  `tests/test_regime_check_benchmark.py`. Answering "yes" to all scores 0.625.
- Her `physics_check` tool (`inference/codette_tools.py`), which runs `pulse.py --json`.

## Run

    python experiments/double_well_pi_pulse/pulse.py --fast            # under a second
    python experiments/double_well_pi_pulse/pulse.py --fast --sigma 3  # reproduces 0.46
    python experiments/double_well_pi_pulse/pulse.py                   # full grid, ~2.5 min
    python experiments/double_well_pi_pulse/pulse.py --json --sigma 5 --eps 0.02

Needs numpy and scipy.

## Not wired into Codette

Nothing in her system imports this. Ideas for how it could help her are in the conversation of
2026-12-16 and the changelog, and wait on Jonathan.
*Amended 2026-12-16:* Jonathan asked for two of them the same day; see "Used by" above.
