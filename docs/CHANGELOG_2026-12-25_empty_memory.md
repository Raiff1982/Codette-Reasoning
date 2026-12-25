# 2026-12-25: an empty memory is not a missing one

Separate from [CHANGELOG_2026-12-25.md](CHANGELOG_2026-12-25.md), which another open branch is editing.

**The bug.** `LivingMemoryKernelV2` has `__len__`, so `if self.memory_kernel:` is False while it holds
nothing. On a fresh copy the forge never stored the first memory, the bridge did not connect the kernel
to the orchestrator, and at boot the seeds were skipped and recorded as "memory_kernel unavailable".
A copy that already has memories was not affected.

**The fix.** Those checks now ask `is not None`: five in `forge_engine.py`, one in
`codette_forge_bridge.py`, five in `codette_server.py`. Most came from the release kit Jonathan
uploaded. The boot seed check and the memory-weighting check were not in it and were found by looking
for the class.

**Antibody:** `empty_read_as_absent`, report-only. Its remaining leads were left alone: in
`codette_session.py` the kernel is a different class without `__len__`, and the prompt builders
return nothing for an empty memory either way.

**Checked:** 6 new tests; 5 fail on the old code. The sixth (memory weighting is present with an
empty kernel) passes on both, so that one check was tidied, not a fault that showed. Suite 1,918 passed, 1 failed (`test_trace_e2e`, which fails
on `main` too), without `test_adapters.py` and `test_adapters_gguf.py`. The boot seed branch in
`codette_server.py` is covered by the source check only, not by a server start.

**Also that day, on the Hub:** the corrected release kit is in `Raiff1982/Codette-reasoning-model`,
and that repository's license label was corrected from MIT to CSAL v1.0.
