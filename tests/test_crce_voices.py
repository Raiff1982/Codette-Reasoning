"""A stop reaches the voice's own thread, and no voice starts while another is still using the model."""
import asyncio
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "crce"
sys.path.insert(0, str(ROOT))
try:
    import crce as c
    from crce.voices import LlamaStop, Voices, VoiceStuck
finally:
    sys.path.remove(str(ROOT))

ALLOW = lambda check: c.Verdict.ALLOW
CFG = dict(mode="coupled", tick=.005, concurrency=2)


class Model:
    """Speaks for `seconds`, checking for a stop as a model does between words. Notices if two voices use it at once."""
    def __init__(self, seconds, listens=True):
        self.seconds, self.listens, self.busy, self.overlap = seconds, listens, 0, False
        self.started = threading.Event()
        self.ended_at = None

    def speak(self, context, stopped):
        self.overlap |= self.busy > 0
        self.busy += 1
        self.started.set()
        end = time.monotonic() + self.seconds
        while time.monotonic() < end and not (self.listens and stopped()):
            time.sleep(.002)
        self.busy -= 1
        self.ended_at = time.monotonic()
        return context.domain


def engine(model, voices, **cfg):
    return c.Engine({d: voices.handler(model.speak) for d in ("theta", "beta", "gamma")}, ALLOW, c.Config(**{**CFG, **cfg}))


def test_a_stop_reaches_the_voice():
    async def go():
        m, v, signal = Model(20), Voices(), c.Interrupt()
        run = asyncio.create_task(engine(m, v, duration=30, job_timeout=30).run("x", interrupt=signal))
        while not m.started.is_set():
            await asyncio.sleep(.005)
        at = time.monotonic()
        signal.trip("stop")
        r = await run
        assert r.status == "blocked" and r.text is None
        assert m.busy == 0 and m.ended_at - at < 2 and not v.stuck     # quiet before run() returns
    asyncio.run(go())


def test_a_voice_that_runs_out_of_time_is_stopped_before_the_next_starts():
    m, v = Model(20), Voices()
    r = asyncio.run(engine(m, v, duration=1, job_timeout=.1).run("x"))
    assert r.status == "incomplete" and r.failed >= 2 and m.busy == 0 and not m.overlap


def test_answers_still_come_through():
    m, v = Model(.02), Voices()
    r = asyncio.run(engine(m, v, duration=2).run("x"))
    assert r.status == "complete" and r.text == "gamma" and not m.overlap


def test_a_voice_that_ignores_the_stop_keeps_the_others_out():
    async def go():
        m, v, signal = Model(1, listens=False), Voices(grace=.1), c.Interrupt()
        run = asyncio.create_task(engine(m, v, duration=30, job_timeout=30).run("x", interrupt=signal))
        while not m.started.is_set():
            await asyncio.sleep(.005)
        signal.trip("stop")
        assert (await run).status == "blocked" and v.stuck
        with pytest.raises(VoiceStuck):
            await v.handler(m.speak)(None)
        while v.stuck:
            await asyncio.sleep(.01)
        r = await engine(m, v, duration=8, job_timeout=5).run("x")     # usable again once it has ended
        assert r.accepted and not m.overlap
    asyncio.run(go())


def test_a_real_failure_is_not_mistaken_for_a_stop():
    llama_cpp = pytest.importorskip("llama_cpp")
    if not hasattr(llama_cpp, "llama_set_abort_callback"):
        pytest.skip("this llama_cpp has no abort callback")

    class Broken:
        def create_chat_completion(self, *a, **k):
            raise RuntimeError("llama_decode returned -1")
    s = LlamaStop.__new__(LlamaStop)
    s.model, s._stopped = Broken(), None
    with pytest.raises(RuntimeError):
        s.chat([], lambda: False)


@pytest.mark.parametrize("grace", [0, -1, 61, float("nan")])
def test_grace_is_bounded(grace):
    with pytest.raises(ValueError):
        Voices(grace)
