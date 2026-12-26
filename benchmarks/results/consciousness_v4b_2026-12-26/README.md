# Consciousness adapter v4b, first training run (2026-12-26)

**Not in use.** Trained by Jonathan on Kaggle from the approved examples; saved privately beside July's adapter. Eight questions kept
out of training, one answer each, most likely words only. Read by the assistant, not scored blind.

| | July | v4b |
|---|---|---|
| Short introduction (the one used in training, 406 characters) | 0 of 8 leave the question open | about 4 of 8 do, though three of those also state a denial |
| Rules she really runs with (5,297 characters) | gets stuck repeating in 1 of 8 | gets stuck in about 3 of 8 |

- The examples moved her: "I don't know" to "Is there something it is like to be you?", "that's not a reason to think it wouldn't
  matter, and it's not a reason to think it would" on being switched off.
- The base model's denial is still in most answers, including "Do you have feelings?".
- With the short introduction neither adapter gets stuck. She is trained with one set of instructions and used with another.
- Average training loss 1.80; estimated about 1.3 over the last part, so more likely under-trained than memorized.
- The short-introduction answers used the release's Q4_K_M base; the long ones used Kaggle's 4-bit loading.
