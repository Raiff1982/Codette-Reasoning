"""Correctness-first benchmark helpers (strict answer contract, paired stats).

Provenance: taken unchanged in its logic from the 2026-12-15 Zenodo/Kaggle audit
addendum (``codette-zenodo-addendum/benchmark_assurance.py``), whose companion
tests passed here. Added 2026-12-16 so that a benchmark can report *correctness*
beside the style/coverage composite of ``ScoringEngine``
(``codette_benchmark_suite.py``), which does not check answers.

Stock, said plainly: an anchored regex for the answer contract, a paired mean
difference with d_z = mean/sd and t = d_z*sqrt(n), and an exact two-sided sign
test (ties excluded) are textbook methods. Nothing here is specific to Codette,
which is the point: it measures answers, not her.

Relation to ``paired_analysis.py``: that file's McNemar test is the sign test on
discordant pairs of right/wrong outcomes. ``paired_numeric`` is the same test on
continuous scores in [0, 1]. They agree on binary data.

Original module docstring follows, as written:

Original correctness-first benchmark helpers.

Answer text is scored only when it conforms to an explicit integer answer
contract. No arbitrary natural language truth judgement. Pairing is by unique
task ID; missing pairs are rejected rather than silently discarded.
"""
import math
import re
import statistics

def score_integer(answer: str, expected: int) -> dict:
    if type(expected) is not int:
        raise ValueError("external integer oracle required")
    if type(answer) is not str:
        raise ValueError("answer must be string")
    match=re.fullmatch(r"\s*(?:Answer:\s*)?([+-]?[0-9]{1,100})\.?\s*",answer,re.IGNORECASE)
    return {"parsed":bool(match),"correct":bool(match and int(match.group(1))==expected)}

def paired_numeric(baseline: dict[str,float], candidate: dict[str,float]) -> dict:
    if not baseline or baseline.keys()!=candidate.keys() or len(baseline)<2:
        raise ValueError("at least two complete matched task IDs required")
    if any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1
           for v in [*baseline.values(),*candidate.values()]):
        raise ValueError("scores must be finite in [0,1]")
    if any(type(k) is not str or not k for k in baseline):
        raise ValueError("IDs must be nonempty strings")
    d=[candidate[k]-baseline[k] for k in sorted(baseline)]
    n=len(d); delta=statistics.mean(d); sd=statistics.stdev(d)
    dz=delta/sd if sd else None
    up=sum(x>0 for x in d); down=sum(x<0 for x in d); m=up+down
    # Exact two-sided sign test, excluding ties; no independence claim.
    p=min(1.,2*sum(math.comb(m,i) for i in range(min(up,down)+1))/2**m) if m else 1.
    return {"n":n,"baseline_mean":statistics.mean(baseline.values()),
            "candidate_mean":statistics.mean(candidate.values()),"delta":delta,
            "paired_d_z":dz,"paired_t":dz*math.sqrt(n) if dz is not None else None,
            "improved":up,"regressed":down,"ties":n-m,"sign_test_exact_p":p}
