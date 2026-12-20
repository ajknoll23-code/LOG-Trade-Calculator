#!/usr/bin/env python3
"""Paired historical and preseason age transport checks, never refits."""
from __future__ import annotations
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random
from statistics import mean
import sys

from long_horizon import (annual,bio,opportunities_by_team,rows,current_age,interp,
    KNOTS,HOLD,spearman,live,normalizer)
ROOT=Path(__file__).resolve().parents[2]
import stat_inputs as inp
sys.path.insert(0,str(ROOT/'research'/'age-curve-v2'))
import age_curve_v2_phase5_prospective_evaluator as preseason

DRAWS=6000

def cluster_ci(paired):
    store=defaultdict(list)
    for player,delta in paired:
        store[player].append(delta)
    x=[(sum(d),len(d)) for d in store.values()]
    rng=random.Random(20261220)
    results=[]
    for _ in range(DRAWS):
        sample=rng.choices(x,k=len(x))
        results.append(sum(n for n,k in sample)/sum(k for n,k in sample))
    results.sort()
    return {'player_clusters':len(x),'point_estimate':mean(d for p,d in paired),
            'percentile_range':[results[int(.025*DRAWS)],results[int(.975*DRAWS)-1]]}

def historical(data,receipts,out,cfg):
    league=json.loads((data/'league.json').read_text())
    s={y:annual(data/f'week-{y}.csv.gz',league['scoring_settings'],y) for y in range(2013,2026)}
    team=opportunities_by_team(receipts/'games.csv')
    allrows,_=rows(s,bio(receipts/'players.csv'),team)
    report={}
    for p,b in out['positions'].items():
        hold=[r for r in allrows if r['year'] in HOLD and r['pos']==p]
        assert len(hold)==b['holdout_n']
        knots=[b['age_knots'][str(k)] for k in KNOTS]
        scored=[]
        for r in hold:
            base=r['rate']*b['fit_workload'][r['band']]
            old=base*b['calibration_scales']['incumbent_shape']*current_age(r,cfg)
            new=base*b['calibration_scales']['continuous_age']*interp(KNOTS,knots,r['age'])
            future=[]
            for y in (r['year']+1,r['year']+2):
                f=s[y].get(r['id'])
                future.append(17*f['points']/normalizer(f,y,team) if f else 0.)
            assert abs(.65*future[0]+.35*future[1]-r['outcome'])<=1e-9
            scored.append(r|dict(old=old,new=new,future=future))
        def compare(rated,a=.65):
            if not rated:return None
            outcomes=[a*r['future'][0]+(1-a)*r['future'][1] for r in rated]
            control=[abs(r['old']-y) for r,y in zip(rated,outcomes)]
            shadow=[abs(r['new']-y) for r,y in zip(rated,outcomes)]
            return {'n':len(rated),'incumbent_mae':mean(control),'continuous_mae':mean(shadow),
                    'delta':mean(c-b for b,c in zip(control,shadow))}
        report[p]={'paired_player_cluster_interval':cluster_ci([(r['id'],abs(r['new']-r['outcome'])-
                                                abs(r['old']-r['outcome'])) for r in scored]),
                   'by_age':{label:compare([r for r in scored if lo<=r['age']<hi])
                             for label,lo,hi in [('under_25',20,25),('25_to_28',25,29),('29_plus',29,46)]},
                   'outcome_year_weight_sensitivity':{a:compare(scored,a) for a in (1,.65,.50,.35,0)}}
    return report

def transport(historical_fit):
    frozen=preseason.read_json(preseason.FROZEN_PATH)
    assert frozen['deployment_authorized'] is False
    ev=preseason.load_model_evaluator()
    realized=preseason.read_json(preseason.OUTCOMES_PATH)
    ev.validate_outcomes(realized)
    assert set(range(1,15))<=set(ev.completed_outcome_weeks(realized))
    maps=ev.build_week_maps(realized)
    r={}
    control=frozen['variants']['deployed_control']
    old_variants=frozen['variant_manifest']
    for start,end in ((1,7),(8,14),(1,14)):
        allrows=preseason.aggregate_realized(sorted(frozen['players']),list(range(start,end+1)),maps)
        rec={}
        for p in inp.POSITIONS:
            keys=sorted(k for k,row in frozen['players'].items() if row['pos']==p)
            truth=[allrows[k]['total_points'] for k in keys]
            old_shapes={v:spearman([frozen['variants'][v][k]['value'] for k in keys],truth) for v in old_variants}
            knots=[historical_fit['positions'][p]['age_knots'][str(k)] for k in KNOTS]
            new=[]; no=[]
            for k in keys:
                entry=frozen['players'][k]
                denom=entry['deployed_age_mult']
                assert denom>0 and abs(denom-control[k]['age_mult'])<1e-12
                neutral=control[k]['value']/denom
                no.append(neutral)
                new.append(neutral*interp(KNOTS,knots,entry['age']))
            rec[p]={'rows':len(keys),'preseason_frozen_controls':old_shapes,'historical_curve_transport':spearman(new,truth),
                    'no_age_transport':spearman(no,truth)}
        r[f'{start}-{end}']=rec
    return r

def main():
    ar=argparse.ArgumentParser(description=__doc__)
    ar.add_argument('--history',type=Path,required=True)
    ar.add_argument('--weekly',type=Path,required=True)
    ar.add_argument('--receipts',type=Path,required=True)
    ar.add_argument('--out',type=Path,required=True)
    a=ar.parse_args()
    fit=json.loads(a.history.read_text())
    payload={'research_only':True,
        'historical_robustness':historical(a.weekly,a.receipts,fit,live.load_from_html(ROOT/'index.html')),
        'age_2026_transport':transport(fit)}
    a.out.write_text(json.dumps(payload,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
