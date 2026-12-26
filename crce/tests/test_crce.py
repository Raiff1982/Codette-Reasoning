import asyncio
import math
import tempfile
import unittest
from pathlib import Path
from crce import Controller, State, Mode, Engine, Config, Interrupt, Verdict, SQLiteMemory, Record

def allow(c): return Verdict.ALLOW
async def worker(c):
    await asyncio.sleep(.001)
    return c.domain

class RhythmTests(unittest.TestCase):
    def test_invalid(self):
        for x in (float("nan"),float("inf"),-1,1.1):
            with self.assertRaises(ValueError): State(x)
        with self.assertRaises(ValueError): Controller().step(State(),.1)

    def test_deterministic_and_bounded(self):
        a,b=Controller(),Controller()
        for _ in range(1000):
            x=a.step(State(.8,.4,.5,.1),.005)
            self.assertEqual(x,b.step(State(.8,.4,.5,.1),.005))
            self.assertTrue(all(0<=p<math.tau for p in x.phases))
            self.assertTrue(all(0<f<=24 for f in x.frequencies))

    def test_load_reduces_rates(self):
        a=Controller(Mode.ADAPTIVE).step(State(load=0),.005)
        b=Controller(Mode.ADAPTIVE).step(State(load=1),.005)
        self.assertTrue(all(x>y for x,y in zip(a.frequencies,b.frequencies)))

    def test_fixed_counts(self):
        a=Controller(Mode.FIXED)
        counts={d:0 for d in ("delta","theta","alpha","beta","gamma")}
        for _ in range(2000):
            for d in a.step(State(1,1,1,0),.005).due: counts[d]+=1
        for d,n in zip(counts,(5,10,20,40,80)): self.assertLessEqual(abs(counts[d]-n),1)

    def test_phase_changes_rates(self):
        a,b=Controller(Mode.PHASE),Controller(Mode.ADAPTIVE)
        differences=[]
        for _ in range(300):
            x=a.step(State(.9,.4,.1,.2),.005)
            y=b.step(State(.9,.4,.1,.2),.005)
            differences.append(x.frequencies!=y.frequencies)
        self.assertTrue(any(differences))

    def test_pac_reduces_gamma_events(self):
        a,b=Controller(Mode.PAC),Controller(Mode.ADAPTIVE)
        n=m=0
        for _ in range(2000):
            n+="gamma" in a.step(State(),.005).due
            m+="gamma" in b.step(State(),.005).due
        self.assertGreater(n,0); self.assertLess(n,m)

class MemoryTests(unittest.TestCase):
    def test_scope_persistence_and_delete(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            m=SQLiteMemory(path)
            m.commit(Record("a","one","text")); m.commit(Record("b","two","other"))
            m.close(); m=SQLiteMemory(path)
            self.assertEqual(m.recent("one"),(Record("a","one","text"),))
            m.delete_scope("one")
            self.assertEqual(m.recent("one"),())
            self.assertEqual(len(m.recent("two")),1)
            m.close()

class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    def engine(self,policy=allow,**kwargs):
        return Engine({d:worker for d in ("theta","beta","gamma")},policy,
                      Config(duration=1.5,tick=.005,concurrency=2,mode=Mode.ADAPTIVE),**kwargs)

    async def test_complete_and_memory(self):
        m=SQLiteMemory()
        try:
            r=await self.engine(memory=m).run("x",state=lambda:State(1,1,1,0),scope="a",remember=True)
            self.assertEqual(r.status,"complete")
            self.assertEqual(r.text,"gamma")
            self.assertGreaterEqual(len(r.synthesis_dependencies),2)
            self.assertLessEqual(r.peak_concurrency,2)
            self.assertEqual(len(m.recent("a")),1)
        finally: m.close()

    async def test_no_default_persistence(self):
        m=SQLiteMemory()
        try:
            r=await self.engine(memory=m).run("x",state=lambda:State(1,1,1,0),scope="a")
            self.assertEqual(r.status,"complete")
            self.assertFalse(r.persisted); self.assertEqual(m.recent("a"),())
        finally: m.close()

    async def test_admission_deny(self):
        r=await self.engine(lambda c:Verdict.DENY).run("x")
        self.assertEqual(r.status,"blocked"); self.assertEqual(r.started,0)
        self.assertIsNone(r.text)

    async def test_unknown_and_exception_fail_closed(self):
        def broken(c): raise RuntimeError()
        for policy in (lambda c:Verdict.UNKNOWN,broken,lambda c:True):
            r=await self.engine(policy).run("x")
            self.assertEqual(r.status,"blocked"); self.assertIsNone(r.text)

    async def test_preexisting_interrupt(self):
        stop=Interrupt(); stop.trip("test")
        r=await self.engine().run("x",interrupt=stop)
        self.assertEqual(r.started,0); self.assertEqual(r.reason,"test")

    async def test_interrupt_inflight(self):
        entered=asyncio.Event(); cancelled=asyncio.Event()
        async def slow(c):
            entered.set()
            try: await asyncio.sleep(10)
            finally: cancelled.set()
            return "late"
        stop=Interrupt()
        e=Engine({"beta":slow},allow,Config(duration=3))
        job=asyncio.create_task(e.run("x",interrupt=stop))
        await asyncio.wait_for(entered.wait(),1)
        stop.trip()
        r=await asyncio.wait_for(job,1)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(r.status,"blocked"); self.assertIsNone(r.text)

    async def test_candidate_rejection(self):
        def policy(c): return Verdict.DENY if c.stage=="candidate" else Verdict.ALLOW
        r=await self.engine(policy).run("x")
        self.assertEqual(r.status,"blocked"); self.assertEqual(r.accepted,0)

    async def test_release_rejection_no_write(self):
        m=SQLiteMemory()
        try:
            def policy(c): return Verdict.DENY if c.stage=="release" else Verdict.ALLOW
            r=await self.engine(policy,memory=m).run("x",state=lambda:State(1,1,1,0),scope="a",remember=True)
            self.assertEqual(r.status,"blocked"); self.assertEqual(m.recent("a"),())
        finally: m.close()

    async def test_persist_rejection_no_write(self):
        m=SQLiteMemory()
        try:
            def policy(c): return Verdict.DENY if c.stage=="persist" else Verdict.ALLOW
            r=await self.engine(policy,memory=m).run("x",state=lambda:State(1,1,1,0),scope="a",remember=True)
            self.assertEqual(r.status,"blocked"); self.assertEqual(m.recent("a"),())
        finally: m.close()

    async def test_timeout_and_budget(self):
        async def slow(c): await asyncio.sleep(1); return "late"
        e=Engine({"beta":slow},allow,Config(duration=.9,job_timeout=.02,max_jobs=2))
        r=await e.run("x",state=lambda:State(1,1,1,0))
        self.assertEqual(r.started,2)
        self.assertEqual(r.failed,2)
        self.assertEqual(r.status,"incomplete")

    async def test_caller_cancellation(self):
        entered=asyncio.Event(); cleaned=asyncio.Event()
        async def slow(c):
            entered.set()
            try: await asyncio.sleep(10)
            finally: cleaned.set()
        e=Engine({"beta":slow},allow,Config(duration=3))
        t=asyncio.create_task(e.run("x"))
        await asyncio.wait_for(entered.wait(),1)
        t.cancel()
        with self.assertRaises(asyncio.CancelledError): await t
        self.assertTrue(cleaned.is_set())

    async def test_gamma_requires_dependencies(self):
        e=Engine({"gamma":worker},allow,Config(duration=.4))
        r=await e.run("x")
        self.assertEqual(r.started,0); self.assertEqual(r.status,"incomplete")

if __name__=="__main__": unittest.main()
