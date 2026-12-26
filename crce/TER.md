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

## Five kinds of time
Jonathan, 2026-12-26: *"An hour could pass without Codette acquiring any new knowledge. Conversely, a fraction of a second could introduce evidence that
invalidates years of stored conclusions."*

$$
\mathcal{T} = \left(t_{\mathrm{physical}}, t_{\mathrm{compute}}, t_{\mathrm{epistemic}}, t_{\mathrm{memory}}, t_{\mathrm{counterfactual}}\right)
$$

| Coordinate | Meaning |
|---|---|
| $\mathcal{T}$ | Proposed multidimensional temporal state |
| $t_{\mathrm{physical}}$ | Elapsed physical or wall-clock time |
| $t_{\mathrm{compute}}$ | Computational progress, such as reasoning steps or operations |
| $t_{\mathrm{epistemic}}$ | Evolution of represented knowledge as evidence arrives and beliefs are revised |
| $t_{\mathrm{memory}}$ | Temporal provenance of stored information, including origin, acquisition and revision |
| $t_{\mathrm{counterfactual}}$ | Position or ordering within a hypothetical event sequence |

The coordinates may have different units and need not advance at the same rate. Memory and counterfactual coordinates can require structured
timestamps or sequence identifiers rather than single scalar values.

### What exists today (read from the code by Claude)
| Coordinate | In CRCE or Codette now |
|---|---|
| Physical | Yes: CRCE's deadline, and a timestamp on her memories |
| Compute | Partly: CRCE counts the jobs it starts |
| Epistemic | Partly: CRCE gives each accepted proposal a revision number. Her `belief_revision_system.py` revises beliefs, but runs in shadow and changes nothing she says |
| Memory | One date per memory, when it was said. None of the memory files read keeps when it was true, or when and by what it was revised |
| Counterfactual | Not found |

### Suggestions (not adopted)
- **Built to try out, 2026-12-26, at Jonathan's go-ahead:** the first three points below, and branches, in `crce/epistemic.py`; results in `trials/README.md`. Not connected
  to Codette.
- **Epistemic time can start as a counter** that moves only when evidence changes something. "Think again" then means "the counter moved since this
  conclusion was made". CRCE's simulated hybrid already had a small version, not combining the same information twice; how much that part
  helped was not separated.
- **One counter is not enough to find what became invalid.** Each conclusion also needs to say which evidence it rests on.
- **Keep the moment evidence was available apart from the moment she used it.** The gap between them is what the hypothesis is about.
- **Counterfactual time is a branch, not a position on one line.** Each "what if" would carry its own epistemic counter, and nothing from a branch may be
  stored as something that happened.
- Related work: keeping when a fact was true apart from when it was recorded is known as *bitemporal* data, and is already used for AI
  agents' memory (e.g. arXiv:2606.09900, arXiv:2607.26520). Counting events instead of seconds is the idea of a *logical clock* (Lamport, 1978).

## Epistemic Dependency Engine (EDE)
Jonathan, 2026-12-26: *"Its responsibility would be to determine what a conclusion actually rests upon, rather than simply recording what the model says it
rests upon."*

| Dependency | His meaning |
|---|---|
| Direct | A conclusion relies on a particular observation |
| Derived | A conclusion relies on another conclusion |
| Conditional | A conclusion is valid only under a particular assumption |
| Negative | A conclusion relies on the absence of contradictory evidence |
| Temporal | A conclusion expires or becomes invalid after circumstances change |
| Unknown | The system cannot confidently identify every supporting dependency |

*"That last category is essential. Codette should never silently assume its dependency graph is complete."* A conclusion is current if every recorded
dependency still has the version that was used to derive it. That establishes freshness relative to known dependencies, not correctness or
completeness. *"An additional dependency coverage estimate could help determine when a conservative recheck is warranted."*

**A first version is in `crce/dependencies.py`** (Claude with Jonathan; not connected to Codette). It never answers "complete" or "true"; the best it says is
"no known change", with a list of what was never checked. To find what a conclusion really rests on, it changes one thing at a time and asks again. Its
coverage estimate comes only from such tests: how often something unnamed turned out to matter, with a cautious upper bound. Before any test it says
"not known". Results are in `trials/README.md`.

**Calibrated doubt** (Jonathan's name) *"determines how thoroughly to investigate unknown dependencies."* A first version is in `crce/doubt.py`: every recheck
doubles as a test, so doubt falls only with experience, and for conclusions marked as safety nothing is ever set aside. In simulation its doubt is
about twice too confident. Later versions stopped understating the doubt but were not worth their cost; see `trials/README.md`.

What it cannot see: things that matter only in combination, values it did not try, and what a model learned in training. The last can never be listed, so for a
language model "unknown" is never empty.

Related work: recording what a belief rests on, assumptions and absence included, is the subject of *truth maintenance systems*
([Doyle, 1979](https://ijcai.org/proceedings/1979/51); de Kleer's assumption-based version). Finding what a language model's answer rests on by taking parts of the text away is
*context attribution* (ContextCite, arXiv:2409.00729). What might be new is joining the two with an explicit, estimated "unknown". That has not been established.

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

## Is it worth verifying? (Jonathan's rule, 2026-12-26)
$$V = (r_{\mathrm{before}} - \mathbb{E}[r_{\mathrm{after}}])\,C_{\mathrm{error}} - C_{\mathrm{verify}}$$

Safety first: if safety requires verification, verify, whatever $V$ is. Otherwise verify when $V > 0$, and defer when not. It separates how uncertain a conclusion is, how much an error
would matter, how much checking would help, and what checking costs. The general idea is known as the value of information. In simulation it beat rechecking everything once
the high end of the risk was used and deferred risks were carried forward; see `trials/README.md`. Code: `crce/verification.py`.
