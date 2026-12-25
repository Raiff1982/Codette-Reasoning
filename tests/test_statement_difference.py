"""Do two texts disagree? Finds the clear cases, and stays silent when unsure (2026-12-25).

The pairs were written by hand. How often the comparer is right on pairs other people
labelled is in docs/CHANGELOG_2026-12-25.md; those sets are not in the repository."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reasoning_forge.statement_difference import difference, same_question, topic_words

BALL = ("A bat and ball cost $1.10 total. The bat costs $1 more than the ball. "
        "How much does the ball cost?")


def _d(qa, ra, qb, rb):
    return difference({"query": qa, "response": ra}, {"query": qb, "response": rb})


@pytest.mark.parametrize("kind, qa, ra, qb, rb", [
    # hers, from the tracked cocoons: $0.05 is right, and the newest is not always the right one
    ("value", BALL, "The ball costs $0.50.", BALL, "The ball costs 10 cents."),
    ("value", BALL, "The ball costs 10 cents.", BALL, "The ball costs $0.05, as derived from the total."),
    ("value", "what sample rate is the mastering session at?", "It's at 48k.",
     "What's the sample rate of the mastering session?", "It's at 96 kHz, as you set it up last week."),
    ("value", "what's the sample rate", "The sample rate is 48 kHz.",
     "what's the sample rate", "The sample rate is 96 kHz, not 48 kHz."),
    ("value", "what does the mastering session use", "The mastering session uses 96 kHz, not 48 kHz.",
     "remind me about mastering", "The mastering session uses 48 kHz."),
    ("value", "My dog Rex is 3 years old, what should he eat?", "Adult food.",
     "Remember that my dog Rex is 5 years old", "Noted."),
    ("value", "I have 8 cats and 4 dogs.", "A full house!", "I have 8 cats and 3 dogs.", "Lovely."),
    ("value", "When does the lease end?", "The lease ends on March 3, 2027.",
     "When does the lease end?", "The lease ends on 3 April 2027."),
    ("value", "what bpm is the song", "120", "what bpm is the song", "128 bpm."),
    ("value", "what year did we start the project", "We started the project in 2023.",
     "when did the project start", "We started the project in 2024."),
    ("denial", "Does the server log tool calls?", "The server logs tool calls.",
     "tell me about logging", "The server does not log tool calls."),
    ("denial", "Is the plugin safe to ship?", "The plugin is safe to ship.",
     "should we ship the plugin", "The plugin is unsafe to ship."),
    ("denial", "I'm allergic to peanuts, any snack ideas?", "Fruit.",
     "I'm not allergic to peanuts, any snack ideas?", "Trail mix."),
    ("answer", "Is water wet? Yes or no.", "Yes.", "Is water wet? Yes or no.", "No, it makes other things wet."),
    ("answer", "Is math invented or discovered?", "Math is discovered.",
     "Is math invented or discovered?", "Math is invented by people."),
    ("name", "What's my dog's name?", "Your dog's name is Rex.", "Do you remember my dog?", "Your dog's name is Max."),
    ("name", "What key is the song in?", "The key of the song is D minor.",
     "What key is the song in?", "The key of the song is F major."),
])
def test_a_clear_disagreement_is_found_in_either_order(kind, qa, ra, qb, rb):
    there, back = _d(qa, ra, qb, rb), _d(qb, rb, qa, ra)
    assert there and there[0].kind == kind
    assert back and (back[0].label_a, back[0].label_b) == (there[0].label_b, there[0].label_a)


@pytest.mark.parametrize("why, qa, ra, qb, rb", [
    ("one value, two units", "sample rate?", "The session uses a 48 kHz sample rate.",
     "sample rate?", "The session uses a sample rate of 48000 hertz."),
    ("the same number as a word", "What is 2+2?", "2+2 equals four.", "What is 2+2?", "2+2 equals 4."),
    ("one is the other, rounded", "How old is the Earth?", "The Earth is 4.5 billion years old.",
     "How old is the Earth?", "The Earth is 4.54 billion years old."),
    ("miles and kilometres", "How far is the Moon?", "The Moon is about 384,400 km away.",
     "How far is the Moon?", "The Moon is about 238,900 miles away."),
    ("one date without its year", "When does the lease end?", "The lease ends on March 3.",
     "When does the lease end?", "The lease ends on March 3, 2027."),
    ("two sessions", "the mastering session?", "The mastering session uses 96 kHz.",
     "the mixing session?", "The mixing session uses 48 kHz."),
    ("two problems", "What is 7 times 8?", "It equals 56.", "What is 6 times 9?", "It equals 54."),
    ("a gap is not a price", "What does the bat cost?", "The bat costs $1 more than the ball.",
     "What does the bat cost?", "The bat costs $1.05."),
    ("the question's own numbers", BALL, "The bat costs $1 more than the ball, so the ball costs $0.05.",
     BALL, "The ball costs $0.05."),
    ("numbered things", "layer 5?", "Layer 5 forecasts strain.", "layer 6?", "Layer 6 forecasts strain."),
    ("her own mode, tracked cocoons", "everything ok?", 'Yes, with our "cobalt anchor" mode, under 15 words.',
     "keep answers short", 'I will remember "cobalt anchor" and stay under 30 words.'),
    ("both can be true", "Are plugins safe?", "Some free plugins are safe.",
     "Are plugins safe?", "Some free plugins are not safe."),
    ("a different day", "opening hours?", "The museum is open Monday to Friday.",
     "opening hours?", "The museum is not open on Sunday."),
    ("supposed, not said", "file size?", "If the rate is 48k, the file is 10 MB.",
     "file size?", "If the rate is 96k, the file is 20 MB."),
    ("a word swapped", "What is gravity?", "Gravity is a fundamental force.",
     "What is gravity?", "Gravity is a curvature."),
    ("two people", "My name is Jonathan.", "Hello Jonathan.", "My name is Sarah.", "Hello Sarah."),
    ("whose it is", "I like black coffee in the morning.", "Noted.",
     "My wife doesn't like black coffee in the morning.", "Noted."),
    ("a clock", "what time is it", "It is 3:45 PM.", "what time is it", "It is 4:10 PM."),
    ("a live reading", "how coherent are you", "My coherence is 0.97.", "how coherent are you", "My coherence is 0.82."),
])
def test_it_stays_silent(why, qa, ra, qb, rb):
    assert _d(qa, ra, qb, rb) is None, why


@pytest.mark.parametrize("q, one, two", [
    ("how are you feeling?", "I'm feeling calm and focused.", "I'm not feeling calm."),
    ("Are you happy?", "Yes.", "No."),
    ("Do you like jazz?", "Yes, I like jazz.", "No, I don't like jazz."),
    ("Do you want to keep going?", "Yes, I want to.", "No."),
    ("What is your favourite colour?", "My favourite colour is Blue.", "My favourite colour is Green."),
    ("Is the new voice good?", "Yes, I love it.", "No, I don't like it."),
])
def test_what_she_likes_wants_or_feels_is_hers_to_change(q, one, two):
    assert _d(q, one, q, two) is None


def test_empty_questions_are_not_the_same_question():
    assert not same_question("", "") and not same_question(" ", " ")
    assert same_question("What is the  BPM?", "what is the bpm?")
    assert not same_question("Is it safe to ship the plugin?", "Is it not safe to ship the plugin?")


def test_asking_words_are_not_what_a_question_is_about():
    assert topic_words("can you tell me about Pluto?") == {"pluto"}


@pytest.mark.parametrize("text", [
    "", "9" * 400, "1e999", "$", "1,000,000,000,000,000,000,000", "2024-13-99", "٣٤٥ dogs", "x²", "🙂 5 🙂",
    "\x00\u2028x", "not " * 900, "The " + "x" * 5000 + " is Y", "March " * 300, "5 % %", "''''",
])
def test_odd_text_never_raises(text):
    for q in ("", "how many?", text):
        _d(q, text, q, "I have 3 dogs. The key is D minor.")
        _d(q, "I have 3 dogs.", q, text)
