"""Carries a stop from the engine through to the voice itself (2026-12-26).

Why: the engine cancels a job at once and shows nothing, but a model runs in its own thread, which asyncio cannot cancel. In the
trial with Codette's real voices that thread worked on for 46 seconds after a stop, and the program crashed twice just after an
answer was cut off, most likely because the next voice used the model while the last one still was.

    voices = Voices()
    handlers = {"theta": voices.handler(lambda context, stopped: ...), ...}

`stopped()` turns True when the engine stops or times out that job; the voice checks it and returns. The engine then waits until the
voice really has gone quiet, and one Voices runs one voice at a time, so give it everything that shares a model.

An event plus a single-worker thread pool: a stock pattern. engine.py is not changed. It is still cooperative: a voice that never
checks `stopped()` cannot be stopped from here. After `grace` seconds it is marked stuck, and nothing new starts until it ends.

A crisis message must not wait for any of this. Send it when the interrupt is tripped, not when run() returns.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import math
import threading
import time
from typing import Callable

Speak = Callable[[object, Callable[[], bool]], str]


class VoiceStuck(RuntimeError):
    """An earlier voice ignored its stop and is still using the model."""


class Voices:
    def __init__(self, grace: float = 5.0):
        if not math.isfinite(grace) or not 0 < grace <= 60:
            raise ValueError("invalid grace")
        self.grace = grace
        self._pool = ThreadPoolExecutor(1, thread_name_prefix="crce-voice")
        self._stuck = None

    @property
    def stuck(self) -> bool:
        return self._stuck is not None and not self._stuck.done()

    def handler(self, speak: Speak):
        async def handle(context):
            if self.stuck:
                raise VoiceStuck("an earlier voice has not stopped yet")
            stop = threading.Event()
            work = self._pool.submit(lambda: "" if stop.is_set() else speak(context, stop.is_set))
            try:
                return await asyncio.shield(asyncio.wrap_future(work))
            except asyncio.CancelledError:
                stop.set()
                if not work.cancel():
                    await self._quiet(work)
                raise
        return handle

    async def _quiet(self, work):
        """Wait for the voice to end. The engine may cancel again meanwhile; that must not cut the wait short."""
        end = time.monotonic() + self.grace
        while not work.done():
            if time.monotonic() >= end:
                self._stuck = work
                return
            try:
                await asyncio.sleep(.005)
            except asyncio.CancelledError:
                pass

    def close(self):
        self._pool.shutdown(wait=False, cancel_futures=True)


class LlamaStop:
    """Lets `stopped()` interrupt a llama-cpp-python model, also while it is still reading a long prompt.

    llama.cpp asks between steps of its work whether to give up. Its documentation says this works on the processor only, so on a
    GPU the check between words, in chat(), is the one that counts. One LlamaStop per model; use it from one thread at a time.
    """

    def __init__(self, model):
        import llama_cpp
        self.model = model
        self._stopped = None
        self._ask = llama_cpp.ggml_abort_callback(lambda _: bool(self._stopped and self._stopped()))   # kept: C calls it later
        llama_cpp.llama_set_abort_callback(model._ctx.ctx, self._ask, None)

    def chat(self, messages, stopped, **options) -> str:
        """The reply, or "" if stopped. A stopped reply is thrown away whole and the model is left clean for the next voice."""
        said = []
        self._stopped = stopped
        try:
            if not stopped():
                for part in self.model.create_chat_completion(messages, stream=True, **options):
                    if stopped():
                        break
                    said.append(part["choices"][0]["delta"].get("content") or "")
        except RuntimeError:
            if not stopped():                  # a real failure, not our stop
                raise
        finally:
            self._stopped = None
        if stopped():
            self.model.reset()
            self.model._ctx.kv_cache_clear()
            return ""
        return "".join(said).strip()
