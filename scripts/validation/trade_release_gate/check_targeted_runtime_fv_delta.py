#!/usr/bin/env python3
"""Validate exact, uniquely roster-verified runtime-only production changes."""
from __future__ import annotations
import argparse
from datetime import date
from pathlib import Path
import json, re
from check_targeted_trade_fv_delta import load_pair,validate,read_allowlist,as_number

def norm(name):
    return re.sub(r'\s+',' ',re.sub(r"[.'’\-]",'',str(name or '').strip().lower()))

def cache_name(row):
    return norm(row.get('full_name') or (row.get('first_name','')+' '+row.get('last_name','')))

def assert_runtime_scope(before, after, p0, p1, cache, rosters, spec):
    """Runtime new price bounds, plus the ordinary zero-change canonical guard."""
    targets=spec.get('players')
    if not isinstance(targets,dict) or not targets or len(targets)>10:
        raise ValueError('Missing bounded runtime allowlist')
    cap=as_number(spec['maximum_exact_quote_delta'])
    if not 0<cap<=as_number('.15'):
        raise ValueError('Runtime release cap must be in (0,15%]')
    ca={k:v.copy() if k=='unpriced_raw_lineage' else v for k,v in p0.items()}
    cb={k:v.copy() if k=='unpriced_raw_lineage' else v for k,v in p1.items()}
    r0=ca['unpriced_raw_lineage'];r1=cb['unpriced_raw_lineage']
    players=cache['players']
    all_rostered=[p for team in rosters['rosters'] for slot in ('starters','bench','taxi','reserve_ir')
                  for p in team.get(slot,[])]
    proofs={}
    for k,r in targets.items():
        sid=r['id'];pos=r['pos'];team=r['team']
        if norm(k)!=k or not re.fullmatch('[1-9][0-9]{0,11}',sid):
            raise ValueError('Unexpected runtime name or ID')
        if k in before or k in after or k not in r0 or k not in r1:
            raise ValueError(f'Not an existing runtime-only production row: {k}')
        same_name=[p for p,val in players.items() if cache_name(val)==k]
        same_rostered=[p for p in all_rostered if norm(p.get('name'))==k or str(p.get('player_id'))==sid]
        if same_name!=[sid] or len(same_rostered)!=1 or str(same_rostered[0]['player_id'])!=sid:
            raise ValueError(f'Nonunique or unverified coverage for {k}')
        c=players[sid];l=same_rostered[0]
        if norm(l['name'])!=k or c['team']!=team or l['team']!=team or c['active'] is not True:
            raise ValueError(f'Mismatched player activity/team at capture: {k}')
        if c['birth_date']!=r['birth_date'] or l['birth_date']!=r['birth_date'] or l['age']!=r['age']:
            raise ValueError(f'Identity or published age drift: {k}')
        if set(c['fantasy_positions'])!=set(r['eligibility']) or set(l['fantasy_positions'])!=set(r['eligibility']) or pos not in r['eligibility']:
            raise ValueError(f'Eligibility drift for {k}')
        a,b=as_number(r0.pop(k)),as_number(r1.pop(k))
        if a!=as_number(r['incumbent_raw']) or b!=as_number(r['proposed_raw']) or a==b:
            raise ValueError(f'Unverified production movement {k}')
        x,y=as_number(r['baseline_trade_quote']),as_number(r['proposed_trade_quote'])
        if x<=0 or y<=0 or abs(y-x)/x>cap or (y>x)!=(b>a):
            raise ValueError(f'Price fixture outside control for {k}')
        proofs[k]={'sleeper_id':sid,'raw':[float(a),float(b)],'runtime_value_fixture':[int(x),int(y)]}
    # Only approved, uniquely confirmed runtime raw keys are excluded from the
    # existing global guard; every static quote, ID, owner and control holds.
    static=validate(before,after,ca,cb,{'max_fv_relative_change':'.15','players':{}})
    return {'status':'PASS','canonical_rows_unchanged':static['canonical_rows'],'runtime_players':proofs}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['base-html','candidate-html','manifest','players-cache','league-rosters']:
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    try:
        spec=read_allowlist(a.manifest)
        (old,p0),(new,p1)=load_pair(a.base_html,a.candidate_html,date.fromisoformat(spec['as_of']))
        d=assert_runtime_scope(old,new,p0,p1,read_allowlist(a.players_cache),read_allowlist(a.league_rosters),spec)
        print(json.dumps(d,indent=2))
    except (ValueError,KeyError,AssertionError,OSError,TypeError) as e:
        print(json.dumps({'status':'FAIL','reason':str(e)}));return 1
    return 0
if __name__=='__main__':
    raise SystemExit(main())
