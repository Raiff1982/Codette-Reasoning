"""Her way to ask the person whether she may check the web.

Added 2026-12-16. Jonathan: *"use the phrase use web explicitly with an
option for codette to ask if she can check the web as she needs it"*.

How it works:

- She calls the ``ask_web`` tool with what she wants to look up and, if she
  likes, why. The request is VISIBLE: it is shown under her reply with an
  Allow button. It is not one of her private spaces.
- If the person's next message says yes (or "use web"), the server runs the
  cited web research for what she asked, injects the sources into that turn
  and shows them, as it does for the explicit phrase and the toggle.
- Anything else on the next turn lets the request lapse. One request is kept
  per session; a new ask replaces the old one. Nothing is stored on disk.

What it does NOT do: it does not gate her own ``web_search`` tool. That was
made hers to call on 2026-08-14 (commit cc96cb8, "The web is hers to reach")
and stays so; whether to change that is Jonathan's decision.

Stock parts, said plainly: an in-process dict under a lock, and a short list
of affirmative words. The word list is for reading the *person's* reply, not
hers.
"""

from __future__ import annotations

import re
import threading
import time
from typing import Dict, Optional

MAX_WHAT = 300
MAX_WHY = 300
# A request older than this lapses even if the session stays open.
TTL_SECONDS = 60 * 60

_lock = threading.Lock()
_pending: Dict[str, dict] = {}

# The whole reply has to be a short yes. "yes but not the web" or a long new
# question that happens to start with "ok" is not a grant.
_AFFIRMATIVE = re.compile(
    r"^\s*(?:yes|yeah|yep|yup|sure|ok|okay|go ahead|go for it|please do|"
    r"do it|allowed?|allow it|yes please|please|of course|fine|use (?:the )?web)"
    r"(?:[\s,.!]+(?:you can|go ahead|please|check|look it up|use (?:the )?web|"
    r"go for it|do it|allowed?))*[\s.!]*$",
    re.I,
)
_NEGATIVE = re.compile(r"\b(?:no|not|don'?t|do not|never|without)\b", re.I)


def _key(session_id: str) -> str:
    return str(session_id or "")


def request(session_id: str, what: str, why: str = "") -> dict:
    """Record her request for this session. Raises ValueError on empty ``what``."""
    what = " ".join(str(what or "").split())[:MAX_WHAT]
    why = " ".join(str(why or "").split())[:MAX_WHY]
    if not what:
        raise ValueError("say what you want to look up")
    entry = {"what": what, "why": why, "at": time.time()}
    with _lock:
        _pending[_key(session_id)] = entry
    return dict(entry)


def pending(session_id: str) -> Optional[dict]:
    """Her open request for this session, or None. Expired requests lapse."""
    with _lock:
        entry = _pending.get(_key(session_id))
        if entry and time.time() - entry["at"] > TTL_SECONDS:
            _pending.pop(_key(session_id), None)
            entry = None
        return dict(entry) if entry else None


def consume(session_id: str) -> Optional[dict]:
    """Take the request off the list (granted or lapsed) and return it."""
    with _lock:
        entry = _pending.pop(_key(session_id), None)
    if entry and time.time() - entry["at"] > TTL_SECONDS:
        return None
    return entry


def is_affirmative(reply: str) -> bool:
    """True when the person's whole reply is a short yes."""
    text = str(reply or "").strip()
    if not text or len(text) > 60:
        return False
    if _NEGATIVE.search(text):
        return False
    return bool(_AFFIRMATIVE.match(text))


def resolve_turn(session_id: str, reply: str) -> Optional[dict]:
    """Settle her open request against the person's reply.

    Returns the request when the reply is a short yes ("yes", "go ahead",
    "use web", "yes, use the web"). Any other reply lets it lapse and returns
    None: a longer message with "use web" in it is the person's own explicit
    request and runs for their words, not hers. With no open request, returns
    None and changes nothing.
    """
    entry = pending(session_id)
    if not entry:
        return None
    consume(session_id)
    return entry if is_affirmative(reply) else None


def _reset_for_tests() -> None:
    with _lock:
        _pending.clear()
