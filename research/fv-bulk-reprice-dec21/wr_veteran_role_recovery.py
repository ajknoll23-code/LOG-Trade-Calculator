"""Descriptive return rates for established WR role-drop cohorts. Not a causal injury model."""
from argparse import ArgumentParser
from pathlib import Path
import json,math
import numpy as np
import pandas as pd

def wilson(k,n,z=1.96):
    if not n:return [None,None]
    r=k/n
    center=(r+z*z/(2*n))/(1+z*z/n)
    drift=z*math.sqrt(r*(1-r)/n+z*z/(4*n*n))/(1+z*z/n)
    return [round(center-drift,4),round(center+drift,4)]

def classify(d,age_low=27,age_high=31,share_drop=.15,maxgames=8):
    cohort=d[d.pos.eq('WR') & d.age.between(age_low,age_high) &
             d.prior_games.ge(12)&d.prior_snap.ge(.65)&d.prior_ppg.ge(7)].copy()
    delta=cohort.recent_snap-cohort.prior_snap
    down=cohort[cohort.current_games.between(4,maxgames)&delta.le(-share_drop)]
    healthy=cohort[cohort.current_games.ge(10)&delta.ge(-.05)]
    return {'decline':down,'stable':healthy}

def stats(d):
    d=d.copy()
    ppg=d.future1/d.games1.clip(lower=1)
    next_good=(d.games1.ge(8)&ppg.ge(.75*d.prior_ppg))
    n=len(d);k=int(next_good.sum())
    return {'n_seasons':n,'n_players':len(set(d.id)),'n_recovered':k,
            'recovered_share':round(k/n,4) if n else None,
            'wilson_naive_ignores_repetition':wilson(k,n),
            'next_year_total_points_median':float(d.future1.median()) if n else None,
            'median_prior_ppg':float(d.prior_ppg.median()) if n else None}

def main():
    p=ArgumentParser();p.add_argument('history',type=Path);p.add_argument('current',type=Path);a=p.parse_args()
    h=pd.read_csv(a.history).query('week==14')
    c=pd.read_csv(a.current).query('year==2026 and week==14')
    assert not h.duplicated(['year','id']).any() and not h[['future1','games1']].isna().any().any()
    res={}
    for label,lo,hi,m,g in [('main',27,31,.15,8),('broader_age',26,32,.15,8),('broader_decline',27,31,.10,9)]:
        z=classify(h,lo,hi,m,g)
        res[label]={name:stats(d) for name,d in z.items()}
    samples=['00-0036252','00-0036322','00-0036554']
    print(json.dumps({'definition':'Prior roles ≥65% offensive snaps and ≥12 games, prior scoring ≥7 PPG. Declined: 4–8 games and recent snap share down ≥15 percentage points. Recovered: ≥8 next-year games at ≥75% of prior PPG; comparison groups not causal.',
      'validation_scope':'2018–23 origin snapshots, Year 1 outcomes, repeated players across years, selection differs on durability by construction',
      'summaries':res,'current_named_cases':json.loads(c[c.id.isin(samples)][['id','age','prior_games','current_games','prior_ppg','current_ppg','prior_snap','recent_snap']].round(4).to_json(orient='records'))},indent=2))
if __name__=='__main__':main()
