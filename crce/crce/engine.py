"""Bounded per-request asyncio scheduling. No streaming or side effects in handlers."""
import asyncio
from dataclasses import dataclass, field
from enum import Enum
import math
import time
import uuid
from typing import Awaitable, Callable

from .rhythm import Controller, State, Mode, DOMAINS
from .memory import Memory, Record

class Verdict(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    UNKNOWN = "unknown"

@dataclass(frozen=True)
class Proposal:
    domain: str
    revision: int
    text: str
    dependencies: tuple[tuple[str,int], ...]

@dataclass(frozen=True)
class Context:
    run_id: str
    domain: str
    prompt: str
    state: State
    proposals: tuple[Proposal, ...]
    memory: tuple[Record, ...]

@dataclass(frozen=True)
class Check:
    stage: str
    context: Context
    candidate: str = ""

Policy = Callable[[Check], Verdict]
Handler = Callable[[Context], Awaitable[str]]

@dataclass(frozen=True)
class Config:
    mode: Mode = Mode.COUPLED
    duration: float = 4.
    tick: float = .005
    job_timeout: float = 1.
    max_jobs: int = 100
    concurrency: int = 2
    max_text: int = 8192
    memory_limit: int = 5
    def __post_init__(self):
        Mode(self.mode)
        for v, lo, hi in ((self.duration,.01,60),(self.tick,.001,.01),(self.job_timeout,.001,60)):
            if not math.isfinite(v) or not lo <= v <= hi:
                raise ValueError("invalid time budget")
        for v,lo,hi in ((self.max_jobs,1,10000),(self.concurrency,1,5),(self.max_text,1,100000),(self.memory_limit,0,100)):
            if type(v) is not int or not lo <= v <= hi:
                raise ValueError("invalid integer budget")

@dataclass
class Interrupt:
    """Single-use latched kill signal. Call on owning event-loop thread."""
    event: asyncio.Event = field(default_factory=asyncio.Event, init=False)
    reason: str = field(default="", init=False)
    def trip(self, reason="external safety interrupt"):
        if not self.event.is_set():
            self.reason = reason
            self.event.set()

@dataclass(frozen=True)
class Result:
    run_id: str
    status: str
    text: str | None
    reason: str
    started: int
    accepted: int
    skipped: int
    failed: int
    peak_concurrency: int
    elapsed: float
    persisted: bool
    trace: tuple[tuple[str,str,int], ...]
    synthesis_dependencies: tuple[tuple[str,int], ...]

class Engine:
    def __init__(self, handlers: dict[str, Handler], policy: Policy, config=Config(),
                 memory: Memory | None = None):
        if not callable(policy) or set(handlers)-set(DOMAINS) or any(not callable(h) for h in handlers.values()):
            raise ValueError("explicit policy and valid handlers required")
        self.handlers = dict(handlers)
        self.policy = policy
        self.config = config
        self.memory = memory

    async def run(self, prompt: str, *, state: Callable[[],State] = State,
                  interrupt: Interrupt | None = None, scope: str | None = None,
                  remember: bool = False) -> Result:
        cfg = self.config
        if not isinstance(prompt,str) or len(prompt)>cfg.max_text:
            raise ValueError("invalid or oversized prompt")
        if (scope is not None and (not isinstance(scope,str) or not scope or len(scope)>256)) or (remember and (self.memory is None or scope is None)):
            raise ValueError("memory requires explicit scope and store")
        signal = interrupt if interrupt is not None else Interrupt()
        run_id = str(uuid.uuid4())
        start = time.monotonic()
        ctl = Controller(cfg.mode)
        current: dict[str, Proposal] = {}
        contexts: dict[str, Context] = {}
        tasks: dict[str, asyncio.Task] = {}
        records: tuple[Record,...] = ()
        trace = []
        started = accepted = skipped = failed = peak = 0
        persisted = False
        final = None
        final_dependencies = ()
        release_context = None
        reason = ""
        status = "incomplete"
        last_state = State()
        waiting: dict[str, float] = {}  # missed turns, one per domain, longest wait first (2026-12-26)

        def log(stage, domain, rev=0):
            if len(trace)<512:
                trace.append((stage,domain,rev))

        def ctx(domain):
            return Context(run_id, domain, prompt, last_state,
                           tuple(current[d] for d in DOMAINS if d in current), records)

        def check(stage, context, candidate=""):
            if signal.event.is_set():
                return False
            try:
                ok = self.policy(Check(stage, context, candidate)) is Verdict.ALLOW
            except Exception:
                ok = False
            if not ok:
                signal.trip("policy rejected or unavailable at "+stage)
            return ok and not signal.event.is_set()

        async def invoke(domain, context):
            async with asyncio.timeout(cfg.job_timeout):
                return await self.handlers[domain](context)

        async def cleanup():
            for task in tasks.values():
                task.cancel()
            if tasks:
                await asyncio.gather(*tasks.values(), return_exceptions=True)
            tasks.clear()

        watcher = asyncio.create_task(signal.event.wait())
        try:
            if check("admission",ctx("request")):
                if self.memory is not None and scope is not None and check("read_memory",ctx("theta")):
                    records = self.memory.recent(scope,cfg.memory_limit)
                    if any(r.scope != scope or len(r.text)>cfg.max_text for r in records) or len(records)>cfg.memory_limit:
                        signal.trip("invalid memory response")
                deadline = start + cfg.duration
                last_tick = time.monotonic()
                while not signal.event.is_set() and time.monotonic()<deadline:
                    # Only the scheduler can publish proposals; workers never commit.
                    for domain in tuple(tasks):
                        task = tasks[domain]
                        if not task.done():
                            continue
                        del tasks[domain]
                        context = contexts.pop(domain)
                        try:
                            candidate = task.result()
                        except (Exception, asyncio.CancelledError):
                            failed += 1
                            log("job_failed",domain)
                            continue
                        if not isinstance(candidate,str) or not candidate.strip() or len(candidate)>cfg.max_text:
                            failed += 1
                            log("invalid_candidate",domain)
                            continue
                        if not check("candidate",context,candidate):
                            break
                        accepted += 1
                        current[domain] = Proposal(domain,accepted,candidate,
                            tuple((p.domain,p.revision) for p in context.proposals))
                        log("accepted",domain,accepted)
                        if domain == "gamma":
                            release_context = context
                    if signal.event.is_set():
                        break
                    if started >= cfg.max_jobs and not tasks:
                        break
                    last_state = state()
                    if not isinstance(last_state,State):
                        raise TypeError("state provider must return State")
                    now = time.monotonic()
                    dt = min(.01, max(1e-9,now-last_tick))
                    last_tick = now
                    tick = ctl.step(last_state,dt)
                    # Gamma needs at least one accepted context and reasoning proposal.
                    # Rotate priority to avoid persistent collision bias.
                    for d in sorted(tick.due,key=lambda d:(DOMAINS.index(d)-started)%len(DOMAINS)):
                        if d not in tasks:
                            waiting.setdefault(d,now)
                    due = sorted(waiting,key=waiting.get)
                    for domain in due:
                        if domain not in self.handlers:
                            continue
                        if (domain in tasks or len(tasks)>=cfg.concurrency or started>=cfg.max_jobs
                                or (domain=="gamma" and not {"theta","beta"}<=current.keys())):
                            skipped += 1
                            continue
                        context = ctx(domain)
                        if not check("dispatch",context):
                            break
                        started += 1
                        waiting.pop(domain,None)
                        log("dispatch",domain,started)
                        contexts[domain] = context
                        tasks[domain] = asyncio.create_task(invoke(domain,context))
                        peak = max(peak,len(tasks))
                    await asyncio.wait({watcher},timeout=min(cfg.tick,max(0,deadline-time.monotonic())))
                # Unfinished tasks are discarded, never accepted after deadline.
                await cleanup()
                # Only a gamma result can be released. Its immutable dependency
                # revisions are preserved in trace; it may not be the latest beta.
                candidate = current.get("gamma")
                if candidate and check("release",release_context,candidate.text):
                    if remember and check("persist",release_context,candidate.text):
                        self.memory.commit(Record(run_id,scope,candidate.text))
                        persisted = True
                    if not signal.event.is_set():
                        final = candidate.text
                        final_dependencies = candidate.dependencies
                        status = "complete"
                elif not signal.event.is_set():
                    reason = "no accepted gamma synthesis within budget"
        except asyncio.CancelledError:
            signal.trip("caller cancelled")
            raise
        except Exception:
            signal.trip("runtime or memory failure")
        finally:
            await cleanup()
            watcher.cancel()
            await asyncio.gather(watcher,return_exceptions=True)
        if signal.event.is_set() and status != "complete":
            final = None
            status = "blocked"
            reason = signal.reason
        return Result(run_id,status,final,reason,started,accepted,skipped,failed,peak,
                      time.monotonic()-start,persisted,tuple(trace),final_dependencies)
