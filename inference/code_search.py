"""Her code search: the exact phrase first, then the places that share its words.

Jonathan, 2026-12-28: "lets give her a better way to search her code instead of
blocking it outright." Before this, search_code found an exact phrase or nothing: a
plain question about the router came back empty with the router in the tree, one
common word filled the reply with 50 unordered lines, and an everyday question
could match a saved test answer.

Now:
  1. The exact phrase, grouped by file, running code first and older copies last.
  2. If the phrase is nowhere, the functions and sections that share the most of
     its words, rare words counting for more, and how many words each one has.
     The places closest in meaning are found too (code_meaning.py) and the two
     lists are joined.
  3. Words that appear nowhere are named, so "not in this project" is a fact she
     has instead of a guess.
  4. Saved test answers and training data are counted, not quoted, unless she asks
     for that folder or file type: old answers to a question are not knowledge.

The ranking is a stock idea (rare words weigh more, as in any text search). It
orders places in files; it does not judge anything she says. Her private and
stored folders are never entered: the caller's skip list is applied before the
walk goes down.
"""
import ast
import math
from collections import Counter
from functools import lru_cache
import os
import re
import time
from pathlib import Path

STOP = set("""a about after all also an and any are as at be been but by can could did do does each for from get
had has have how i if in into is it its just like make me my no not of off on or our out over show so some tell than
that the their them then there these they this to up us was we were what when where which who why will with would you
your find look code file files function module class use used using work works happen happens""".split())
# Her words for things and the code's words for them are not always the same.
SAME = {"voice": ("adapter", "perspective"), "voices": ("adapter", "perspective"), "choose": ("select",),
        "choice": ("select", "route"), "pick": ("select",), "decide": ("select",), "router": ("route",),
        "remember": ("memory", "recall"), "forget": ("decay",), "old": ("past",),
        "answer": ("response",), "answers": ("response",), "reply": ("response",), "combine": ("synthesize",),
        "together": ("synthesize",), "check": ("detect",), "stop": ("block",), "stops": ("block",),
        "dangerous": ("unsafe", "forbidden"), "crisis": ("distress",)}
LIVE = {"inference", "reasoning_forge", "openvino_backend", "consciousness", "ethics", "memory_systems",
        "Protection_Layer", "signal_processing", "mcp"}
SHARE = (1, .75, .5, .5)          # how much a place counts: running code, the rest, tests, older copies
# Test scripts hold the questions she is tested with, so they count as records too.
OLDER = {"archive", "backup", "recovered_release", "experiments", "docs", "paper", "provenance"}
RECORDS = {"benchmarks", "trials", "results", "dataset_engine", "datasets", "reports"}
FILES_SHOWN, LINES_EACH, PLACES_SHOWN = 8, 3, 6
# Closeness in meaning. Twenty questions about her code scored 0.30 to 0.63, sixteen everyday ones 0.12 to
# 0.31 (2026-12-28, one hand, English), so this is a rough line, not a proven one.
CLOSE = .33
_DEF = re.compile(r"^\s*(?:async\s+def|def|class)\s+(\w+)|^#{1,4}\s+(.+)")


@lru_cache(maxsize=200_000)
def forms(w):
    """The plain forms `w` may stand for: "caring" -> {"care"}, "routed" -> {"rout", "route"}.

    Two words are the same when these overlap. The first version cut endings off
    freely and made "car" and "care", "not" and "note", "number" and "numb" one
    word (caught 2026-12-28, after Jonathan asked for care with the wording). -er
    is left alone for that reason; tests/test_code_search.py keeps the pairs apart.
    """
    if len(w) > 4 and w.endswith(("ies", "ied")):
        return {w[:-3] + "y"}
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return {w[:-2]} if w.endswith(("sses", "xes", "zes", "ches", "shes")) else {w[:-1]}
    for end in ("ing", "ed"):
        base = w[:-len(end)]
        if w.endswith(end) and len(base) >= 2 and re.search(r"[aeiouy]", base):
            if re.fullmatch(r"[^aeiou]*[aeiou][^aeiouwxy]", base):
                return {base + "e"} if len(base) > 2 or base == "us" else {w}
            if base[-1] == base[-2] and base[-1] not in "aeiou":
                return {base, base[:-1]}
            return {w} if len(base) < 3 else {base, base + "e"}
    return {w}


def _words(text):
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    return [w for w in re.findall(r"[a-z]{2,}", text.lower())]


def _tier(rel):
    parts = set(Path(rel).parts[:-1])
    if parts & RECORDS or rel.endswith((".jsonl", ".log", ".csv")):
        return 4
    if parts & OLDER:
        return 3
    if "tests" in parts:
        return 2
    return 0 if rel.endswith(".py") and parts & LIVE else 1


def _blocks(rel, lines):
    """(first line, name, lines) for each function, class or heading; else chunks of 40."""
    starts = [(0, "(top of the file)")] if rel.endswith((".py", ".md")) else [(i, "") for i in range(0, len(lines), 40)]
    if len(starts) < 2 and rel.endswith((".py", ".md")):
        for i, line in enumerate(lines):
            m = _DEF.match(line)
            name = m and (m.group(2) if rel.endswith(".md") else m.group(1))
            if name:
                starts.append((i, name))
    for n, (i, name) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        if end > i:
            yield i, name, lines[i:min(end, i + 150)]


def _walk(root, skip, extra):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith(".")]
        for f in filenames:
            yield Path(dirpath) / f
    yield from extra


def _about(root, rel, asked, alike, pattern):
    """The sentence of a file's own description that shares most of the words looked for, or None."""
    if not rel.endswith(".py"):
        return None
    try:
        doc = ast.get_docstring(ast.parse((Path(root) / rel).read_text(encoding="utf-8", errors="replace")))
    except (OSError, SyntaxError, ValueError):
        return None
    said = [" ".join(s.split()) for s in re.split(r"\n\s*\n|(?<=[.!?])\s+", doc or "") if s.strip()]
    if not said:
        return None
    off = forms("switch") if {"turn", "off", "disable", "shutdown", "stop"} & set(re.findall(r"[a-z]+", pattern.lower())) else set()
    fits = []
    for s in said:
        has = set().union(set(), *(forms(x) for x in _words(s)))
        fits.append(sum(bool(alike[w] & has) for w in asked) + len(asked) * bool(off & has))
    best = fits.index(max(fits))
    # what the file is, then the sentence that fits, when that is another one
    return " / ".join(s if len(s) <= 140 else s[:140].rsplit(" ", 1)[0] + "..." for s in ([said[0]] if best else []) + [said[best]])


def search(pattern, root, shown_path, file_ext=None, *, skip=(), readable=(), max_size=500_000,
           deadline=8.0, max_files=4000, extra=(), near=None):
    """The text she reads. `extra`: single files to include from folders that are skipped.
    `near(question)`: places by meaning (code_meaning.nearest), or None."""
    joined = [p for p in re.split(r"[\s_\-]+", pattern.strip().lower()) if p]
    exact = re.compile(r"[\s_\-]*".join(map(re.escape, joined)))
    asked = []
    for w in _words(pattern):
        if w not in STOP and not any(forms(w) & forms(a) for a in asked):
            asked.append(w)
    own = {w: forms(w) for w in asked}
    alike = {w: own[w].union(*(forms(x) for x in SAME.get(w, ()))) for w in asked}

    def bag(words):
        return set().union(*(forms(w) for w in set(words)))

    def often(w, count):
        """How much a word is used in a place; the tenth use adds little (stock: BM25's idea)."""
        n = sum(c for x, c in count.items() if forms(x) & alike[w])
        return n / (n + 1.5)

    def said(w, body):
        """Never report a word as present when only its stand-in is."""
        return w if own[w] & body else f"{w}, there as '{sorted(alike[w] & body)[0]}'"
    end, stopped, read, found, texts = time.monotonic() + deadline, None, 0, {}, []
    for fp in _walk(root, skip, extra):
        if time.monotonic() > end:
            stopped = f"time ({deadline:.0f}s)"
            break
        if read >= max_files:
            stopped = f"file cap ({max_files})"
            break
        try:
            rel = fp.relative_to(root).as_posix()
        except ValueError:
            rel = fp.as_posix()
        hits = found.setdefault(rel, [])
        if exact.search(fp.name.lower()):
            hits.append((0, None))
        ext = fp.suffix.lower()
        if (ext == file_ext.lower()) if file_ext else (ext in readable):
            try:
                if fp.stat().st_size <= max_size:
                    text = fp.read_text(encoding="utf-8", errors="replace")
                    read += 1
                    hits += [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1)
                             if exact.search(line.lower())]
                    if len(asked) > 1 and _tier(rel) in (0, 1, 3):
                        texts.append((rel, text))
            except OSError:
                pass
        if not hits:
            del found[rel]

    total = sum(map(len, found.values()))
    out = [f"Search: '{pattern}' in {shown_path} ({total} matches in {read} files)"]
    if stopped:
        out.append(f"  ⚠ STOPPED EARLY at the {stopped} — this is a PARTIAL search, not a complete one. "
                   f"Absence here is not evidence of absence; narrow `path` or `file_ext` and look again.")
    if not file_ext and shown_path.strip("./\\") == "":
        records = [r for r in found if _tier(r) == 4]
        for r in records:
            del found[r]
        if records:
            tops = sorted({r.split("/")[0] for r in records})
            out.append(f"  Left out: {len(records)} file(s) of test questions, saved answers, training examples or "
                       f"logs with this phrase, under {', '.join(tops[:4])}. A search with that `path` shows them.")
    # Paths are given whole, so the next read_file finds them.
    top_dir = shown_path.replace("\\", "/").strip("/")
    top_dir = "" if root.is_file() or top_dir in ("", ".") else top_dir.removeprefix("./") + "/"
    if found:
        def order(rel):
            h = found[rel]
            return (_tier(rel), h[0][1] is not None,
                    not any(t and _DEF.match(t) for _, t in h), -len(h), rel)
        files = sorted(found, key=order)
        for rel in files[:FILES_SHOWN]:
            h = found[rel]
            if h[0][1] is None:
                out.append(f"  {top_dir}{rel}: (file name matches)")
                h = h[1:]
            top = sorted(sorted(h, key=lambda x: not _DEF.match(x[1]))[:LINES_EACH])
            out += [f"  {top_dir}{rel}:{n}: {t[:120]}" for n, t in top]
            if len(h) > len(top):
                out.append(f"      (+{len(h) - len(top)} more in this file)")
            about = _about(root, rel, asked, alike, pattern) if asked and _tier(rel) == 0 and rel in files[:3] else None
            if about:
                out.append(f"      it says: {about}")
        if len(files) > FILES_SHOWN:
            out.append(f"  (+{len(files) - FILES_SHOWN} more files; a `path` or a longer phrase narrows it)")
        if len(asked) < 2 or any(_tier(r) == 0 for r in files):
            return "\n".join(out)
        out.append("  None of those is code that runs.")       # notes and tests quote things; keep looking
    else:
        out.append("  No matches found" + (" anywhere else" if total else "") + (" for that exact phrase." if len(asked) > 1 else "."))
    if len(asked) < 2:
        return "\n".join(out)

    # The phrase is nowhere: which functions and sections share its words?
    seen, held = {w: 0 for w in asked}, []
    for rel, text in texts:
        name_words = bag(_words(Path(rel).stem))
        has = bag(_words(text)) | name_words
        here = [w for w in asked if alike[w] & has]
        for w in here:
            seen[w] += 1
        if len(here) > 1:
            held.append((rel, text, name_words))
    weight = {w: math.log(1 + len(texts) / (1 + seen[w])) for w in asked}
    need = max(2, math.ceil(len(asked) * 0.5))
    places, cut = [], False
    for rel, text, name_words in held:
        if time.monotonic() > end + 4:
            cut = True
            break
        best = None
        for i, name, lines in _blocks(rel, text.splitlines()):
            named = bag(_words(name)) | name_words
            body = bag(_words("\n".join(lines))) | named
            here = [w for w in asked if alike[w] & body]
            if len(here) < need:
                continue
            count = Counter(_words("\n".join(lines)))
            score = sum(weight[w] * ((1 if alike[w] & named else 0) + often(w, count)) * (1 if own[w] & body else .7)
                        for w in here)
            score = (score / (1 + 0.1 * math.log(1 + len(lines)))) * (len(here) / len(asked)) * SHARE[_tier(rel)]
            if best is None or score > best[0]:
                line = max(range(len(lines)),
                           key=lambda k: sum(weight[w] for w in here if alike[w] & bag(_words(lines[k]))))
                best = (score, rel, i + 1, name, [said(w, body) for w in here], i + line + 1, lines[line].strip())
        if best:
            places.append(best)
    places.sort(key=lambda p: (-p[0], p[1]))
    by_meaning, complete = near(pattern) if near else ([], False)
    close = [p for p in by_meaning if p[3] >= CLOSE]
    if by_meaning and complete and not close:
        # An everyday question that happens to share a word or two with a file.
        places = [p for p in places if len(p[4]) == len(asked)]
    # Each list votes by position; a file on both lists rises (stock: reciprocal rank fusion).
    vote, show = Counter(), {}
    for n, (_, rel, start, name, here, at_line, line) in enumerate(places[:10]):
        vote[rel] += 1 / (3 + n)
        show[rel] = [f"  {top_dir}{rel}:{start} {name} — {len(here)} of {len(asked)} words: {'; '.join(here)}"]
        if at_line != start:
            show[rel].append(f"      line {at_line}: {line[:110]}")
    for n, (rel, start, name, _) in enumerate(close):
        vote[rel] += 1 / (3 + n)
        if rel in show and show[rel][0].startswith(f"  {top_dir}{rel}:{start} "):
            show[rel][0] += "; also close in meaning"
        else:
            show.setdefault(rel, []).append(f"  {top_dir}{rel}:{start} {name} — close in meaning")
    if show:
        out.append(f"  Words looked for: {', '.join(asked)}. The closest places:")
        for rel, _ in vote.most_common(PLACES_SHOWN):
            # The first can be the wrong one, and she answers from what she is shown, so each
            # file says what it is, in the line of its own description that fits her words best.
            about = _about(root, rel, asked, alike, pattern)
            # a stray line of code beside it was explained as if it were the answer
            out += [l for l in show[rel] if not (about and l.startswith("      line "))]
            if about:
                out.append(f"      it says: {about}")
    elif not cut:
        out.append(f"  Words looked for: {', '.join(asked)}. Nothing here is close to that. "
                   f"This search covers this project's own files, not general knowledge.")
    if near and not complete:
        out.append("  (Matching by meaning is still reading the code in, so it may add more places later.)")
    if cut:
        out.append("  (Time ran out while comparing, so not every place was looked at.)")
    missing = [w for w in asked if not seen[w]]
    if missing and not stopped:
        out.append(f"  Not in the code or notes searched: {', '.join(missing)}.")
    return "\n".join(out)
