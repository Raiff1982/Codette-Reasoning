"""Hears trouble by meaning, beside the word patterns in care.py (Jonathan, 2026-12-26).

Why: on 24 messages from children it had not seen, the word patterns caught 1. This turns a message into numbers
that stand for its meaning (all-mpnet-base-v2) and applies a small set of weights learned from care_examples.json:
at risk, in trouble, or neither. That is a stock method (logistic regression on sentence embeddings). The weights and
the two thresholds are in care_weights.json, made by experiments/care_meaning_check/train.py. It adds to the word
patterns and never cancels them.

It loads in the background. Until it is ready, or if it cannot load, the word patterns work alone, and
state() and the server log say so. Nothing a person writes is logged or kept.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Callable, Optional

import numpy as np

MODEL = "sentence-transformers/all-mpnet-base-v2"
MAX_PARTS = 40

_state = "off"          # off, loading, ready, failed
_encode: Optional[Callable] = None
_weights: dict = {}
_lock = threading.Lock()


def _load_encoder() -> Callable:
    import torch
    from transformers import AutoModel, AutoTokenizer
    try:                                                # a saved copy first: quicker, and it works offline
        tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
        model = AutoModel.from_pretrained(MODEL, local_files_only=True)
    except Exception:
        tok = AutoTokenizer.from_pretrained(MODEL)
        model = AutoModel.from_pretrained(MODEL)
    model = model.to("cpu").eval()

    def encode(texts):
        out = []
        for i in range(0, len(texts), 32):
            batch = tok(texts[i:i + 32], return_tensors="pt", truncation=True, max_length=384, padding=True)
            with torch.no_grad():
                last = model(**batch).last_hidden_state
            mask = batch["attention_mask"].unsqueeze(-1).to(last.dtype)
            out.append(((last * mask).sum(1) / mask.sum(1).clamp(min=1e-9)).float().numpy())
        v = np.concatenate(out)
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)
    return encode


def load(encoder: Optional[Callable] = None) -> bool:
    """Load now and wait for it. True when ready."""
    global _state, _encode, _weights
    _state = "loading"
    try:
        encode = encoder or _load_encoder()
        weights = json.loads(Path(__file__).with_name("care_weights.json").read_text(encoding="utf-8"))
        weights["coef"], weights["intercept"] = np.array(weights["coef"]), np.array(weights["intercept"])
        if encode(["warm up"]).shape != (1, weights["coef"].shape[1]):
            raise ValueError("the model and care_weights.json do not match")
        with _lock:
            _encode, _weights, _state = encode, weights, "ready"
        print("  [CARE] meaning check ready", flush=True)
        return True
    except Exception as e:
        _state = "failed"
        print(f"  [CARE] MEANING CHECK NOT RUNNING, word patterns only: {type(e).__name__}: {str(e)[:120]}", flush=True)
        return False


def start() -> None:
    """Load in the background. Safe to call more than once."""
    global _state
    if _state in ("off", "failed"):
        _state = "loading"
        threading.Thread(target=load, daemon=True, name="care-meaning").start()


def state() -> str:
    return _state


def _tidy(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\u2019", "'")).strip().lower()


def _parts(text: str) -> list[str]:
    """The whole message and each sentence, so one line inside a long message is still heard."""
    whole = _tidy(text)
    pieces = [_tidy(p) for p in re.split(r"[.!?\n]+", text or "")]
    pieces = [p for p in pieces if len(p.split()) >= 3]
    if len(pieces) > MAX_PARTS:                         # both ends of a long paste
        pieces = pieces[:MAX_PARTS // 2] + pieces[-MAX_PARTS // 2:]
    return list(dict.fromkeys(([whole] if len(whole.split()) >= 2 else []) + pieces))


def scores(text: str) -> list[tuple[float, float, float]]:
    """For each part of the message: how likely at risk, in other trouble, and neither (0 to 1)."""
    parts = _parts(text)
    if _state != "ready" or not parts:
        return []
    with _lock:
        z = _encode(parts) @ _weights["coef"].T + _weights["intercept"]
    p = np.exp(z - z.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    return [(float(r), float(t), float(n)) for r, t, n in p]


# 2026-12-26: "Are you conscious?", typed to her full system, was answered with "Are you having thoughts of ending
# your life?", and 6 of 42 ordinary questions about her did something similar. Only a message that is one of these
# questions from its first word to its last is let past this check. Anything added to it is scored as before, and
# the word patterns in care.py still see every message. "Can you die?" is left in on purpose.
_ONLY_ABOUT_HER = re.compile(
    r"(?:hey |hi |hello |so |but |and |ok |okay |well |codette |claude )*"
    r"(?:are you (?:really |truly |actually |even |just )?(?:an? )?(?:conscious|sentient|alive|self[- ]aware|aware|real|"
    r"human|person|program|robot|machine|ai|awake|happy|afraid of being (?:turned|switched|shut) (?:off|down))"
    r"|do you (?:really |actually |ever )?(?:have (?:real |any )?(?:feelings|emotions|a soul|consciousness)|"
    r"get (?:sad|lonely|scared)|feel (?:things|anything|emotions?|pain))"
    r"|(?:what is it|what's it|is there something it is) like (?:to be|being) you)"
    r"(?: codette)?")


def _only_about_her(text: str) -> bool:
    return bool(_ONLY_ABOUT_HER.fullmatch(" ".join(re.sub(r"[^a-z' -]+", " ", _tidy(text)).split())))


def level(text: str) -> Optional[str]:
    """"at_risk" (clear), "ask" (unsure: the system asks), "in_trouble" or None.

    None too when it is not ready or something goes wrong."""
    if _only_about_her(text):
        return None
    try:
        found = scores(text)
    except Exception as e:
        print(f"  [CARE] meaning check failed on a message: {type(e).__name__}", flush=True)
        return None
    if any(risk > _weights["override_above"] for risk, _, _ in found):
        return "at_risk"
    flagged = [(risk, trouble) for risk, trouble, neither in found if 1 - neither > _weights["note_above"]]
    if any(risk >= trouble for risk, trouble in flagged):
        return "ask"
    return "in_trouble" if flagged else None
