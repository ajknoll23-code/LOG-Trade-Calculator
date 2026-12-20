#!/usr/bin/env python3
"""Create a forward-only LB/DB diagnostic receipt. No FV fields are written."""
from __future__ import annotations
import argparse
from datetime import datetime,UTC
import hashlib
import json
from pathlib import Path

from idp_splash import annual,registry,rate,read
from idp_robustness import aggregate_weekly

def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def run(snap_data,raw_data,cache,study,capture):
    captured=datetime.fromisoformat(capture)
    assert captured.tzinfo is not None and captured.astimezone(UTC).date().isoformat()=='2026-12-20'
    results=read(study)
    supported={p:c for p,c in results['positions'].items() if c['passed']}
    assert set(supported)=={'LB','DB'}
    files=[snap_data/'snaps-2026.csv',snap_data/'players.csv',raw_data/'league.json',cache,study,
           *[snap_data/f'defense-w{w}.json' for w in range(1,15)]]
    weights=read(raw_data/'league.json')['scoring_settings']
    i=registry(snap_data/'players.csv',cache)
    wk=list(range(1,15))
    source=annual(snap_data/'snaps-2026.csv',aggregate_weekly(snap_data,wk),2026,*i,weights,weeks=set(wk))
    rows=[]
    for pid,row in sorted(source['joined'].items()):
        if row['snaps']<200 or len(row['labels'])!=1:continue
        p=next(iter(row['labels']))
        if p not in supported:continue
        model=supported[p]
        k=model['k']
        prior=model['splash_prior_per_100']/100
        n=row['snaps']
        raw=rate(row,prior,0)
        revised=rate(row,prior,k)
        observed_splash=row['splash']/n
        implied=revised-row['tackles']/n
        assert min(observed_splash,prior)-1e-12<=implied<=max(observed_splash,prior)+1e-12
        rows.append(dict(gsis_id=pid,position=p,defensive_snaps=n,
            raw_selected_log_points_per_100=round(100*raw,8),
            smoothed_selected_log_points_per_100=round(100*revised,8),
            raw_full_log_points_per_100=round(100*row['full_points']/n,8),
            smoothed_full_log_points_per_100=round(100*(row['full_points']/n+revised-raw),8),
            unchanged_tackle_points_per_100=round(100*row['tackles']/n,8)))
    assert len(rows)>=200
    return {'study':'IDP splash-rate forward-only validation', 'as_of_utc':capture,
            'new_prices_or_game_scoring_changed':False,'weeks_in_features':wk,
            'first_eligible_followup_weeks':[16,17],
            'two_week_checkpoint_semantics':'Pipeline check only; not enough evidence to deploy',
            'source_sha256':{p.name:fingerprint(p) for p in files},
            'coverage_by_pos':{p:sum(r['position']==p for r in rows) for p in supported},
            'forecasts':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap-data',type=Path,required=True)
    p.add_argument('--raw-data',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--study',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--capture',required=True)
    a=p.parse_args()
    result=run(a.snap_data,a.raw_data,a.cache,a.study,a.capture)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(result['coverage_by_pos'])
