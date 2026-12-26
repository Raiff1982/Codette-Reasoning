"""Dependency-injected Codette boundary. No guessed native method signatures."""
from dataclasses import dataclass
from typing import Callable
from .engine import Engine, Handler, Policy, Config
from .memory import Record

@dataclass(frozen=True)
class MemoryBridge:
    """Caller maps validated, scoped records to/from existing storage.
    write must be atomic, synchronous, non-reentrant, and raise before committing
    on failure. Use native cocoon builder/validator for native cocoon writes.
    """
    read: Callable[[str,int],tuple[Record,...]]
    write: Callable[[Record],None]
    def recent(self,scope,limit):
        return self.read(scope,limit)
    def commit(self,record):
        self.write(record)

@dataclass(frozen=True)
class Bindings:
    # Each handler must be pure with respect to tools, memory and external effects.
    # The host must serialize shared model/adapter mutation (concurrency=1 initially).
    handlers: dict[str,Handler]
    enforcing_policy: Policy
    memory: MemoryBridge | None = None

    def build(self, config: Config | None = None):
        return Engine(self.handlers,self.enforcing_policy,
                      config if config is not None else Config(concurrency=1),
                      self.memory)
