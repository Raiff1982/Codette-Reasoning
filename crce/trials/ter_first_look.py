"""First look at Jonathan's TER objective, J(a,t), used directly to choose each action. Exploratory: practice runs only, no model.

The estimates of each term are simple stand-ins by the assistant. "J" has a fixed price per turn, "J+" one that rises as turns run short.
    python crce/trials/ter_first_look.py
"""
import sys,math,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from functools import partial
import event_driven as e, what_rhythm_is_good_at as w
class TER(e.Events):
    """Actions: read theta, read beta, combine, wait. Gains use only what is known now.
    read: chance that source changed since last read (assumed rate .5/s, more when novelty is high). combine: 1 if there is something new.
    S: the current answer's chance of being out of date is what makes reading worth it, so it sits inside the gain. W: a held-up new combination."""
    def __init__(self,lam,price,k,news,rng):
        super().__init__('none',1,k,news,rng);self.lam,self.price,self.k=lam,price,k;self.at={'theta':-2,'beta':-1};self.used=None;self.failed=False
    def __call__(self,t,state,failed,read,busy,ready,workers,left):
        self.failed|=failed;self.again=getattr(self,'again',False) or failed;out=[]
        lam=self.lam
        if self.price:lam*=((self.k['time']-t)/max(left,1))/.2      # a turn costs more when few are left for the time left
        J={}
        for d in('theta','beta'):
            if d in busy:continue
            rate=.5*(3 if state.novelty==1 else 1);p=1-math.exp(-rate*(t-self.at[d]))
            if d=='beta' and self.again:p=1
            J[d]=p-lam
        if ready and 'gamma' not in busy:
            f=(read['theta'][0],read['beta'][0]);J['gamma']=(1 if f!=self.used or(self.failed and read['beta'][1]>=0) else 0)-lam
        J['wait']=0
        for a in sorted(J,key=J.get,reverse=True):
            if a=='wait' or len(out)>=min(workers-len(busy),left):break
            out.append(a)
            if a=='gamma':self.used=f;self.failed=False
            else:
                self.at[a]=t
                if a=='beta':self.again=False
        return out
if __name__=='__main__':
    L=(.05,.1,.15,.2,.3,.4)
    arms={'plain':'plain','paced':'paced','hybrid':partial(e.Hybrid,'event'),**{f'J {l}':partial(TER,l,False) for l in L},**{f'J+{l}':partial(TER,l,True) for l in L}}
    P=e.table(arms,w.PRACTICE[:100]);e.show(P,arms)
    top={k:min(st.mean(P[k][a]) for a in arms) for k in w.KINDS}
    print('one for all',{a:round(st.mean(st.mean(P[k][a])/top[k] for k in w.KINDS),2) for a in arms})
    print('late finished',{a:st.mean(x<8 for x in P['late'][a]) for a in arms})
