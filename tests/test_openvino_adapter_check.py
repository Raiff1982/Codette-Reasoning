import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "openvino_backend"))
from check_adapters_apply import openvino_name, verdict  # noqa: E402


def test_names_are_turned_into_the_ones_openvino_looks_for():
    assert openvino_name("blk.3.attn_q.weight.lora_a") == "base_model.model.model.layers.3.self_attn.q_proj.lora_A.weight"
    assert openvino_name("blk.31.attn_output.weight.lora_b") == "base_model.model.model.layers.31.self_attn.o_proj.lora_B.weight"
    assert openvino_name("something.else") is None


def test_the_verdict_says_ignored_only_when_the_words_are_the_same():
    assert verdict("a", "a", "b").startswith("IGNORED") and "repair works" in verdict("a", "a", "b")
    assert verdict("a", "c", "b").startswith("WORKING")
    assert "Do not rely on it" in verdict("a", "a", "a")
