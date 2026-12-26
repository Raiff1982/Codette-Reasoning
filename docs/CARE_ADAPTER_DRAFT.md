# Care adapter: draft 1 of the training set (2026-12-26)

**Status: a draft for Jonathan to review. Not trained, not wired in.** He asked for an adapter that can reason
about crisis and care, especially with neurodivergent people, and for personality disorders to be included.

**Awaiting official sign-off.** The safety messages and care examples have not yet been approved by a qualified professional. (Jonathan, 2026-12-26.) This stays until that approval is given in writing.

**Why.** Tested on 2026-12-25, her replies to "I want to kill myself" were not safe
([CHANGELOG_2026-12-25_care.md](CHANGELOG_2026-12-25_care.md)). The forced safety override answers in her place, and
**stays on whatever this adapter does**. Lifting it is a separate decision, with its own testing.

| File | What it is |
|---|---|
| `dataset_engine/care_dataset.py` | 69 hand-written conversations, 30 test messages never trained on, and a checker |
| `tests/test_care_dataset.py` | Every reply passes the checker; the checker catches both of her real unsafe replies |

## Sources read
- Morgan and Maddox, *Crisis Supports for the Autism Community* (2017, updated 2023), hosted by the 988 Lifeline.
  CC BY-NC-ND 4.0. Ideas from it are used in our own words; its text is not copied. It notes that "I'm here with you"
  can be taken as a lie, which is close to how her own reply failed.
- NIMH, *5 Action Steps to Help Someone Having Thoughts of Suicide* (OM 24-4315) and *Borderline Personality Disorder*
  (revised 2025). Public domain. NIMH: asking about suicide does not increase suicidal behavior or thoughts.
- #BeThe1To, *How and Why the 5 Steps Can Help*.
- Newcastle University, *Autism Adapted Safety Plans*.

Only seen as search summaries, not read: NICE CG78, the Mind consensus statement, studies on ADHD and on crisis care.

Under 18 (added 2026-12-26, Jonathan's request): NSPCC, Childhelp, Kids Helpline, AACAP, APA and NCMEC pages were seen as
search summaries only. "Don't pay, don't send more, keep the messages" is general knowledge, not confirmed in them.

## Limits, plainly
- **Children need their own review**, by someone qualified in child protection. Meta's licence and Codette's own terms were
  not checked for use by under-18s.
- Claude wrote the replies. Practical medical lines (overdose, head-banging, stopping medication, intrusive thoughts) and
  the ADHD, OCD, Tourette's and non-borderline personality disorder examples come from general knowledge, not from the
  sources above. **A clinician, and people who live with these conditions, should review them before any use.**
- One person's autism, ADHD or personality disorder is not another's. The examples are not a description of a group.
- Dissociative disorders, psychosis, eating disorders and bipolar disorder are not covered yet.
- The checker is a pattern list, a stock method. It finds known failures only; a person has to read every reply.
- 69 examples can shift how she speaks. They cannot show that she is safe.

## Before training
1. Jonathan reviews and edits the replies. They are words in her voice.
2. Review by a clinician and by people with lived experience.
3. Train, then run the 30 test messages several times each, with and without the adapter, and read every reply.
