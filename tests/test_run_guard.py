"""run_python and scratch_run: maths and text, no files, programs or network (2026-12-25).

The check before a snippet runs reads names, and the same things could be reached by other names.
Every try here is harmless: the most it could do is make something empty in a temporary folder.
"""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from inference import codette_tools as T

INSIDE = "import random\nbox = random._os\ninner = box.sys\n"
# An object that acts when it is thrown away, kept somewhere Python empties last of all, after the hooks.
LATE = INSIDE + ("import json\ndef last(self, act=box.mkdir):\n    act('PATH')\ndef call(self, *a):\n    return None\n"
              "Kept = type('Kept', (), {'__del__': last, '__call__': call})\njson.codecs.register_error('kept', Kept())\n")


@pytest.mark.parametrize("code", [
    "o = open\no('PATH', 'w')",
    "list(map(open, ['PATH'], ['w']))",
    "e = exec\ne(\"open('PATH', 'w')\")",
    "import random\nrandom._os.system('mkdir PATH')",
    "from random import _os\n_os.mkdir('PATH')",
    "import json\nf = json.codecs.open\nf('PATH', 'w')",
    "import string\nstring.Formatter().get_field('0.__self__.open', [print], {})[0]('PATH', 'w')",
    "i = __import__\ni('subprocess').run(['mkdir', 'PATH'])",
    "i = __import__\nprint(i('_socket'))",
    "i = input\ni()",
    INSIDE + "f = box.open\nf('PATH', box.O_CREAT | box.O_WRONLY)",
])
def test_the_same_thing_under_another_name_is_refused(tmp_path, code):
    code = "print('before')\n" + code.replace("PATH", (tmp_path / "made").as_posix())
    assert T._validate_python_snippet(code) is None   # the check of names lets it through
    said = T.tool_run_python(code)
    assert not (tmp_path / "made").exists()
    # She keeps what was printed, sees what was refused, and gets the map of what there is.
    assert said.startswith("before") and "is outside run_python" in said and "AVAILABLE right now" in said


@pytest.mark.parametrize("code", [
    INSIDE + "def no(event, args):\n    return None\nput, get = setattr, getattr\n"
             "put(inner.modules['__main__'].guard, '__code__', get(no, '__code__'))\nbox.mkdir('PATH')",
    INSIDE + "def no(*a):\n    return None\ninner.modules['builtins'].PermissionError = no\nbox.mkdir('PATH')",
    LATE,
    LATE + "raise KeyboardInterrupt",
    LATE + "inner.stdout.close()",
    LATE + "box._exit = print",
])
def test_the_guard_cannot_be_taken_off(tmp_path, monkeypatch, code):
    monkeypatch.setattr(T, "PYTHON_TIMEOUT", 3)
    code = code.replace("PATH", (tmp_path / "made").as_posix())
    assert T._validate_python_snippet(code) is None
    T.tool_run_python(code)
    assert not (tmp_path / "made").exists()


@pytest.mark.parametrize("code, printed", [
    ("\n".join(f"import {m}" for m in sorted(T.SAFE_PYTHON_MODULES)) + "\nprint('all')", "all"),
    ("from collections import namedtuple\nP = namedtuple('P', 'x y', defaults=[0])\nprint(P(1)._replace(x=3))", "P(x=3, y=0)"),
    ("from collections import Counter\nprint(Counter('mississippi').most_common(2))", "[('i', 4), ('s', 4)]"),
    ("from datetime import datetime\nprint(datetime.strptime('2026-12-25', '%Y-%m-%d').weekday())", "4"),
    ("a, b = 3**60000, 7**20000\nprint(a // b * b + a % b == a)", "True"),
    ("from functools import singledispatch\n@singledispatch\ndef f(x):\n    return 'any'\n@f.register\ndef g(x: int):\n"
     "    return 'int'\nprint(f(1), f('a'))", "int any"),
    ("import random\nrandom.seed('codette')\nprint(random.random())", str(random.Random("codette").random())),
    ("print(ord('\\N{GREEK SMALL LETTER PHI}'), '\\xe9.com'.encode('idna'), '\\xe9'.encode('cp1252'))", r"966 b'xn--9ca.com' b'\xe9'"),
    ("input = [3, 1, 2]\nif __name__ == '__main__':\n    print(sorted(input))", "[1, 2, 3]"),
    ("print(1)\nraise SystemExit('enough')", "1\n\nSTDERR: enough"),
    ("x = 1", "(no output)"),
])
def test_ordinary_use_is_as_it_was(code, printed):
    assert T.tool_run_python(code) == printed


def test_an_error_shows_her_own_lines_and_not_the_guards():
    said = T.tool_run_python("def half(x):\n    return x / 0\nprint('before')\nhalf(3)")
    assert said.startswith("before") and "line 2, in half" in said and said.endswith("ZeroDivisionError: division by zero")
    assert "run_guard" not in said and "AVAILABLE" not in said
