#!/usr/bin/env python3
"""Compare two research-only intervals with exactly the same forecast center."""
from __future__ import annotations
import argparse
import json
from math import ceil, sqrt
from pathlib import Path
from statistics import mean
import stat_inputs as inputs

ALPHA=.20
K=35

def factor(n):
    assert n>0
    return sqrt(1+K/n)

def conformal(errors):
    values=sorted(errors)
    loc=ceil((len(values)+1)*(1-ALPHA))
    assert 1<=loc<=len(values)
    return values[loc-1]

def fit(rows):
    return {'constant':conformal(abs(r['residual']) for r in rows),
            'sample_aware':conformal(abs(r['residual'])/factor(r['n']) for r in rows)}

def interval(width,forecast=0.):
    assert width>=0
    return forecast-width,forecast+width

def score_interval(lo,hi,actual):
    assert hi>=lo
    return hi-lo + 2/ALPHA*(max(lo-actual,0)+max(actual-hi,0))

def metrics(rows,protocol,method):
    if not rows:
        return None
    envelopes=[interval(protocol[method]*(factor(x['n']) if method=='sample_aware' else 1.)) for x in rows]
    y=[r['residual'] for r in rows]
    return {'n': len(y),'coverage':mean(lo<=truth<=hi for (lo,hi),truth in zip(envelopes,y)),
            'mean_width':mean(hi-lo for lo,hi in envelopes),
            'interval_score':mean(score_interval(lo,hi,truth) for (lo,hi),truth in zip(envelopes,y))}

def compare(rows,protocol):
    return {m:metrics(rows,protocol,m) for m in protocol}

def run_rows(rows):
    report={}
    for p in inputs.POSITIONS:
        full=[r for r in rows if r['pos']==p and r['residual'] is not None]
        development=[r for r in full if r['y'] in inputs.FIT]
        fitted=fit(development)
        final=[r for r in full if r['y'] in inputs.FINAL]
        all_metrics=compare(final,fitted)
        groups={label:compare([r for r in final if lo<=r['n']<=hi],fitted)
                for label,lo,hi in [('15-30',15,30),('31-50',31,50),('51-100',51,100),('101+',101,1000)]}
        small=compare([r for r in final if r['n']<=50],fitted)
        years={y:compare([r for r in final if r['y']==y],fitted) for y in inputs.FINAL}
        ok={'interval_score_improves_3pct':all_metrics['sample_aware']['interval_score']<=.97*all_metrics['constant']['interval_score'],
            'improvement_in_two_seasons':sum(b['sample_aware']['interval_score']<b['constant']['interval_score'] for b in years.values())>=2,
            'overall_coverage_between_75_and_85pct':.75<=all_metrics['sample_aware']['coverage']<=.85,
            'small_coverage_decline_no_more_than_3pp':small['sample_aware']['coverage']>=small['constant']['coverage']-.03}
        report[p]={'trained_on':len(development),'fitted':fitted,'final':all_metrics,'final_by_sample':groups,
            'final_small':small,'final_by_year':years,'intermediate_2022':compare([r for r in full if r['y']==2022],fitted),
            'gates':ok,'passed':all(ok.values())}
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    league=json.loads((a.inputs/'league.json').read_text())
    assert league['league_id']=='1326679131051532288'
    w=league['scoring_settings']
    seasons={y:inputs.season(a.inputs/f'week-{y}.csv.gz',y,w) for y in range(2011,2026)}
    rows,_=inputs.construct(seasons)
    report={'target':'future per-opportunity efficiency residual, not dynasty price','nominal_coverage':1-ALPHA,
            'report':run_rows(rows)}
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
