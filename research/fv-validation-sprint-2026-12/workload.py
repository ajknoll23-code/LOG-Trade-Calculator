#!/usr/bin/env python3
"""Forward test of late-season workload momentum with efficiency held fixed."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from statistics import mean
from long_horizon import annual,bio,opportunities_by_team,rows,bounds,normalizer,weighted_median,HOLD,DEVELOP
import stat_inputs as inp

SLOPES=(0,.10,.20,.30)
METHODS=('band','carry_forward','late_trend')
BANDS=('50-99','100-174','175-249','250+')

def trend(early,late,weeks):
    assert early>=0 and late>=0 and weeks>8 and early+late>0
    return bounds((late/(weeks-8)-early/8)/((early+late)/weeks),-1.,1.)

def fit_bands(dev):
    means={b:mean(z) for b in BANDS if (z:=[r['future_volume'] for r in dev if r['band']==b])}
    return {b:means[min(means,key=lambda x:(abs(BANDS.index(x)-BANDS.index(b)),BANDS.index(x)))] for b in BANDS}

def with_slope(base,move,slope):
    assert base>=0 and -1<=move<=1 and 0<=slope<=.30
    return base*bounds(1+slope*move,.70,1.30)

def evaluate(scope,slope,base_calibration):
    return {m:{'opportunity_mae':mean(abs(r['future_volume']-forecast(r,slope,m)) for r in scope),
               'point_mae':mean(abs(r['outcome']-base_calibration[m]*r['rate']*forecast(r,slope,m)) for r in scope)}
            for m in METHODS}

def forecast(r,s,m):
    if m=='band':return r['band_rate']
    if m=='carry_forward':return r['carry_rate']
    assert m=='late_trend'
    return with_slope(r['band_rate'],r['trend'],s)

def run(data,receipts):
    score=json.loads((data/'league.json').read_text())['scoring_settings']
    teams=opportunities_by_team(receipts/'games.csv')
    schedules={y:annual(data/f'week-{y}.csv.gz',score,y) for y in range(2013,2026)}
    cohort,_=rows(schedules,bio(receipts/'players.csv'),teams)
    result={}
    for p in inp.POSITIONS:
        dataset=[r for r in cohort if r['pos']==p]
        dev=[r for r in dataset if r['year'] in DEVELOP]
        final=[r for r in dataset if r['year'] in HOLD]
        band=fit_bands(dev)
        for r in dataset:
            y=r['year']
            actual=schedules[y][r['id']]
            r.update(band_rate=band[r['band']],carry_rate=17*actual['opps']/normalizer(actual,y,teams),
                     trend=trend(actual['early_opps'],actual['late_opps'],inp.total_weeks(y)))
        train_errors={s:mean(abs(r['future_volume']-forecast(r,s,'late_trend')) for r in dev) for s in SLOPES}
        s=min(SLOPES,key=lambda x:(train_errors[x],x))
        scales={}
        for m in METHODS:
            preds=[r['rate']*forecast(r,s,m) for r in dev]
            scales[m]=weighted_median((r['outcome']/x,x) for r,x in zip(dev,preds))
        total=evaluate(final,s,scales)
        blocks={y:evaluate([r for r in final if r['year']==y],s,scales) for y in HOLD}
        w=total['late_trend']
        checks={'pooled_volume_5pct_better_than_both':w['opportunity_mae']<=.95*min(total[t]['opportunity_mae'] for t in METHODS[:2]),
            'not_worse_than_band_in_both_blocks':all(x['late_trend']['opportunity_mae']<=x['band']['opportunity_mae'] for x in blocks.values()),
            'pooled_points_not_worse_than_best_control':w['point_mae']<=min(total[t]['point_mae'] for t in METHODS[:2])}
        result[p]={'training_n':len(dev),'holdout_n':len(final),'development_grid':train_errors,'slope':s,
            'holdout':total,'by_anchor':blocks,'gates':checks,'passed':all(checks.values())}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--weekly',type=Path,required=True)
    p.add_argument('--receipts',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(run(a.weekly,a.receipts),indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    main()
