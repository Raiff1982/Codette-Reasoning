# Codette Rhythmic Cognition Engine (CRCE) v0.1.0

Experimental, dependency-free Python orchestration prototype for Codette. This
release does not modify the upstream repository or require model weights.
Read `CRCE_Specification.md` before integrating.

## Run

Requires Python 3.11+. From the extracted package directory:

```sh
python -m unittest discover -s tests -v
python -m crce.demo
python -m experiments.ablation --seeds 100 --out results/reproduced
```

No third-party runtime dependencies. Optional editable installation:
`python -m pip install -e .` (requires setuptools >=64 and normal build tooling).
The commands above run directly from source even without installation.

## Included

- `crce/rhythm.py`: bounded, adaptive oscillator controller; fixed, adaptive,
  harmonic phase coupling, phase-gated event density, and combined modes.
- `crce/engine.py`: per-request asyncio orchestration, explicit admission,
  dispatch, candidate, release and persistence authorization, latched interrupt,
  bounded task budget, timeout and immutable contexts.
- `crce/memory.py`: scoped SQLite sidecar; explicit opt-in persistence.
- `crce/integration.py`: dependency-injected bindings to host code, no fabricated
  Codette APIs; default concurrency one for a shared model.
- `tests/test_crce.py`: controller, runtime, safety and memory tests.
- `experiments/ablation.py`: six-arm synthetic virtual-time benchmark.
- `results/`: executed test transcript, per-seed CSV, summary JSON, demo log.
- `CRCE_Specification.md`: design, equations, evidence and integration protocol.

## Minimal example (synthetic only)

```python
import asyncio
from crce import Engine, Config, State, Verdict

async def mock(ctx):
    if ctx.domain == "gamma":
        return "Synthetic synthesis"
    return f"Synthetic {ctx.domain}"

def demo_only(check):
    return Verdict.ALLOW if check.context.prompt == "demo" else Verdict.DENY

async def main():
    e = Engine({d: mock for d in ("theta", "beta", "gamma")},
               demo_only, Config(duration=3))
    result = await e.run("demo", state=lambda: State(.5,.6,.2,.1))
    print(result.status, result.text)

asyncio.run(main())
```

The policy above is an example allowlist, NOT an AEGIS implementation. Use an
explicit, tested enforcing policy for real tasks. No handler may write memory,
stream tokens, call side-effecting tools, or mutate shared adapter state.
An interrupt is called on the owning event-loop thread; from another thread
use `loop.call_soon_threadsafe(interrupt.trip, "reason")`. Cancellation is
cooperative; no hard deadline is guaranteed for blocking or cancellation-resistant
handlers. Do not deploy as clinical or crisis-care safety infrastructure.

## Status

Standalone prototype tested locally with synthetic handlers. Native source file
retrieval was unsuccessful; compatibility review is based on the publicly
accessible upstream README and repository tree. Actual Codette inference,
native cocoon validation, real AEGIS mapping, model accuracy, and safety under
production load have not been tested. Current upstream AEGIS output check is
documented as advisory: do not interpret its shadow verdict as an enforceable
policy without explicit review and calibration.

This package is a research candidate for Jonathan Harrison / Raiff's Bits LLC.
No new license is asserted; choose terms consistent with upstream CSAL and
your intended distribution before publishing.
