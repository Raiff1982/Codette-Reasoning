"""When someone asks about her code, the code is looked up and put beside the question.

Jonathan said yes to this on 2026-12-29, for llama.cpp and OpenVINO. She has 29 tools, and
asked where her code picks a voice she did not reach for the code search at all; the answers
were made up (benchmarks/results/code_search_2026-12-28). So, like the calculator, the search
runs first and what it found stands beside the question. She can still search for herself.

It runs only when the question names her code, files, server or a part of her to switch on or
off, and something in the code is close to it. Never on a message the care check picked up, and
never on a question about who or what she is: that is hers to answer, not a file's.
What she reads is the code's own words, with the file and line, so it can be checked.
Her safety check is left out of the words on purpose.
Limits: English only, the trigger words are ours, and the closest place can be the wrong one.

Switch it off with CODETTE_CODE_LOOKUP=0.
"""
import ast
import os
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = (r"calculator|router|web search|code search|code lookup|memory|"
         r"adapters?|voices?|perspectives?|tools?|server|logs?|telemetry")
ASKS = re.compile(
    r"\b(?:your|codette'?s) (?:own )?(?:source ?code|code(?:base)?|source files?|files?|scripts?|modules?|repo(?:sitory)?|server)\b"
    r"|\b(?:in|of|from) (?:the|this) (?:codebase|repo(?:sitory)?)\b"
    r"|\b(?:which|what) (?:python |source )?(?:file|function|module|script)\b.{0,60}\b(?:you|your|codette)\b"
    rf"|\b(?:turn|switch|shut)\b(?: (?:on|off))? (?:your|codette'?s) (?:{PARTS})\b"
    rf"|\bhow (?:do|can|would) (?:i|we|you) (?:disable|enable|configure|change) (?:your|codette'?s) (?:{PARTS})\b",
    re.I)
FILE_CHARS, PLACE_CHARS = 900, 450
LIKE = {"turn": "switch", "disable": "switch", "enable": "switch", "shut": "switch"}


def switched_on():
    return os.environ.get("CODETTE_CODE_LOOKUP", "1").strip().lower() not in ("0", "off", "false", "no")


def asks_about_her_code(question):
    if not ASKS.search(question or ""):
        return False
    from reasoning_forge.base_voice import asks_about_her
    return not asks_about_her(question)


def _cut(text, limit):
    text = textwrap.dedent(text).strip()
    return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0].rstrip() + "\n[cut here; the file has the rest]"


def _to_the_point(about, question):
    """The first paragraph, then the ones sharing most words with the question, in the file's order."""
    try:
        from code_search import STOP, _words, forms
    except ImportError:
        from inference.code_search import STOP, _words, forms

    def bag(text):
        words = _words(text)
        return set().union(set(), *(forms(w) for w in words if w not in STOP),
                           *(forms(LIKE[w]) for w in words if w in LIKE))
    paragraphs, asked = re.split(r"\n\s*\n", about.strip()), bag(question)
    share = [len(asked & bag(p)) for p in paragraphs]
    keep, used = {0}, len(paragraphs[0])
    for i in sorted(range(1, len(paragraphs)), key=lambda i: (-share[i], i)):
        if used + len(paragraphs[i]) <= FILE_CHARS:
            keep.add(i)
            used += len(paragraphs[i])
    out = "\n\n".join(paragraphs[i] for i in sorted(keep))
    return out if len(keep) == len(paragraphs) else out + "\n[parts left out; the file has the rest]"


def _own_words(rel, line, question):
    """What the file says it is, and the start of the place at `line`."""
    text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    out = []
    if rel.endswith(".py"):
        try:
            about = ast.get_docstring(ast.parse(text)) or ""
        except SyntaxError:
            about = ""
        if about:
            out.append(f"{rel} says about itself:\n{_to_the_point(about, question)}")
    if line > 1 or not out:
        out.append(f"{rel}, from line {line}:\n{_cut(chr(10).join(text.splitlines()[line - 1:line + 24]), PLACE_CHARS)}")
    return "\n\n".join(out)


def for_question(question):
    """(note to put beside the question, [places]) or (None, None)."""
    if not switched_on() or not asks_about_her_code(question):
        return None, None
    try:
        from codette_tools import closest_places
    except ImportError:
        from inference.codette_tools import closest_places
    places = closest_places(question)[:4]
    if not places:
        return None, None
    note = ("(Your project's files were searched for this question. This is the closest place, in the file's own words. "
            "It may not be the whole answer.)\n\n" + _own_words(*places[0], question))
    if places[1:]:
        note += "\n\nOther places that came close, not shown: " + ", ".join(f"{rel}:{line}" for rel, line in places[1:]) + "."
    return note, [f"{rel}:{line}" for rel, line in places]
