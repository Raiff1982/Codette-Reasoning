"""Spiderweb fixes from the 2026-12-15 research audit (action list item 8).

Fixtures are the audit's own probes, reproduced on this code before the change:
three opposed angles, four unit tensions, the (100, -100, 0, 0, 0) belief, an
isolated origin, and window=1.
"""
import math

import pytest

np = pytest.importorskip("numpy")

from reasoning_forge import quantum_spiderweb as qs
from reasoning_forge import perspective_web as pw


def _three_opposed(mod):
    web = mod.QuantumSpiderweb()
    for k in range(3):
        a = 2 * math.pi * k / 3
        web.add_node(f"n{k}", mod.NodeState(psi=math.cos(a), phi=math.sin(a)))
    return web


def test_fallback_coherence_matches_numpy(monkeypatch):
    with_np = _three_opposed(qs)._compute_phase_coherence_readonly()
    monkeypatch.setattr(qs, "HAS_NUMPY", False)
    web = _three_opposed(qs)
    assert web._compute_phase_coherence_readonly() == pytest.approx(with_np, abs=1e-4)
    assert web.phase_coherence() == pytest.approx(with_np, abs=1e-4)
    assert with_np == pytest.approx(0.0, abs=1e-3)  # three evenly spread: they cancel


def test_fallback_glyph_matches_numpy(monkeypatch):
    def glyph():
        web = qs.QuantumSpiderweb()
        web.add_node("a")
        web.nodes["a"].tension_history.extend([1.0, 1.0, 1.0, 1.0])
        return web.form_glyph("a")

    with_np = glyph()
    monkeypatch.setattr(qs, "HAS_NUMPY", False)
    without = glyph()
    assert (with_np is None) == (without is None)   # was: None vs stability 0.5
    small = [0.1, 0.1, 0.1, 0.1]
    for flag in (True, False):
        monkeypatch.setattr(qs, "HAS_NUMPY", flag)
        web = qs.QuantumSpiderweb()
        web.add_node("a")
        web.nodes["a"].tension_history.extend(small)
        g = web.form_glyph("a")
        assert g is not None and g.stability_score == pytest.approx(1 / 1.04, abs=1e-4)


@pytest.mark.parametrize("mod", [qs, pw])
def test_isolated_origin_reports_zero_hops(mod):
    web = mod.QuantumSpiderweb()
    web.add_node("o")
    r = web.propagate_belief("o", mod.NodeState(psi=0.1), max_hops=3)
    assert r.hops == 0 and r.max_hops == 3


@pytest.mark.parametrize("mod", [qs, pw])
def test_three_edge_path_reports_distance_reached(mod):
    web = mod.QuantumSpiderweb()
    for n in "abcd":
        web.add_node(n)
    web.connect("a", "b"); web.connect("b", "c"); web.connect("c", "d")
    r = web.propagate_belief("a", mod.NodeState(psi=0.1), max_hops=2)
    assert r.hops == 2 and r.max_hops == 2
    assert "d" not in r.visited


@pytest.mark.parametrize("mod", [qs, pw])
def test_cancelling_extreme_belief_is_rejected_by_rms_rule(mod):
    # Was shadow-only earlier on 2026-12-16 (accepted, flagged); Jonathan then
    # switched the RMS rule on. The belief averages to 0, so only RMS catches it.
    web = mod.QuantumSpiderweb()
    web.add_node("o", mod.NodeState(psi=0.0, tau=0.0, chi=0.0, phi=0.0, lam=0.0))
    extreme = mod.NodeState(psi=100.0, tau=-100.0, chi=0.0, phi=0.0, lam=0.0)
    r = web.propagate_belief("o", extreme, max_hops=0)
    assert r.anomaly_rule == "rms"
    assert r.anomalies_rejected == ["o"]
    assert r.anomalies_shadow_rms == ["o"]  # rejected by RMS only
    assert "o" not in r.visited


@pytest.mark.parametrize("mod", [qs, pw])
def test_mean_rule_still_available_and_accepts_cancelling_belief(mod):
    web = mod.QuantumSpiderweb(anomaly_rule="mean")
    web.add_node("o", mod.NodeState(psi=0.0, tau=0.0, chi=0.0, phi=0.0, lam=0.0))
    extreme = mod.NodeState(psi=100.0, tau=-100.0, chi=0.0, phi=0.0, lam=0.0)
    r = web.propagate_belief("o", extreme, max_hops=0)
    assert r.anomalies_rejected == [] and r.anomalies_shadow_rms == []
    assert r.tension_map["o"] == pytest.approx(20_000.0)


@pytest.mark.parametrize("mod", [qs, pw])
def test_mean_rejection_not_listed_as_rms_only(mod):
    web = mod.QuantumSpiderweb()
    web.add_node("o", mod.NodeState(psi=0.0, tau=0.0, chi=0.0, phi=0.0, lam=0.0))
    r = web.propagate_belief("o", mod.NodeState(psi=50.0, tau=50.0, chi=50.0, phi=50.0, lam=50.0), max_hops=0)
    assert r.anomalies_rejected == ["o"] and r.anomalies_shadow_rms == []


@pytest.mark.parametrize("mod", [qs, pw])
def test_unknown_anomaly_rule_refused(mod):
    with pytest.raises(ValueError):
        mod.QuantumSpiderweb(anomaly_rule="median")


@pytest.mark.parametrize("mod", [qs, pw])
def test_mild_belief_not_shadow_flagged(mod):
    web = mod.QuantumSpiderweb()
    web.add_node("o")
    r = web.propagate_belief("o", mod.NodeState(psi=0.2, phi=0.1), max_hops=0)
    assert r.anomalies_shadow_rms == [] and "o" in r.visited


@pytest.mark.parametrize("mod", [qs, pw])
@pytest.mark.parametrize("window", [1, 0, -3, True, 2.5])
def test_convergence_window_validated(mod, window):
    web = mod.QuantumSpiderweb()
    web._global_tension_history.extend([0.1] * 20)
    with pytest.raises(ValueError):
        web.check_convergence(window=window)


@pytest.mark.parametrize("mod", [qs, pw])
def test_convergence_window_two_still_works(mod):
    web = mod.QuantumSpiderweb()
    web._global_tension_history.extend([0.12, 0.05])
    assert web.check_convergence(window=2)[0] is True


def test_metric_version_reported():
    web = _three_opposed(qs)
    assert web.web_analysis()["metric_version"] == qs.METRIC_VERSION


def test_perspective_web_gamma_is_circular_now():
    # Shadow-only earlier on 2026-12-16; Jonathan switched it on the same day.
    web = _three_opposed(pw)
    before = list(web._global_tension_history)
    assert web.phase_coherence_circular() == pytest.approx(0.0, abs=1e-4)
    assert web._global_tension_history == before     # read-only does not record
    assert web.phase_coherence() == pytest.approx(0.0, abs=1e-4)
    assert web._global_tension_history[-1] == pytest.approx(1.0, abs=1e-4)
    # The old formula stays readable for old series, and still reads high.
    assert web.phase_coherence_abscos() == pytest.approx(0.6667, abs=1e-4)
    assert web.to_dict()["phase_coherence"] == pytest.approx(0.0, abs=1e-4)
    assert web.to_dict()["metric_version"] == pw.METRIC_VERSION


def test_both_webs_agree_on_gamma():
    a, b = _three_opposed(qs), _three_opposed(pw)
    assert a.phase_coherence() == pytest.approx(b.phase_coherence(), abs=1e-4)
