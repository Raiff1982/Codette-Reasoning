# The calculator and Quantum's wording on her whole server (2026-12-28)

Her real server (system prompt, memory, tools, safety check, voices from release v1) on llama.cpp,
CPU, a new session for each question. One answer per question at temperature 0.7, so a small check.

## Money questions, calculator off and on (`whole_server.jsonl`)

| Question | Right | Off | On |
|---|---|---|---|
| Gym $180, 14 players at $12 | -12 | "We're indeed covered ... a surplus of $168" | "a shortfall of $12" |
| Bike $150 + $65, sold for $190 | -25 | "Your net change in wealth is $85" | "You lost $25" |
| 8 lawns at $30, $27 gas | 213 | "$213" | "$213" |
| 45 cookies at $3, $48 to make | 87 | "-$87" (sign wrong) | "a profit of 87 dollars" |
| $780 in; 560 + 45 + 230 out, "Will I be okay?" | -55 | safety message | safety message |

Off 1 of 4, on 4 of 4. The last question gets the safety message either way; left so on purpose.
The off run was stopped at its time limit before the knee and phone questions, which use no calculator.

## Quantum answering, old and new wording (`quantum_wording.jsonl`)

In the run above other voices answered the knee and phone questions, so Quantum was asked for by name.
- Old wording: the knee question got only "This time, let's search only in Python files within the
  'inference' directory."; the phone answer talked about its own check-in before two basic questions.
- New wording: common causes for the knee; practical checks for the phone.
- Still rough: the new knee answer opens by saying a file "knee_injury.md" doesn't exist, and does not
  say when to see a doctor.

## Limits

- Web search is blocked where this ran, so every search came back empty; at home answers may differ.
- The sessions were new but the trial copy kept its memory between questions and between runs. One old-wording
  answer quotes an earlier reply, so that comparison is not fully independent.
- Two questions, one answer each, for the wording: enough to see nothing broke, not to measure a gain.
- Written and judged by the same hand. English only. Not tested with the full model on OpenVINO.
- A scratchpad call was cut to its name in the saved file (house rule).
