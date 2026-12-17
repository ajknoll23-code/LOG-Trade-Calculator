#!/usr/bin/env python3
"""Read-only comparator for saved LOG 2026 regular-season player score receipts.

No network, no app writes and no mutation of historical artifacts.
"""
import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from log_2026_scoring_shadow import score_player,assert_settings,decimal

POSITIONS={'QB','RB','WR','TE','DL','LB','DB'}
BUCKET={'DE':'DL','DT':'DL','OLB':'LB','ILB':'LB','CB':'DB','S':'DB','FS':'DB','SS':'DB'}

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def active_indicator(stats):
    return any(decimal(stats.get(k,0))>0 for k in ('off_snp','def_snp','st_snp','gms_active','gp'))

def positions_from_rosters(doc):
    out={}
    rosters=doc['rosters']
    if {r['roster_id'] for r in rosters}!=set(range(1,13)) or len(rosters)!=12:
        raise ValueError('Complete twelve-roster snapshot required')
    for r in rosters:
        for group in ('starters','bench','taxi','reserve_ir'):
            for player in r.get(group,[]):
                rawpos=player.get('position')
                pos=BUCKET.get(rawpos,rawpos)
                if pos not in POSITIONS:continue
                k=str(player.get('player_id',''))
                if not re.fullmatch(r'[0-9]{1,12}',k) or k=='0':continue
                if k in out:raise ValueError('Player ID appears in more than one roster slot')
                out[k]=pos
    return out

def compare_week(settings, raw, matchup, positions, example_limit=0):
    assert_settings(settings)
    if not isinstance(raw,dict) or any(not isinstance(x,dict) for x in raw.values()):
        raise ValueError('Expected a player-ID keyed Sleeper stats object')
    if len(matchup)!=12 or {r['roster_id'] for r in matchup}!=set(range(1,13)):
        raise ValueError('Complete twelve-roster matchup receipt required')
    published={}
    for row in matchup:
        for pid,actual in row['players_points'].items():
            if pid not in positions or actual is None: continue
            if pid in published:raise ValueError('Duplicate player ID in matchup receipts')
            published[pid]=decimal(actual)
    pairs=[];skipped=Counter();skipped_nonzero=0
    for pid,actual in published.items():
        stats=raw.get(pid)
        if stats is None:
            skipped['missing_raw_stats']+=1
            skipped_nonzero+=int(actual!=0);continue
        if not active_indicator(stats):
            skipped['no_recorded_activity']+=1
            skipped_nonzero+=int(actual!=0);continue
        got=score_player(stats,settings)
        pairs.append((pid,str(actual),str(got),got-actual))
    errors=[d for d in pairs if abs(d[-1])>Decimal('0.001')]
    return {'scored_pairs':len(pairs),'exact_pairs':len(pairs)-len(errors),
            'mismatches':len(errors),'skipped':dict(skipped),'unverified_nonzero':skipped_nonzero,
            'example_differences':[{'sleeper_id':k,'published':a,'shadow':b,'delta':str(g)}
                                   for k,a,b,g in sorted(errors,key=lambda e:-abs(e[-1]))[:example_limit]]}

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('league','rosters','stats-dir','matchups-dir'):a.add_argument('--'+k,required=True,type=Path)
    a.add_argument('--from-week',type=int,default=1)
    a.add_argument('--through-week',type=int,required=True)
    a.add_argument('--examples',type=int,default=0)
    c=a.parse_args()
    if not 1<=c.from_week<=c.through_week<=18 or not 0<=c.examples<=10:
        a.error('Specify a valid regular-season range and ≤10 examples')
    league=read(c.league)
    if str(league.get('season'))!='2026' or league.get('total_rosters')!=12:
        a.error('This shadow is pinned to 2026 12-team LOG scoring')
    settings=league['scoring_settings'];assert_settings(settings)
    positions=positions_from_rosters(read(c.rosters))
    weeks={}
    for w in range(c.from_week,c.through_week+1):
        weeks[str(w)]=compare_week(settings,read(c.stats_dir/f'{w}.json'),read(c.matchups_dir/f'{w}.json'),positions,c.examples)
    total=sum(r['scored_pairs'] for r in weeks.values())
    mismatches=sum(r['mismatches'] for r in weeks.values())
    unverified=sum(r['unverified_nonzero'] for r in weeks.values())
    passing=all(r['scored_pairs']>0 for r in weeks.values()) and not (mismatches or unverified)
    print(json.dumps({'shadow_only':True,'rule_version':'log-2026-exact-idp-key-shadow-v1',
         'week_totals':weeks,'scored_pairs':total,'mismatches':mismatches,'unverified_nonzero':unverified,
         'receipts_covered_and_exact':passing},indent=2))
    return 0 if passing else 1
if __name__=='__main__':raise SystemExit(main())
