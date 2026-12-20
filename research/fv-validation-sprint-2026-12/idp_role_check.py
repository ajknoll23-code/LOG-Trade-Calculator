#!/usr/bin/env python3
"""Retrospective robustness check: broad versus nominal subtype splash priors."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from statistics import mean

from idp_splash import annual,cohorts,registry,rate,read,DEV,HOLD

def role(r):
    counts=r['role_snaps']
    assert sum(counts.values())<=r['snaps']
    if not counts:
        return 'unknown'
    label=max(counts,key=counts.get)
    return label if counts[label]/r['snaps']>=.8 else 'unknown'

def compute(data,base):
    full=list(cohorts(data))
    rq={}
    for p in ('DL','DB'):
        stat=base['positions'][p]
        prior=stat['splash_prior_per_100']/100
        k=stat['k']
        tr=[r for r in full if r['pos']==p and r['year'] in DEV]
        held=[r for r in full if r['pos']==p and r['year'] in HOLD and r['future_snaps']>=200]
        topics=('corner','safety') if p=='DB' else ('edge','interior')
        models={}
        for t in topics:
            rows=[r for r in tr if role(r)==t]
            n=sum(r['snaps'] for r in rows)
            valid=len(rows)>=20 and n>=30000
            q=((sum(r['splash'] for r in rows)+15000*prior)/(n+15000)) if valid else prior
            models[t]={'training_n':len(rows),'training_snaps':n,'prior_per_100':100*q,'valid':valid}
        def comp(rows):
            if not rows:return None
            scores=[]
            for r in rows:
                exact=100*r['future_points']/r['future_snaps']
                b=rate(r,prior,k)*100
                c=rate(r,models.get(role(r),{}).get('prior_per_100',100*prior)/100,k)*100
                scores.append((abs(b-exact),abs(c-exact)))
            return {'n':len(rows),'broad_mae':mean(a for a,b in scores),'subtype_mae':mean(b for a,b in scores)}
        rq[p]={'reference_prior_per_100':100*prior,'training_subtypes':models,'heldout':comp(held),
              'heldout_by_role':{t:comp([r for r in held if role(r)==t]) for t in (*topics,'unknown')},
              'heldout_by_anchor':{a:comp([r for r in held if r['year']==a]) for a in HOLD}}
    return rq

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap',type=Path,required=True)
    p.add_argument('--annual',type=Path,required=True)
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    ids=registry(a.snap/'players.csv',a.cache)
    weights=read(a.raw/'league.json')['scoring_settings']
    source={y:annual(a.snap/f'snaps-{y}.csv',a.annual/f'ss-{y}.json',y,*ids,weights) for y in range(2017,2026)}
    a.out.write_text(json.dumps(compute(source,read(a.results)),sort_keys=True,indent=2)+'\n')
