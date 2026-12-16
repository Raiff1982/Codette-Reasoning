"""Regime-check benchmark and her physics_check tool (2026-12-16).

The expected answers are recomputed from experiments/double_well_pi_pulse
(needs scipy; skipped without it). Nothing is written to the repository.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks"))
sys.path.insert(0, str(ROOT / "inference"))

import regime_check_benchmark as rcb  # noqa: E402


def test_question_set_is_balanced_enough_to_catch_always_yes():
    doc = rcb.load()
    exp = [i["expected"] for i in doc["items"]]
    assert set(exp) == {0, 1}
    always_yes = rcb.score({i["id"]: "1" for i in doc["items"]}, doc)
    assert always_yes["accuracy"] == always_yes["always_yes_accuracy"] < 1.0


def test_expected_answers_have_a_margin_from_the_line():
    for i in rcb.load()["items"]:
        assert abs(i["P1_computed"] - 0.90) > 0.04, i["id"]


def test_scoring_contract():
    doc = rcb.load()
    ids = [i["id"] for i in doc["items"]]
    right = {i["id"]: str(i["expected"]) for i in doc["items"]}
    assert rcb.score(right, doc)["accuracy"] == 1.0
    wordy = {k: f"I think the answer is {v}" for k, v in right.items()}
    r = rcb.score(wordy, doc)
    assert r["parsed"] == 0 and r["correct"] == 0
    r = rcb.score({ids[0]: "Answer: " + right[ids[0]]}, doc)
    assert r["answered"] == 1 and r["correct"] == 1
    assert r["score_kind"] == "correctness"


def test_prompt_carries_the_calibration_and_the_contract():
    item = rcb.load()["items"][1]
    p = rcb.prompt_for(item)
    assert "pi / (|mu_01| sigma sqrt(2 pi))" in p
    assert "Reply with only 1 for yes or 0 for no." in p
    assert str(item["sigma_t"]) in p


@pytest.fixture(scope="module")
def pulse():
    pytest.importorskip("scipy")
    sys.path.insert(0, str(ROOT / "experiments" / "double_well_pi_pulse"))
    import pulse as P
    return P


def test_expected_answers_recompute(pulse):
    for i in rcb.load()["items"]:
        r = pulse.fast_check(i["sigma_t"], i["eps"])
        assert r["P1"] == pytest.approx(i["P1_computed"], abs=1e-3), i["id"]
        assert int(r["P1"] >= 0.90) == i["expected"], i["id"]


def test_original_result_reproduced(pulse):
    r = pulse.fast_check(3.0, 0.005)
    assert r["P1"] == pytest.approx(0.464, abs=0.002)        # full grid: 0.4652
    assert r["regime"]["calibration_trusted"] is False


def test_physics_check_tool_registered_and_visible():
    import codette_tools as T
    spec = T.ToolRegistry().tools["physics_check"]
    assert "Visible" in spec["description"]
    assert "physics_check" not in T.FREE_ROUND_TOOLS          # it computes outside her state


@pytest.mark.parametrize("bad", [("x",), (0.1,), (500,), (10, 0.5), (10, "no")])
def test_physics_check_refuses_bad_input_without_running(bad, monkeypatch):
    import codette_tools as T
    monkeypatch.setattr(T.subprocess, "run", lambda *a, **k: pytest.fail("ran"))
    out = T.tool_physics_check(*bad)
    assert "Nothing was computed" in out or "needs numbers" in out


def test_physics_check_computes(pulse):
    import codette_tools as T
    out = T.tool_physics_check(3.0)
    assert out.startswith("Computed")
    assert "P1 = 0.46" in out and "assumptions met: no" in out


def test_server_mode_records_tools(monkeypatch, tmp_path, capsys):
    doc = rcb.load()
    def fake(url, prompt, timeout=0):
        used = [{"tool": "physics_check"}] if "sigma = 3.0" in prompt else []
        return {"response": "0", "tools_used": used}
    monkeypatch.setattr(rcb, "ask_server", fake)
    out = tmp_path / "r.json"
    rcb.main(["--server", "http://127.0.0.1:1", "--out", str(out)])
    r = json.loads(out.read_text())
    assert r["computed_with_physics_check"] == sum(i["sigma_t"] == 3.0 for i in doc["items"])
    assert r["correct"] == sum(i["expected"] == 0 for i in doc["items"])
