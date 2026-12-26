"""Does each rhythm finish when voices take as long as a real model? Stand-in text, simulated clock, one worker, 30 s.

30 random states per setting. theta costs one voice, beta two, gamma one and a half.   python crce/trials/voice_length.py
"""
import asyncio,sys,random
from pathlib import Path
from multiprocessing import Pool
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
import crce,keep_turns
crce_fair=keep_turns.load()
class Loop(asyncio.SelectorEventLoop):
    now=0.
    def time(s):return s.now
    def _run_once(s):
        if not s._ready and s._scheduled:s.now=max(s.now,s._scheduled[0]._when)
        super()._run_once()
class Clock:
    @staticmethod
    def monotonic():return asyncio.get_running_loop().time()
def one(a):
    pk,mode,cost,seed=a;P={'as sent':crce,'keeps place':crce_fair}[pk];P.engine.time=Clock;r=random.Random(seed);s=P.State(*[r.random() for _ in range(4)])
    def h(c):
        async def f(x):await asyncio.sleep(c);return 'x'
        return f
    l=Loop();x=l.run_until_complete(P.Engine({'theta':h(cost),'beta':h(2*cost),'gamma':h(1.5*cost)},lambda c:P.Verdict.ALLOW,P.Config(mode=mode,duration=30,tick=.01,job_timeout=30,concurrency=1)).run('q',state=lambda:s));l.close()
    first=next((i for i,t in enumerate([t for t in x.trace if t[0]=='accepted']) if t[1]=='gamma'),None)
    return pk,mode,cost,x.status=='complete',first
if __name__=='__main__':
    N=30;J=[(p,m,c,s) for p in('as sent','keeps place') for m in('fixed','adaptive','phase','pac','coupled') for c in(.1,.5,2) for s in range(N)]
    with Pool(4) as p:R=p.map(one,J,chunksize=10)
    for pk in('as sent','keeps place'):
        for m in('fixed','adaptive','phase','pac','coupled'):print(f'{pk:12}{m:9}',' '.join(f"voice {c}s: {sum(r[3] for r in R if r[:3]==(pk,m,c)):2}/{N}" for c in(.1,.5,2)))
