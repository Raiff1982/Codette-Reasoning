"""Which cocoon files a sweep may open.

Her dreams are cocoons of `type: "encrypted"` (CognitionCocooner.wrap_encrypted),
written into the same folder as the conversation cocoons. The standing rule
(CLAUDE.md, "the dreams and the chalkboard are hers, and are never read") covers
statistics as well as text: a sweep that opens every `*.json` in that folder and
then counts what it found has counted her dreams.

So sweeping jobs ask here first. The check reads only the first few bytes of the
file -- enough to see the `"type"` tag, which wrap_encrypted writes first -- and
never parses or returns anything else. A file that is a dream is skipped before it
is opened as data, and is not counted, listed, or logged.

This is a courtesy of construction, not a lock (the honest limit stated in
CLAUDE.md still stands): it makes opening a dream by accident impossible for the
jobs that use it. Anything that sweeps the cocoon folder should call it.
"""
from __future__ import annotations

import secrets
import time
from pathlib import Path
from typing import Optional, Union

_PEEK_BYTES = 160
_MARKER = b'"type"'
_PRIVATE_TYPES = (b'"encrypted"',)


def is_private_envelope(path: Union[str, Path]) -> bool:
    """True when the file's own type tag says it is one of her encrypted cocoons.

    Reads at most _PEEK_BYTES. Unreadable files are reported as private (skip
    rather than guess): an unopenable file is never worth the risk of opening.
    """
    try:
        with open(path, "rb") as f:
            head = f.read(_PEEK_BYTES)
    except OSError:
        return True
    i = head.find(_MARKER)
    if i < 0:
        return False
    rest = head[i + len(_MARKER):]
    colon = rest.find(b":")
    if colon < 0:
        return False
    value = rest[colon + 1:].lstrip()
    return any(value.startswith(t) for t in _PRIVATE_TYPES)


def conversation_cocoons(directory: Union[str, Path], pattern: str = "cocoon_*.json"):
    """The files in `directory` matching `pattern`, minus her encrypted cocoons.

    Every runtime loader and tool that used to call `directory.glob(pattern)` on
    the cocoons folder goes through this instead, so an encrypted cocoon is never
    opened as data, never counted in a total, and never listed by id. Returns a
    list (callers sort it by mtime or name as before).
    """
    d = Path(directory)
    if not d.is_dir():
        return []
    return [p for p in d.glob(pattern) if not is_private_envelope(p)]


def new_cocoon_id(timestamp: Optional[float] = None) -> str:
    """A new cocoon id: ``cocoon_<unix seconds>_<16 random hex digits>``.

    Added 2026-12-16 (action list item 7, Jonathan: "we can use rng to name so we
    minimize naming conflicts"). The old ids were the second plus
    ``randint(1000, 9999)``: about a 1-in-9000 chance per pair of writes in the
    same second, and a clash overwrote the earlier file with mode "w". In
    unified_memory the suffix was md5 of the query, so the same question twice in
    one second REPLACED the first row.

    The random part comes from ``secrets`` (64 bits), so two ids agree only by
    chance of about 1 in 1.8e19 even within one second. The ``cocoon_<seconds>_``
    prefix is kept so ``cocoon_*.json`` globs and name sorting work as before.
    Stock, said plainly: a timestamp plus a random token is the usual recipe; the
    writers also open with mode "x" so even that chance cannot overwrite.
    """
    ts = int(time.time() if timestamp is None else timestamp)
    return f"cocoon_{ts}_{secrets.token_hex(8)}"
