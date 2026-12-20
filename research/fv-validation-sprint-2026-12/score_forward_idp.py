#!/usr/bin/env python3
"""Read-only Week 16–17 diagnostic, refusing an incomplete or late capture."""
from __future__ import annotations
import argparse
import csv
from datetime import datetime
import json
from math import isfinite
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

from idp_robustness import aggregate_weekly
from idp_splash import annual,registry

MIN_SNAPS=40

def eligible_schedule(games,week_set,capture):
    if set(week_set)!={16,17}:
        raise ValueError('Only the frozen two-week 16–17 pipeline checkpoint is covered')
    rows=[r for r in games if r['season']=='2026' and r['game_type']=='REG' and int(r['week']) in week_set]
    # Weeks 16 and 17 each have 16 scheduled matchups in the published 2026 calendar.
    for w in week_set:
        selected=[r for r in rows if int(r['week'])==w]
        if len(selected)!=16 or len({r['game_id'] for r in selected})!=16:
            raise ValueError(f'Week {w} schedule receipt is incomplete')
    for r in rows:
        if r['result'] in ('',None):
            raise ValueError('Refusing a checkpoint with unfinished NFL games')
        kickoff=datetime.fromisoformat(r['gameday']+'T'+r['gametime']).replace(tzinfo=ZoneInfo('America/New_York'))
        if not capture<kickoff:
            raise ValueError('Freeze must strictly precede kickoff')
    return {r['game_id'] for r in rows}


def verify_sleeper_game_coverage(games,week_set,folder):
    from long_horizon import canon_team
    for week in week_set:
        expected={canon_team(r[k]) for r in games
                  if r['season']=='2026' and r['game_type']=='REG' and int(r['week'])==week
                  for k in ('home_team','away_team')}
        path=folder/f'defense-w{week}.json'
        raw=json.loads(path.read_text())
        by_team={canon_team(r['team']) for r in raw if isinstance(r.get('team'),str)}
        if not expected or not expected<=by_team:
            raise ValueError(f'Week {week} Sleeper stats do not cover every scheduled team')

def snap_support(snap_file, week_set):
    with snap_file.open() as f:
        return {r['game_id'] for r in csv.DictReader(f)
                if r['game_type']=='REG' and r['season']=='2026' and int(r['week']) in week_set and int(r['defense_snaps'] or '0')>0}


def evaluate(forecasts,joined):
    groups={'DB':[],'LB':[]}
    offered={p:sum(q['position']==p for q in forecasts) for p in groups}
    for q in forecasts:
        obs=joined.get(q['gsis_id'])
        if not obs or obs['snaps']<MIN_SNAPS:
            continue
        n=obs['snaps']
        target=(obs['tackles']+obs['splash'])*100/n
        real=obs['full_points']*100/n
        vals=(abs(q['raw_selected_log_points_per_100']-target),
              abs(q['smoothed_selected_log_points_per_100']-target),
              abs(q['raw_full_log_points_per_100']-real),
              abs(q['smoothed_full_log_points_per_100']-real))
        assert all(isfinite(t) for t in vals)
        groups[q['position']].append(vals)
    out={}
    for p,x in groups.items():
        out[p]={'frozen':offered[p],'rated':len(x),'unrated':offered[p]-len(x)}
        if x:
            a,b,c,d=[mean(i) for i in zip(*x)]
            out[p]['mapped_rate_mae_per_100']={'raw':a,'smoothed':b}
            out[p]['full_log_rate_mae_per_100']={'raw':c,'smoothed':d}
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--freeze',type=Path,required=True)
    p.add_argument('--receipts',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    freeze=json.loads(a.freeze.read_text())
    assert freeze['new_prices_or_game_scoring_changed'] is False and freeze['weeks_in_features']==list(range(1,15))
    weeks=freeze['first_eligible_followup_weeks']
    capture=datetime.fromisoformat(freeze['as_of_utc'])
    with (a.receipts/'games.csv').open() as f:
        games=list(csv.DictReader(f))
        eligible=eligible_schedule(games,weeks,capture)
    verify_sleeper_game_coverage(games,weeks,a.receipts)
    snaps=a.receipts/'snaps-2026.csv'
    if snap_support(snaps,weeks)!=eligible:
        raise ValueError('PFR snap receipts do not cover every scheduled game')
    weights=json.loads((a.receipts/'league.json').read_text())['scoring_settings']
    roster=registry(a.receipts/'players.csv',a.cache)
    raw=aggregate_weekly(a.receipts,weeks)
    actual=annual(snaps,raw,2026,*roster,weights,weeks=set(weeks))
    ans={'status':'descriptive_pipeline_check_only','can_promote_to_fv':False,
         'weeks':weeks,'evaluated':evaluate(freeze['forecasts'],actual['joined'])}
    a.out.write_text(json.dumps(ans,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
