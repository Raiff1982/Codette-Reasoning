"""run_python and scratch_run: maths and text, no files, programs or network (2026-12-25).

The check before a snippet runs reads names, and the same things could be reached by other names.
Every try here is harmless: the most it could do is make something empty in a temporary folder.
"""
import random
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from inference import codette_tools as T
from inference import run_guard as G

MODULES = sorted(T.SAFE_PYTHON_MODULES)

# What a snippet reached before `given`: the whole process, by way of what random imported for itself.
INSIDE = "import random\nbox = random._os\ninner = box.sys\n"

# The second way on its own: the real modules and built-ins, as if a snippet had got past `given`.
BARE = ("import sys; sys.path.insert(0, sys.argv[1]); import run_guard as G; del sys.path[0]; "
        "G.given = lambda modules, refused: vars(G.builtins); G.run(sys.argv[2].split(','), [], sys.argv[3])")


def bare(code, timeout=30):
    run = subprocess.run([sys.executable, "-I", "-S", "-X", "utf8", "-c", BARE, str(T.RUN_GUARD.parent), ",".join(MODULES), code],
                         stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=timeout)
    return run.stdout + run.stderr


# ── the first way: what a snippet is given ───────────────────────────────────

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
    "f = __builtins__['open']\nf('PATH', 'w')",
    "from json import codecs\nf = codecs.open\nf('PATH', 'w')",
])
def test_the_same_thing_under_another_name_is_refused(tmp_path, code):
    code = "print('before')\n" + code.replace("PATH", (tmp_path / "made").as_posix())
    assert T._validate_python_snippet(code) is None   # the check of names lets it through
    said = T.tool_run_python(code)
    assert not (tmp_path / "made").exists()
    # She keeps what was printed, sees what was refused, and gets the map of what there is.
    assert said.startswith("before") and "is outside run_python" in said and "AVAILABLE right now" in said


@pytest.mark.parametrize("code", [
    "g = (x for x in [1])\nprint('GOT', g.gi_frame)",
    "def h():\n    yield me[0].gi_frame.f_back\nme = []\nme.append(h())\nprint('GOT', next(me[0]))",
    "import json\nmatch json.dumps:\n    case object(__globals__=g):\n        print('GOT', g)",
    "import json\ndef yes(c, o):\n    return True\nM = type('M', (type,), {'__instancecheck__': yes})\n"
    "X = M('X', (), {'__match_args__': ('__globals__',)})\nmatch json.dumps:\n    case X(g):\n        print('GOT', g)",
    "import functools, json\ndef f():\n    return 1\n"
    "functools.update_wrapper(f, json.dumps, assigned=(), updated=('__globals__',))\nprint('GOT', codecs)",
    "import functools, json\ndef f():\n    return 1\n"
    "functools.wraps(json.dumps, assigned=(), updated=('__globals__',))(f)\nprint('GOT', codecs)",
    "import json, string\nprint('GOT', string.Formatter().get_field('0.__globals__', [json.dumps], {}))",
    "import json\ng = getattr\nprint('GOT', g(json.dumps, '__globals__'))",
    "i = __import__\nprint('GOT', i('sys').modules)",
    "import functools, json\ndef f(x):\n    return 1\ns = functools.singledispatch(f)\n"
    "def g(x: \"print('GOT', json.dumps.__globals__) or int\"):\n    return 2\ns.register(g)",
    "from random import *\nprint('GOT', _os)",
])
def test_no_way_from_what_she_is_given_to_what_is_behind_it(code):
    assert "GOT" not in T.tool_run_python(code).replace("print('GOT'", "")


@pytest.mark.skipif(not hasattr(time, "clock_settime"), reason="not on this system")
def test_time_reads_the_clock_and_does_not_set_it():
    said = T.tool_run_python("import time\nprint(time.time() > 0)\ntime.clock_settime(time.CLOCK_MONOTONIC, 0)")   # no clock allows this one
    assert said.startswith("True") and "clock_settime is outside run_python" in said


def test_try_is_refused_in_both_spellings():
    for word in ("except", "except*"):
        assert T._validate_python_snippet(f"try:\n    x = 1\n{word} ValueError:\n    x = 2")


def test_a_module_comes_without_what_it_imported_for_itself():
    for name in MODULES:
        __import__(name)
    names = G.given(MODULES, T.BLOCKED_PYTHON_CALLS)
    assert all(type(names[n]) is G.Outside for n in T.BLOCKED_PYTHON_CALLS - {"__import__"})
    look, seen = [names["__import__"](m) for m in MODULES], 0
    while look:
        module = look.pop()
        assert module is not sys.modules[module.__name__]
        for name, value in vars(module).items():
            seen += 1
            if type(value) is G.Outside:
                continue   # it is named so that asking for it says why, and leads nowhere
            assert not name.startswith("_") or name in {"__all__", "__name__", "__doc__", "__loader__", "__package__", "__spec__"}
            if isinstance(value, types.ModuleType):
                assert value.__name__ == f"{module.__name__}.{name}"   # a part of it, such as json.decoder
                look.append(value)
    assert seen > 400


# ── the second way, on its own: what is left to reach ────────────────────────

# The type of sys.stdout's file: it opens files, and take_out cannot take a type away from the things made with it.
MAKE = INSIDE + "make = type(inner.stdout.buffer.raw)\n"
# An object that acts when it is thrown away, kept somewhere Python empties last of all, after the hooks.
LATE = MAKE + ("import json\ndef last(self, act=make):\n    act('PATH', 'w')\ndef call(self, *a):\n    return None\n"
               "Kept = type('Kept', (), {'__del__': last, '__call__': call})\njson.codecs.register_error('kept', Kept())\n")
# Loads a module that is built into Python, which Python does without announcing it.
LOAD = INSIDE + ("imp = inner.modules['_imp']\nS = type('S', (), {'name': 'gc', 'origin': 'built-in', 'loader': None, 'parent': '',\n"
                 "    'submodule_search_locations': None})\n")


@pytest.mark.parametrize("code", [
    MAKE + "make('PATH', 'w')",
    MAKE + "def no(event, args):\n    return None\ninner.modules['run_guard'].guard.__code__ = no.__code__\nmake('PATH', 'w')",
    INSIDE + "box.mkdir('PATH')",
    INSIDE + "box.open('PATH', box.O_CREAT | box.O_WRONLY)",
    INSIDE + "inner.modules['os'].system('mkdir PATH')",
    "open('PATH', 'w')",
])
def test_nothing_is_left_that_makes_a_file(tmp_path, code):
    said = bare("print('before')\n" + code.replace("PATH", (tmp_path / "made").as_posix()))
    assert not (tmp_path / "made").exists()
    assert said.startswith("before") and "is outside run_python" in said


@pytest.mark.parametrize("event", """open import exec_module os.system os.mkdir os.unsetenv subprocess.Popen socket.connect ctypes.dlopen
    winreg.OpenKey marshal.loads code.__new__ sys.addaudithook sys.settrace sys.remote_exec _thread.start_new_thread
    something.nobody.thought.of""".split())
def test_what_is_not_named_is_refused(event):
    with pytest.raises(PermissionError):
        G.guard(event, ())


@pytest.mark.parametrize("code", [
    LATE, LATE + "raise KeyboardInterrupt", LATE + "inner.stdout.close()", LATE + "box._exit = print",
    MAKE + "def no(*a):\n    return None\ninner.modules['builtins'].PermissionError = no\nmake('PATH', 'w')",
])
def test_the_guard_holds_to_the_very_end(tmp_path, code):
    try:
        bare(code.replace("PATH", (tmp_path / "made").as_posix()), timeout=3)
    except subprocess.TimeoutExpired:
        pass   # held until the time limit
    assert not (tmp_path / "made").exists()


@pytest.mark.parametrize("code", [
    LOAD + "imp.create_builtin(S())",
    LOAD + "inner.modules['_frozen_importlib']._imp.create_builtin(S())",
    LOAD + "inner.modules['_frozen_importlib'].BuiltinImporter.create_module(S())",
    INSIDE + "box.stat('.')",
    INSIDE + "if not inner.modules['os.path'].exists('.'):\n    box.lstat('.')",
    INSIDE + "for f in box.supports_follow_symlinks:\n    f('.')\nbox.access('.', 0)",
])
def test_what_acts_without_being_announced_is_gone(code):
    said = bare("print('before')\n" + code + "\nprint('GOT')")
    assert said.startswith("before\nTraceback") and "is outside run_python" in said


def test_nothing_still_holds_what_was_taken_out():
    count = ("import sys, weakref; sys.path.insert(0, sys.argv[1]); import run_guard as G\n"
             "for name in sys.argv[2].split(',') + G.LATER:\n    try: __import__(name)\n    except ImportError: pass\n"
             "held = {f'{m}.{n}': weakref.ref(f) for m in ('_imp', '_winapi', 'nt', 'posix') if m in sys.modules\n"
             "        for n, f in vars(sys.modules[m]).items() if type(f) is type(len) and n not in G.KEPT}\n"
             "G.take_out()\nprint(len(held) > 100, [n for n, f in held.items() if f() is not None])")
    run = subprocess.run([sys.executable, "-I", "-S", "-c", count, str(T.RUN_GUARD.parent), ",".join(MODULES)],
                         capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "True []", run.stderr


# ── what she keeps ───────────────────────────────────────────────────────────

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
    ("print('\u221a2 \u2248 1.4142, \u03c6 \u2192 \u2713')", "\u221a2 \u2248 1.4142, \u03c6 \u2192 \u2713"),
    ("import collections.abc, json.decoder\nprint(isinstance([], collections.abc.Sequence), json.decoder.JSONDecoder().decode('[1]'))", "True [1]"),
    ("from functools import wraps\ndef twice(f):\n    @wraps(f)\n    def g(x):\n        return 2 * f(x)\n    return g\n"
     "@twice\ndef one(x):\n    'about one'\n    return x\nprint(one(4), one)".replace(", one)", ")"), "8"),
    ("import random\nprint(0 <= random.SystemRandom().random() < 1)", "True"),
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
    if sys.version_info >= (3, 13):   # older ones never show the line, with or without the guard
        assert "    statistics.mean([])" in T.tool_run_python("import statistics\nstatistics.mean([])")


def test_both_ends_agree_on_how_symbols_are_written(monkeypatch):
    """On Windows a snippet that printed a root sign or an arrow failed, and its whole output was lost."""
    kept = {}
    monkeypatch.setattr(T.subprocess, "run", lambda command, **how: kept.update(how, command=command))
    T.tool_run_python("print(1)")
    assert kept["encoding"] == "utf-8" and kept["command"][3:5] == ["-X", "utf8"]


# Read one by one for what they can do without announcing it. If this fails, a compiled module that nobody
# has looked at is within reach of a snippet that got past `given`: look at what it does, then add its name.
LOOKED_AT = set("""
    _abc _ast _bisect _codecs _collections _contextvars _datetime _decimal _functools _heapq _imp _io _json _locale _opcode
    _operator _random _sha2 _sha512 _signal _sre _stat _statistics _string _suggestions _thread _tokenize _types _typing
    _warnings _weakref builtins errno itertools marshal math nt posix sys time unicodedata _winapi winreg""".split())


def test_every_compiled_module_within_reach_has_been_looked_at():
    said = bare(INSIDE + "for name, m in sorted(inner.modules.items()):\n    origin = str(getattr(getattr(m, '__spec__', None), 'origin', ''))\n"
                "    if type(m) is type(random) and origin != 'frozen' and not str(getattr(m, '__file__', '')).endswith('.py'):\n"
                "        print(name)")
    loaded = set(said.split()) - {"__main__"}
    assert {"builtins", "sys", "_io"} < loaded and loaded <= LOOKED_AT
