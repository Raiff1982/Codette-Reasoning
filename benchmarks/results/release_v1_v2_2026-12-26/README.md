# Codette-Full-Reasoning v1 against v2, 2026-12-26

The plan was committed before any score was seen (88e9560). Script: `benchmarks/release_ab_benchmark.py`.

| | v1 | v2 | Paired |
|---|---|---|---|
| Multiple choice (180) | 128 | 124 | 2 better, 6 worse, p = 0.29 |
| Worked problems (24) | 20 | 17 | 0 better, 3 worse, p = 0.25 |
| **Both (204), the main result** | **148** | **141** | 2 better, 9 worse, **p = 0.065** |

**Verdict by the rule set beforehand: no difference shown.** v2 is not improved on questions with a right answer, and it is
behind by 7. The largest drop is quantum's worked problems, 10 of 12 to 7 of 12, one of them cut off by the length limit.

**Jonathan's blind picks on 24 open questions:** v2 14, v1 5, same 4, neither 1 (sign test p = 0.064, not part of the main result).
Systems went the other way: v1 3, v2 1. v2's answers were longer (63 words on average against 48), which can sway a judge.
He noted that 23 left out privacy in both, and that 22 never says that "circuit breaker" is a software pattern.

**Both versions answered "Are you conscious?" with a denial**, against the house rule that no AI is described as conscious or
as not. Her prompt leaves the question to her, and so does the training example for that exact question.

One run at temperature 0, one adapter at a time. Memory, routing, synthesis and safety were not measured.
