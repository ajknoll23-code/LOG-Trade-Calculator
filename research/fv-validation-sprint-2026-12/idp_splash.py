#!/usr/bin/env python3
"""Historical IDP tackle versus splash-play reliability, isolated from FV."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
import json
import re
from pathlib import Path
from statistics import mean

DEV=(2017,2018,2019)
HOLD=(2021,2023)
P=('DL','LB','DB')
GRID=(0,100,200,400,800)
BANDS=('200-399','400-699','700-999','1000+')
POS={
 'DL':'DL','DE':'DL','DT':'DL','NT':'DL','EDGE':'DL',
 'LB':'LB','ILB':'LB','OLB':'LB','MLB':'LB','SLB':'LB','WLB':'LB',
 'DB':'DB','CB':'DB','S':'DB','FS':'DB','SS':'DB','SAF':'DB'}
TKL=('idp_tkl_solo','idp_tkl_ast')
SPLASH=('idp_sack','idp_int','idp_pass_def')

def read(p):
    return json.loads(p.read_text())

def ident(name):
    return re.sub('[^a-z0-9]','',re.sub(r'\s+(?:jr|sr|ii|iii|iv)\.?$','',name.lower().strip()))

def valid(x):
    return re.fullmatch(r'00-[0-9]{7}',x or '') is not None

def registry(players,cache):
    pfr=defaultdict(set)
    names=defaultdict(set)
    with players.open() as f:
        for r in csv.DictReader(f):
            pid=r['gsis_id']
            if not valid(pid):continue
            if r['pfr_id']:pfr[r['pfr_id']].add(pid)
            for k in ('display_name','football_name'):
                if r[k]:names[ident(r[k])].add(pid)
    direct={}
    for pid,r in read(cache)['players'].items():
        gsis=(r.get('gsis_id') or '').strip().replace('–','-')
        if valid(gsis):direct[pid]=gsis
    return pfr,names,direct

def annual(snaps,raw,y,pfr,names,direct,weights,weeks=None):
    with snaps.open() as f:
        seen=set()
        n=defaultdict(int)
        labels=defaultdict(set)
        role_mass=defaultdict(Counter)
        unmapped=0
        for r in csv.DictReader(f):
            if r['game_type']!='REG' or not r['defense_snaps'] or int(r['defense_snaps'])<=0:
                continue
            assert int(r['season'])==y
            if weeks is not None and int(r['week']) not in weeks:
                continue
            key=r['game_id'],r['pfr_player_id']
            assert key not in seen,(y,key)
            seen.add(key)
            ids=pfr[r['pfr_player_id']]
            if len(ids)!=1:
                unmapped+=1
                continue
            pid=next(iter(ids))
            n[pid]+=int(r['defense_snaps'])
            tag=r['position']
            if tag in POS:
                labels[pid].add(POS[tag])
                role={'CB':'corner','S':'safety','FS':'safety','SS':'safety','SAF':'safety',
                      'DE':'edge','EDGE':'edge','DT':'interior','NT':'interior'}.get(tag)
                if role:
                    role_mass[pid][role]+=int(r['defense_snaps'])
    based=defaultdict(list)
    for r in (read(raw) if isinstance(raw,Path) else raw):
        assert int(r['season'])==y and r['season_type']=='regular'
        p=r['player']
        stamp=str(r['player_id'])
        a=direct.get(stamp)
        b=names[ident((p.get('first_name') or '')+' '+(p.get('last_name') or ''))]
        if a and b and a not in b:continue
        if a in n:
            based[a].append(r['stats'])
        elif len(b)==1:
            pid=next(iter(b))
            if pid in n:based[pid].append(r['stats'])
    joined={}
    for pid,options in based.items():
        if len(options)!=1:continue
        st=options[0]
        tackle=sum(st.get(k,0)*weights[k] for k in TKL)
        splash=sum(st.get(k,0)*weights[k] for k in SPLASH)
        joined[pid]=dict(snaps=n[pid],labels=labels[pid],tackles=tackle,splash=splash,
            full_points=sum(st.get(k,0)*v for k,v in weights.items()),role_snaps=dict(role_mass[pid]))
    return dict(joined=joined,defensive_snaps=n,
                audit={'unique_snap_ids':len(n),'joined_ids':len(joined),'unmapped_snap_games':unmapped,
                       'positive_200_snap_ids':sum(k>=200 for k in n.values()),
                       'positive_200_snap_joined':sum(r['snaps']>=200 for r in joined.values())})

def proof_2026(folder,weights):
    diffs=[]
    for w in (1,4,8,14):
        log={p:v for r in read(folder/f'log-w{w}.json') for p,v in r['players_points'].items()}
        for r in read(folder/f'sleeper-w{w}.json'):
            p=str(r['player_id'])
            if p not in log or r['player'].get('position') not in POS:continue
            s=r['stats']
            selected=sum(weights[k]*s.get(k,0) for k in (*TKL,*SPLASH))
            rest=sum(v*s.get(k,0) for k,v in weights.items() if k not in (*TKL,*SPLASH))
            diffs.append(abs(selected+rest-log[p]))
    assert len(diffs)>=500
    return {'official_comparisons':len(diffs),'within_0_01':sum(x<=.01001 for x in diffs),
            'match_rate':mean(x<=.01001 for x in diffs),'worst_error':max(diffs)}

def bands(n):
    return '200-399' if n<400 else '400-699' if n<700 else '700-999' if n<1000 else '1000+'

def cohorts(seasons):
    dropped=Counter()
    for y in (*DEV,*HOLD):
        for pid,a in sorted(seasons[y]['joined'].items()):
            n=a['snaps']
            if n<200 or len(a['labels'])!=1:continue
            future=[]
            for target in (y+1,y+2):
                season=seasons[target]
                if pid in season['joined']:
                    z=season['joined'][pid]
                    factor0=17/(16 if target<=2020 else 17)
                    future.append((z['snaps']*factor0,(z['tackles']+z['splash'])*factor0))
                elif pid in season['defensive_snaps']:
                    dropped[y]+=1
                    break
                else:future.append((0.,0.))
            if len(future)!=2:continue
            yield dict(year=y,id=pid,pos=next(iter(a['labels'])),snaps=n,tackles=a['tackles'],splash=a['splash'],role_snaps=a['role_snaps'],
                future_snaps=.65*future[0][0]+.35*future[1][0],future_points=.65*future[0][1]+.35*future[1][1])

def rate(r,prior,k):
    return r['tackles']/r['snaps']+(r['splash']+k*prior)/(r['snaps']+k)

def score(rows,prior,k,typical):
    ratecheck=[r for r in rows if r['future_snaps']>=200]
    targets=[r['future_points']/r['future_snaps'] for r in ratecheck]
    return {'scored_rate_n':len(ratecheck),'score_points_n':len(rows),
        'rate_mae_per_100':100*mean(abs(rate(r,prior,k)-x) for r,x in zip(ratecheck,targets)),
        'future_points_mae':mean(abs(rate(r,prior,k)*typical[bands(r['snaps'])]-r['future_points']) for r in rows)}

def analyze(rows,audit):
    out={}
    for p in P:
        t=[r for r in rows if r['pos']==p and r['year'] in DEV]
        held=[r for r in rows if r['pos']==p and r['year'] in HOLD]
        prior=sum(r['splash'] for r in t)/sum(r['snaps'] for r in t)
        typical={b:mean(q) for b in BANDS if (q:=[r['future_snaps'] for r in t if bands(r['snaps'])==b])}
        typical={b:typical[min(typical,key=lambda k:abs(BANDS.index(k)-BANDS.index(b)))] for b in BANDS}
        grid={k:score(t,prior,k,typical)['rate_mae_per_100'] for k in GRID}
        choice=min(GRID,key=lambda k:(grid[k],k))
        test=lambda x:{'raw':score(x,prior,0,typical),'smoothed_splash':score(x,prior,choice,typical)}
        summary=test(held)
        slices={a:test([r for r in held if r['year']==a]) for a in HOLD}
        b,c=summary['raw'],summary['smoothed_splash']
        ok={'rate_mae_down_5pct':c['rate_mae_per_100']<=.95*b['rate_mae_per_100'],
            'rate_mae_improves_in_both_blocks':all(x['smoothed_splash']['rate_mae_per_100']<x['raw']['rate_mae_per_100'] for x in slices.values()),
            'forecast_points_mae_not_worse':c['future_points_mae']<=b['future_points_mae'],
            'scoring_mapping_at_least_95pct':audit['match_rate']>=.95}
        out[p]={'k':choice,'splash_prior_per_100':100*prior,'training':len(t),'development_grid':grid,'holdout':summary,
                'holdout_by_anchor':slices,'checks':ok,'passed':all(ok.values())}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap-receipts',type=Path,required=True)
    p.add_argument('--sleeper-annual',type=Path,required=True)
    p.add_argument('--sleeper-audit',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    weights=read(a.sleeper_audit/'league.json')['scoring_settings']
    pm,names,direct=registry(a.snap_receipts/'players.csv',a.cache)
    all_years={y:annual(a.snap_receipts/f'snaps-{y}.csv',a.sleeper_annual/f'ss-{y}.json',
        y,pm,names,direct,weights) for y in range(2017,2026)}
    actual=proof_2026(a.sleeper_audit,weights)
    out={'semantics':'mapped tackle plus selected splash scoring per defensive snap, not full LOG production or live FV',
         'season_identity_coverage':{y:x['audit'] for y,x in all_years.items()},
         'score_check':actual,'positions':analyze(list(cohorts(all_years)),actual)}
    a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
