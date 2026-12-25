"""What a snippet from run_python or scratch_run runs inside: maths and text, no files, programs or network.

codette_tools reads a snippet before it runs, but it reads names, and the same thing can be reached
by another name: ``o = open``, or the ``os`` that ``random`` imports for itself. So the act is refused
here instead. Python announces every file, program, connection and new module before it opens one (an
"audit event"), whatever name led there, and only the few events named in ``guard`` are let through. A
hook like this cannot be taken out again once it is added.

Python's own documentation says that hooks are no complete sandbox: a fault in Python itself could get
past one. What a snippet can still do is use the processor and memory until the time limit, and see
whether a path exists.

    python -I -S run_guard.py <modules, with commas> <code>
"""
import linecache
import os
import sys

# Nothing can be loaded once the guard is on, so what the allowed modules load only when
# it is needed is loaded first: for strptime, Counter.most_common, very large numbers,
# "\N{...}", the lines shown under an error.
LATER = ("_pylong _sha2 _strptime _suggestions ast copy heapq traceback types typing unicodedata warnings weakref "
         "encodings.cp1252 encodings.idna encodings.punycode encodings.unicode_escape").split()


def guard(event, args):
    if event in {"builtins.id", "compile", "exec", "object.__getattr__", "sys._getframe",
                 "sys._getframemodulename", "sys.excepthook", "time.sleep"}:
        return
    if event == "object.__setattr__" and args[1] != "__code__":   # named tuples need it; __code__ would rewrite this
        return
    while event == "cpython.PyInterpreterState_Clear":
        pass   # Python is about to drop its hooks. Only a way round os._exit() gets this far: hold it until the time limit.
    raise PermissionError(f"{event} is outside run_python")


def run(modules, code):
    for name in modules + LATER:
        try:
            __import__(name)
        except ImportError:
            pass   # not every Python has all of LATER
    linecache.cache["<string>"] = (len(code), None, code.splitlines(True), "<string>")
    sys.addaudithook(guard)
    try:
        exec(compile(code, "<string>", "exec"), {"__name__": "__main__"})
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
    run(sys.argv[1].split(","), sys.argv[2])
