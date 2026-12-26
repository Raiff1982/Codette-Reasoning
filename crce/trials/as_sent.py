"""Jonathan's engine as he first sent it, for comparison with the one in crce/ now.

As sent, a domain that came due while another job was running lost that turn. With one worker and voices that take seconds, a
frequent domain could keep taking the free slot, so a rarer one never spoke and no answer was released. Since 2026-12-26, at his
word, a missed turn is kept, one per domain, and the one that has waited longest goes first: an ordinary fair queue, a stock
pattern the specification lists as a future control. Permission, stopping, limits and release are the same in both.
"""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "crce"
# (as sent, now)
EDITS = [
    ("        last_state = State()\n\n",
     "        last_state = State()\n        waiting: dict[str, float] = {}  # missed turns, one per domain, longest wait first (2026-12-26)\n\n"),
    ("                    due = sorted(tick.due,key=lambda d:(DOMAINS.index(d)-started)%len(DOMAINS))\n",
     "                    for d in sorted(tick.due,key=lambda d:(DOMAINS.index(d)-started)%len(DOMAINS)):\n"
     "                        if d not in tasks:\n"
     "                            waiting.setdefault(d,now)\n"
     "                    due = sorted(waiting,key=waiting.get)\n"),
    ("                        started += 1\n", "                        started += 1\n                        waiting.pop(domain,None)\n"),
]


def load():
    """The package with engine.py as sent (commit 30022e7), imported as crce_as_sent. Files in crce/ are not touched."""
    if "crce_as_sent" in sys.modules:
        return sys.modules["crce_as_sent"]
    copy = Path(tempfile.mkdtemp(prefix="crce-as-sent-")) / "crce_as_sent"
    shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns("__pycache__"))
    text = (copy / "engine.py").read_text(encoding="utf-8")
    for sent, now in EDITS:
        assert text.count(now) == 1, "engine.py has changed again; update this comparison"
        text = text.replace(now, sent)
    (copy / "engine.py").write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("crce_as_sent", copy / "__init__.py", submodule_search_locations=[str(copy)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["crce_as_sent"] = module
    spec.loader.exec_module(module)
    return module
