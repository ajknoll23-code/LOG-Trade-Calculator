#!/usr/bin/env python3
"""Inspect persistent splash-play outliers without retuning the registered model."""
import argparse
import json
from pathlib import Path
from statistics import mean

from idp_splash import annual,cohorts,registry,rate,read,HOLD

def outcome(history,data):
    results={}
    for pos in ('LB','DB'):
        candidate=history['positions'][pos]
        prior=candidate['splash_prior_per_100']/100
        k=candidate['k']
        groups={g:[] for g in ('repeat_high','recent_high_only','not_enough_prior','not_high_splash')}
        for r in cohorts(data):
            if r['year'] not in HOLD or r['pos']!=pos or r['future_snaps']<200:continue
            old=data[r['year']-1]['joined'].get(r['id'])
            if r['splash']/r['snaps']<1.5*prior:
                key='not_high_splash'
            elif not old or old['snaps']<300:
                key='not_enough_prior'
            elif old['splash']/old['snaps']>=1.5*prior:
                key='repeat_high'
            else:
                key='recent_high_only'
            groups[key].append(r)
        results[pos]={}
        for key,rows in groups.items():
            if not rows:
                results[pos][key]={'n':0}
                continue
            z=[r['future_points']/r['future_snaps'] for r in rows]
            results[pos][key]={'n':len(rows),
                'raw_mae_per_100':100*mean(abs(rate(r,prior,0)-v) for r,v in zip(rows,z)),
                'damped_mae_per_100':100*mean(abs(rate(r,prior,k)-v) for r,v in zip(rows,z)),
                'raw_mean_bias_per_100':100*mean(rate(r,prior,0)-v for r,v in zip(rows,z)),
                'damped_mean_bias_per_100':100*mean(rate(r,prior,k)-v for r,v in zip(rows,z))}
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap',type=Path,required=True)
    p.add_argument('--annual',type=Path,required=True)
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    weights=read(a.raw/'league.json')['scoring_settings']
    ids=registry(a.snap/'players.csv',a.cache)
    data={y:annual(a.snap/f'snaps-{y}.csv',a.annual/f'ss-{y}.json',y,*ids,weights) for y in range(2017,2026)}
    result=outcome(read(a.results),data)
    a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
