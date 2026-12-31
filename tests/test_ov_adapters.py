"""The voices take effect on OpenVINO (confirmed ignored on Jonathan's computer, 2026-12-31)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "openvino_backend"), str(ROOT / "adapters")]
import ov_adapters as oa  # noqa: E402
from convert_peft_to_gguf import to_llama_cpp_order  # noqa: E402

Q = "base_model.model.model.layers.0.self_attn.q_proj.lora_B.weight"
BACKEND = (ROOT / "openvino_backend" / "backend.py").read_text(encoding="utf-8")


def test_the_row_order_is_undone_exactly():
    for proj, rows in (("q_proj", 4096), ("k_proj", 1024)):
        name, x = Q.replace("q_proj", proj), np.arange(rows * 2, dtype=np.float32).reshape(rows, 2)
        assert (oa.back_to_trained_order(name, to_llama_cpp_order(name, x)) == x).all()
        assert not (to_llama_cpp_order(name, x) == x).all()
    v = np.ones((4, 2))
    assert oa.back_to_trained_order(Q.replace("q_proj", "v_proj"), v) is v


def _installed(tmp_path, scrambled):
    st = pytest.importorskip("safetensors.numpy")
    x = np.random.default_rng(0).normal(size=(4096, 16)).astype(np.float16)
    f = tmp_path / "newton-behavioral-lora.safetensors"
    st.save_file({"blk.0.attn_q.weight.lora_a": np.ones((16, 4096), np.float16),
                  "blk.0.attn_q.weight.lora_b": np.ascontiguousarray(to_llama_cpp_order(Q, x) if scrambled else x)}, str(f))
    return st, x, f


@pytest.mark.parametrize("scrambled", [False, True])
def test_a_known_adapter_ends_up_named_and_in_trained_order(tmp_path, monkeypatch, scrambled):
    import hashlib
    st, x, f = _installed(tmp_path, scrambled)
    h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:16]
    (tmp_path / "adapter_fingerprints.json").write_text(json.dumps(
        {"as_trained": {h(x): "v4/newton"}, "llama_cpp_order": {h(to_llama_cpp_order(Q, x)): "v4/newton"}}))
    monkeypatch.setattr(oa, "HERE", tmp_path)
    monkeypatch.setattr(oa, "READY", tmp_path / "ready")
    before = f.read_bytes()
    out, strength, says = oa.prepare(f)
    assert strength == 2.0 and (st.load_file(str(out))[Q] == x).all() and says.startswith("v4/newton")
    assert ("put back" in says) == scrambled and f.read_bytes() == before


def test_an_unknown_adapter_is_used_and_says_so(tmp_path, monkeypatch):
    _, _, f = _installed(tmp_path, False)
    monkeypatch.setattr(oa, "READY", tmp_path / "ready")
    assert "NOT RECOGNISED" in oa.prepare(f)[2]


def test_a_bfloat16_file_saved_as_trained_is_read(tmp_path, monkeypatch):
    import struct
    pytest.importorskip("safetensors.numpy")
    x = np.array([[1.0, -2.5], [0.125, 3.0]], np.float32)
    raw = (x.view(np.uint32) >> 16).astype(np.uint16).tobytes()
    a = Q.replace("lora_B", "lora_A")
    head = json.dumps({a: {"dtype": "BF16", "shape": [2, 2], "data_offsets": [0, 8]},
                       Q.replace("q_proj", "v_proj"): {"dtype": "BF16", "shape": [2, 2], "data_offsets": [8, 16]}}).encode()
    f = tmp_path / "newton-star-behavioral-lora.safetensors"
    f.write_bytes(struct.pack("<Q", len(head)) + head + raw + raw)
    monkeypatch.setattr(oa, "READY", tmp_path / "ready")
    out, strength, says = oa.prepare(f)
    assert (oa.read(out)[a] == x).all() and strength == 16.0 and "saved as it was trained" in says


def test_the_backend_registers_a_voice_and_never_builds_a_request_without_saying_which():
    assert "self._voices.load(MODEL_DIR, device)" in BACKEND
    assert BACKEND.count("GenerationConfig()") == 3
    assert BACKEND.count("self._voices.config(") == 4       # shim: none; single: none, then one; blend


def test_the_fingerprints_cover_every_voice():
    known = json.loads((ROOT / "openvino_backend" / "adapter_fingerprints.json").read_text(encoding="utf-8"))
    names = set(known["as_trained"].values())
    assert names == set(known["llama_cpp_order"].values())
    for v in ("newton", "davinci", "empathy", "philosophy", "quantum", "consciousness", "multi_perspective", "systems_architecture"):
        assert f"codette-adapters-v4/{v}" in names
