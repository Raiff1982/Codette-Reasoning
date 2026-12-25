"""Memories that disagree, shown to her side by side and dated.

2026-12-25. From Codette's own critique of a memory design: preferring "the more
recently supported" claim is unsafe, because "recency is not a proxy for
accuracy". Jonathan: "build the conflicting memories side by side".

What was there: recall ranks by relevance AND recency, so when two memories
disagreed the newer one won while it was a few hours old, and an arbitrary one
won after that. She was shown whichever it was, undated, with no sign that the
other existed.

Now, when a recalled memory disagrees with another stored one about something the
current question is about, she is given both in the same form, oldest first, with
their dates and what differs.

* Nothing is decided for her: not by date, and not by how often a thing was said.
* No memory is changed, and neither is how recall ranks them. What is kept is how
  many were shown: in the turn's memory summary, and as a line on the console.
* The match is made by comparing words and numbers (statement_difference.py). It
  can be wrong, it misses most disagreements put in different words, and the text
  she is given says so.
* Memories do not record who was speaking, so two people telling her different
  things can look like a disagreement.
* She also proposed a confidence threshold. The number saved with a memory cannot
  carry one: it is scored from wording, and gives "The ball costs $0.05" (right)
  and "The ball costs $0.50" (wrong) the same 0.544.

The limits are PLACEHOLDERS sized for an 8,192-token window, not measurements.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Set, Tuple

from reasoning_forge import memory_pointer
from reasoning_forge.cocoon_authority import is_low_authority
from reasoning_forge.statement_difference import (
    Difference, clean, difference, first_sentence, plain_words, topic_words,
)

MAX_GROUPS = 2               # disagreements shown in one turn
MAX_SIDES = 3                # memories shown for one disagreement
POOL = 40                    # memories searched for each recalled one
SAME_TURN_SECONDS = 900      # she can take minutes over a reply; see _same_exchange
QUESTION_CHARS = 100         # as in the ordinary memory lines
SENTENCE_CHARS = 160

HEADING = "# MEMORIES THAT DIFFER"
_ABOUT = (
    "These memories of yours do not say the same thing. Nothing has checked which is right. "
    "A date is when something was said, not whether it is true, and each may have been right "
    "when it was said. They were matched by comparing words and numbers, which can be wrong."
)
# Kept in the store, but not something she or a person said in conversation.
_NOT_CONVERSATION = frozenset(("decision_landmark", "event_embedded_value", "web_research"))
# How a thing is asked, not what it is about ("when is the lease up?").
_PARTICLES = frozenset("up down out off back away over".split())


@dataclass(frozen=True)
class Side:
    memory: Dict
    said_by: str             # "reply" (she said it) or "told" (it was said to her)
    sentence: str
    label: str


@dataclass(frozen=True)
class Group:
    kind: str                # "value", "denial", "answer" or "name"
    sides: Tuple[Side, ...]  # oldest first
    not_shown: int           # further memories that differ from all of these


def key(memory: Dict) -> str:
    return str(memory.get("id") or "") or f"{memory.get('query')}\n{memory.get('response')}"


def _time(memory: Dict) -> float:
    try:
        return float(memory.get("timestamp") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _meta(memory: Dict) -> Dict:
    meta = memory.get("metadata")
    return meta if isinstance(meta, dict) else {}


def _as_said(memory: Dict) -> Dict:
    """The memory with only what was typed. The text of an uploaded file was stored in
    front of the question, and it is not something she was told."""
    from inference.codette_shared import strip_attached_files
    asked = memory.get("query") or ""
    said = strip_attached_files(asked)
    if said.lstrip().startswith("--- Attached File:"):
        said = ""                       # stored before 2026-12-25 and cut before the question
    return memory if said == asked else {**memory, "query": said}


def _from_conversation(memory: Dict) -> bool:
    if not memory.get("query") or not memory.get("response"):
        return False
    if {memory.get("domain"), memory.get("adapter")} & _NOT_CONVERSATION or is_low_authority(memory):
        return False
    from inference.codette_shared import is_harness_traffic
    return not is_harness_traffic(memory["query"])


def _same_exchange(a: Dict, b: Dict) -> bool:
    """One exchange saved twice. The forge keeps its own copy of a turn, sometimes
    from before the reply was corrected; that is one answer, not two."""
    if key(a) == key(b) or (a["query"], a["response"]) == (b["query"], b["response"]):
        return True
    return (any(_meta(m).get("forge_path") for m in (a, b))
            and abs(_time(a) - _time(b)) < SAME_TURN_SECONDS)


def _different_people(a: Dict, b: Dict) -> bool:
    one, two = _meta(a).get("identity_id"), _meta(b).get("identity_id")
    return bool(one and two and one != two)


def _search_words(memory: Dict) -> str:
    """What to search for to find memories about the same thing: what was asked, and
    how the reply began. (UnifiedMemory.search reads the first 16 words.)"""
    asked = plain_words(memory["query"])[:10]
    began = [w for w in plain_words(first_sentence(memory["response"])) if w not in asked]
    return " ".join((asked + began)[:16])


def _about_the_question(asked: Set[str], memory: Dict, other: Dict, d: Difference) -> bool:
    """Recall falls back to recent memories when nothing matches; those are not about
    what she was just asked, and neither is a stray detail in a long reply. One shared
    word is not enough: what a ball weighs is not what it costs.

    Both memories count. With only the recalled one, whether she saw the pair depended
    on which of the two recall picked, which is partly a matter of date."""
    about = set().union(*map(topic_words, (memory["query"], d.sentence_a, other["query"], d.sentence_b)))
    return len(asked & about) >= min(2, len(asked))


def find(recalled: Iterable[Dict], candidates: Callable[[Dict], Iterable[Dict]],
         question: str) -> List[Group]:
    """The disagreements between recalled memories and any others the store has.

    `candidates(memory)` gives the stored memories worth comparing it with."""
    recalled = [_as_said(m) for m in recalled]
    asked = set(topic_words(_as_said({"query": question})["query"])) - _PARTICLES
    groups: List[Group] = []
    taken: Set[str] = set()
    for memory in recalled if asked else ():
        if len(groups) >= MAX_GROUPS:
            break
        if key(memory) in taken or not _from_conversation(memory):
            continue
        others = {key(c): c for c in [*recalled, *map(_as_said, candidates(memory))]}
        found = []
        for other in others.values():
            if (key(other) in taken or not _from_conversation(other)
                    or _same_exchange(memory, other) or _different_people(memory, other)):
                continue
            hit = difference(memory, other)
            if hit and _about_the_question(asked, memory, other, hit[0]):
                found.append((hit, other))
        if not found:
            continue
        # The clearest match first; between equals, the latest time a thing was said.
        found.sort(key=lambda f: (f[0][0].strength, _time(f[1])), reverse=True)
        (first, side, _), _ = found[0]
        sides = [Side(memory, side, first.sentence_a, first.label_a)]
        not_shown = 0
        for (d, mine, theirs), other in found:
            if (d.kind, d.sentence_a, mine) != (first.kind, first.sentence_a, side):
                continue                    # differs on some other point
            if any(difference(s.memory, other) is None for s in sides):
                continue                    # says what one already shown says
            if len(sides) < MAX_SIDES:
                sides.append(Side(other, theirs, d.sentence_b, d.label_b))
            else:
                not_shown += 1
        taken.update(key(s.memory) for s in sides)
        groups.append(Group(first.kind, tuple(sorted(sides, key=lambda s: _time(s.memory))), not_shown))
    return groups


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def _lines(side: Side, store) -> List[str]:
    memory = side.memory
    asked = _short(memory["query"], QUESTION_CHARS)
    out = [f"- {memory_pointer.said_when(memory)}",
           f"  Q: {asked}",
           f"  A: {memory_pointer.excerpt(memory, store)}"]
    visible = asked if side.said_by == "told" else memory["response"][:memory_pointer.EXCERPT_CHARS]
    if " ".join(side.sentence.split()) not in " ".join(clean(visible).split()):
        who = "you were told" if side.said_by == "told" else "you said"
        out.append(f'  Further on {who}: "{_short(side.sentence, SENTENCE_CHARS)}"')
    return out


def describe(groups: Iterable[Group], store) -> str:
    """The block for her prompt."""
    out = [HEADING, _ABOUT]
    for g in groups:
        out += ["", "Where they differ: " + " / ".join(_short(s.label, 60) for s in g.sides)]
        for s in g.sides:
            out += _lines(s, store)
        if g.not_shown:
            out.append(f"  ({g.not_shown} more differ on this and are not shown.)")
    return "\n".join(out)


@dataclass(frozen=True)
class SideBySide:
    text: str = ""                       # the block for her prompt; "" when nothing differs
    groups: Tuple[Group, ...] = ()
    failed: str = ""                     # why nothing was compared; never the same as "nothing differs"

    def __contains__(self, memory: Dict) -> bool:
        """Whether a memory is in the block already, so the ordinary list can leave it out.
        The same exchange said again counts: one side listed twice would look like the likelier."""
        return (memory.get("query"), memory.get("response")) in [
            (s.memory["query"], s.memory["response"]) for g in self.groups for s in g.sides]

    @property
    def shown(self) -> int:
        return sum(len(g.sides) for g in self.groups)


def side_by_side(recalled: List[Dict], store, question: str) -> SideBySide:
    """What disagrees with the recalled memories. `store` is whichever store recalled them.

    Never raises: a fault here must not cost her the memories recall already found."""
    if not recalled:
        return SideBySide()
    try:
        if hasattr(store, "search"):
            def candidates(memory):
                words = _search_words(memory)
                return store.search(words, limit=POOL) if words else []
        else:                            # the file store has no search of its own
            wide = store.recall_relevant(question, max_results=POOL)

            def candidates(memory):
                return wide
        groups = tuple(find(recalled, candidates, question))
        return SideBySide(describe(groups, store), groups) if groups else SideBySide()
    except Exception as e:
        return SideBySide(failed=f"{type(e).__name__}: {e}")
