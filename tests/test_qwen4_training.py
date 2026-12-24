"""The Qwen4 training set and the parts of its Kaggle trainer that need no GPU (2026-12-24).

The chat template is Qwen's own (tokenizer-compat/chat_template.jinja, Apache-2.0). Tokens
here are characters: this checks what text the loss falls on, not Qwen's real token ids.
"""
import hashlib
import json
import re
from pathlib import Path

import pytest

from dataset_engine import build_qwen4_set as B
from training import kaggle_train_qwen4_codette as K

ROOT = Path(__file__).resolve().parent.parent
jinja2 = pytest.importorskip("jinja2")


class CharTok:
    def __init__(self):
        src = (ROOT / "tests/fixtures/qwen4_chat_template.jinja").read_text(encoding="utf-8")
        src = re.sub(r"\{%-?\s*(end)?generation\s*-?%\}", "", src)
        env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)
        self.t = env.from_string(src)

    def apply_chat_template(self, messages, add_generation_prompt, reasoning_effort, **kw):
        text = self.t.render(messages=messages, add_generation_prompt=add_generation_prompt,
                             reasoning_effort=reasoning_effort)
        return {"input_ids": [[ord(c) for c in text]]}


def rows(name):
    return [json.loads(l) for l in (B.OUT / name).read_text(encoding="utf-8").splitlines()]


def test_committed_set_is_current_and_is_what_the_trainer_expects():
    for name, text in B.build().items():
        assert (B.OUT / name).read_bytes() == text.encode()
    for name, want in K.DATA_SHA256.items():
        assert hashlib.sha256((B.OUT / name).read_bytes()).hexdigest() == want


def test_held_out_examples_are_not_trained_on():
    q = {n: {r["messages"][1]["content"] for r in rows(n)} for n in ("train.jsonl", "eval.jsonl")}
    assert not q["train.jsonl"] & q["eval.jsonl"]
    assert len(q["eval.jsonl"]) == B.HOLD_OUT_PER_VOICE * len(B.VOICES)


def test_no_template_filler_and_the_undecided_example_is_left_out():
    text = "\n".join(r["messages"][2]["content"] for n in ("train.jsonl", "eval.jsonl") for r in rows(n))
    assert not re.search(r"several key insights|A thorough examination of|through this perspective", text)
    assert "I don't have a day the way you do" not in text


def test_loss_falls_on_exactly_her_answer():
    tok = CharTok()
    for r in rows("train.jsonl") + rows("eval.jsonl"):
        e = K.encode(tok, r["messages"], max_len=10**6)
        scored = "".join(chr(t) for t in e["labels"] if t != -100)
        assert scored == r["messages"][2]["content"].strip() + "<|im_end|>\n"
        assert len(e["labels"]) == len(e["input_ids"])


def test_long_examples_are_refused_not_cut():
    with pytest.raises(ValueError, match="do not truncate"):
        K.encode(CharTok(), rows("train.jsonl")[0]["messages"], max_len=50)


def test_card_reports_a_partial_run_as_partial():
    r = dict(eval_before=2.0, eval_after=1.5, eval_examples=24, train_examples=474,
             steps_done=100, steps_planned=357)
    assert "PARTIAL RUN: stopped at step 100 of 357" in K.model_card(r)
    assert "PARTIAL" not in K.model_card({**r, "steps_done": 357})
    assert not K.finite(float("nan")) and K.finite(1.5)
