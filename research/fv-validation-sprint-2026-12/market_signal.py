#!/usr/bin/env python3
"""Fixed capped market blend evaluated only from exact historical source receipts."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from long_horizon import spearman,bounds
from quote_drift import attach,ARCHIVE,ALIASES,norm,POSITIONS
ROOT=Path(__file__).resolve().parents[2]
WINDOWS={1:6,8:10,11:14}

def read(p):
    return json.loads(p.read_text())

def confidence(artifact,row):
    ev=row.get('evidence') or {}
    m=artifact.get('method_version','')
    if m.startswith('market-value-v2'):
        return 'v2_robustness_flag' if ev.get('phase2_robustness_passed') is True else None
    return 'legacy_same_position_flag' if ev.get('same_position_enough_data') is True else None

def quote_map(snapshot,source):
    values=snapshot['model']['calculator_values']
    roster,_=attach(snapshot)
    inverse=defaultdict(set)
    for r in snapshot['sources']['sleeper']['projections']:
        if isinstance(r['player'],str):
            p=ALIASES.get(r['pos'],r['pos'])
            inverse[p,norm(r['player'])].add(str(r.get('sleeper_id','')))
    archive_market=snapshot['sources']['market_value']['players']
    evidence=source['players']
    verified=[]
    skipped=Counter()
    for key,m in evidence.items():
        p=m.get('pos')
        incumbent=values.get(key)
        flags=confidence(source,m)
        if not incumbent or p not in POSITIONS or incumbent['pos']!=p:
            skipped['no_same_position_incumbent']+=1;continue
        if not flags:
            skipped['no_explicit_method_specific_support']+=1;continue
        fv=incumbent['value']
        mv=m.get('market_value')
        if fv<=0 or type(mv) not in (int,float) or mv<=0 or m.get('fundamental_value')!=fv:
            skipped['unproven_center_or_quote']+=1;continue
        old=archive_market.get(key)
        if not old or any(old.get(k)!=m.get(k) for k in ('fundamental_value','market_value','pos')):
            skipped['compacted_quote_disagrees']+=1;continue
        ids=inverse[p,norm(key)]
        if len(ids)!=1:
            skipped['no_exact_archived_identity']+=1;continue
        sid=next(iter(ids))
        if sid not in roster or roster[sid]['value']!=fv:
            skipped['no_exact_archived_identity']+=1;continue
        f=bounds(.85*fv+.15*mv,.9*fv,1.1*fv)
        verified.append(dict(id=sid,key=key,pos=p,fv=fv,bounded_blend=f,mv=mv,evidence=flags))
    byid=Counter(v['id'] for v in verified)
    eligible=[v for v in verified if byid[v['id']]==1]
    return eligible,dict(skipped)

def outcome(archive,first,last):
    total=defaultdict(float)
    active=Counter()
    assert set(range(first,last+1))<=set(archive['weeks_with_realized_data'])
    for w in range(first,last+1):
        seen=set()
        for r in archive['weeks'][str(w)]['players']:
            pid=str(r['sleeper_id'])
            assert pid not in seen and type(r['fantasy_points']) in (int,float)
            seen.add(pid)
            total[pid]+=r['fantasy_points']
            active[pid]+=1
    return total,active

def score(rows):
    truth=[r['outcome'] for r in rows]
    return {'n':len(rows),'rank':{k:spearman([r[k] for r in rows],truth) if len(rows)>=10 else None
                                  for k in ('fv','bounded_blend','mv')}}

def run(inputs):
    manifest=read(inputs/'market-manifest.json')
    played=read(ROOT/'research/model-history/outcomes/2026.json')
    with (inputs/'games.csv').open() as f:
        games=list(csv.DictReader(f))
    windows={}
    for start,end in WINDOWS.items():
        entry=manifest[str(start)]
        snap=read(ARCHIVE/entry['snapshot'])
        ko=min(datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ZoneInfo('America/New_York'))
               for g in games if g['season']=='2026' and g['game_type']=='REG' and int(g['week'])==start)
        assert datetime.fromisoformat(snap['captured_at_utc'])<ko
        assert entry['source_sha256']==snap['source_file_sha256']['market_value']
        result=dict(snapshot=entry['snapshot'],weeks=list(range(start,end+1)),source_commit=entry['exact_receipt_commit'],
                    source_digest=entry['source_sha256'],compact_evidence_counts=dict(Counter(
                    str(r.get('same_position_enough_data')) for r in snap['sources']['market_value']['players'].values())))
        if not entry['exact_receipt_commit']:
            windows[start]=result|{'eligible':False,'reason':'exact original market artifact unavailable'}
            continue
        market_path=inputs/f'market-w{start}.json'
        assert hashlib.sha256(market_path.read_bytes()).hexdigest()==entry['source_sha256']
        source=read(market_path)
        assert source['method_version']==snap['sources']['market_value']['method_version']
        rows,miss=quote_map(snap,source)
        truth,active=outcome(played,start,end)
        rows=[r|{'outcome':truth[r['id']]} for r in rows]
        if len(rows)<20:
            windows[start]=result|{'eligible':False,'reason':'under 20 exact matching quotes','counts':miss,'coverage':len(rows)}
            continue
        comp=score(rows)
        windows[start]=result|{'eligible':True,'method':source['method_version'],'active':sum(active[r['id']]>0 for r in rows),
          'rows_with_clear_nonlegacy_flag':sum(r['evidence']=='v2_robustness_flag' for r in rows), 'exclusions':miss,
          'paired':comp,'within_position':{p:score([r for r in rows if r['pos']==p]) for p in POSITIONS},
          'rank_delta':comp['rank']['bounded_blend']-comp['rank']['fv'],
          'at_cap':sum(abs(r['bounded_blend']/r['fv']-1)>.09999 for r in rows)}
    known=[w for w in windows.values() if w['eligible']]
    persistent=[]
    for p in POSITIONS:
        bad=0
        for w in known:
            s=w['within_position'][p]
            if s['n']>=20 and s['rank']['fv'] is not None and s['rank']['bounded_blend'] is not None and (
                    s['rank']['bounded_blend']-s['rank']['fv']<=-.02):
                bad+=1
        if bad>=2:
            persistent.append(p)
    return {'mode':'research only; internal market signal against future realized points, not dynasty price accuracy',
            'windows':windows,'persistent_position_degradation':persistent,
            'passed':len(known)==3 and min(w['rank_delta'] for w in known)>=.02 and not persistent}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--receipts',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(run(a.receipts),indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    main()
