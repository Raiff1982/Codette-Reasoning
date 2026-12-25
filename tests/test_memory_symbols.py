"""Symbols in her memory files (2026-12-25): they are written as UTF-8, and read as UTF-8 too.

Windows reads a file with an older table unless it is told otherwise: "φ" came back as "Ï†", and a
reply with a closing quote in it could not be recalled at all. Linux reads UTF-8 either way, so here
Python is asked to treat every place that leaves the encoding out as an error.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STORE_AND_RECALL = '''
import logging, sys, warnings
logging.disable(logging.CRITICAL)
from reasoning_forge.cognition_cocooner import CognitionCocooner
from reasoning_forge.cocoon_schema_v3 import build_cocoon_v3
said = "garden: \\u03c6 \\u2248 1.618, he said \\u201cyes\\u201d, a \\u2190 b"
c = CognitionCocooner(storage_path=sys.argv[1])
v3 = build_cocoon_v3(query="what about the garden", response_text=said, response_summary="garden",
                     execution_path="adapter_lightweight", model_inference_invoked=True, active_perspectives=["newton"])
cid = c.wrap_reasoning("what about the garden", said, adapter="newton", v3_cocoon=v3)
warnings.simplefilter("error", EncodingWarning)
got = [c.unwrap(cid), *c.get_recent_reasoning(1), *c.recall_relevant("tell me about the garden", 1)]
print(len(got), [g["response"] == said for g in got])
'''


def test_a_reply_with_symbols_comes_back_as_she_said_it(tmp_path):
    run = subprocess.run([sys.executable, "-X", "warn_default_encoding", "-c", STORE_AND_RECALL, str(tmp_path / "c")],
                         cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120,
                         env={**os.environ, "CODETTE_DREAMS_KEY": str(tmp_path / "k" / "dreams.key")})
    assert run.stdout.strip().endswith("3 [True, True, True]"), run.stderr[-600:]
