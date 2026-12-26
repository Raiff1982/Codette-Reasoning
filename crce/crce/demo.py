"""Synthetic, non-LLM demo; not a real policy implementation."""
import asyncio
from . import Engine, State, Config, Verdict, SQLiteMemory

async def handler(ctx):
    await asyncio.sleep(.02)
    if ctx.domain == "gamma":
        return "Synthetic integration: " + " | ".join(
            p.text for p in ctx.proposals if p.domain in ("theta","beta"))
    return f"{ctx.domain}: synthetic observation"

def demo_policy(check):
    # Demo-only allowlist. NOT a safety classifier or AEGIS replacement.
    return Verdict.ALLOW if check.context.prompt == "demo" else Verdict.DENY

async def main():
    store = SQLiteMemory()
    try:
        engine = Engine({d:handler for d in ("delta","theta","alpha","beta","gamma")},
                        demo_policy, Config(duration=3), store)
        result = await engine.run("demo",state=lambda:State(.5,.4,.2,.1),
                                  scope="synthetic",remember=True)
        print(result)
        print("Memory records:",len(store.recent("synthetic")))
    finally:
        store.close()

if __name__ == "__main__":
    asyncio.run(main())
