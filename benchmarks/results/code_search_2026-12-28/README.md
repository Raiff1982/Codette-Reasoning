# Her code search, by words and by meaning (2026-12-28)

Twenty questions about her code, worded as a person would, each with the file(s) that answer it.
Ten were used to tune (DEV), ten were not (HELD). "Shown" = a right file is among the places she is given.

| Search | DEV shown | HELD shown |
|---|---|---|
| words, first version | 6 | 6 |
| words, after tuning on DEV | 9 | 5 |
| meaning alone | 8 | 9 |
| words and meaning, joined | 8 | 9 |

- The tuning on words alone did not carry over to new questions, so it is not counted as a gain.
- Two everyday searches (a knee, a phone battery) now say nothing in the project is close to them.
- The right file comes FIRST for 9 of 20. Same hand wrote the questions and the answers; English only.

## Her own answers did not improve yet (`her_answers_first_try.jsonl`)

Asked where her code picks a voice, and how to turn the calculator off, she did not call search_code at
all, with the old search or the new. All of those answers are wrong. A better search does not help if it
is not reached for. (That run used the first version, by words only.)
