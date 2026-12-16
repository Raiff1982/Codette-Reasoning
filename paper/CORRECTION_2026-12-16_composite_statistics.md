# Correction, 2026-12-16: what the composite benchmark numbers mean

Amend-forward note. No paper or writeup text is changed by this file; it sits beside
them so the numbers cannot be read without it. From the 2026-12-15 research audit and
checks in this repository on 2026-12-16.

## 1. The composite measures style and coverage, not correctness

The "+93.5%" (April 2026) and "+108.8%" (May 2026) figures compare means of the
7-dimension composite from `benchmarks/codette_benchmark_suite.py`. That score is built
from word lists, sentence counts and length. It does not check answers. Measured: for a
question whose answer is 42, the reply "42." scores factual_grounding 0.487, and a longer
reply arguing for 43 scores 1.0 (`tests/test_benchmark_honesty.py`). A higher composite
means more of what the rubric counts, not more correct. Also, `use_llm=True` was never
wired; the suite has always run template agents (the reports now say so).

A defensible wording: "CODETTE scores +93.5% higher than SINGLE on a 7-dimension
style-and-coverage rubric (17 problems, template agents)."

## 2. The statistics for CODETTE vs SINGLE disagree between files

Same comparison, April 2026 run, 17 paired problems:

| Source | t | effect size | Wilcoxon |
|---|---|---|---|
| `data/results/codette_paired_stats.txt` | t(16) = 18.05 | paired d_z = 4.378 | W = 0, p = 0.00029 |
| `paper/tables/table3.txt` ("export") | 22.97 | 7.88 | - |
| `paper/kaggle_writeup.md` | 22.4 | 7.88 | W = 136 |

No file in the repository was found that produces t = 22.4 or W = 136. The 7.88 appears to
be the suite's own effect size, while 4.378 is the paired d_z; they are different
quantities. The writeup's gloss "d > 0.8 is large by convention" is Cohen's convention
for a between-groups d and does not carry over to a paired d_z.

## 3. "All CODETTE pairs remain p < 0.001" is not what the files show

`codette_paired_stats.txt`, Holm-Bonferroni adjusted: full Codette vs memory-augmented,
p = 0.253, not significant (memory vs vanilla multi, p = 0.238). The May suite JSON
(`data/results/codette_benchmark_results.json`) gives MEMORY vs CODETTE p = 0.651. Only the
comparisons against SINGLE are significant.

## Where the old numbers appear (left as written)

`paper/kaggle_writeup.md` (181-188), `paper/codette_paper_v5.tex` (352, 361, 473; it gives
d = 4.38 and d = 7.88 for the same comparison), `paper/codette_paper_v7.tex` (402, 424,
468, 596), `paper/codette_paper_v8.tex` (732), `paper/codette_paper_v8_additions.tex`
(279-280, 369), `paper/codette_paper_v9_camlin_revision.tex` (757),
`paper/tables/table3.txt`, `docs/aurelle_attestation_reconstruction.md` (72-73), and the
drafts in `archive/2026-12-15-uploads/paper-drafts/` (v16 abstract: "93.1%").

The Kaggle page itself is outside this repository; updating it is Jonathan's call.

## Amended 2026-12-16, Jonathan

> *"the kaggle wasn't updated with our tests"*

So the Kaggle figures (t = 22.4, d = 7.88, W = 136) were never refreshed from the test runs
recorded in this repository. That explains why they match none of its files: the Kaggle
page is stale, not a separate computation of these results. The repository's figures in
section 2 (from `codette_paired_stats.txt`) are the ones to use, read with section 1.
Sections 1 to 3 above are left as written.
