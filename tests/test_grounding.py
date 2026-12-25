"""Tests for reasoning_forge/grounding.py — the verifying half of the mind.

The most important tests here are the HONESTY ones: a claim the verifier cannot
formalize must come back UNVERIFIABLE, never VERIFIED. A grounding layer that
guesses is worse than none.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reasoning_forge.grounding import (
    verify, extract_claims, log_shadow, refuted_sentences, verify_consistency, Verdict, GroundingResult, _HAS_SYMPY,
)


# ── Core correctness ────────────────────────────────────────────────────────

def test_true_arithmetic_is_verified():
    assert verify("2 + 2 == 4").verdict is Verdict.VERIFIED
    assert verify("10 * 10 = 100").verdict is Verdict.VERIFIED

def test_false_arithmetic_is_refuted():
    assert verify("2 + 2 == 5").verdict is Verdict.REFUTED
    assert verify("1 = 2").verdict is Verdict.REFUTED

def test_algebraic_identity_verified():
    # (x+1)^2 == x^2 + 2x + 1 is true for all x
    assert verify("(x + 1)**2 == x**2 + 2*x + 1").verdict is Verdict.VERIFIED

def test_algebraic_falsehood_refuted():
    assert verify("(x + 1)**2 == x**2 + 1").verdict is Verdict.REFUTED

def test_inequalities():
    assert verify("5 > 3").verdict is Verdict.VERIFIED
    assert verify("3 > 5").verdict is Verdict.REFUTED
    assert verify("4 >= 4").verdict is Verdict.VERIFIED
    assert verify("4 < 4").verdict is Verdict.REFUTED
    assert verify("2 != 3").verdict is Verdict.VERIFIED


# ── THE HONESTY INVARIANTS (the whole point) ────────────────────────────────

def test_non_claim_is_unverifiable_not_verified():
    # Natural language with no formal comparator must NOT be VERIFIED.
    for text in [
        "the sky is a metaphor for hope",
        "Newton and DaVinci agree here",
        "this is a beautiful idea",
        "",
    ]:
        assert verify(text).verdict is Verdict.UNVERIFIABLE, text

def test_unparseable_math_is_unverifiable_not_verified():
    # Looks like a claim, can't be parsed — must be UNVERIFIABLE, never guessed.
    r = verify("2 +* 2 == 4")
    assert r.verdict is Verdict.UNVERIFIABLE

def test_non_constant_ordering_is_unverifiable():
    # x > 0 is not universally true or false -> we must NOT decide it.
    assert verify("x > 0").verdict is Verdict.UNVERIFIABLE

def test_every_result_carries_a_reason():
    # Omit-never-fabricate: a verdict always explains itself.
    for text in ["2+2==4", "x>0", "hello", "2+2==5"]:
        assert verify(text).detail

def test_symbolic_equation_that_is_conditional_not_verified():
    # x == 5 is only true for one value; as a universal claim it's not verified.
    # (simplify(x-5) != 0 in general) -> REFUTED as a universal identity.
    assert verify("x == 5").verdict is Verdict.REFUTED


# ── Text is read, never run (2026-12-25) ────────────────────────────────────

@pytest.mark.parametrize("sentence", [
    "open('{f}', 'w') == 1", "[open('{f}', 'w')] == 1", "(lambda: open('{f}', 'w'))() == 1", "sqrt(open('{f}', 'w')) == 1",
    "exec('open(\\'{f}\\', \\'w\\')') == 1", "f'{{open('{f}', 'w')}}' == 1", "x if open('{f}', 'w') else 1 == 1"])
def test_a_sentence_cannot_run_as_code(tmp_path, sentence):
    """What she says can be steered by a document or a web page, and it all came through here."""
    said = sentence.format(f=(tmp_path / "ran").as_posix())
    assert verify(said).verdict is Verdict.UNVERIFIABLE
    verify_consistency([said, said])
    refuted_sentences(said)
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("right, wrong", [
    ("0.1 + 0.2 = 0.3", "0.1 + 0.2 = 0.31"), ("0.01 + 0.28 = 0.29", "0.01 + 0.28 != 0.29"), ("0.1 + 0.2 <= 0.3", "0.1 + 0.2 > 0.3"),
    ("1.1 * 3 = 3.3", "1.1 * 3 = 3.31"), ("-2 + 2 = 0", "- 2 + 2 = 4"), ("7 / 2 = 3.5", "7 / 2 = 3"), ("2^10 = 1024", "2^10 = 8"),
    ("sqrt(2)**2 = 2", "sqrt(2) = 1.41"), ("2 * pi > 6.28", "2 * pi > 6.29"), ("log(E) = 1", "sin(pi / 2) = 0")])
def test_decimals_are_exact(right, wrong):
    """0.1 + 0.2 = 0.3 was refuted, and so was one in five sums like it."""
    assert verify(right).verdict is Verdict.VERIFIED and verify(wrong).verdict is Verdict.REFUTED


def test_a_claim_about_a_huge_number_does_not_stop_her():
    claims = ["9^9^9 > 10^100", "9**(9*9*9*9*9*9*9*9*9) = 1", "2**9999 * 2**9999 = 1", "((x + 1)**9)**9 = 1",
              "(a + b + c + d + e + f + g + h)**9 = 1", "(1 + sqrt(2))**99999 = 1", "1" * 5000 + " = 1", "(" * 500 + "1 = 1"]
    code = f"from reasoning_forge.grounding import verify\nprint([verify(c).verdict.value for c in {claims!r}])"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=30)
    assert out.stdout.strip() == str(["unverifiable"] * len(claims)), out.stderr[-500:]


def test_only_wrong_arithmetic_is_called_wrong():
    assert refuted_sentences("All of them.\n- 2 + 2 = 4.\n- 0.5 + 0.25 = 0.75. 1. 3 * 3 = 9. -2 + 2 = 0.") == []
    assert refuted_sentences("We know. 2 + 2 = 5. Also 1 = 2. .5 + .5 = 2!") == ["2 + 2 = 5"]
    # A law, a solution and a definition are not wrong for not holding everywhere.
    assert refuted_sentences("F = m * a. x = 5. price = 5.") == [] == refuted_sentences("") == refuted_sentences(None)


# ── Claim extraction (conservative) ─────────────────────────────────────────

def test_extract_pulls_arithmetic_claims():
    claims = extract_claims("The result is 2 + 2 = 4 and also 3 * 3 = 9 here.")
    assert any("2 + 2" in c for c in claims)
    assert any("3 * 3" in c for c in claims)

def test_extract_ignores_pure_prose():
    assert extract_claims("This thought bridges empathy and physics beautifully.") == []

def test_extract_requires_a_digit():
    # "x = y" has no digit -> not extracted as an arithmetic claim to check.
    assert extract_claims("we set x = y for clarity") == []


# ── Purity + shadow logging ─────────────────────────────────────────────────

def test_verify_is_pure(tmp_path):
    # verify() must not create the shadow log; only log_shadow() writes.
    default_log = Path(__file__).resolve().parent.parent / "data" / "grounding_shadow.jsonl"
    before = default_log.exists()
    verify("2 + 2 == 4")
    after = default_log.exists()
    assert before == after  # verify() created nothing

def test_log_shadow_writes_applied_false(tmp_path):
    import json
    p = tmp_path / "g.jsonl"
    log_shadow(verify("2 + 2 == 4"), path=p)
    line = p.read_text(encoding="utf-8").strip()
    rec = json.loads(line)
    assert rec["applied"] is False
    assert rec["mode"] == "shadow"
    assert rec["verdict"] == "verified"


if __name__ == "__main__":
    import subprocess
    raise SystemExit(subprocess.call(["pytest", "-q", __file__]))
