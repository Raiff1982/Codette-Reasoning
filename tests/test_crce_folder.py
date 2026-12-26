"""Jonathan's CRCE package works from crce/, and the suggested fix still fits his engine without changing it."""
import asyncio
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "crce"


def test_his_own_tests_pass():
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "tests.test_crce"], cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert r.returncode == 0, r.stderr[-1500:]


def test_the_fix_applies_to_a_copy_and_still_obeys_a_stop():
    sys.path.insert(0, str(ROOT / "trials"))
    try:
        import keep_turns
    finally:
        sys.path.pop(0)
    before = (ROOT / "crce" / "engine.py").read_bytes()
    p = keep_turns.load()
    assert (ROOT / "crce" / "engine.py").read_bytes() == before

    async def voice(c):
        return c.domain
    e = p.Engine({d: voice for d in ("theta", "beta", "gamma")}, lambda c: p.Verdict.DENY, p.Config(duration=.2))
    r = asyncio.run(e.run("x"))
    assert (r.status, r.started, r.text) == ("blocked", 0, None)
