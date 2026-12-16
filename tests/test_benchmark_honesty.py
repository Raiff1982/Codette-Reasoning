"""The benchmark says what it measured and what actually ran (2026-12-16).

From the 2026-12-15 research audit: the 7-dimension composite rewards style and
coverage, not correctness, and ``use_llm=True`` silently ran template agents.
These tests pin the labels and the strict correctness helper beside it.
"""
import logging
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "benchmarks"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import benchmark_assurance as ba  # noqa: E402
from benchmarks import codette_benchmark_suite as suite  # noqa: E402


def _problem():
    return suite.BenchmarkProblem(
        id="t42", category="reasoning",
        question="What is six times seven?", difficulty="easy",
        expected_dimensions=["analytical"], scoring_criteria={},
        ground_truth_elements=["42"],
    )


def test_composite_is_not_correctness_and_says_so():
    """The fixture that motivated the label: right-and-short loses to wrong-and-long."""
    eng = suite.ScoringEngine()
    right = eng.score("42.", _problem())
    wrong = eng.score(
        "Consider the evidence carefully. Research and data from studies show that, "
        "for example, the product is 43, because multiplication is repeated "
        "addition; specifically, 6 added 7 times gives 43, as measured.",
        _problem())
    assert wrong["factual_grounding"].score > right["factual_grounding"].score
    assert suite.ScoringEngine.SCORE_KIND == "style_coverage_not_correctness"
    assert "not check whether an answer is right" in " ".join(suite.ScoringEngine.__doc__.split())

    # The strict contract gets it the right way round.
    assert ba.score_integer("42.", 42) == {"parsed": True, "correct": True}
    assert ba.score_integer("Answer: 43", 42)["correct"] is False
    assert ba.score_integer("it is 42 I think", 42)["parsed"] is False


def test_use_llm_request_is_recorded_as_template(caplog, monkeypatch):
    # Make the engine imports fail fast, so no store is opened; _init_engines
    # already tolerates each one being unavailable.
    for mod in ("reasoning_forge.forge_engine",
                "reasoning_forge.synthesis_engine_v3",
                "reasoning_forge.cocoon_synthesizer"):
        monkeypatch.setitem(sys.modules, mod, None)
    with caplog.at_level(logging.WARNING):
        r = suite.BenchmarkRunner(use_llm=True, verbose=False)
    assert "not wired" in caplog.text
    assert r.use_llm_requested is True
    assert r.inference_mode == "template"


def test_reports_carry_inference_mode_and_score_kind():
    dims = {d: suite.DimensionScore(dimension=d, score=0.5, evidence=[], penalties=[])
            for d in suite.ScoringEngine.DIMENSION_WEIGHTS}
    score = suite.BenchmarkScore(
        problem_id="t42", condition="SINGLE", dimensions=dims,
        composite=0.5, response_text="42.", response_length=1, latency_ms=1.0)
    rep = suite.ReportGenerator([score], [_problem()],
                                run_info={"use_llm_requested": True})
    meta = rep.generate_json_report()["metadata"]
    assert meta["inference_mode"] == "template"
    assert meta["use_llm_requested"] is True
    assert meta["score_kind"] == "style_coverage_not_correctness"
    md = rep.generate_markdown_report()
    assert "Inference mode: template" in md
    assert "not correctness" in md


@pytest.mark.parametrize("base,cand", [
    ({}, {}),
    ({"a": 0.1}, {"a": 0.2}),                       # fewer than two pairs
    ({"a": 0.1, "b": 0.2}, {"a": 0.1, "c": 0.2}),   # unmatched IDs
    ({"a": 0.1, "b": float("nan")}, {"a": 0.1, "b": 0.2}),
    ({"a": 0.1, "b": True}, {"a": 0.1, "b": 0.2}),  # bool is not a score
    ({"a": 0.1, "b": 1.5}, {"a": 0.1, "b": 0.2}),
])
def test_paired_numeric_rejects_bad_input(base, cand):
    with pytest.raises(ValueError):
        ba.paired_numeric(base, cand)


def test_paired_numeric_sign_test_matches_mcnemar():
    import paired_analysis as pa
    base = {f"q{i}": v for i, v in enumerate([0, 0, 0, 0, 1, 1, 0, 1])}
    cand = {f"q{i}": v for i, v in enumerate([1, 1, 1, 0, 1, 0, 1, 1])}
    out = ba.paired_numeric(base, cand)
    assert (out["improved"], out["regressed"], out["ties"]) == (4, 1, 3)
    assert out["sign_test_exact_p"] == pytest.approx(pa.mcnemar(4, 1))
