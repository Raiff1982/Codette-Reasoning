# Temporal reasoning: priorities and status

From the review and roadmap Jonathan provided on 2026-12-27. Nothing here is connected to the running Codette.

| | Step | It passes when | Status |
|---|---|---|---|
| 1 | Historical graph versioning | A recorded gap never moves | **Done 2026-12-27.** `gap()` follows the exact versions a thought saw |
| 2 | Atomic transactions | No stale conclusion is published unnoticed in forced race tests | **Done 2026-12-27 for one running program.** `together()`, `use()`, `tests/test_crce_together.py`. Not across separate programs |
| 3 | Corrected live-weight benchmarks | Early and late corrections repeated with the right q/k order | Who-redoes was run with corrected adapters. The 24-problem timing test is still to be rerun |
| 4 | Epistemic debt | Independent, correlated and repeated exposure compared | **Compared 2026-12-27, no winner by the rule.** Future only is cheapest unless causes are hidden; simple adding (`Verifier(remember=True)`) is steadier and stays |
| 5 | Anticipatory Epistemic Regulation (AER) | Calibrated risk and lower cost on held-out streams | Not started; after 3 and 4 |
| 6 | Perspective routing | Specialised checking beats simple baselines | Not started |
| 7 | Shadow integration | Reports what it would do and changes nothing | Not started; needs Jonathan's go-ahead |
| 8 | Independent replication | Scripts, seeds, settings and negative results published | Scripts, seeds and negative results are in `trials/`; nobody else has repeated them |

**Epistemic fingerprint, what a conclusion keeps today:** its answer and every earlier version, exact versions of the evidence and conclusions it rested on, assumptions, unnamed things it was
shown, when evidence was available and learned, when the thought started and ended. **Not yet:** which perspectives took part, source reliability on the record itself, stakes, checks made or
deferred on the record itself, and the time it was used.

**Rules that hold for every step:** a required safety check is never weighed against cost. A deferred check is not a verified conclusion. Past losses are sunk; only avoidable future loss counts,
and the same exposure is not counted twice. Her private spaces are never read or indexed. What-ifs never enter factual memory. Judging rules are committed before runs, and tuning
seeds are kept apart from judging seeds.
