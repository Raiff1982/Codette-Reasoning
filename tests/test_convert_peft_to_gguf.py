"""The converter must put q and k in llama.cpp's row order. It once did not, and nothing complained: the file loads either way."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "adapters"))
from convert_peft_to_gguf import to_llama_cpp_order  # noqa: E402

NAME = "base_model.model.model.layers.0.self_attn.{}.lora_{}.weight"


@pytest.mark.parametrize("proj, heads, rows", [("q_proj", 32, 4096), ("k_proj", 8, 1024)])
def test_rows_go_where_llama_cpp_expects_them(proj, heads, rows):
    got = to_llama_cpp_order(NAME.format(proj, "B"), np.arange(rows)[:, None])[:, 0]
    size = rows // heads                          # within each head: first half and second half, interleaved
    want = [h * size + half * size // 2 + i for h in range(heads) for i in range(size // 2) for half in (0, 1)]
    assert got.tolist() == want


def test_everything_else_is_left_alone():
    for proj, ab in (("q_proj", "A"), ("k_proj", "A"), ("v_proj", "B"), ("o_proj", "B")):
        x = np.random.default_rng(0).random((16, 4))
        assert to_llama_cpp_order(NAME.format(proj, ab), x) is x


def test_another_model_is_refused_instead_of_scrambled():
    with pytest.raises(ValueError):
        to_llama_cpp_order(NAME.format("q_proj", "B"), np.zeros((2048, 16)))


def test_no_converter_here_writes_a_gguf_without_the_reorder():
    """Two scripts had their own copy of the same mistake."""
    root = Path(__file__).resolve().parent.parent
    writers = [p for d in ("adapters", "training", "tools", "scripts", "openvino_backend") for p in (root / d).rglob("*.py")
               if "add_tensor(" in p.read_text(encoding="utf-8", errors="replace")]
    assert len(writers) >= 2
    assert not [str(p) for p in writers if "to_llama_cpp_order(peft_name" not in p.read_text(encoding="utf-8", errors="replace")]
