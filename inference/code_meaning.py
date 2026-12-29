"""Finding the place in her code that means what was asked, not only what shares its words.

Used by code_search.py when the exact phrase is nowhere (2026-12-28). It compares
the question with what each file, class and function says it is for (its name and
the start of its docstring), using the small sentence model the safety check
already loads (reasoning_forge/care_meaning.py). No model, no meaning search: the
word search stands alone.

Only .py files in the folders that make up her running code are read. The result is
kept in reasoning_forge/.logs/ (not in git), keyed by the text itself, so after the
first time only changed places are read again. Nothing she writes is ever included.
"""
import ast
import hashlib
import threading
import time
from pathlib import Path

import numpy as np

FOLDERS = ("inference", "reasoning_forge", "openvino_backend", "consciousness", "ethics", "memory_systems")
_lock, _vectors, _thread = threading.Lock(), {}, None


def places(root):
    """(file, line, name, text) for every file, class and function that says what it is for."""
    out = []
    for folder in FOLDERS:
        for f in sorted((Path(root) / folder).glob("*.py")):
            try:
                tree = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
            except (SyntaxError, ValueError, OSError):
                continue
            rel, stem = f"{folder}/{f.name}", f.stem.replace("_", " ")
            out.append((rel, 1, "(the file as a whole)",
                        f"{stem}. " + " ".join((ast.get_docstring(tree) or "").split())[:300]))
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    doc = " ".join((ast.get_docstring(n) or "").split())[:200]
                    if doc:
                        out.append((rel, n.lineno, n.name, f"{stem}: {n.name.replace('_', ' ')}. {doc}"))
    return out


def _key(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _read_in(encode, texts, store):
    try:
        for i in range(0, len(texts), 8):
            part = texts[i:i + 8]        # small, so a safety check never waits long behind it
            got = np.asarray(encode(part), dtype=np.float32)
            with _lock:
                _vectors.update(zip(map(_key, part), got))
        with _lock:
            keys, vecs = list(_vectors), np.stack(list(_vectors.values()))
        store.parent.mkdir(parents=True, exist_ok=True)
        tmp = store.with_name(store.stem + ".tmp.npz")
        np.savez_compressed(tmp, keys=np.array(keys), vecs=vecs)
        tmp.replace(store)
    except Exception as e:          # a search helper must never reach a chat turn
        print(f"  [CODE-MEANING] stopped: {type(e).__name__}: {str(e)[:100]}", flush=True)


def nearest(question, root, encode, *, limit=6, wait=6.0, store=None):
    """([(file, line, name, closeness)], complete). One place per file, closest first."""
    global _thread
    store = Path(store) if store else Path(root) / "reasoning_forge" / ".logs" / "code_meaning.npz"
    here = places(root)
    if not here:
        return [], True
    if not _vectors and store.exists():
        try:
            with np.load(store) as z:
                _vectors.update(zip(z["keys"].tolist(), z["vecs"]))
        except Exception:
            pass                    # unreadable: it is only a copy, so read the code again
    todo = [t for t in dict.fromkeys(p[3] for p in here) if _key(t) not in _vectors]
    if todo and not (_thread and _thread.is_alive()):
        _thread = threading.Thread(target=_read_in, args=(encode, todo, store), daemon=True)
        _thread.start()
    if todo:
        _thread.join(wait)
    with _lock:
        ready = [(p, _vectors[_key(p[3])]) for p in here if _key(p[3]) in _vectors]
    if not ready:
        return [], False
    score = np.stack([v for _, v in ready]) @ np.asarray(encode([question]), dtype=np.float32)[0]
    out, seen = [], set()
    for i in np.argsort(-score):
        rel, line, name, _ = ready[i][0]
        if rel not in seen:
            seen.add(rel)
            out.append((rel, line, name, float(score[i])))
        if len(out) == limit:
            break
    return out, len(ready) == len(here)
