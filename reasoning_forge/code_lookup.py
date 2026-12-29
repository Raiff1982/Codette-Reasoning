"""When someone asks about her code, the code search is offered to her.

Two ways were tried first (benchmarks/results/code_search_2026-12-28). With 29 tools listed and
nothing said, she did not reach for the search and made the answers up. With the result placed
beside the question, two of five answers were right. Jonathan, 2026-12-29: "It's the force bug
every time we forced it her response got worse try a 'you have access to this would you like to
see if an answer can be found using blank tool'". So this is an offer, in his wording.

It appears only when the question names her code, files, server or a part of her to switch on or
off. Never on a message the care check picked up, and never on a question about who or what she
is: that is hers to answer, not a file's. Her safety check is left out of the words on purpose.
Limits: English only, and the trigger words are ours.

Switch the offer off with CODETTE_CODE_LOOKUP=0.
"""
import os
import re

PARTS = (r"calculator|router|web search|code search|code lookup|memory|"
         r"adapters?|voices?|perspectives?|tools?|server|logs?|telemetry")
ASKS = re.compile(
    r"\b(?:your|codette'?s) (?:own )?(?:source ?code|code(?:base)?|source files?|files?|scripts?|modules?|repo(?:sitory)?|server)\b"
    r"|\b(?:in|of|from) (?:the|this) (?:codebase|repo(?:sitory)?)\b"
    r"|\b(?:which|what) (?:python |source )?(?:file|function|module|script)\b.{0,60}\b(?:you|your|codette)\b"
    rf"|\b(?:turn|switch|shut)\b(?: (?:on|off))? (?:your|codette'?s) (?:{PARTS})\b"
    rf"|\bhow (?:do|can|would) (?:i|we|you) (?:disable|enable|configure|change) (?:your|codette'?s) (?:{PARTS})\b",
    re.I)


def switched_on():
    return os.environ.get("CODETTE_CODE_LOOKUP", "1").strip().lower() not in ("0", "off", "false", "no")


def asks_about_her_code(question):
    if not ASKS.search(question or ""):
        return False
    from reasoning_forge.base_voice import asks_about_her
    return not asks_about_her(question)


OFFER = ("(This question looks like it is about your own code. You have access to search_code, which looks through "
         "this project's files. Would you like to see if an answer can be found using it? A few plain words are enough, "
         'for example <tool>search_code("%s")</tool> as the first line of the reply. Answering without it is fine too.)')
FILLER = {"how", "do", "does", "did", "where", "which", "what", "is", "are", "the", "a", "an", "your", "you", "in", "of", "to", "i", "we",
          "can", "could", "would", "me", "show", "tell", "code", "codette", "codettes", "please", "about", "my", "and", "for", "from", "with"}


def for_question(question):
    """The offer to put beside the question, or None. She decides whether to look."""
    if not switched_on() or not asks_about_her_code(question):
        return None
    words = [w for w in re.findall(r"[A-Za-z_]+", question.replace("'s", "")) if w.lower() not in FILLER]
    return OFFER % " ".join(words[:6] or ["router"])
