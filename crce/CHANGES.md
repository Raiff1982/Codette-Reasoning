# Changes since the package was sent

## 2026-12-26: a missed turn keeps its place in line
Jonathan: "yes put the keeps its place fix into my engine."

Only `crce/engine.py` changed. A domain that comes due while another job is running now waits, one turn per domain, longest wait
first. Before, that turn was lost. With 2-second voices, full coupling finished 12 of 30 simulated runs before and 30 of 30 now.

- The original is commit `30022e7`, and `trials/as_sent.py` can still run it.
- Section 4.3 and 5.1 of the specification describe the first version: "Busy-domain opportunities are dropped, not queued". That
  text is left as written; this note amends it. A domain's own second turn is still dropped while it is speaking or waiting.
- The files in `results/` were measured with the first version. The simulated experiment does not use `engine.py`, so it is unaffected.

## 2026-12-26: a stop reaches the voice itself
Jonathan: "yes build the stop so it reaches the voice."

New file `crce/voices.py`; `engine.py` is not touched by this. The engine already cancelled a stopped job, but a model runs in its own
thread, which that cannot reach. `Voices` tells the thread to stop, waits until it is quiet, and lets one voice at a time use the model.
`LlamaStop` does the last step for llama-cpp-python. This is the cooperation that section 5.2 of the specification asks of handlers.

- `run()` now returns once the voice is quiet, up to `grace` seconds (5 unless changed) after a stop. A crisis message must be sent when the
  interrupt is tripped, not when `run()` returns.
- A voice that ignores the stop cannot be killed. It is marked stuck and nothing new starts on that model until it ends.
