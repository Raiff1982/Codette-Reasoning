"""Two controls the specification asks for, on its own simulated task: random starting phases, and plain turn-taking.

plain3 takes turns over only theta, beta and gamma. With --three the rhythms also skip delta and alpha, so nobody has a head
start. The trial logic is copied from experiments/ablation.py. No model.   python crce/trials/controls.py [--three]
"""
import sys,random,math,statistics as st
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));THREE='--three' in sys.argv
from crce.rhythm import *
from experiments.ablation import DT,HORIZON,CAP,SERVICE
ARMS=['sequential','plain3','fixed','adaptive','phase','pac','coupled'];N=400
def trial(a):
    seed,arm,rand=a;rng=random.Random(seed);ta,ba=rng.uniform(.1,3),rng.uniform(.1,3);s=State(*[rng.random() for _ in range(4)])
    ctl=Controller(Mode(arm)) if arm in [m.value for m in Mode] else None
    if ctl and rand: pr=random.Random(seed+10**6);ctl.phases=[pr.uniform(0,TAU) for _ in range(5)]
    order=DOMAINS if arm=='sequential' else ('theta','beta','gamma');got=set();act=None;starts=k=0
    for step in range(1,int(HORIZON/DT)+1):
        t=step*DT
        if act and act[0]<=step:
            _,d,v=act;act=None
            if d in('theta','beta') and v:got.add(d)
            if d=='gamma' and v:return arm,rand,seed,1,t,starts
        if ctl:due=ctl.step(s,DT).due
        else:
            due=(order[k%len(order)],) if act is None else ()
            k+=bool(due)
        for d in sorted(due,key=lambda d:(DOMAINS.index(d)-starts)%5):
            if THREE and d in('delta','alpha') and arm!='sequential':continue
            if act or starts>=CAP or(d=='gamma' and not{'theta','beta'}<=got):continue
            v=t>=ta if d=='theta' else t>=ba if d=='beta' else True
            starts+=1;act=(step+SERVICE,d,v)
    return arm,rand,seed,0,HORIZON,starts
if __name__=='__main__':
    with Pool(3) as p:R=p.map(trial,[(s,a,r) for s in range(N) for a in ARMS for r in(0,1)],chunksize=50)
    D={(a,r,s):(ok,l,j) for a,r,s,ok,l,j in R};rng=random.Random(1)
    for r in(0,1):
        print('RANDOM START' if r else 'ALL START AT ZERO')
        for a in ARMS:
            x=[D[a,r,s] for s in range(N)];d=[D[a,r,s][1]-D['adaptive',r,s][1] for s in range(N)]
            b=sorted(st.mean(rng.choices(d,k=N)) for _ in range(1000))
            print(f"  {a:10} done {100*st.mean(i[0] for i in x):5.1f}%  latency {st.mean(i[1] for i in x):.2f}s jobs {st.mean(i[2] for i in x):4.1f}  vs adaptive {st.mean(d):+.2f} [{b[25]:+.2f},{b[974]:+.2f}]")
