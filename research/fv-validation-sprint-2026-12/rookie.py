#!/usr/bin/env python3
"""NFL rookie draft-slot priors. Does not touch LOG fantasy draft-pick FV."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
import json
from math import exp,log
from pathlib import Path
import re
from statistics import mean,median

from long_horizon import annual,horizon,opportunities_by_team,spearman,weighted_median
import stat_inputs

DEV=range(2013,2019)
HOLD=(2020,2022,2024)
GRID=range(1,271)
BW=.45
HIT=100.

def pfr_registry(path):
    out=defaultdict(set)
    with path.open() as f:
        for r in csv.DictReader(f):
            if r['pfr_id'] and re.fullmatch(r'00-[0-9]{7}',r['gsis_id']):
                out[r['pfr_id']].add(r['gsis_id'])
    return out

def cohort(drafts,ids,seasons,team_games):
    collected=[]
    missing=Counter()
    seen=set()
    with drafts.open() as f:
        for d in csv.DictReader(f):
            y=int(d['season'])
            p={'HB':'RB','FB':'FB'}.get(d['position'],d['position'])
            if y not in (*DEV,*HOLD) or p not in stat_inputs.POSITIONS:
                continue
            pick=int(d['pick'])
            rnd=int(d['round'])
            assert pick in GRID and 1<=rnd<=7 and (y,pick) not in seen
            seen.add((y,pick))
            raw=d['gsis_id']
            other=ids[d['pfr_player_id']]
            if re.fullmatch(r'00-[0-9]{7}',raw):
                if other and raw not in other:
                    missing[y,p]+=1
                    continue
            elif len(other)==1:
                raw=next(iter(other))
            else:
                missing[y,p]+=1
                continue
            outcome=horizon(seasons,y-1,raw,team_games,'points')
            collected.append(dict(y=y,position=p,pick=pick,round=rnd,id=raw,points=outcome))
    assert len({p['id'] for p in collected})==len(collected)
    return collected,{'%s-%s'%k:v for k,v in sorted(missing.items())}

def monotonize(values,weights):
    # Weighted PAVA: adjacent violating blocks share their weighted mean.
    blocks=[]
    for i,(v,w) in enumerate(zip(values,weights,strict=True)):
        assert w>0
        blocks.append([i,i+1,w,w*v])
        while len(blocks)>1 and blocks[-2][3]/blocks[-2][2]<blocks[-1][3]/blocks[-1][2]:
            a,b=blocks[-2:]
            blocks[-2:]=[[a[0],b[1],a[2]+b[2],a[3]+b[3]]]
    out=[]
    for i,j,w,y in blocks:
        assert i==len(out)
        out.extend([y/w]*(j-i))
    assert len(out)==len(values)
    return out

def fit(train):
    rounds={}
    for k in range(1,8):
        target=[p for p in train if p['round']==k]
        if target:
            n=len(target)
            rounds[k]=(max(0.,median(p['points'] for p in target)),(1+sum(p['points']>=HIT for p in target))/(n+2))
    expected=[]; chance=[]; support=[]
    for k in GRID:
        raw=[exp(-.5*(log(r['pick']/k)/BW)**2) for r in train]
        n=sum(raw)
        expected.append(max(0.,weighted_median((r['points'],w) for r,w in zip(train,raw))))
        chance.append((1+sum(w for r,w in zip(train,raw) if r['points']>=HIT))/(2+n))
        support.append(n)
    new=monotonize(expected,support)
    probability=monotonize(chance,support)
    assert min(new)>=0 and min(probability)>=0 and max(probability)<=1
    assert all(a>=b-1e-10 for a,b in zip(new,new[1:]))
    assert all(a>=b-1e-10 for a,b in zip(probability,probability[1:]))
    return rounds,new,probability,support

def score(rows,rounds,expected,probability):
    values=[r['points'] for r in rows]
    control=[rounds[min(rounds,key=lambda n:(abs(n-x['round']),n))] for x in rows]
    challenge=[(expected[x['pick']-1],probability[x['pick']-1]) for x in rows]
    summarize=lambda predictions:{'mae':mean(abs(q-y) for (q,p),y in zip(predictions,values)),
        'spearman':spearman([q for q,p in predictions],values),
        'hit_brier':mean((p-(y>=HIT))**2 for (q,p),y in zip(predictions,values))}
    return {'n':len(values),'hits':sum(y>=HIT for y in values),'zero':sum(y==0 for y in values),
            'round_only':summarize(control),'continuous_pick':summarize(challenge)}

def run(drafts,bio,weekly,receipts):
    weights=json.loads((weekly/'league.json').read_text())['scoring_settings']
    sched={y:annual(weekly/f'week-{y}.csv.gz',weights,y) for y in range(2013,2026)}
    teams=opportunities_by_team(receipts)
    rows,missing=cohort(drafts,pfr_registry(bio),sched,teams)
    result={}
    for position in stat_inputs.POSITIONS:
        train=[r for r in rows if r['position']==position and r['y'] in DEV]
        hold=[r for r in rows if r['position']==position and r['y'] in HOLD]
        rounds,rate,chance,support=fit(train)
        scored=score(hold,rounds,rate,chance)
        windows={y:score([r for r in hold if r['y']==y],rounds,rate,chance) for y in HOLD}
        b,c=scored['round_only'],scored['continuous_pick']
        gates={'5pct_mae_gain':c['mae']<=.95*b['mae'],'rank_gain':c['spearman']>b['spearman'],
            'brier_not_worse':c['hit_brier']<=b['hit_brier'],
            'mae_improves_in_two_of_three':sum(z['continuous_pick']['mae']<z['round_only']['mae'] for z in windows.values())>=2}
        result[position]={'training_count':len(train),'holdout':scored,'by_class':windows,
            'gate':gates,'pass':all(gates.values()),
            'sample_curve':{p:{'expected':rate[p-1],'hit_p':chance[p-1],'effective_support':support[p-1]}
                            for p in (1,5,10,20,32,40,64,75,100,160,200,250)}}
    return {'scope':'NFL rookie player prior; no LOG draft-pick price change','missing_exact_identities':missing,
            'outcome':'65/35 starter-agnostic rushing and receiving points over two NFL seasons',
            'results':result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--weekly',required=True,type=Path)
    p.add_argument('--receipts',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    r=run(a.receipts/'draft_picks.csv',a.receipts/'players.csv',a.weekly,a.receipts/'games.csv')
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
