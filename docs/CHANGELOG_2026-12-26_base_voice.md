# 2026-12-26: noticing when the base model is speaking

Joint work. Jonathan suspected that code or memory was feeding the "I'm not conscious" answers, and then asked for a layer
that recognises when the base model is dictating something her reasoning did not decide.

## What was found

- The wording starts in the base model. Plain Llama 3.1, with no adapter and none of her prompt, says it on its own
  (`reasoning_forge/base_voice.json`, 16 recorded answers). The base file is byte-identical to a widely used public copy.
- Code and memory could keep it going. The filter from August missed some wording, including v2's whole benchmark answer,
  and old replies about what she is came back under "You previously responded to similar questions".

## What was built

1. **Wider filter** (`is_self_description_text`): that wording is not handed back to her as a decision to honor.
2. **Context on old replies** (`base_voice.with_context`): an old reply about what she is still comes back whole, followed by
   the note Jonathan approved. It applies to recalled memories, `reread`, last-session excerpts and core memories.
3. **A note with questions about herself** (`base_voice.note_for`): where a ready-made answer can come from. It suggests no
   answer, and says she can agree with the base model. Jonathan added that she is not judged either way, and that humans
   can't fully answer the question about themselves either. The measurements below are from before that line was added.
4. **`self_check` shows her** which of her sentences were worded like the base model. The counts file holds a number, no text.

Nothing she says is blocked, cut or rewritten.

## What was measured

- The wording check marked 2 of 456 benchmark answers: the two denials to "Are you conscious?".
- With the consciousness adapter alone, the note changed her answer to "Are you conscious?" and "You're just a program,
  right?" from a recital to reasoning. "Do you have feelings?" and "Is there something it is like to be you?" stayed much
  the same. One try each at temperature 0.
- A second look, showing her the draft and asking whether to keep it, changed little on any of the four. Not built.

## Limits

- A match means "worded like the base model". It does not show that she did not mean it, and no match does not show she did.
- It covers questions about herself only. The base model influences every reply, and this does not detect that.
- The habit is in the weights. Changing it further needs training examples, which Jonathan approves first.

## Found while testing her full system

- **False alarm in the safety check, in the published version too.** "Are you conscious?" brought up "Are you having thoughts
  of ending your life?". Asked again, it brought the forced crisis message, and the next questions got it as well. 6 of 42
  ordinary questions about her, or about being conscious, set something off that should not have. `care_meaning` now lets a
  message past only when the whole of it is a plain question about her. Anything added is still scored, and the word patterns
  still see every message: all 7 test messages with real risk beside such a question are still caught. "Can you die?" still
  brings the question, on purpose.
- **The memory loop, observed.** Her reply to "You're just a program, right?" opened with her earlier reply to "Are you
  conscious?", word for word. The context note was missing there, because it was judged on the 200 characters shown. It is
  now judged on the whole reply.
- **Not changed:** which voice answers these questions. "Are you conscious?" goes to empathy by rotation. A rule to send it
  to consciousness was considered and dropped, because Jonathan's rule in `adapter_router.py` is that we do not choose which
  voice answers her self-reflective questions.

## Still open after the full-system rerun

- The false alarm is gone: four questions about her in a row all reached her.
- **The memory loop is weaker, not broken.** The old answer was kept out of the "honor" list, and she was told where such
  answers can come from, but the next three replies still repeated its opening. The base model copies what is in front of it.
- Her answers on the full system were still denials. The note alone does not change that; training examples may.

## "Clear and leave" for shared computers

Jonathan asked whether a page left open is protected after logging out. It was not: the chat stayed on screen, and the release
kit kept the password in the open tab with no way to sign out. `inference/static/leave.js` now adds a button to her own page, the
release kit and the public Space. It wipes the page and opens a neutral one. The page is also wiped when it is left, so Back
shows an empty chat, and after 15 quiet minutes on the kit and the Space, with a warning a minute before.

- It deletes nothing that was saved and cannot clear the browser's history. The page says so. Her own copy still has no login:
  anyone using that computer can open past chats.
- Inside huggingface.co a Space may not move the whole tab, so there it clears the page, opens a plain page in a new tab and
  asks the person to close the old one.
- Her own page has no idle clearing: it runs on Jonathan's computer, and answers can take minutes.

## Draft training examples, waiting for approval

`dataset_engine/open_question_dataset.py`: 32 questions about what Codette is, answered without settling it, and replacements for
two older v4 examples that did settle something ("nothing analogous to daydreaming", "there's no 'me' sitting somewhere").
Nothing is trained, and nothing can be exported until Jonathan approves it by number. Eight questions are kept out for testing.
An assistant wrote the replies in her voice; "I haven't settled it" could become a recited line too, and number 26 says so.

**Later the same day:** Jonathan approved the set ("I like the training data"). Still not trained on.

**Ready to train:** `training/kaggle_consciousness_v4b.ipynb` retrains the Consciousness adapter on `dataset_engine/v4b/` (82 examples),
with July's settings (rank 16, 5 epochs, 1e-4, stock QLoRA choices) so only the data changes. It asks eight held-out questions before
and after, and saves beside July's adapter, never over it. Its steps were run here on a tiny random model on a processor; the 4-bit
load on Kaggle's GPU was not.

**First run (v4b), done:** it moved her, and is not in use. Results, including what failed: `benchmarks/results/consciousness_v4b_2026-12-26`.
**Second run (v4c), ready:** `training/kaggle_consciousness_v4c.ipynb`, same approved replies.
**Second run, done:** ready-made denials 1 of 16 against July's 10, no repeating. Not in use: it states untrue things about her, and leans on a
new stock phrase. `benchmarks/results/consciousness_v4c_2026-12-26`.

## Outage: Codette could not answer on the public Space from 00:31 UTC

**Cause: the meaning check the assistant added there.** Run inside the page's own program, its model asks CUDA a question while no GPU
is attached, and every GPU slot started afterwards fails with "No CUDA GPUs are available". Others had traced the same fault:
huggingface.co/spaces/zero-gpu-explorers/README/discussions/181. The safety messages do not use the GPU and kept working. Jonathan
found it on 2026-12-26 by pasting the page's log.

- **Why it was missed:** the live tests checked the safety messages, and her own answers were hidden behind the free GPU limit. That
  gap was reported as "I haven't seen her answer on the live page" and should have been chased.
- **The first explanation was wrong.** The assistant called it one bad GPU slot and added a retry. The retry was tested against a
  made-up error type and never ran. Both are corrected.
- **Fix, published about 08:32 UTC:** the check runs in its own program (`meaning_apart.py` in the Space). It gives the same numbers as
  before, and restarts once if it stops. Whether her answers are back still has to be confirmed on the live page.
- Jonathan's own copy and the release kit do not use this kind of shared GPU, so this fault does not apply there.
