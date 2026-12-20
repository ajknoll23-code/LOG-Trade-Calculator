#!/usr/bin/env python3
"""Count true point-in-time trade evidence before fitting LOG prices."""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=ROOT/'research/package-adjustment-v1/prospective/trade_evidence.json'
TRADES=ROOT/'data/trade_history.json'

def read(path):
    return json.loads(path.read_text())

def d(s):
    return datetime.fromisoformat(s)

def shape(sides):
    assert len(sides)>=2
    n=[len(s['received_players']) for s in sides]
    picks=sum(len(s['received_picks']) for s in sides)
    faab=sum(len(s['received_faab']) for s in sides)
    if faab:return 'faab_involved'
    if picks:return 'mixed_players_picks' if sum(n) else 'picks_only'
    assert sum(n)>0
    return 'one_for_one_player' if n==[1,1] else 'other_player_only'

def run(evidence=EVIDENCE,trades=TRADES):
    archive=read(evidence)
    hist=[r for r in read(trades)['trade_comps'] if str(r['league_season'])=='2026']
    records={t['transaction_id']:t for t in hist}
    assert len(records)==len(hist)
    totals=Counter(shape(r['sides']) for r in hist)
    registry=archive['trades']
    matched=Counter()
    admitted=Counter()
    exclusions=Counter()
    anomalies=[]
    for key,row in registry.items():
        if key not in records:
            anomalies.append(key)
            continue
        trade=records[key]
        category=shape(trade['sides'])
        matched[category]+=1
        if not row.get('eligible_for_numeric_package_research'):
            exclusions[row.get('exclusion_reason','unknown')]+=1
            continue
        frozen=d(row['pretrade_snapshot']['captured_at_utc'])
        created=datetime.fromtimestamp(trade['created']/1000,tz=frozen.tzinfo)
        actual=datetime.fromtimestamp(trade['completed']/1000,tz=frozen.tzinfo)
        assert created==d(row['created_at_utc']) and created<=actual
        if not frozen<created:
            exclusions['numeric_snapshot_not_before_trade_creation']+=1
            continue
        receipt_ids={str(z['player_id']) for side in row['sides'] for z in side['received_assets'] if z['type']=='player'}
        hist_ids={str(z['player_id']) for side in trade['sides'] for z in side['received_players']}
        assert receipt_ids==hist_ids
        assert all(z['fv']>0 for side in row['sides'] for z in side['received_assets'])
        admitted[category]+=1
    passed=admitted['one_for_one_player']>=30
    return {'verified_trade_count':len(hist),'archived_count':len(registry),'archive_ids_not_in_comps':anomalies,
        'trade_comps_shape_counts':dict(totals),'archived_shape_counts':dict(matched),
        'admissible_pre_creation_shape_counts':{k:admitted[k] for k in totals},
        'exclusion_counts':dict(exclusions),'player_one_for_one_minimum_count_passed':passed,
        'fit_performed':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(run(),indent=2,sort_keys=True)+'\n')
