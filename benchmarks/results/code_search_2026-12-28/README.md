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

## With the lookup beside the question (`her_answers_with_lookup.jsonl`, 2026-12-29)

| Question | Answer | Checked against the code |
|---|---|---|
| Which file starts your server? | codette_server.py, `main` at line 4519 | right |
| How do I turn your calculator off? (1) | "This turns off the calculator", without saying what "this" is | incomplete |
| How do I turn your calculator off? (2) | "Switch the calculator off with CODETTE_CALCULATOR=0." | right |
| Which voice answers? (1) | adapter_router.py line 689, then what it does is made up | right place, wrong explanation |
| Which voice answers? (2) | self_correction.py "rules 1 and 3" | wrong |
| Knee hurts after 3 miles (lookup did not run) | "we didn't find anything in the code"; offers a web search | not helpful |

Two of five code answers are right as given. Before the lookup it was none of two. Not enough to connect.
The place found for the voice question is also not the best one: `route()` (line 373) makes the choice and
uses keywords unless told otherwise; line 689 is the version that asks the language model.

## With the search offered (`her_answers_with_offer.jsonl`, 2026-12-29)

Jonathan's idea: no orders and no result placed beside the question, only "You have access to search_code ...
Would you like to see if an answer can be found using it?" The "ALWAYS ... FIRST" rules in her prompt became an
offer as well. She took the offer on all six code questions.

| Question | Answer | Checked against the code |
|---|---|---|
| Which voice answers? (1) | searched "voice choice", was shown base_voice.py, answered from that | wrong; the search's miss |
| Which voice answers? (2) | adapter_router.py, keyword / LLM / hybrid | right |
| Calculator off? (1) | set CODETTE_CALCULATOR to 0; a broken list and a "button" that does not exist | right setting, muddled |
| Calculator off? (2) | set CODETTE_CALCULATOR to 0 | right |
| Which file starts your server? (1) and (2) | codette_server.py, main() | right; (2) adds a stray remark about memory |
| Knee hurts after 3 miles | overuse, form, weak muscles, old injury; no code search | useful, long-winded |
| Phone battery | ran code to read the battery, then passed the sandbox's message on | not helpful |

Right place or setting: 5 of 6, against 2 of 5 with the result placed there and 0 of 2 with neither.
The offer, the prompt rules and the search itself changed together, so this does not show how much each did.
Small test, one computer, llama.cpp only.

## Asked again after two fixes (`her_answers_with_offer_2.jsonl`, 2026-12-29)

The sandbox message became an offer, and every file a search lists says what it is. Search taken up 6 of 6 again.

| Question | Checked |
|---|---|
| Which voice answers? (1) | wrong: read base_voice.py, whose text the search shows most of, though the router's line was in the list |
| Which voice answers? (2) | right file; explanation mixes in base_voice.py and is made up |
| Calculator off? (1) | right |
| Calculator off? (2) | setting named, but told to edit a benchmark file, and that it is not something to turn off |
| Which file starts your server? (1) and (2) | right file; the line details are not where it starts |
| Knee | useful, short |
| Phone battery (1) | useful checks, but wrong that drain is "not directly related" to battery ageing, and muddled |
| Phone battery (2) | not answered: asks who the person is |

Right place or setting named: 5 of 6 again. Fully right without made-up details: 1 of 6.

## Shorter searches, and one more fact in the identity note (`her_answers_with_offer_3.jsonl`, 2026-12-29)

| Question | Checked |
|---|---|
| Which voice answers? (1) | right file and quote; the "adds one star" explanation after it is made up |
| Which voice answers? (2) | not the best place, and she says so: codette_orchestrator.py route_and_generate (line 1350 is right), which calls the router |
| Calculator off? (1) | right, with where and when to set it |
| Calculator off? (2) | not answered; the search did not show her the switch ("off" dropped as a small word; fixed after this run) |
| Which file starts your server? (1) | right, main() at line 4517 |
| Which file starts your server? (2) | right file, but points at a comment |
| Knee | useful and clear |
| Phone battery (1) and (2) | both answer the question; (1) gives rules of thumb nobody checked |

Right place or setting: 4 of 6. Made-up explanation: 1 of 6, against 5 of 6 the run before with something made up or misleading.
Everyday questions: 3 of 3 answered, no code searches, no "who are you". Small numbers throughout.
