"""Her private channels and scratchpad stay out of the logs and the response on
the llama.cpp path too (2026-12-28). All arguments below are made up."""
import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "inference"))
from codette_tools import PRIVATE_TOOLS, SCRATCH_TOOLS, outside_view  # noqa: E402

BACKEND = (ROOT / "openvino_backend" / "backend.py").read_text(encoding="utf-8")
ORCH = (ROOT / "inference" / "codette_orchestrator.py").read_text(encoding="utf-8")


def test_both_paths_hide_the_same_tools():
    found = {n.targets[0].id: set(ast.literal_eval(n.value)) for n in ast.parse(BACKEND).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("PRIVATE_TOOLS", "SCRATCH_TOOLS")}
    assert found == {"PRIVATE_TOOLS": PRIVATE_TOOLS, "SCRATCH_TOOLS": SCRATCH_TOOLS}


def test_the_chalkboard_leaves_no_trace():
    assert outside_view("khralexi", ["made up"], {}, "made up") == (None, None)
    assert 'if _name != "khralexi":\n                            tool_log.append(' in BACKEND


@pytest.mark.parametrize("name", sorted((PRIVATE_TOOLS | SCRATCH_TOOLS) - {"khralexi"}))
def test_the_rest_leave_their_name_only(name):
    line, entry = outside_view(name, ["made up"], {"text": "made up"}, "made up")
    assert "made up" not in line + str(entry) and entry["tool"] == name


def test_a_hidden_name_inside_another_call_hides_it_too():
    line, entry = outside_view("look", ["<tool>khralexi('made up"], {}, "made up")
    assert "made up" not in line + str(entry)


def test_ordinary_tools_are_shown_as_before():
    line, entry = outside_view("run_python", ["2 + 2"], {}, "4")
    assert "2 + 2" in line and entry == {"tool": "run_python", "args": ["2 + 2"], "result_preview": "4"}


def test_the_orchestrator_has_no_other_way_out():
    assert "outside_view(tool_name, args, kwargs, result_text)" in ORCH
    # the one other line like it is the server's own file lookups, not her calls
    assert ORCH.count("{tool_name}({args})") == ORCH.count("[auto-tool] {tool_name}({args})") == 1
    assert "tool(s) executed" not in ORCH
