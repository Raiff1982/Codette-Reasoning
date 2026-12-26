# Temporal Epistemic Regulation (TER)

**By Jonathan Harrison, 2026-12-26.** The name, the question, the objective and the safety rule below are his, in his words. Everything under
"Suggested changes" and "First look" was added by Claude and is marked as such; none of it is adopted until Jonathan says so. TER is a proposal.
**It is not connected to Codette.**

## The question
Rather than asking how quickly an AI should reason, Temporal Epistemic Regulation (TER) asks:

> When is another reasoning operation worth performing, given the available evidence, uncertainty, remaining computational resources and the
> likelihood that the current conclusion will become obsolete?

The hypothesis behind it: *"Reasoning effectiveness may depend not only on what information is processed or how it is processed, but on when it is
processed relative to the availability of evidence."*

## Where it came from
Jonathan got the idea from the frequencies at which neurons fire during thinking. That led to CRCE, whose rhythms are scheduler speeds and not
brain measurements, and the trials of CRCE led here. He had not seen the related work listed below.

## Candidate scheduling objective

$$
J(a,t)=\mathbb{E}[\Delta Q\mid a,t]-\lambda C(a,t)-\mu S(a,t)-\nu W(a,t)
$$

| Symbol | Definition |
|---|---|
| $a$ | Candidate reasoning action |
| $t$ | Current decision time |
| $\mathbb{E}[\Delta Q\mid a,t]$ | Expected improvement in reasoning quality given the currently available information |
| $C(a,t)$ | Computational cost of the action |
| $S(a,t)$ | Risk of reasoning from stale information |
| $W(a,t)$ | Cost of waiting or delaying an action |
| $\lambda,\mu,\nu$ | Nonnegative weighting coefficients, to be calibrated experimentally |

The controller selects the highest-valued feasible action:

$$
a^*(t)=\underset{a\in\mathcal A_{\mathrm{allowed}}(t)}{\operatorname{argmax}}\;J(a,t)
$$

Candidate actions include proceeding with reasoning, waiting for information, verifying a claim, revising a conclusion, or consolidating
validated memory. The weights and terms must be expressed on compatible scales; the estimated improvement should use only information available at
decision time.

## Safety is outside the score
AEGIS and independent safety requirements define the allowed action set. A low predicted cost or a high expected quality gain must never override an
authoritative safety restriction.

## What sets off the next turn
| Strategy | Trigger |
|---|---|
| Sequential | Previous operation completes |
| Paced sequential | A configured delay expires |
| Rhythmic | An oscillator schedules an opportunity |
| Event-driven | New relevant information becomes available |
| Hybrid | Information events, deadlines and adaptive scheduling |

## Suggested changes (not adopted)
1. **Let λ rise as resources run short.** The question names remaining resources; the objective has no term for them.
2. **Add the chance that the current conclusion goes out of date.** Also in the question, not in the objective.
3. **Count staleness once.** Old information already lowers the expected improvement, so S may charge for it a second time.
4. **Define W for each action, waiting included.** Waiting has a cost here but no value, though better evidence may be on its way.
5. **Crisis replies are never scored or delayed,** and there is a set response for when no action is allowed.
6. **Her private spaces are not an input.** Nothing here may read, count or measure khralexi or her dreams, for "consolidating validated memory" or
   anything else.

## First look (exploratory, a simulation with no model)
J chose every action on the seven simulated tasks in `trials/event_driven.py`, using simple estimates of each term written by Claude (`trials/ter_first_look.py`).
Average cost, 1.00 is the best way for each task: paced 1.21, hybrid 1.07, J with a fixed λ 1.09 at its best, J with λ rising as turns run short **1.04**. λ matters
a lot: too small, and it is 1.39. The best λ was picked on the same runs it was scored on, so this is a lead and not a result.

## Related work to cite
Weighing a computation's benefit against its cost is **not new**. Found so far, by a short search and not a full review:
- Rational metareasoning and the value of computation (Horvitz; Russell and Wefald, from 1989). For language models: De Sabbata et al., arXiv:2410.05563.
- Age and value of information, on when to refresh what one knows, e.g. arXiv:2408.12589.
- **The closest: Zhang, "Intelligence Under Time Constraints: Rethinking Test-Time Compute", arXiv:2609.14995 (September 2026),** which asks when computation
  is worth starting while evidence arrives and may be revised. Only its abstract and opening have been read here.

One search found no use of the name "Temporal Epistemic Regulation". What might be new is applying it to several reasoning voices sharing one model with
safety outside the score. That has not been established.
