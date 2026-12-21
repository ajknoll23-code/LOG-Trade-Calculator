"""Aggregate observed LOG starter quality, not unrostered replacement."""
from argparse import ArgumentParser
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from backtest import POS
from exact import prep_schedule,team
from score_check import identity

FLEX={'FLEX':{'RB','WR','TE'},'SUPER_FLEX':{'QB','RB','WR','TE'},'IDP_FLEX':{'DL','LB','DB'}}
def score(raw,weights):
    return sum(raw.get(k,0)*v for k,v in weights.items())

def run(public,logs,source):
    current=json.loads((public/'scoring.json').read_text())['scoring_settings']
    sched=prep_schedule(public/'games.csv')
    idx=identity(public).set_index('sleeper_id').gsis_id.to_dict()
    matches=[]
    counts=Counter(); fingerprints={}
    for y in (2024,2025,2026):
        log=logs/str(y)
        settings=json.loads((log/'league.json').read_text())
        assert int(settings['season'])==y and settings['total_rosters']==12
        old=settings['scoring_settings']
        counts[f'{y}_scoring_rule_differences']=sum(current.get(k,0)!=old.get(k,0) for k in current.keys()|old.keys())
        starting=[p for p in settings['roster_positions'] if p!='BN']
        counts[f'{y}_starter_slots_per_team']=len(starting)
        for p in POS:counts[f'{y}_dedicated_{p}']=starting.count(p)
        nfl=pd.read_csv(public/'unified'/f'stats-{y}.csv',low_memory=False)
        nfl=nfl[nfl.season_type.eq('REG')&nfl.season.eq(y)&nfl.position_group.isin(POS)][['player_id','week','position_group']]
        assert not nfl.duplicated(['player_id','week']).any()
        groups=nfl.set_index(['player_id','week']).position_group.to_dict()
        for w in range(7,15):
            with gzip.open(source/f'{y}-{w}.json.gz','rb') as f:payload=f.read()
            raw={}
            for r in json.loads(payload):
                t=team(r.get('team'));o=team(r.get('opponent'));fixture=sched.get((y,w,t))
                if not fixture or fixture[:2]!=(o,r.get('date')) or r.get('category')!='stat' or r.get('week')!=w or str(r.get('season'))!=str(y) or r.get('season_type')!='regular':continue
                identity_=str(r['player_id'])
                v=r.get('stats') or {}
                a=(score(v,current),score(v,old))
                if identity_ in raw:assert raw[identity_]==a
                raw[identity_]=a
            path=log/f'match-{w}.json'
            data=json.loads(path.read_text());fingerprints[f'{y}-{w}']=hashlib.sha256(path.read_bytes()).hexdigest()
            assert len(data)==12 and len({r['roster_id'] for r in data})==12
            used=set()
            for line in data:
                av=line['starters'];pts=line['starters_points']
                assert len(av)==len(pts)==len(starting)
                for i,((s,val),pos) in enumerate(zip(zip(av,pts,strict=True),starting,strict=True)):
                    if s is None or str(s)=='0':
                        counts['empty_starts']+=1;continue
                    s=str(s)
                    assert s not in used
                    used.add(s)
                    counts['starts']+=1
                    if pos=='K':continue
                    if s not in raw:
                        counts['unverified_start_stat_row']+=1;continue
                    new,exact=raw[s]
                    if abs(exact-val)>.011:
                        counts['league_score_conflict']+=1;continue
                    group=pos if pos in POS else groups.get((idx.get(s),w))
                    if pos in FLEX and group not in FLEX[pos]:
                        counts['ambiguous_flex_group']+=1;continue
                    assert group in POS
                    matches.append((y,w,group,new,float(val),pos))
    obs=pd.DataFrame(matches,columns=['year','week','pos','current_scored','recorded','slot'])
    report=[]
    for (y,p),g in obs.groupby(['year','pos']):
        per=[]
        for w,k in g.groupby('week'):
            values=k.current_scored
            per.append((values.quantile(.33),values.median(),len(k)))
        rep=np.array(per)
        report.append({'year':int(y),'pos':p,'starts':len(g),'weeks':len(rep),'median_weekly_bottom_third':float(np.median(rep[:,0])),
                       'median_weekly_starter_score':float(np.median(rep[:,1])),'median_starters_per_week':float(np.median(rep[:,2]))})
    return {'crosscheck':dict(counts),'rows':report,'receipt_sha256':fingerprints}
def main():
    p=ArgumentParser();p.add_argument('public',type=Path);p.add_argument('league',type=Path);p.add_argument('raw',type=Path)
    p.add_argument('--out',type=Path,default=Path('actual-starter-floor-receipt.json'));a=p.parse_args()
    result=run(a.public,a.league,a.raw)
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(result['crosscheck']);print(pd.DataFrame(result['rows']).pivot(index='pos',columns='year',values='median_weekly_bottom_third'))
if __name__=='__main__':main()
