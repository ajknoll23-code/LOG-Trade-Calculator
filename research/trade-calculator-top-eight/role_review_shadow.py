#!/usr/bin/env python3
"""Exploratory time-ordered active-week evaluation. Read-only; no price or future-source inputs."""
import csv, gzip, json, math, re, sys
from collections import defaultdict,Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean,median
PUB=Path('log/research/model-history/snapshots')
CROSS=Path('../rowdy-opportunity-shadow/capture-test-2026W15/crosswalk.csv')
OUTCOME=Path('source/research/model-history/outcomes/2026.json')
SNAPS=Path('inputs/snap_counts_2026.csv.gz')
SCHEDULE=Path('inputs/games.csv')
PATS={11:'20261117T225150',12:'20261124T234934',13:'20261202T130006',14:'20261204T221743'}
OFF={'QB','RB','WR','TE'}
POS=OFF|{'DL','LB','DB'}

def checked_id(x):
    return x if isinstance(x,str) and re.fullmatch('[0-9]+',x) and x!='0' else None

def single_bijective(pairs):
    maps,revs=defaultdict(set),defaultdict(set)
    for a,b in pairs:
        if a and b: maps[a].add(b); revs[b].add(a)
    return {a:next(iter(bs)) for a,bs in maps.items() if len(bs)==1 and len(revs[next(iter(bs))])==1}

def read_data():
    outcomes=json.loads(OUTCOME.read_text())['weeks']
    roles=single_bijective([(r['pfr_id'] if r['pfr_id'] not in ('','NA') else None,checked_id(r['sleeper_id']))
                            for r in csv.DictReader(CROSS.open())])
    snaps=defaultdict(list)
    for r in csv.DictReader(gzip.open(SNAPS,'rt')):
        if r['game_type']!='REG' or r['season']!='2026' or not r['week'].isdigit():continue
        week=int(r['week']); key=roles.get(r['pfr_player_id'])
        if key and 1<=week<=14: snaps[(week,key)].append(r)
    snaps={k:xs[0] for k,xs in snaps.items() if len(xs)==1}
    points={}
    name_to_id=defaultdict(set); ids_to_name=defaultdict(set)
    for w,d in outcomes.items():
        week=int(w)
        if not 1<=week<=14:continue
        for r in d['players']:
            ps=checked_id(r['sleeper_id'])
            if ps and isinstance(r['fantasy_points'],(int,float)):
                assert (week,ps) not in points
                points[week,ps]=r['fantasy_points']
                for key in r.get('model_keys',[]):
                    name_to_id[key].add(ps);ids_to_name[ps].add(key)
    name_map={k:next(iter(vals)) for k,vals in name_to_id.items() if len(vals)==1}
    kickoff=defaultdict(list)
    for r in csv.DictReader(SCHEDULE.open()):
        if r['season']=='2026' and r['game_type']=='REG' and r['week'].isdigit():
            if r['gameday']:kickoff[int(r['week'])].append(r['gameday'])
    return snaps,points,name_map,kickoff

def ranks(rows):
    sorted_rows=sorted(rows.items(),key=lambda t:(-t[1],t[0]));n=len(rows);out={};i=0
    while i<n:
        j=i+1
        while j<n and sorted_rows[j][1]==sorted_rows[i][1]:j+=1
        percentile=1-(i+j-1)/2/max(1,n-1)
        for k,_ in sorted_rows[i:j]:out[k]=percentile
        i=j
    return out

def top12(rows):
    # deterministic tie handling retained and disclosed; do not add top hits at the tie boundary.
    return {k for k,v in sorted(rows.items(),key=lambda x:(-x[1],x[0]))[:12]}

def main():
    snaps,points,names,kickoff=read_data()
    outcomes=[]
    for w,pat in PATS.items():
        f=list(PUB.glob(pat+'*'));assert len(f)==1
        doc=json.loads(f[0].read_text());capture=doc['captured_at_utc'][:10]
        assert kickoff[w] and capture<min(kickoff[w]),(w,capture,kickoff[w])
        seed=doc['model']['calculator_values']
        x=[]
        for k,obj in seed.items():
            pos=obj['pos'];sid=names.get(k)
            if not sid or pos not in POS or not isinstance(obj.get('value'),int):continue
            side='offense' if pos in OFF else 'defense'
            def game(j):
                row=snaps.get((j,sid));val=points.get((j,sid))
                if not row or val is None:return None
                try:
                    if int(row[side+'_snaps'])<1:return None
                    share=float(row[side+'_pct'])
                except (KeyError, ValueError):return None
                return share,val
            late=game(w)
            if late is None:continue
            recent=[v for j in range(w-4,w) if (v:=game(j)) is not None]
            earlier=[v for j in range(w-8,w-4) if (v:=game(j)) is not None]
            if len(recent)<3 or len(earlier)<2:continue
            now=median(v[0] for v in recent)
            prior=median(v[0] for v in earlier)
            x.append(dict(id=sid,key=k,pos=pos,base=obj['value'],recent=mean(v[1] for v in recent),future=late[1],share=now,drift=now-prior))
        cnt=Counter((r['id'],r['pos']) for r in x)
        x=[r for r in x if cnt[(r['id'],r['pos'])]==1]
        print('as-of',w,capture,'test first',min(kickoff[w]),'N active eligible',len(x))
        for pos in sorted(POS):
            group=[r for r in x if r['pos']==pos]
            if len(group)<20:continue
            baseline=ranks({r['id']:r['base'] for r in group})
            latest=ranks({r['id']:r['recent'] for r in group})
            truth=ranks({r['id']:r['future'] for r in group})
            gated={};ungated={};flags=[]
            for r in group:
                k=r['id'];gap=latest[k]-baseline[k];delta=max(-.10,min(.10,.25*gap))
                up=r['drift']>=.12-1e-9 and r['share']>=.55 and gap>=.15
                down=r['drift']<=-.12+1e-9 and r['share']<=.55 and gap<=-.15
                gated[k]=max(0,min(1,baseline[k]+delta*(up or down)))
                ungated[k]=max(0,min(1,baseline[k]+delta))
                if up or down:flags.append((k,'up' if up else 'down'))
            t=top12(truth)
            m_err=[round(100*mean(abs(h[k]-truth[k]) for k in h),5) for h in [baseline,gated,ungated]]
            hits=[len(top12(h)&t) for h in [baseline,gated,ungated]]
            correct=sum((truth[id]>baseline[id] if sign=='up' else truth[id]<baseline[id]) for id,sign in flags)
            results=dict(w=w,pos=pos,n=len(group),mae=m_err,hits=hits,flags=len(flags),direction_hits=correct)
            outcomes.append(results)
            print(pos,results)
    print('equal-position-week means / top-12 aggregate / flagged direction')
    for label in ['all']+sorted(POS):
        rows=[q for q in outcomes if label=='all' or q['pos']==label]
        if not rows:continue
        print(label,'N',sum(q['n'] for q in rows),'groups',len(rows),
            'MAE',*[round(mean(q['mae'][i] for q in rows),2) for i in range(3)],
            'hits',*[sum(q['hits'][i] for q in rows) for i in range(3)],
            'flags',sum(q['flags'] for q in rows),'direction',sum(q['direction_hits'] for q in rows))
    for w in PATS:
        rows=[q for q in outcomes if q['w']!=w]
        print('omit',w,'gated-baseline MAE',round(mean(q['mae'][1]-q['mae'][0] for q in rows),3))
    Path('analysis/role-shadow-metrics.json').write_text(json.dumps(outcomes,indent=2)+'\n')
if __name__=='__main__':main()
