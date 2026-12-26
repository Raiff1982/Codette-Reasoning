"""The suggested fix, kept apart from Jonathan's engine.py until he decides.

As written, a domain that comes due while another job is running loses that turn. With one worker and voices that take seconds,
a frequent domain can keep taking the free slot, so a rarer one never speaks and no answer is released. Here a missed turn is
kept, one per domain, and the one that has waited longest goes first. That is an ordinary fair queue, a stock pattern; the
specification already lists fair queues as a future control. Nothing about permission, stopping, limits or release changes.
"""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "crce"
EDITS = [
    ("        last_state = State()\n\n",
     "        last_state = State()\n        waiting: dict[str, float] = {}\n\n"),
    ("                    due = sorted(tick.due,key=lambda d:(DOMAINS.index(d)-started)%len(DOMAINS))\n",
     "                    for d in sorted(tick.due,key=lambda d:(DOMAINS.index(d)-started)%len(DOMAINS)):\n"
     "                        if d not in tasks:\n"
     "                            waiting.setdefault(d,now)\n"
     "                    due = sorted(waiting,key=waiting.get)\n"),
    ("                        started += 1\n", "                        started += 1\n                        waiting.pop(domain,None)\n"),
]


def load():
    """The package with the fix, imported as crce_keep_turns. Files in crce/ are not touched."""
    if "crce_keep_turns" in sys.modules:
        return sys.modules["crce_keep_turns"]
    copy = Path(tempfile.mkdtemp(prefix="crce-keep-turns-")) / "crce_keep_turns"
    shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns("__pycache__"))
    text = (copy / "engine.py").read_text(encoding="utf-8")
    for old, new in EDITS:
        assert text.count(old) == 1, "engine.py has changed; check this fix again"
        text = text.replace(old, new)
    (copy / "engine.py").write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("crce_keep_turns", copy / "__init__.py", submodule_search_locations=[str(copy)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["crce_keep_turns"] = module
    spec.loader.exec_module(module)
    return module
