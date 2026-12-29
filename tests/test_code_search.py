"""search_code finds the place from a plain question, not only an exact phrase (2026-12-28)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "inference"))
import codette_tools as ct  # noqa: E402
from code_search import forms, search  # noqa: E402


@pytest.fixture
def tree(tmp_path):
    def put(name, text):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    put("core/kettle.py", "import os\n\ndef boil_water(cup):\n    '''Heat the cup slowly.'''\n    return cup\n\n\ndef pour(cup):\n    return cup\n")
    put("archive/kettle_old.py", "def boil_water(cup):\n    return None\n")
    put("tests/test_kettle.py", "from kettle import boil_water\n\ndef test_it():\n    assert boil_water(1)\n")
    put("bench/results/answers.jsonl", '{"q": "why is my garden gate stuck"}\n')
    put("hers/private.py", "def boil_water(): made_up_private = 1\n")
    put("skipped/runner.py", "def boil_faster():\n    pass\n")
    return tmp_path


def run(tree, q, shown=".", root=None, **k):
    return search(q, root or tree, shown, skip={"hers", "skipped"}, readable={".py", ".md", ".jsonl"}, **k)


def test_exact_phrase_shows_running_code_first_then_tests_then_old_copies(tree):
    out = run(tree, "boil_water")
    assert out.index("core/kettle.py:3") < out.index("tests/test_kettle.py") < out.index("archive/kettle_old.py")


def test_a_plain_question_finds_the_function(tree):
    out = run(tree, "how does it boil the water in a cup")
    first = out.split("closest places")[1].splitlines()[1]
    assert "core/kettle.py:3 boil_water" in first and "3 of 3 words: " in first


def test_an_everyday_question_is_told_plainly_it_is_not_here(tree):
    out = run(tree, "tomato leaves turning yellow")
    assert "not general knowledge" in out and "Not in the code or notes searched" in out and "tomato" in out


def test_saved_answers_are_counted_not_quoted_unless_asked_for(tree):
    out = run(tree, "garden gate stuck")
    assert "why is my" not in out and "Left out: 1 file(s)" in out and "under bench" in out
    assert "why is my" in run(tree, "garden gate stuck", "bench/results", tree / "bench" / "results")


def test_skipped_folders_are_never_entered_and_single_files_can_be_added(tree):
    assert "made_up_private" not in run(tree, "boil_water") and "hers/" not in run(tree, "boil_water")
    assert "skipped/runner.py" in run(tree, "boil_faster", extra=[tree / "skipped" / "runner.py"])


def test_a_search_that_stopped_does_not_claim_words_are_absent(tree):
    out = run(tree, "tomato leaves turning yellow", max_files=1)
    assert "STOPPED EARLY" in out and "Not in the code or notes" not in out


def test_the_real_tree(monkeypatch):
    out = ct.tool_search_code("where is the " + "calculator switched off")
    assert "reasoning_forge/calculator.py" in out and "switched_on" in out
    assert "openvino_backend/backend.py" in ct.tool_search_code("_make_gen_config")
    for q in ("def ", "care", "memory"):
        assert len(ct.tool_search_code(q)) < ct.MAX_OUTPUT_LENGTH


def test_her_spaces_stay_outside_the_search():
    assert {"cocoons", "data", ".logs", "logs"} <= ct._SEARCH_SKIP_DIRS


@pytest.mark.parametrize("pair", """car care|not note|number numb|water wat|hat hate|paper pap|power pow|matter mat|time tim
rate rat|rating rat|plan plane|pin pine|form former|temper temp|state stat|star stare|win wine|red reed|sing single|hop hope
hoping hop|caring car|cared car|her here|process proces|danger dang|sum summer|thing th|need ne|string str|past paste
used us|lay layer|user use|bus bu|this thi|during dur|cat cater|tap tape|later late""".replace("\n", "|").split("|"))
def test_words_that_only_look_alike_stay_apart(pair):
    a, b = pair.split()
    assert not forms(a) & forms(b)


@pytest.mark.parametrize("pair", """care cares|care caring|care cared|note notes|note noted|route routed|route routing|run running
log logged|switch switched|voice voices|choose choosing|combine combined|memory memories|plan planning|hope hoping|process processes
box boxes|match matches|mean meaning|use used|use using|try tried|rate rating|open opened|pass passed|call calling|safety safety""".replace("\n", "|").split("|"))
def test_forms_of_one_word_meet(pair):
    a, b = pair.split()
    assert forms(a) & forms(b)


def test_a_stand_in_word_is_reported_as_what_it_is(tree):
    (tree / "core" / "pick.py").write_text("def select_kettle(cup):\n    return cup\n")
    out = run(tree, "choose which kettle for the cup")
    assert "choose, there as 'select'" in out and "words: choose;" not in out


def test_the_trial_questions_are_not_shown_as_places():
    out = ct.tool_search_code("my " + "knee hurts after miles")
    assert "benchmarks/" not in out


@pytest.mark.parametrize("path", ["reasoning_forge", "reasoning_forge/", "./reasoning_forge", "reasoning_forge/calculator.py"])
def test_a_path_from_a_folder_search_can_be_read_next(path):
    out = ct.tool_search_code("def switched_on", path)
    found = next(l for l in out.splitlines() if "def switched_on" in l and "Search" not in l).split(":")[0].strip()
    assert found == "reasoning_forge/calculator.py"
    assert not ct.tool_read_file(found, 1, 3).startswith("Error")


def test_meaning_adds_the_place_and_a_far_question_is_told_so(tree):
    near = lambda q: ([("core/kettle.py", 8, "pour", .6)], True)
    out = run(tree, "getting tea into the mug", near=near)
    assert "core/kettle.py:8 pour — close in meaning" in out and "Nothing here" not in out
    far = lambda q: ([("core/kettle.py", 8, "pour", .1)], True)
    out = run(tree, "slowly heat my cold soup", near=far)
    assert "Nothing here is close to that" in out and "close in meaning" not in out
    assert "still reading the code in" in run(tree, "getting tea into the mug", near=lambda q: ([], False))


def test_places_by_meaning_are_read_once_and_only_from_her_code(tmp_path, monkeypatch):
    import numpy as np
    import code_meaning as cm
    monkeypatch.setattr(cm, "_vectors", {})
    monkeypatch.setattr(cm, "_thread", None)
    (tmp_path / "inference").mkdir()
    (tmp_path / "cocoons").mkdir()
    (tmp_path / "cocoons" / "x.py").write_text('def made_up():\n    """made up"""\n')
    (tmp_path / "inference" / "a.py").write_text('def pour():\n    """tea"""\n\ndef boil():\n    """water"""\n')
    asked = []

    def encode(texts):
        asked.extend(texts)
        return np.array([[1.0, 0.0] if "tea" in t else [0.0, 1.0] for t in texts])
    got, complete = cm.nearest("tea", tmp_path, encode)
    assert got[0][:3] == ("inference/a.py", 1, "pour") and complete
    assert not any("made" in t for t in asked)
    asked.clear()
    cm.nearest("tea", tmp_path, encode)
    assert asked == ["tea"]
