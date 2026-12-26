"""Virtual-time scheduler ablation. No model; all jobs synthetic and equal cost.
Common seeds, workload, service time, horizon and job cap.
"""
import argparse
import csv
import json
import random
import statistics
from pathlib import Path
from crce.rhythm import Controller, State, Mode, DOMAINS

ARMS=("sequential","fixed","adaptive","phase","pac","coupled")
DT=.005
HORIZON=8
CAP=40
SERVICE=16  # 80 ms per simulated job, one worker
def trial(seed,arm):
    rng=random.Random(seed)
    # Two independently arriving evidence revisions. Completion requires both
    # acquired after their arrival, followed by gamma. A change is a synthetic
    # data-availability event, independent of controller phase.
    theta_at=rng.uniform(.1,3.)
    beta_at=rng.uniform(.1,3.)
    uncertainty=rng.random()
    complexity=rng.random()
    novelty=rng.random()
    load=rng.random()
    ctl=Controller(Mode(arm)) if arm!="sequential" else None
    acquired=set()
    active=None
    starts=skips=0
    latency=None
    seq_index=0
    gamma_events=0
    for step in range(1,int(HORIZON/DT)+1):
        t=step*DT
        if active and active[0]<=step:
            _,d,valid=active
            active=None
            if d in ("theta","beta") and valid: acquired.add(d)
            if d=="gamma" and valid and latency is None: latency=t
        if ctl:
            due=ctl.step(State(uncertainty,complexity,novelty,load),DT).due
        else:
            # Work-conserving round-robin, no rhythm, same cost and cap.
            due=(DOMAINS[seq_index%5],) if active is None else ()
            if due: seq_index+=1
        gamma_events+="gamma" in due
        for d in sorted(due,key=lambda d:(DOMAINS.index(d)-starts)%5):
            if active or starts>=CAP or (d=="gamma" and not {"theta","beta"}<=acquired):
                skips+=1; continue
            valid=(t>=theta_at if d=="theta" else t>=beta_at if d=="beta"
                   else {"theta","beta"}<=acquired if d=="gamma" else True)
            starts+=1
            active=(step+SERVICE,d,valid)
        if latency is not None: break
    return dict(seed=seed,arm=arm,success=int(latency is not None),
                latency_s=latency,penalized_latency_s=latency if latency is not None else HORIZON,
                jobs=starts,skips=skips,gamma_events=gamma_events)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seeds",type=int,default=100)
    p.add_argument("--out",type=Path,default=Path("results"))
    a=p.parse_args()
    if a.seeds<1: p.error("seeds must be positive")
    rows=[trial(seed,arm) for seed in range(a.seeds) for arm in ARMS]
    summary={}
    for arm in ARMS:
        subset=[r for r in rows if r["arm"]==arm]
        summary[arm]={k:round(statistics.mean(r[k] for r in subset),4)
                      for k in ("success","penalized_latency_s","jobs","skips","gamma_events")}
    # Paired bootstrap of difference in penalized latency vs adaptive arm.
    baseline={r["seed"]:r for r in rows if r["arm"]=="adaptive"}
    for arm in ARMS:
        diffs=[r["penalized_latency_s"]-baseline[r["seed"]]["penalized_latency_s"]
               for r in rows if r["arm"]==arm]
        rng=random.Random(923)
        boot=sorted(statistics.mean(rng.choices(diffs,k=len(diffs))) for _ in range(1000))
        summary[arm]["paired_latency_delta_vs_adaptive_s"]=round(statistics.mean(diffs),4)
        summary[arm]["bootstrap_95pct"]=[round(boot[25],4),round(boot[974],4)]
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/"ablation_rows.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    report={"scope":"synthetic virtual-time scheduler; not LLM quality",
            "seeds":a.seeds,"dt_s":DT,"horizon_s":HORIZON,"job_cap":CAP,
            "service_s":SERVICE*DT,"workers":1,"summary":summary}
    (a.out/"ablation_summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
