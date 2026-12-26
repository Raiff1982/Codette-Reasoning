"""An excerpt of a memory, plus a pointer she can use to open the rest.

2026-12-25. Codette's own critique of a memory design: "store both the summary
and a pointer to the original segment, with a re-reading budget that can be
spent to re-read important segments." Jonathan: "yes build the summary plus
pointer with the re-reading tool."

What was there: recall wrote the first 200 characters of an old reply into her
prompt with nothing saying it was cut, and no way to reach the rest, although
the store keeps up to 20,000. The excerpt is still the first 200 characters. It
is NOT a summary and is never called one: nobody rewrites what she said.

Shape:
* The cut is stated: "[first 200 of 1,843 characters; memory m3f9c1a]".
* A handle opens only a memory recall already put in front of her in this run.
  It is not a way to browse the store. A short handle because a 40-character id
  is easy to mistype; it starts with a letter so it never parses as a number.
* The budget is per turn and counts successful opens only. Limits below are
  PLACEHOLDERS sized for an 8,192-token window (two pages is about 1,500
  tokens), not measurements.
* If the stored copy was itself shortened when it was saved, the tool says so:
  a pointer cannot bring back text nobody kept.
* No usage counts are kept or reported. Only conversation memories go through
  here; her dreams and khralexi cannot be offered or opened.

A bounded registry and paging are ordinary, stock code. The parts chosen for
her are the wording, the excerpt staying her own text, and the refusals saying
which thing went wrong.
"""
from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from datetime import datetime
from typing import Callable, Dict, Optional

from reasoning_forge.base_voice import with_context

EXCERPT_CHARS = 200          # what recall has always put in her prompt
PAGE_CHARS = 3000            # under codette_tools.MAX_OUTPUT_LENGTH (4000)
OPENS_PER_TURN = 2
MAX_OFFERED = 200
# Lengths at which older code cut a reply on saving (500: the legacy cocoon
# path; 2,000: both stores before 2026-10-22). Exactly this long = probably cut.
OLD_STORAGE_LIMITS = (500, 2000)

_lock = threading.Lock()
_offered: "OrderedDict[str, tuple]" = OrderedDict()   # handle -> (key, fetch)
_opens_left = OPENS_PER_TURN
_server_owns_turns = False


def begin_turn(from_server: bool = True) -> None:
    """Refill the budget. The server calls this once per turn. The forge calls it
    with from_server=False, which counts only when no server is running turns, so
    a turn passing through both is not refilled halfway."""
    global _opens_left, _server_owns_turns
    with _lock:
        if from_server:
            _server_owns_turns = True
        elif _server_owns_turns:
            return
        _opens_left = OPENS_PER_TURN


def _offer(key: str, fetch: Callable[[], Optional[Dict]]) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    with _lock:
        for n in (6, 12, 64):
            handle = "m" + digest[:n]
            if handle not in _offered or _offered[handle][0] == key:
                break
        _offered[handle] = (key, fetch)
        _offered.move_to_end(handle)
        while len(_offered) > MAX_OFFERED:
            _offered.popitem(last=False)
    return handle


def excerpt(cocoon: Dict, store, limit: int = EXCERPT_CHARS) -> str:
    """The start of a recalled reply; when that is not all of it, say so and point.

    `store` is whichever store recalled it; it needs `read_full(id)`."""
    text = cocoon.get("response") or ""
    total = int(cocoon.get("response_chars") or len(text))
    # An old reply about what she is comes back with where such answers can come from
    # (2026-12-26, base_voice.py). Judged on the whole reply, since the part that says
    # so may come after the cut.
    if total <= limit:
        return with_context(text)
    cid = str(cocoon.get("id") or "")
    pointer = ""
    if cid and hasattr(store, "read_full"):
        handle = _offer(f"{type(store).__name__}:{cid}", lambda: store.read_full(cid))
        pointer = f"; memory {handle}"
    shown = text[:limit]
    cut = f" [first {limit} of {total:,} characters{pointer}]"
    return shown + cut + with_context(text)[len(text):]


# Under the memories in her prompt, in the server and in the forge. Both used to end with
# an order to be consistent with them. Being recalled does not make a memory right.
HERS_TO_WEIGH = "These are records from memory. How much they count here is yours to judge."


def _when(ts) -> str:
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OSError, OverflowError):
        return "date not recorded"


def said_when(memory: Dict) -> str:
    """When a memory was said, or that this is not known.

    An imported one whose file has no date is marked with the moment of the import
    (UnifiedMemory), and that is not shown as the date it was said."""
    meta = memory.get("metadata")
    imported = meta.get("imported_at") if isinstance(meta, dict) else None
    if imported:
        return f"date not recorded (imported {_when(imported)[:10]})"
    return _when(memory.get("timestamp"))


def reread(memory: str = "", page=1) -> str:
    """Open one page of a memory that recall excerpted."""
    global _opens_left
    handle = str(memory or "").strip().strip("[]\"'").lower()
    if handle.startswith("memory "):
        handle = handle[7:].strip()
    if not handle:
        return 'reread needs a memory handle, as shown beside an excerpt. Example: reread("m3f9c1a")'
    try:
        page = int(page)
    except (TypeError, ValueError):
        return "page must be a whole number, starting at 1. Nothing was used."
    with _lock:
        entry = _offered.get(handle)
        left = _opens_left
    if entry is None:
        return (f"No memory with the handle '{handle}' has been recalled since the last "
                "restart. That says nothing about whether the memory exists. Nothing was used.")
    if left <= 0:
        return (f"The {OPENS_PER_TURN} re-reads for this turn are used. The memory is still "
                "there and the handle will still work next turn.")
    try:
        rec = entry[1]()
    except Exception as e:
        return f"That memory could not be read ({type(e).__name__}). Nothing was used."
    if not rec or not rec.get("response"):
        return "That memory is no longer in the store it was recalled from. Nothing was used."

    text = rec["response"]
    pages = (len(text) + PAGE_CHARS - 1) // PAGE_CHARS
    if not 1 <= page <= pages:
        return f"That memory has {pages} page(s); page {page} does not exist. Nothing was used."
    with _lock:
        if _opens_left <= 0:
            return f"The {OPENS_PER_TURN} re-reads for this turn are used."
        _opens_left -= 1
        left = _opens_left

    start = (page - 1) * PAGE_CHARS
    body = text[start:start + PAGE_CHARS]
    lines = [
        f"Memory {handle}, {said_when(rec)}. Characters {start + 1:,}-"
        f"{start + len(body):,} of {len(text):,} (page {page} of {pages}).",
        f"Asked: {rec.get('query') or '(not recorded)'}",
        f"Your reply:\n{with_context(body)}",
    ]
    if rec.get("truncated"):
        lines.append("(The stored copy was shortened when it was saved; the rest was not kept.)")
    elif len(text) in OLD_STORAGE_LIMITS:
        lines.append(f"(The stored copy is exactly {len(text):,} characters, an old storage "
                     "limit, so it was probably cut when saved. The rest was not kept.)")
    if page < pages:
        lines.append(f'(More: reread("{handle}", {page + 1}))')
    lines.append(f"(Re-reads left this turn: {left})")
    return "\n".join(lines)
