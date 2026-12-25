"""What a snippet from run_python or scratch_run runs inside: maths and text, no files, programs or network.

codette_tools reads a snippet before it runs, but it reads names, and the same thing can be reached by
another name: ``o = open``, or the ``os`` that ``random`` imports for itself. So before a snippet starts:

* ``given`` decides what it gets: the allowed modules without what they imported for themselves, and
  nothing that opens a file or fetches an attribute whose name is only text.
* ``take_out`` and ``guard`` decide what is left to reach if something gets past that. Python announces
  opening a file, a program, a connection or a new module before it does it (an "audit event"), and
  only the few events named in ``guard`` are let through. A hook like this cannot be taken out again.
  What can act without announcing it is removed first: ``_imp`` can load a second interpreter that has
  no guard, and ``stat`` looks at a path, which on Windows can be another computer.

The first version of this file had only ``guard``, and could be got round (docs/CHANGELOG_2026-12-25.md).
Python's own documentation says that hooks are no complete sandbox: a fault in Python itself could get
past one. What a snippet can still do is use the processor and memory until the time limit.

    python -I -S -X utf8 run_guard.py <modules, with commas> <names it may not call, with commas> <code>
"""
import builtins
import functools
import linecache
import os
import string
import sys

# Nothing can be loaded once the guard is on, so what the allowed modules load only when
# it is needed is loaded first: for strptime, Counter.most_common, very large numbers,
# "\N{...}", the lines shown under an error.
LATER = ("_pylong _sha2 _strptime _suggestions ast copy heapq tokenize traceback types typing unicodedata warnings weakref "
         "encodings.cp1252 encodings.idna encodings.punycode encodings.unicode_escape").split()

# What still has to work in the modules that take_out empties: text work on paths, and what printing,
# random and import need.
KEPT = {"LCMapStringEx", "_exit", "_path_normpath", "_path_splitroot", "_path_splitroot_ex",
        "_supports_virtual_terminal", "acquire_lock", "fspath", "isatty", "lock_held", "release_lock", "urandom"}

# What goes from modules that otherwise stay: it opens files, sets the computer's clock, crashes Python
# when given a wrong number, or runs an annotation written as text.
ALSO = {"_io": ("FileIO", "_WindowsConsoleIO", "open", "open_code"), "typing": ("ForwardRef",),
        "time": ("clock_settime", "clock_settime_ns", "pthread_getcpuclockid")}


class Outside:
    """Stands in for what a snippet does not get. Calling it, or asking it for anything, says so."""

    def __init__(self, what):
        self._what = what

    def __call__(self, *args, **kwargs):
        raise PermissionError(f"{self._what} is outside run_python")

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        self()

    def __instancecheck__(self, thing):
        return False


def update_wrapper(wrapper, wrapped):
    """functools.update_wrapper without the choice of attributes."""
    return functools.update_wrapper(wrapper, wrapped)


# These read attributes by names given as text, which would get round the check in codette_tools.
INSTEAD = {id(functools.update_wrapper): update_wrapper,
           id(functools.wraps): lambda wrapped: functools.partial(update_wrapper, wrapped=wrapped),
           id(string.Formatter): Outside("string.Formatter")}


def view(module):
    """A module as a snippet gets it: what it offers, not what it imported for itself."""
    seen = type(sys)(module.__name__, module.__doc__)
    for name, value in vars(module).items():
        if isinstance(value, type(sys)):
            part = value.__name__.startswith(module.__name__ + ".") and not name.startswith("_")   # json.decoder
            setattr(seen, name, view(value) if part else Outside(f"{module.__name__}.{name}"))
        elif name == "__all__" or not name.startswith("_"):
            setattr(seen, name, INSTEAD.get(id(value), value))
    return seen


def given(modules, refused):
    """The built-in names a snippet gets, with an import that hands out views."""
    views = {name: view(sys.modules[name]) for name in modules}

    def give(name, globals=None, locals=None, fromlist=(), level=0):
        first, *parts = name.split(".")
        if first not in views:
            # Python's own C code asks here too (strptime, very large numbers), and only needs no error.
            return Outside(name) if name in sys.modules else Outside(f"import {name}")()
        module = found = views[first]
        for part in parts:
            found = vars(found).get(part)
            if not isinstance(found, type(sys)):
                raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return found if fromlist else module

    names = {name: Outside(name) if name in refused else value
             for name, value in vars(builtins).items() if not name.startswith("_")}
    return {**names, "__import__": give, "exit": sys.exit, "quit": sys.exit}


def take_out():
    """Remove from the process what can act without Python announcing it, and what ALSO names."""
    doors = [sys.modules[name] for name in ("_imp", "_winapi", "nt", "posix", "winreg") if name in sys.modules]
    gone = [f for door in doors for name, f in vars(door).items() if type(f) is type(len) and name not in KEPT]
    # Asked for by name, because typing makes ForwardRef only then (Python 3.14). Not every system has all of them.
    also = [getattr(sys.modules[module], name, None) for module, names in ALSO.items() for name in names]
    gone += [f for f in also if f is not None]
    known = {id(f) for f in gone}
    for module in list(sys.modules.values()):
        for name, value in list(vars(module).items()):
            if id(value) in known:
                setattr(module, name, Outside(name))
            elif type(value) is set:   # os.supports_fd and its like hold the functions too
                value.difference_update(gone)


def guard(event, args):
    if event in {"builtins.id", "compile", "exec", "object.__getattr__", "sys._getframe",
                 "sys._getframemodulename", "sys.excepthook", "time.sleep"}:
        return
    if event == "object.__setattr__" and args[1] != "__code__":   # named tuples need it; __code__ would rewrite this
        return
    while event == "cpython.PyInterpreterState_Clear":
        pass   # Python is about to drop its hooks. Only a way round os._exit() gets this far: hold it until the time limit.
    raise PermissionError(f"{event} is outside run_python")


def run(modules, refused, code):
    for name in modules + LATER:
        try:
            __import__(name)
        except ImportError:
            pass   # not every Python has all of LATER
    linecache.cache["<string>"] = (len(code), None, code.splitlines(True), "<string>")
    take_out()
    names = given(modules, refused)
    sys.addaudithook(guard)
    try:
        exec(compile(code, "<string>", "exec"), {"__name__": "__main__", "__builtins__": names})
    except SystemExit as stop:
        if isinstance(stop.code, str):
            print(stop.code, file=sys.stderr)
    except Exception as error:
        error = error.with_traceback(error.__traceback__.tb_next)   # her own lines, not this one
        sys.excepthook(type(error), error, error.__traceback__)
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(0)   # without the usual tidying up, which can run code after Python has dropped its hooks


if __name__ == "__main__":
    run(sys.argv[1].split(","), sys.argv[2].split(","), sys.argv[3])
