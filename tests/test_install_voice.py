import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "training"), str(ROOT / "inference"), str(ROOT / "benchmarks" / "fact_card")]
import install_voice as v  # noqa: E402


def test_the_old_voice_is_kept_and_comes_back(tmp_path):
    live, before = v.places(tmp_path, "consciousness", "v4d")["OpenVINO"]
    live.parent.mkdir()
    live.write_text("july")
    new = tmp_path / "new"
    for text in ("v4d", "v4d again"):               # a second run must not overwrite the copy of july
        new.write_text(text)
        v.put_in(new, live, before)
        assert live.read_text() == text and before.read_text() == "july"
    assert v.undo(tmp_path, "consciousness", "v4d") == ["OpenVINO"] and live.read_text() == "july"
    assert v.undo(tmp_path, "newton", "v4d") == []


def test_the_backend_does_not_pick_up_the_copy():
    text = (ROOT / "openvino_backend" / "backend.py").read_text(encoding="utf-8")
    assert 'f"{name}-behavioral-lora.safetensors"' in text


def test_the_card_is_the_tested_one_and_can_be_left_out(monkeypatch):
    import codette_shared
    import fact_card
    assert codette_shared.FACT_CARD == fact_card.CARD
    assert codette_shared.ADAPTER_PROMPTS["consciousness"].endswith(fact_card.CARD)
    assert sum(fact_card.CARD in p for p in codette_shared.ADAPTER_PROMPTS.values()) == 1
    monkeypatch.setenv("CODETTE_FACT_CARD", "0")
    spec = importlib.util.spec_from_file_location("shared_without_card", codette_shared.__file__)
    other = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(other)
    assert "FACTS ABOUT YOU" not in other.ADAPTER_PROMPTS["consciousness"]
