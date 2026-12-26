"""Jonathan's CRCE package works from crce/, and a voice that misses its turn keeps its place in line."""
import asyncio
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "crce"


def test_his_own_tests_pass():
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "tests.test_crce"], cwd=ROOT, capture_output=True, text=True, timeout=90)
    assert r.returncode == 0, r.stderr[-1500:]


def _load():
    sys.path[:0] = [str(ROOT), str(ROOT / "trials")]
    try:
        import as_sent
        import crce
        import crce.engine
        return crce, as_sent.load()
    finally:
        del sys.path[:2]


class _Loop(asyncio.SelectorEventLoop):
    """A clock that jumps to the next event, so 30 simulated seconds take a moment."""
    now = 0.0

    def time(self):
        return self.now

    def _run_once(self):
        if not self._ready and self._scheduled:
            self.now = max(self.now, self._scheduled[0]._when)
        super()._run_once()


class _Clock:
    @staticmethod
    def monotonic():
        return asyncio.get_running_loop().time()


def _run(p, policy, monkeypatch):
    monkeypatch.setattr(p.engine, "time", _Clock)

    def voice(seconds):
        async def f(c):
            await asyncio.sleep(seconds)
            return c.domain
        return f
    e = p.Engine({"theta": voice(2), "beta": voice(4), "gamma": voice(3)}, policy,
                 p.Config(mode="coupled", duration=30, tick=.01, job_timeout=20, concurrency=1))
    loop = _Loop()
    try:
        return loop.run_until_complete(e.run("x", state=lambda: p.State(.5, .5, .5, .5)))
    finally:
        loop.close()


def test_a_slow_voice_no_longer_shuts_the_others_out(monkeypatch):
    now, sent = _load()
    old = _run(sent, lambda c: sent.Verdict.ALLOW, monkeypatch)
    assert old.status == "incomplete" and old.text is None   # as sent; which voice is shut out depends on the timing
    new = _run(now, lambda c: now.Verdict.ALLOW, monkeypatch)
    assert new.status == "complete" and {d for s, d, _ in new.trace if s == "dispatch"} == {"theta", "beta", "gamma"}
    assert new.peak_concurrency == 1


def test_waiting_turns_still_need_permission(monkeypatch):
    now, _ = _load()
    r = _run(now, lambda c: now.Verdict.DENY if c.stage == "release" else now.Verdict.ALLOW, monkeypatch)
    assert r.status == "blocked" and r.text is None
    r = _run(now, lambda c: now.Verdict.DENY, monkeypatch)
    assert r.started == 0 and r.text is None
