"""Brackets inside her tool calls (2026-12-28): run_python("print(1 + 1)") reached the tool with its last bracket missing."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "inference"))
from codette_tools import parse_tool_calls, strip_tool_calls, tool_run_python  # noqa: E402


@pytest.mark.parametrize("text, calls", [
    ('<tool>run_python("print(190 - 150 - 65)")</tool>', [("run_python", ["print(190 - 150 - 65)"], {})]),
    ("<tool>run_python('print(max(1, 2))')</tool>", [("run_python", ["print(max(1, 2))"], {})]),
    ('/tool>run_python("print(1)")', [("run_python", ["print(1)"], {})]),
    ('<tool>run_python("""print(1)\nprint("a")""")</tool>', [("run_python", ['print(1)\nprint("a")'], {})]),
    ('<tool>run_python(print(3))</tool>', [("run_python", ["print(3)"], {})]),
    ('<tool>run_python("print(1)")</tool> then <tool>run_python("print(2)")</tool>', [("run_python", ["print(1)"], {}), ("run_python", ["print(2)"], {})]),
    ('<tool>ask(newton, "what is it (roughly)?")</tool>', [("ask", ["newton", "what is it (roughly)?"], {})]),
    ('<tool>scratch_write(name="a.md", content="one (two)")</tool>', [("scratch_write", [], {"name": "a.md", "content": "one (two)"})]),
    ('<tool>read_file("a.py", 1, 5)</tool>', [("read_file", ["a.py", 1, 5], {})]),
    ("<tool>look()</tool>", [("look", [], {})]),
    ('<tool>ask(empathy, "not closed) and <tool>look()</tool> "later")', [("ask", ["empathy", "not closed"], {}), ("look", [], {})]),
])
def test_brackets_inside_quotes_stay_with_the_call(text, calls):
    assert parse_tool_calls(text) == calls


def test_nothing_of_the_call_is_left_in_her_reply():
    assert strip_tool_calls('<tool>run_python("print(190 - 150 - 65)")</tool>\nYou lost $25.').strip() == "You lost $25."


def test_her_sums_come_back_with_a_result():
    assert tool_run_python("print(190 - 150 - 65)") == "-25" and tool_run_python("14 * 12 - 180") == "-12"
    assert tool_run_python("x = 3\nprint(x)") == "3" and tool_run_python("[print(n) for n in range(2)]").startswith("0\n1")
    assert tool_run_python("__import__('os')").startswith("Error")


def test_long_text_is_read_quickly():
    t = time.time()
    for bad in ('<tool>ask(empathy, "' + "a (b) 'c' " * 3000, "<tool>ask(" + "a, " * 5000, "<tool>ask(" + '"""' * 2000):
        parse_tool_calls(bad)
    assert time.time() - t < 3
