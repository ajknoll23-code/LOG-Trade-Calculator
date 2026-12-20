#!/usr/bin/env python3
"""Compare historical rankings for the fixed IDP splash candidate."""
from __future__ import annotations
import argparse
from math import ceil
import json
from pathlib import Path

from idp_splash import annual,cohorts,registry,rate,read,HOLD
from long_horizon import spearman


def top(predictions,n):
    return {i for i,p in sorted(enumerate(predictions),key=lambda z:(-z[1],z[0]))[:n]}


def rank_metrics(rows,prior,k):
    # Use the same list and immutable GSIS sort for every arm and target.
    rows=sorted(rows,key=lambda r:(r['id'],r['year']))
    x=[r['future_points']/r['future_snaps'] for r in rows]
    a=[rate(r,prior,0) for r in rows]
    b=[rate(r,prior,k) for r in rows]
    n=ceil(len(rows)*.25)
    true_top=top(x,n)
    return {'n':len(rows),'top_quartile_review_count':n,'raw_rank':spearman(a,x),
            'damped_rank':spearman(b,x),'raw_top_hits':len(top(a,n)&true_top),
            'damped_top_hits':len(top(b,n)&true_top)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap',type=Path,required=True)
    p.add_argument('--annual',type=Path,required=True)
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    weights=read(a.raw/'league.json')['scoring_settings']
    source=read(a.results)['positions']
    ids=registry(a.snap/'players.csv',a.cache)
    years={y:annual(a.snap/f'snaps-{y}.csv',a.annual/f'ss-{y}.json',y,*ids,weights) for y in range(2017,2026)}
    rows=[r for r in cohorts(years) if r['year'] in HOLD and r['future_snaps']>=200]
    out={}
    for pos in ('LB','DB','DL'):
        prior=source[pos]['splash_prior_per_100']/100
        k=source[pos]['k']
        unique=[r for r in rows if r['pos']==pos]
        out[pos]={'pooled':rank_metrics(unique,prior,k),
         'blocks':{y:rank_metrics([r for r in unique if r['year']==y],prior,k) for y in HOLD}}
    a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
