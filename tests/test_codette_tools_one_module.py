"""`codette_tools` and `inference.codette_tools` are one module (2026-12-16, N6).

Before: two module objects, so pipeline state the server published never
reached `look`, and `drain_nameless` drained a list the `nameless` tool never
wrote to. Runs in a fresh interpreter, because the test session may already
have imported either name. Checks machinery only: identity of the modules and
a pipeline count; no note of hers is written or read.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r"""
import sys, importlib
sys.path.insert(0, "inference")
first = importlib.import_module(sys.argv[1])
second = importlib.import_module(sys.argv[2])
first.set_pipeline_state({"recalled_memories": 3}, reset=True)
print(first is second, second._PIPELINE.get("recalled_memories"),
      first._NAMELESS is second._NAMELESS)
"""


@pytest.mark.parametrize("a,b", [
    ("inference.codette_tools", "codette_tools"),
    ("codette_tools", "inference.codette_tools"),
])
def test_both_import_names_share_one_module(a, b):
    out = subprocess.run([sys.executable, "-c", SCRIPT, a, b], cwd=ROOT,
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.split()[-3:] == ["True", "3", "True"]
