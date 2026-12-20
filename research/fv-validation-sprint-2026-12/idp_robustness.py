#!/usr/bin/env python3
"""Check the successful component test on clustered history and later 2026 data."""
from __future__ import annotations
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean

from age_robustness import cluster_ci
from idp_splash import annual,registry,cohorts,bands,rate,DEV,HOLD,P,read


def aggregate_weekly(folder,weeks):
    out={}
    for w in weeks:
        seen=set()
        receipt=read(folder/f'defense-w{w}.json')
        if not isinstance(receipt,list) or len(receipt)<1000:
            raise ValueError(f'Week {w} Sleeper raw-stat receipt looks incomplete')
        for r in receipt:
            sid=str(r['player_id'])
            assert sid not in seen and int(r['week'])==w and int(r['season'])==2026 and r['season_type']=='regular'
            seen.add(sid)
            place=out.setdefault(sid,dict(player_id=sid,season=2026,season_type='regular',player=r['player'],
                                           stats=defaultdict(float)))
            for key,v in r['stats'].items():
                if type(v) in (int,float):
                    place['stats'][key]+=v
    return list(out.values())

def movement(r,p,k):
    return rate(r,p,k)-rate(r,p,0)

def evaluate(history,new):
    ks={p:v['k'] for p,v in history['positions'].items()}
    priors={p:v['splash_prior_per_100']/100 for p,v in history['positions'].items()}
    rows=list(cohorts(new))
    returns={}
    for p in P:
        q=priors[p]
        k=ks[p]
        train=[r for r in rows if r['pos']==p and r['year'] in DEV]
        means={b:mean(z) for b in set(bands(r['snaps']) for r in train)
               if (z:=[r['future_snaps'] for r in train if b==bands(r['snaps'])])}
        test=[r for r in rows if r['pos']==p and r['year'] in HOLD]
        all_points=[]
        per_rate=[]
        for r in test:
            b,c=rate(r,q,0),rate(r,q,k)
            y=r['future_points']
            n=means[bands(r['snaps'])]
            all_points.append((r['id'],abs(c*n-y)-abs(b*n-y)))
            if r['future_snaps']>=200:
                z=y/r['future_snaps']
                per_rate.append((r['id'],100*(abs(c-z)-abs(b-z))))
        estimated=history['positions'][p]['holdout']
        assert abs(mean(d for _,d in per_rate)-(estimated['smoothed_splash']['rate_mae_per_100']-
            estimated['raw']['rate_mae_per_100']))<1e-10
        returns[p]={'rate_error_delta':cluster_ci(per_rate),'total_points_error_delta':cluster_ci(all_points)}
    return returns

def transport(old,actual,history):
    rows={p:[] for p in P}
    for pid,a in old['joined'].items():
        if a['snaps']<200 or len(a['labels'])!=1 or pid not in actual['joined']:
            continue
        b=actual['joined'][pid]
        if b['snaps']<200:
            continue
        p=next(iter(a['labels']))
        base=(a['tackles']+a['splash'])/a['snaps']
        change=movement(a,history['positions'][p]['splash_prior_per_100']/100,history['positions'][p]['k'])
        observed=(b['tackles']+b['splash'])/b['snaps']
        # Full scoring sensitivity holds every non-targeted category fixed.
        full=a['full_points']/a['snaps']
        full_out=b['full_points']/b['snaps']
        rows[p].append((base,base+change,observed,full,full+change,full_out))
    return {p:{'n':len(lst),'mapped':{'raw':100*mean(abs(x-z) for x,y,z,a,b,c in lst),
                    'damped':100*mean(abs(y-z) for x,y,z,a,b,c in lst)},
               'full_log':{'raw':100*mean(abs(a-c) for x,y,z,a,b,c in lst),'damped':100*mean(abs(b-c) for x,y,z,a,b,c in lst)}}
            for p,lst in rows.items() if lst}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--snap-receipts',type=Path,required=True)
    ap.add_argument('--sleeper-annual',type=Path,required=True)
    ap.add_argument('--sleeper-audit',type=Path,required=True)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--primary-results',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    weights=read(a.sleeper_audit/'league.json')['scoring_settings']
    ids=registry(a.snap_receipts/'players.csv',a.cache)
    years={y:annual(a.snap_receipts/f'snaps-{y}.csv',a.sleeper_annual/f'ss-{y}.json',y,*ids,weights)
           for y in range(2017,2026)}
    history=read(a.primary_results)
    transferable={}
    for lo,hi in ((1,7),(8,14),(1,14)):
        weeks=set(range(lo,hi+1))
        raw=aggregate_weekly(a.snap_receipts,sorted(weeks))
        late=annual(a.snap_receipts/'snaps-2026.csv',raw,2026,*ids,weights,weeks=weeks)
        transferable[f'{lo}-{hi}']=transport(years[2025],late,history)
    out={'historical_player_clusters':evaluate(history,years),'independent_2026_rate_transport':transferable,
         'research_only':True}
    a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    main()
