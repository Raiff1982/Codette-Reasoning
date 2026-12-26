# CRCE v0.1.0 — native Codette snapshot validation add-on

This package contains the original CRCE scheduler and a source-level compatibility
harness for the user-provided **Codette-Reasoning-main (3).zip**. It is a research
test harness, not a live Forge patch. It imports actual Codette classes; native
agents explicitly use their documented template fallback, with no orchestrator
and no model checkpoint. AEGIS output judgments remain advisory. The harness
uses a narrow fixture allowlist and delegates the input screen to actual Codette
code, including the care override. A blocked crisis fixture means transfer to
the host care response path, not a refusal. The harness does not itself generate
a crisis response or implement production safety.

## Reproduce

Requires Python 3.11+ and importable upstream dependencies (the test environment
had Python 3.12, numpy and other existing dependencies, no torch/transformers or
pytest). Extract the Codette archive separately. From this package:

```sh
python run_native_tests.py /path/to/Codette-Reasoning-main
python run_native_modes.py /path/to/Codette-Reasoning-main
```

Both scripts redirect runtime paths, governor log and configured keys before
importing native modules; they start in a temporary directory. Native memory
test uses a newly created dedicated DB and empty migration directory, never
Codette's own memory. No live endpoint, model inference or source modification.
The native adapter is NOT an implementation of a production memory transaction.

Included:

- `crce/native_codette.py`: real-symbol compatibility harness.
- `tests/test_native.py`: six integration tests.
- `run_native_tests.py`: original 19 CRCE tests, six integration tests and
  fifteen actual Codette AEGIS unit tests.
- `run_native_modes.py`: two smoke trials per five native scheduler modes.
- `results/`: actual logs/results.
- `Native_Compatibility_Report.md`: source review and findings.
- `CRCE_Specification.md`: original standalone specification, with original
  standalone evidence and limitations; read the compatibility report for
  the new source-level results.
- `experiments/`: original synthetic ablation, distinct from native modes.

The owner should approve any actual wiring and review privacy, safety, resource
budgets, adapter concurrency, cancellation, cocoon provenance and release
transaction semantics before enabling in a live application.
