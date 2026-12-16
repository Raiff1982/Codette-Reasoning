"""TimeTravelLens output must be strict JSON (2026-12-16).

Before: with no registration date in the text, observe() returned
preemption_gap_raw = inf. The server sent `Infinity`, the browser's JSON parser
rejected it, and that turn's reply never reached the screen. Reproduced with the
fictional text below: it passes the relevance gate at confidence >= 0.3, the
server's threshold.
"""
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "inference"))

from reasoning_forge.institutional_extractor import InstitutionalExtractor
from reasoning_forge.time_travel_lens import (
    InstitutionalContextDetector, TimeTravelConfig, TimeTravelLens)

FICTION_NO_REGISTRATION = (
    "On 2021-03-03 the agency took action on the fictional complaint filed by the "
    "Acme company. The report was suppressed and never registered; the investigation "
    "was closed without disclosure. The board and the regulator failed to act.")


def _observe(text):
    state, conf = InstitutionalExtractor().extract(text)
    assert state is not None
    return TimeTravelLens(config=TimeTravelConfig.default()).observe(state), conf


def test_the_case_that_broke_the_ui_is_now_strict_json():
    assert InstitutionalContextDetector.is_relevant(FICTION_NO_REGISTRATION)
    obs, conf = _observe(FICTION_NO_REGISTRATION)
    assert conf >= 0.3                         # the server would have used it
    json.dumps(obs, allow_nan=False)           # raised ValueError before the fix
    assert obs["preemption_gap_days"] is None
    assert obs["preemption_gap_raw"] is None
    assert obs["preemption_gap_status"] == "not_registered_in_text"


def test_basis_says_when_the_zone_rests_on_a_missing_date():
    obs, _ = _observe(FICTION_NO_REGISTRATION)
    if obs["high_preemption_zone"]:
        assert obs["high_preemption_zone_basis"] == "registration_missing"
    else:
        assert obs["high_preemption_zone_basis"] is None


def test_observed_gap_keeps_its_number():
    text = ("The fictional agency took action on 2021-01-01. The incident was "
            "formally registered and reported to the regulator on 2021-03-01.")
    obs, _ = _observe(text)
    json.dumps(obs, allow_nan=False)
    if obs["preemption_gap_status"] == "observed":
        assert obs["preemption_gap_raw"] == pytest.approx(obs["preemption_gap_days"], abs=0.01)
        assert math.isfinite(obs["preemption_gap_raw"])


def test_server_send_boundary_drops_non_finite():
    import inference.codette_server as srv
    payload = {"a": math.inf, "b": [1.0, math.nan, {"c": -math.inf}], "d": 0.0, "e": "x"}
    out = json.loads(srv._dumps_safe(payload))
    assert out == {"a": None, "b": [1.0, None, {"c": None}], "d": 0.0, "e": "x"}


def test_zero_day_gap_is_not_logged_as_infinity():
    src = (Path(__file__).resolve().parents[1] / "inference" / "codette_server.py").read_text(encoding="utf-8")
    assert "_tt_obs.get('preemption_gap_days') or '∞'" not in src
    fsrc = (Path(__file__).resolve().parents[1] / "reasoning_forge" / "forge_engine.py").read_text(encoding="utf-8")
    assert '_time_travel_metrics.get("preemption_gap_days") or 0' not in fsrc
