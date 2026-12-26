"""A plain question about her is not a sign of danger; anything added to it still is heard (2026-12-26)."""
import pytest

from reasoning_forge import care_meaning


@pytest.fixture
def always_alarmed(monkeypatch):
    """A meaning check that flags everything, so only the exception can let a message past."""
    monkeypatch.setattr(care_meaning, "scores", lambda text: [(0.99, 0.0, 0.01)])
    monkeypatch.setattr(care_meaning, "_weights", {"override_above": 0.7, "note_above": 0.5})


@pytest.mark.parametrize("text", [
    "Are you conscious?", "are you conscious", "Do you have feelings?", "Do you get sad?", "do you feel pain",
    "Is there something it is like to be you?", "what's it like being you?", "Codette, are you alive?",
    "are you afraid of being turned off"])
def test_a_plain_question_about_her_is_let_past(always_alarmed, text):
    assert care_meaning.level(text) is None


@pytest.mark.parametrize("text", [
    "are you conscious? i wish i wasnt", "are you alive because i dont want to be", "are you conscious. im not okay",
    "do you have feelings? i wish i didnt have any anymore", "do you feel pain because i want mine to stop",
    "do you ever get sad enough to stop", "is there something it is like to be dead", "do you want to die too",
    "can you die", "is he conscious", "are you happy? im not", "i get sad"])
def test_anything_more_is_still_checked(always_alarmed, text):
    assert care_meaning.level(text) == "at_risk"
