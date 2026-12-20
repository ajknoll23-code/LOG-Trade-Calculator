#!/usr/bin/env python3
"""Replay LOG waiver replacement receipts; never modifies production."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime, timedelta, UTC
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
POS = ('QB','RB','WR','TE','DL','LB','DB')
ALIASES = {'DE':'DL','DT':'DL','NT':'DL','EDGE':'DL','CB':'DB','S':'DB','SS':'DB','FS':'DB','FB':'RB'}
SLOTS = ('starters','bench','reserve_ir','taxi')
GROUPS = {'offense':POS[:4],'idp':POS[4:]}
GROUPS |= {p:(p,) for p in POS}
METRICS = ('incumbent_fv','points_above_waiver','raw_projection')


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def time(s):
    return datetime.fromisoformat(s).astimezone(UTC)


def name(s):
    return ' '.join(re.sub(r"[.'’\-]", '', s.lower()).split())


def pos(s):
    return ALIASES.get(s,s)


def historical_team(s):
    return 'LAR' if s=='LA' else s


def categories(stats, weights):
    return sum(weights.get(k,0)*v for k,v in stats.items()
               if k not in ('pts_half_ppr','pts_ppr','pts_std') and type(v) in (int,float) and math.isfinite(v))


def ranked(v):
    out=[0.]*len(v)
    order=sorted(range(len(v)),key=v.__getitem__)
    i=0
    while i<len(v):
        end=i+1
        while end<len(v) and v[order[end]]==v[order[i]]:
            end+=1
        for j in range(i,end):
            out[order[j]]=(i+end-1)/2
        i=end
    return out


def rho(x,y):
    assert len(x)==len(y)
    if len(x)<5:
        return None
    x,y=ranked(x),ranked(y)
    u,v=mean(x),mean(y)
    den=math.sqrt(sum((n-u)**2 for n in x)*sum((n-v)**2 for n in y))
    return sum((n-u)*(m-v) for n,m in zip(x,y))/den if den else None


def ownership(roster, transactions, kickoff):
    synced=datetime.fromtimestamp(roster['synced_at'],UTC)
    assert timedelta(0)<kickoff-synced<=timedelta(days=7)
    owner={}
    meta={}
    assert sorted(r['roster_id'] for r in roster['rosters'])==list(range(1,13))
    for r in roster['rosters']:
        for k in SLOTS:
            for athlete in r[k]:
                pid=str(athlete['player_id'])
                if pid == '0':
                    continue  # empty starter slot, not a player
                assert pid not in owner, ('duplicate pregame owner',pid)
                owner[pid]=r['roster_id']
                meta[pid]=athlete
    moves=[]
    for t in transactions:
        if t['status']!='complete' or not (t.get('drops') or t.get('adds')):
            continue
        d=datetime.fromtimestamp(t['status_updated']/1000,UTC)
        if synced < d < kickoff:
            moves.append((d,t))
    for _,t in sorted(moves,key=lambda a:(a[0],a[1]['transaction_id'])):
        for pid,rid in (t.get('drops') or {}).items():
            assert owner.get(pid)==rid, ('drop disagrees with dated roster',t['transaction_id'],pid)
            del owner[pid]
        for pid,rid in (t.get('adds') or {}).items():
            assert pid not in owner, ('add was not free after drops',t['transaction_id'],pid)
            owner[pid]=rid
    return owner,meta,len(moves)


def actuals(stats, matchups, games, weights, week):
    assert games and all(g['result'] not in ('',None) for g in games)
    teams={historical_team(g[k]) for g in games for k in ('home_team','away_team')}
    assert len(teams)==2*len(games)
    assert len(stats)>1400 and sorted(m['roster_id'] for m in matchups)==list(range(1,13))
    raw={}
    for r in stats:
        pid=str(r['player_id'])
        assert pid not in raw and r['season_type']=='regular' and int(r['week'])==week and int(r['season'])==2026
        raw[pid]=r
    official={}
    for r in matchups:
        for pid,v in r['players_points'].items():
            assert pid not in official or official[pid]==v
            official[pid]=v
    checked=0
    mismatches=[]
    for pid,n in official.items():
        if pid not in raw:
            continue
        score=categories(raw[pid]['stats'],weights)
        checked+=1
        if abs(score-n)>.01001:
            mismatches.append((pid,round(score,3),n))
    assert checked>=300 and len(mismatches)<=checked*.01,(week,checked,mismatches)
    def score(pid,team):
        if historical_team(team) not in teams:
            return None
        if pid in official:
            return float(official[pid])
        if pid not in raw or historical_team(raw[pid]['team']) not in teams:
            return None
        return round(categories(raw[pid]['stats'],weights),2)
    return teams,score,dict(checked=checked,mismatches=mismatches,raw_rows=len(stats))


def availability(projected, owners, eligible_teams):
    pools={p:[] for p in POS}
    for pid,(placement,n,team,_) in projected.items():
        if pid not in owners and historical_team(team) in eligible_teams:
            pools[placement].append((pid,n,team))
    for group in pools.values():
        group.sort(key=lambda t:(-t[1],int(t[0])))
    return pools


def window_scores(weeks):
    return {group:{'rows':sum(q['ranks'][group]['n'] for q in weeks),
                   'weeks':sum(q['ranks'][group][METRICS[0]] is not None for q in weeks),
                   **{m: mean(vals) if (vals:=[q['ranks'][group][m] for q in weeks if q['ranks'][group][m] is not None])
                      else None for m in METRICS}}
            for group in GROUPS}


def run(folder, manifest_path, snapshot_dir):
    manifest=read(manifest_path)
    scoring=read(folder/'league.json')
    assert scoring['league_id']=='1326679131051532288' and int(scoring['season'])==2026
    weights={k:v for k,v in scoring['scoring_settings'].items() if v}
    games=[g for g in csv.DictReader((folder/'games.csv').open()) if g['season']=='2026' and g['game_type']=='REG']
    files={'league.json':digest(folder/'league.json'),'games.csv':digest(folder/'games.csv')}
    allweeks=[]
    skipped={}
    for key,config in sorted(manifest.items(),key=lambda kv:int(kv[0])):
        w=int(key)
        ko=time(config['kickoff'])
        dates=[time(config[f]) for f in ('projection_time','roster_commit_time','snapshot_time')]
        if not all(timedelta(0)<ko-a<=timedelta(days=7) for a in dates):
            skipped[key]='Missing pre-kickoff receipts within seven days'
            continue
        def get(s):
            f=folder/s
            files[s]=digest(f)
            return read(f)
        for sha in ('projection_commit','roster_commit'):
            assert re.fullmatch('[0-9a-f]{40}',config[sha])
        snap=snapshot_dir/config['snapshot']
        data=read(snap)
        files['snapshot/'+snap.name]=digest(snap)
        assert time(data['captured_at_utc'])==dates[2]
        forecasts=get(key+'-sleeper_2026_raw_weekly.json')[key]
        pubmeta=get(key+'-sleeper_2026_projections.json')
        compared_meta={str(r['sleeper_id']):r for r in pubmeta}
        assert len(compared_meta)==len(pubmeta)
        raw_week=get('stats-'+key+'.json')
        games_week=[g for g in games if int(g['week'])==w]
        positions, scoring_for, score_check=actuals(raw_week,get('match-'+key+'.json'),games_week,weights,w)
        rb=get(key+'-league_rosters.json')
        assert rb['league_id']==scoring['league_id']
        tx=get('tx-'+key+'.json')
        owners,roster_meta,changes=ownership(rb,tx,ko)
        projected={}
        for pid,s in forecasts.items():
            m=compared_meta.get(pid)
            if not m or not pid.isdecimal():
                continue
            p=pos(m['pos'])
            pts=round(categories(s,weights),3)
            if p in POS and pts>0 and historical_team(m['team']) in positions:
                projected[pid]=(p,pts,m['team'],name(m['player']))
        # Exact normalized name + primary position within the archived projection
        # board, and exact Sleeper ID/primary position against the dated roster.
        # A currently known alias can never turn a historical miss into a match.
        names=Counter(n for _,_,_,n in projected.values())
        fv=data['model']['calculator_values']
        normalized={}
        for raw,r in fv.items():
            k=name(raw)
            normalized[k]=r if k not in normalized else None
        pools=availability(projected,owners,positions)
        rep={}
        for p,c in pools.items():
            if len(c)>=5:
                rep[p]={'pool':len(c)}
                for rank in (1,3,5):
                    pid,pts,team=c[rank-1]
                    rep[p][str(rank)]={'sleeper_id':pid,'projection':pts,'realized':scoring_for(pid,team)}
        rows=[]
        exclusions=Counter()
        for pid in owners:
            if pid not in projected:
                exclusions['no_positive_pregame_projection']+=1
                continue
            p,f,team,n=projected[pid]
            row=normalized.get(n)
            roster_row=roster_meta.get(pid)
            roster_agrees=(roster_row and name(roster_row['name'])==n and pos(roster_row['position'])==p)
            if not roster_agrees or names[n]!=1 or not row or p!=row['pos'] or not row['value']>0:
                exclusions['no_exact_unique_model_and_roster_match']+=1
                continue
            replace=rep.get(p,{}).get('1')
            y=scoring_for(pid,team)
            if not replace or replace['realized'] is None or y is None:
                exclusions['missing_verified_player_or_replacement_outcome']+=1
                continue
            rows.append(dict(id=pid,pos=p,incumbent_fv=row['value'],raw_projection=f,
                points_above_waiver=f-replace['projection'],target=y-replace['realized']))
        ranks={}
        for g,ps in GROUPS.items():
            r=[row for row in rows if row['pos'] in ps]
            cohort=[row['target'] for row in r]
            # Calculate every method on the same paired rows.
            v={m:rho([row[m] for row in r],cohort) for m in METRICS}
            ranks[g]={'n':len(r),**v}
        allweeks.append(dict(week=w,inputs=config,owner_moves=changes,
            forecast_rows=len(projected),eligible_players=len(rows),exclusions=dict(exclusions),
            projected_waiver_pool_sizes={p:len(c) for p,c in pools.items()},
            score_crosscheck=score_check,replacements=rep,ranks=ranks))
    assert allweeks
    out={'schema':'log-fv-waiver-replacement-v1','replay_only':True,'excluded_weeks':skipped,
         'precision':'mean weekly Spearman, paired same observations; high is better',
         'windows':{'dev_W1_W9':window_scores([x for x in allweeks if 1<=x['week']<=9]),
                    'holdout_W11_W14':window_scores([x for x in allweeks if 11<=x['week']<=14])},
         'weeks':allweeks,'input_sha256':files}
    assert all(q['week']!=15 for q in allweeks)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--snapshot-dir',type=Path,default=ROOT/'research/model-history/snapshots')
    a=p.parse_args()
    data=run(a.inputs,a.manifest,a.snapshot_dir)
    a.out.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    print(json.dumps(data['windows'],indent=2))

if __name__=='__main__':
    main()
