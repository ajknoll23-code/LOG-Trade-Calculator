#!/usr/bin/env python3
"""Two-future-season RB/WR age and workload-retention experiments."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
from datetime import date
import gzip
import json
from math import floor, sqrt
from pathlib import Path
import re
from statistics import mean
import sys

import stat_inputs as inp
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'/'validation'))
import snapshot_values as live

DEVELOP=range(2014,2019)
HOLD=(2021,2023)
KNOTS=(21,23,25,27,29,31,33,35)
PEAK={'RB':27,'WR':29}
MODELS=('no_age','incumbent_shape','continuous_age','workload_retention')

def bounds(n,lo,hi):
    assert lo<=hi
    return min(hi,max(lo,n))

def canon_team(n):
    return {'LA':'LAR','JAC':'JAX','STL':'LAR','SD':'LAC','OAK':'LV'}.get(n,n)

def opportunities_by_team(filepath):
    times=Counter()
    with filepath.open() as f:
        for game in csv.DictReader(f):
            y=int(game['season'])
            if y<2013 or y>2025 or game['game_type']!='REG' or not game['result']:
                continue
            for club in ('home_team','away_team'):
                t=canon_team(game[club])
                times[y,t]+=1
    assert times[2022,'BUF']==16 and times[2022,'CIN']==16
    assert set(times.values())=={16,17}
    return times

def bio(path):
    identities={}
    with path.open() as f:
        for row in csv.DictReader(f):
            key=row['gsis_id']
            if not key or not row['birth_date']:
                continue
            b=date.fromisoformat(row['birth_date'])
            e=int(row['rookie_season']) if row['rookie_season'].isdigit() else 0
            if key in identities:
                assert identities[key]==(b,e),key
            identities[key]=b,e
    return identities

def annual(archive,weights,y):
    raw=defaultdict(lambda:dict(opps=0,points=0.,games=0,teams=set(),labels=set(),early_opps=0,late_opps=0))
    seen=set()
    coverage=Counter()
    with gzip.open(archive,'rt') as f:
        for row in csv.DictReader(f):
            if row['season_type']!='REG':
                continue
            assert int(row['season'])==y
            coverage[int(row['week'])]+=1
            if row['position'] not in inp.POSITIONS:
                continue
            pid=row['player_id']
            key=pid,row['game_id']
            assert key not in seen and re.fullmatch('00-[0-9]{7}',pid)
            seen.add(key)
            opps,pts=inp.game(row,weights)
            r=raw[pid]
            r['opps']+=sum(opps)
            r['early_opps' if int(row['week'])<=8 else 'late_opps']+=sum(opps)
            r['points']+=sum(pts)
            r['games']+=int(sum(opps)>0)
            r['teams'].add(canon_team(row['team']))
            r['labels'].add(row['position'])
    assert set(coverage)==set(range(1,inp.total_weeks(y)+1)) and min(coverage.values())>500
    return raw

def max_games(y):
    return 16 if y<=2020 else 17

def normalizer(row,year,team_games):
    if row and len(row['teams'])==1:
        t=next(iter(row['teams']))
        return team_games.get((year,t),max_games(year))
    return max_games(year)

def role_band(n):
    return '50-99' if n<100 else '100-174' if n<175 else '175-249' if n<250 else '250+'

def horizon(schedules,year,player,team_games,field):
    q=[]
    for y in (year+1,year+2):
        r=schedules[y].get(player)
        q.append(17*r[field]/normalizer(r,y,team_games) if r else 0.)
    return .65*q[0]+.35*q[1]

def weighted_median(sample):
    items=sorted(sample)
    target=sum(w for x,w in items)/2
    acc=0.
    assert target>0
    for x,w in items:
        acc+=w
        if acc>=target:
            return x
    raise AssertionError('nonempty sample required')

def retention(games,opportunities):
    return bounds(((games+4*.75)/(opportunities+4))/.75,.70,1.25)

def rows(sched,ages,team_games):
    result=[]
    exclusions=Counter()
    for y in (*DEVELOP,*HOLD):
        for pid,r in sorted(sched[y].items()):
            n=r['opps']
            if n<50 or r['games']<4:
                continue
            if len(r['labels'])!=1 or pid not in ages:
                exclusions[y]+=1
                continue
            bd,rookie=ages[pid]
            age=(date(y,12,31)-bd).days/365.2425
            if not 20<=age<=45:
                exclusions[y]+=1
                continue
            a=r['points']/n
            previous=sched[y-1].get(pid)
            use_previous=previous is not None and previous['opps']>=25
            if use_previous:
                a=.7*a+.3*previous['points']/previous['opps']
            if a<=0:
                exclusions[y]+=1
                continue
            active=r['games']
            denom=normalizer(r,y,team_games)
            if previous or 0<rookie<y:
                active+=0 if previous is None else previous['games']
                denom+=normalizer(previous,y-1,team_games)
            active=min(denom,active)
            result.append(dict(year=y,id=pid,pos=next(iter(r['labels'])),age=age,
                band=role_band(n),rate=a,retention=retention(active,denom),
                outcome=horizon(sched,y,pid,team_games,'points'),
                future_volume=horizon(sched,y,pid,team_games,'opps')))
    return result,dict(exclusions)

def interp(knots,multipliers,age):
    if age<=knots[0]: return multipliers[0]
    for i,(lo,hi) in enumerate(zip(knots,knots[1:])):
        if age<=hi:
            t=(age-lo)/(hi-lo)
            return (1-t)*multipliers[i]+t*multipliers[i+1]
    return multipliers[-1]

def current_age(row,cfg):
    p=row['pos']
    if p=='RB':
        return live.rb_continuous_age_multiplier(row['age'],'Starter',1.,1.,cfg)
    return live.age_multiplier(p,floor(row['age']),'Starter',1.,1.,cfg)

def estimate_age(dev,reference):
    p=dev[0]['pos']
    per_knot=defaultdict(list)
    for row in dev:
        a=row['age']
        knot=min(KNOTS,key=lambda k:(abs(k-a),k))
        per_knot[knot].append(row['outcome']/(reference*row['base']))
    result=[]
    for k in KNOTS:
        values=per_knot[k]
        val=bounds((sum(values)+20)/(len(values)+20),.70,1.25)
        if result and k>PEAK[p]:
            val=min(val,result[-1])
        result.append(val)
    return result,{k:len(per_knot[k]) for k in KNOTS}

def rrank(series):
    order=sorted(range(len(series)),key=series.__getitem__)
    out=[0.]*len(series)
    a=0
    while a<len(order):
        b=a+1
        while b<len(order) and series[order[b]]==series[order[a]]:
            b+=1
        for i in range(a,b):out[order[i]]=(a+b-1)*.5
        a=b
    return out

def spearman(x,y):
    a,b=rrank(x),rrank(y); u,v=mean(a),mean(b)
    den=sqrt(sum((n-u)**2 for n in a)*sum((n-v)**2 for n in b))
    return sum((i-u)*(j-v) for i,j in zip(a,b))/den if den else None

def results(rows,scale,factors):
    actual=[r['outcome'] for r in rows]
    points={m:[scale[m]*r['base']*factors[m](r) for r in rows] for m in MODELS}
    return {m:{'mae':mean(abs(y-x) for x,y in zip(pred,actual)), 'spearman':spearman(pred,actual)} for m,pred in points.items()}

def analyze(full,cfg):
    outputs={}
    for p in inp.POSITIONS:
        cohort=[r.copy() for r in full if r['pos']==p]
        dev=[r for r in cohort if r['year'] in DEVELOP]
        bands=('50-99','100-174','175-249','250+')
        receipts={b:[r['future_volume'] for r in dev if r['band']==b] for b in bands}
        use_band={}
        for i,b in enumerate(bands):
            use_band[b]=min((bb for bb in bands if receipts[bb]),key=lambda bb:(abs(bands.index(bb)-i),bands.index(bb)))
        usage={b:mean(receipts[use_band[b]]) for b in bands}
        for r in cohort:
            r['base']=r['rate']*usage[r['band']]
        common=weighted_median((r['outcome']/r['base'],r['base']) for r in dev)
        curve,coverage=estimate_age(dev,common)
        factors={'no_age':lambda r:1.,'incumbent_shape':lambda r:current_age(r,cfg),
                 'continuous_age':lambda r:interp(KNOTS,curve,r['age']),
                 'workload_retention':lambda r:r['retention']}
        scale={}
        for m in MODELS:
            xs=[r['base']*factors[m](r) for r in dev]
            scale[m]=weighted_median((r['outcome']/x,x) for r,x in zip(dev,xs))
        hold=[r for r in cohort if r['year'] in HOLD]
        paired=results(hold,scale,factors)
        blocks={y:results([r for r in hold if r['year']==y],scale,factors) for y in HOLD}
        gate={}
        for m in MODELS[2:]:
            v=paired[m]
            checks={'pooled_mae_5pct_better_than_both':v['mae']<=.95*min(paired[b]['mae'] for b in MODELS[:2]),
                'does_not_worsen_either_block':all(g[m]['mae']<=min(g[b]['mae'] for b in MODELS[:2]) for g in blocks.values()),
                'rank_not_worse_than_either':v['spearman']>=max(paired[b]['spearman'] for b in MODELS[:2])}
            gate[m]=dict(checks=checks,passed=all(checks.values()))
        outputs[p]={'development_n':len(dev),'holdout_n':len(hold),
            'holdout_counts':{y:sum(r['year']==y for r in hold) for y in HOLD},
            'zero_future_production':sum(r['outcome']==0 for r in hold),'age_knots':dict(zip(KNOTS,curve)),
            'age_knot_coverage':coverage,'fit_workload':usage,'workload_training_band':use_band,'calibration_scales':scale,
            'holdout':paired,'by_anchor':blocks,'gate':gate}
    return outputs

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--weekly-data',type=Path,required=True)
    p.add_argument('--receipts',type=Path,required=True)
    p.add_argument('--index',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    league=json.loads((a.weekly_data/'league.json').read_text())
    assert league['league_id']=='1326679131051532288'
    weights=league['scoring_settings']
    seasons={y:annual(a.weekly_data/f'week-{y}.csv.gz',weights,y) for y in range(2013,2026)}
    t=opportunities_by_team(a.receipts/'games.csv')
    cohort,excluded=rows(seasons,bio(a.receipts/'players.csv'),t)
    report={'holdout_anchor_years':HOLD,'development_anchor_years':list(DEVELOP),
            'excluded_eligible_identity_age_or_rate':excluded,'positions':analyze(cohort,live.load_from_html(a.index))}
    a.out.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
