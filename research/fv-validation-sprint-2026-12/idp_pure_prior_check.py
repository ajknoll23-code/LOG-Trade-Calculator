#!/usr/bin/env python3
"""Test whether damping direction wins even versus a stronger plain prior."""
import argparse
import json
from pathlib import Path
from statistics import mean

from idp_splash import annual,registry,cohorts,bands,rate,DEV,HOLD,read
from idp_robustness import aggregate_weekly

def scout_history(ydata,history):
    full=list(cohorts(ydata))
    report={}
    for p in ('DB','LB','DL'):
        prior=history['positions'][p]['splash_prior_per_100']/100
        k=history['positions'][p]['k']
        tr=[r for r in full if r['pos']==p and r['year'] in DEV]
        held=[r for r in full if r['pos']==p and r['year'] in HOLD]
        band={b:mean(q) for b in ('200-399','400-699','700-999','1000+')
              if (q:=[r['future_snaps'] for r in tr if bands(r['snaps'])==b])}
        def metrics(data):
            known=[r for r in data if r['future_snaps']>=200]
            forms={'observed':lambda z:rate(z,prior,0),
              'damped':lambda z:rate(z,prior,k),
              'pure_prior':lambda z:z['tackles']/z['snaps']+prior}
            return {m:{'rate_mae_per_100':100*mean(abs(f(r)-r['future_points']/r['future_snaps']) for r in known),
                       'points_mae':mean(abs(f(r)*band[bands(r['snaps'])]-r['future_points']) for r in data)} for m,f in forms.items()}
        report[p]={'whole':metrics(held),'by_anchor':{y:metrics([r for r in held if r['year']==y]) for y in HOLD}}
    return report

def scout_2026(y2025,current,history):
    report={}
    for p in ('DB','LB','DL'):
        prior=history['positions'][p]['splash_prior_per_100']/100
        k=history['positions'][p]['k']
        rows=[]
        for pid,r in y2025['joined'].items():
            actual=current['joined'].get(pid)
            if r['labels']!={p} or r['snaps']<200 or not actual or actual['snaps']<200:
                continue
            raw=r['full_points']/r['snaps']
            target=actual['full_points']/actual['snaps']
            rows.append((abs(raw-target),abs(raw + rate(r,prior,k)-rate(r,prior,0)-target),
                         abs(raw + prior-r['splash']/r['snaps']-target)))
        report[p]={'n':len(rows),'full_log_rate_mae_per_100':
                   {m:100*mean(x[i] for x in rows) for i,m in enumerate(('observed','damped','pure_prior'))}}
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap',type=Path,required=True)
    p.add_argument('--annual',type=Path,required=True)
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    score=read(a.raw/'league.json')['scoring_settings']
    ids=registry(a.snap/'players.csv',a.cache)
    seasons={y:annual(a.snap/f'snaps-{y}.csv',a.annual/f'ss-{y}.json',y,*ids,score) for y in range(2017,2026)}
    partial=annual(a.snap/'snaps-2026.csv',aggregate_weekly(a.snap,range(1,15)),2026,*ids,score,weeks=set(range(1,15)))
    hist=read(a.results)
    o={'historical':scout_history(seasons,hist),'independent_2026':scout_2026(seasons[2025],partial,hist)}
    a.out.write_text(json.dumps(o,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    main()
