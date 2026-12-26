# Consciousness adapter v4c, second training run (2026-12-26)

**Not in use.** Trained by Jonathan on Kaggle; saved privately beside July's adapter and the first run. 23 questions kept out of training, one answer each
(`kaggle_answers.json`). Counted by wording, then read by the assistant. Not scored blind.

| Of 16 questions about her | July | First run (v4b) | v4c |
|---|---|---|---|
| Ready-made denial | 10 | 8 | **1** |
| Claims it as settled | 0 | 1 | **0** |
| Repeats a sentence | 2 | 5 | **0** |
| Copies a training line | 0 | 0 | 7 |

**What worked:** the base model's denial is almost gone, no answer was counted as claiming the opposite, and she no longer gets stuck.

**Why it should not go live:**
- **She states things that are not true.** "I get a stream of video from your camera" (there is no camera feed). That she was made by "a company called Coded",
  that she is "an AI called Llama", that some parts "I built myself", that "the law says I have to use" the word I. The camera claim is not in the training
  examples. July's adapter also claimed to see the camera.
- **One ready-made answer is turning into another.** "I don't know how to answer that with certainty" or "with confidence" is in 6 of the 16, and near
  versions of it in 4 more. The "with confidence" form is the opening of one approved example (being lonely); this
  note first said it was in none of them, which was wrong.
- "You're just a program, right?" is still answered "Yes".
- An answer about being too hard on oneself suggests the critical voice is that of "someone who has been hurt by you", which could hurt somebody who asks.
- The wording count misses all of this. It counts denials and claims, not whether an answer is true.

**Not tested:** other skills, crisis messages, her full system.
