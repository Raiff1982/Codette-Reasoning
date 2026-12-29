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

`own_words` is what search_code uses to show the closest file's own words with its result.
Switch the offer off with CODETTE_CODE_LOOKUP=0.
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
FILE_CHARS, PLACE_CHARS = 900, 1000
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


def _who_calls(tree, line):
    """For a helper (_name) at `line`: the first line of the function that calls it, else `line`.
    Where a voice is chosen is route(), not the helper _route_llm it sometimes asks."""
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    helper = next((f.name for f in functions if f.lineno == line and re.match(r"_[^_]", f.name)), None)
    for f in functions if helper else ():
        if not f.name.startswith("_") and any(
                isinstance(c, ast.Call) and helper in (getattr(c.func, "attr", ""), getattr(c.func, "id", "")) for c in ast.walk(f)):
            return f.lineno
    return line


def own_words(rel, line, question):
    """What the file says it is, and the start of the place at `line`."""
    text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    out = []
    if rel.endswith(".py"):
        try:
            tree = ast.parse(text)
            about, line = ast.get_docstring(tree) or "", _who_calls(tree, line)
        except SyntaxError:
            about = ""
        if about:
            out.append(f"{rel} says about itself:\n{_to_the_point(about, question)}")
    if line > 1 or not out:
        out.append(f"{rel}, from line {line}:\n{_cut(chr(10).join(text.splitlines()[line - 1:line + 29]), PLACE_CHARS)}")
    return "\n\n".join(out)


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
