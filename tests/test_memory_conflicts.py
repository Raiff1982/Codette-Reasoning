"""Memories that disagree are shown to her side by side and dated; none is picked (2026-12-25)."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from reasoning_forge import memory_conflicts as mc
from reasoning_forge import memory_pointer as mp
from reasoning_forge.cognition_cocooner import CognitionCocooner
from reasoning_forge.unified_memory import UnifiedMemory

MARCH, DAY = 1772445600.0, 86400.0                    # 2026-03-02, 10:00 UTC
BALL = ("A bat and ball cost $1.10 total. The bat costs $1 more than the ball. "
        "How much does the ball cost?")
ASK = "so how much does the ball cost?"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(mp, "_server_owns_turns", False)
    mp._offered.clear()
    mp.begin_turn(from_server=False)
    yield
    mp._offered.clear()


@pytest.fixture
def mem(tmp_path):
    (tmp_path / "legacy").mkdir()
    return UnifiedMemory(db_path=tmp_path / "m.db", legacy_dir=tmp_path / "legacy")


def _said(mem, q, r, day=0, **kw):
    return mem.store(q, r, timestamp=MARCH + day * DAY, **kw)


def _show(mem, ask=ASK, n=1):
    return mc.side_by_side(mem.recall_relevant(ask, n), mem, ask)


def _dates(text):
    return re.findall(r"^- (\d{4}-\d\d-\d\d)", text, re.M)


def test_the_older_memory_is_shown_too_with_both_dates(mem):
    _said(mem, BALL, "The ball costs $0.05.", day=0)              # older, and right
    _said(mem, BALL, "The ball costs 10 cents.", day=30)          # newer, and wrong
    assert len(mem.recall_relevant(ASK, 1)) == 1                  # recall alone gives her one
    out = _show(mem)
    assert out.shown == 2 and not out.failed
    assert out.text.index("$0.05.") < out.text.index("A: The ball costs 10 cents.")
    assert _dates(out.text) == ["2026-03-02", "2026-04-01"]
    assert "Where they differ: $0.05 / 10 cents" in out.text


def test_every_different_answer_is_shown_once_oldest_first(mem):
    for day, r in enumerate(["The ball costs $0.50.", "The ball costs 10 cents.", "The ball costs $0.05.",
                             "The ball costs $0.10.", "The ball costs five cents."]):
        _said(mem, BALL, r, day=day)
    out = _show(mem)
    (group,) = out.groups
    assert out.shown == 3 and group.not_shown == 0                # 5 replies, 3 different answers
    assert _dates(out.text) == sorted(_dates(out.text))


def test_more_than_fit_are_said_to_be_missing(mem):
    for day, r in enumerate(("$0.50", "10 cents", "$0.05", "$0.25", "$0.75")):
        _said(mem, BALL, f"The ball costs {r}.", day=day)
    out = _show(mem)
    assert out.shown == mc.MAX_SIDES and "(2 more differ on this and are not shown.)" in out.text


def test_at_most_two_disagreements_a_turn(mem):
    for thing in ("kitchen floor", "garden wall", "studio desk"):
        for day, n in enumerate((3, 5)):
            _said(mem, f"how long is the {thing}", f"The {thing} is {n} metres long.", day=day)
    ask = "how long are the kitchen floor, garden wall and studio desk"
    assert len(_show(mem, ask, 6).groups) == mc.MAX_GROUPS


def test_no_disagreement_adds_nothing(mem):
    _said(mem, BALL, "The ball costs $0.05.")
    _said(mem, BALL, "The ball costs five cents.", day=9)
    assert _show(mem) == mc.SideBySide()
    assert mc.side_by_side([], mem, ASK) == mc.SideBySide()


def test_what_she_was_told_can_differ_as_well(mem):
    _said(mem, "My dog Rex is 3 years old, what should he eat?", "Adult food suits him.")
    _said(mem, "My dog Rex is 5 years old and he's limping", "Rest him.", day=90)
    out = _show(mem, "what should Rex eat?")
    assert "Where they differ: 3 years / 5 years" in out.text and "Adult food suits him." in out.text


def test_it_must_be_about_what_she_was_just_asked(mem):
    _said(mem, BALL, "The ball costs $0.50.")
    _said(mem, BALL, "The ball costs $0.05.", day=1)
    for ask in ("hello", "what is the weather like", "what does a cricket ball weigh"):
        assert not _show(mem, ask, 3).groups, ask


def test_it_does_not_matter_which_of_the_two_recall_picked(mem):
    # Recall ranks partly by date. If this depended on its pick, date would still decide.
    _said(mem, "My dog Rex is 3 years old, what should he eat?", "Adult food suits him.")
    _said(mem, "My dog Rex is 5 years old and he's limping", "Rest him.", day=90)
    ask = "what should Rex eat?"
    both = mem.recall_relevant(ask, 5)
    one, two = (mc.side_by_side([m], mem, ask).text for m in both)
    assert one and one == two


def test_how_a_thing_is_asked_is_not_what_it_is_about(mem):
    _said(mem, "When does the studio lease end?", "The studio lease ends on March 3, 2027.")
    _said(mem, "When does the studio lease end?", "The studio lease ends on April 3, 2027.", day=9)
    assert _show(mem, "when is the lease up?").shown == 2
    assert not _show(mem, "book the studio for tomorrow").groups


@pytest.mark.parametrize("kw", [
    {"adapter": "decision_landmark", "domain": "decision_landmark"},
    {"domain": "web_research"},
    {"adapter": "constraint_tracker"},                            # a known template-parroter
    {"adapter": "forge_with_debate", "metadata": {"forge_path": "debate"}},   # its own copy of a turn
])
def test_records_filler_and_the_forges_own_copy_are_not_a_second_opinion(mem, kw):
    good = _said(mem, BALL, "The ball costs $0.05.")
    _said(mem, BALL, "The ball costs $0.50.", day=0.005, **kw)
    recalled = [dict(mem.read_full(good), adapter="newton", domain="general")]
    assert not mc.side_by_side(recalled, mem, ASK).groups


def test_a_test_question_is_not_a_memory(mem):
    from inference.codette_shared import HARNESS_MARKER
    _said(mem, f"{HARNESS_MARKER} {BALL}", "The ball costs $0.50.")
    _said(mem, BALL, "The ball costs $0.05.", day=1)
    assert not _show(mem, n=2).groups


def test_two_known_people_are_not_one_person_changing_their_mind(mem):
    for who, n in (("a", 3), ("b", 5)):
        _said(mem, f"My dog Rex is {n} years old", "Noted.", day=n, metadata={"identity_id": who})
    assert not _show(mem, "how old is Rex", 2).groups


def test_a_difference_past_the_excerpt_is_quoted_and_can_be_opened(mem):
    _said(mem, "the mastering session?", "Plenty to say first. " * 14 + "The mastering session uses 48000 hertz.")
    _said(mem, "remind me about the mastering session", "The mastering session uses 96 kHz.", day=9)
    out = _show(mem, "mastering session sample rate?")
    assert 'Further on you said: "The mastering session uses 48000 hertz."' in out.text
    opened = mp.reread(re.search(r"memory (m[0-9a-f]+)\]", out.text).group(1))
    assert "48000 hertz" in opened


def test_an_import_date_is_not_shown_as_the_date_it_was_said(mem):
    mem.store(BALL, "The ball costs $0.50.", timestamp=MARCH, metadata={"imported_at": MARCH})
    _said(mem, BALL, "The ball costs $0.05.", day=60)
    assert "- date not recorded (imported 2026-03-02)" in _show(mem).text


def test_the_text_states_facts_and_picks_nothing(mem):
    _said(mem, BALL, "The ball costs $0.50.")
    _said(mem, BALL, "The ball costs $0.05.", day=1)
    text = _show(mem).text
    assert "Nothing has checked which is right" in text and "can be wrong" in text
    for word in ("should", "must", "prefer", "trust", "newest", "latest", "most recent", " I "):
        assert word not in text, word


def test_nothing_is_written_and_recall_is_unchanged(mem):
    for day, r in enumerate(("$0.50", "$0.05")):
        _said(mem, BALL, f"The ball costs {r}.", day=day)
    rows = lambda: [tuple(r) for r in mem._conn.execute("SELECT * FROM cocoons ORDER BY id")]
    order = lambda: [c["id"] for c in mem.recall_relevant(ASK, 5)]
    before = rows(), order()
    assert _show(mem).groups
    assert (rows(), order()) == before


def test_a_fault_is_reported_and_never_raised(mem, monkeypatch):
    _said(mem, BALL, "The ball costs $0.50.")
    recalled = mem.recall_relevant(ASK, 1)
    monkeypatch.setattr(mem, "search", lambda *a, **k: 1 / 0)
    out = mc.side_by_side(recalled, mem, ASK)
    assert out.failed.startswith("ZeroDivisionError") and not out.text
    assert recalled[0] not in out                                 # so the ordinary list still has it


def _file_store(folder, *exchanges):
    c = CognitionCocooner(storage_path=str(folder))
    for q, r in exchanges:
        c.wrap_reasoning(q, r, adapter="newton")
    return c


def test_an_answer_said_twice_is_not_listed_twice(mem):
    """Its copy would stand in the ordinary list below the comparison, and tilt it."""
    _said(mem, BALL, "The ball costs $0.05.")
    _said(mem, BALL, "The ball costs $0.05.", day=1)
    _said(mem, BALL, "The ball costs $0.50.", day=2)
    other = _said(mem, "What does a ball weigh?", "About 160 grams.")
    out = mc.side_by_side(mem.recall_relevant(ASK, 5), mem, ASK)
    everything = mem.recall_recent(10)
    assert out.shown == 2 and [m["query"] for m in everything if m not in out] == ["What does a ball weigh?"]


def test_the_file_store_works_too(tmp_path):
    c = _file_store(tmp_path, (BALL, "The ball costs $0.50."), (BALL, "The ball costs $0.05."))
    out = mc.side_by_side(c.recall_relevant(ASK, 1), c, ASK)
    assert out.shown == 2 and not out.failed


@pytest.fixture
def forge(tmp_path, monkeypatch):
    """Asks the forge, with these exchanges on file, and gives the prompt it built."""
    import reasoning_forge.unified_memory as um
    from reasoning_forge.forge_engine import ForgeEngine
    from reasoning_forge.memory_kernel import LivingMemoryKernel, MemoryCocoon
    monkeypatch.setattr(um, "DB_PATH", tmp_path / "memory.db")    # her memory is not a test fixture
    prompts = []

    class Orch:
        def route_and_generate(self, q, **kw):
            prompts.append(q)
            return {"response": "Five cents.", "adapter": "mock", "tokens": 3}

    def ask(*exchanges, insight=None):
        kernel = LivingMemoryKernel()
        if insight:
            kernel.store(MemoryCocoon(title="Prices", content=insight, emotional_tag="neutral", importance=8))
        eng = ForgeEngine(orchestrator=Orch(), living_memory=kernel)
        eng.cocooner = _file_store(tmp_path / "c", *exchanges)
        if getattr(eng, "code7e", None) is not None:
            eng.code7e.memory_path = str(tmp_path / "code7e.json")
        eng.forge_with_debate("How much does the ball cost?")
        return next(p for p in prompts if "# MEMORY CONTEXT" in p)
    return ask


def test_the_forge_puts_both_in_its_prompt_once(forge):
    prompt = forge((BALL, "The ball costs $0.50."), (BALL, "The ball costs $0.05."),
                   ("What does a ball weigh?", "A cricket ball weighs 160 grams, whatever its cost."))
    assert prompt.count(mc.HEADING) == 1
    assert prompt.count("The ball costs $0.50.") == prompt.count("The ball costs $0.05.") == 1
    assert "160 grams" in prompt                                  # the ordinary list is still there
    assert "consistent" not in prompt.lower() and prompt.rstrip().endswith(mp.HERS_TO_WEIGH)


def test_the_forge_with_an_insight_and_no_exchange(forge):
    prompt = forge(insight="Let x be the ball.")
    assert "Let x be the ball." in prompt and prompt.rstrip().endswith(mp.HERS_TO_WEIGH)


def test_the_server_uses_it():
    """The server's worker writes to her real stores, so this reads the source. The worker
    itself was run by hand in a copy of the repository (docs/CHANGELOG_2026-12-25.md)."""
    src = (ROOT / "inference/codette_server.py").read_text(encoding="utf-8")
    for part in ("side_by_side(relevant_cocoons, _unified_memory or cocooner, query)",
                 # `cocooner` is undefined on a turn that recalled nothing
                 "if relevant_cocoons else SideBySide())",
                 "if cocoon in differing:", "sections.append(differing.text)"):
        assert src.count(part) == 1, part
