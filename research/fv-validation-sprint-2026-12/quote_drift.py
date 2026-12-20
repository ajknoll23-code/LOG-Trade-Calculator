#!/usr/bin/env python3
"""Compare archived sensitivity envelopes with realized later calculator quote movement."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
from datetime import date,datetime,timedelta
import json
from pathlib import Path
import re
from statistics import mean

from intervals import conformal,score_interval

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/'research/model-history/snapshots'
POSITIONS=('QB','RB','WR','TE','DL','LB','DB')
ALIASES={'DE':'DL','DT':'DL','NT':'DL','EDGE':'DL','CB':'DB','FS':'DB','SS':'DB','S':'DB','FB':'RB'}

def norm(k):
    return ' '.join(re.sub(r"[.'’\-]",'',k.lower()).split())

def when(x):
    return datetime.fromisoformat(x)

def attach(snapshot):
    identities=defaultdict(set)
    for r in snapshot['sources']['sleeper']['projections']:
        p=ALIASES.get(r['pos'],r['pos'])
        pid=str(r.get('sleeper_id',''))
        if p not in POSITIONS or not re.fullmatch(r'[1-9][0-9]{0,11}',pid) or not isinstance(r['player'],str):
            continue
        identities[p,norm(r['player'])].add(pid)
    quotes=snapshot['model']['calculator_values']
    ranges=snapshot['sources'].get('value_uncertainty',{}).get('players',{})
    by_id=defaultdict(list)
    weak=Counter()
    for key,c in quotes.items():
        p=c['pos']
        if p not in POSITIONS:
            continue
        stamps=identities[p,norm(key)]
        if len(stamps)!=1:
            weak['no_unique_exact_archived_identity']+=1
            continue
        pid=next(iter(stamps))
        value=c['value']
        slot=ranges.get(key)
        bounds=None
        if not slot or slot.get('center_value')!=value:
            weak['missing_or_mismatched_bound_center']+=1
        elif 0<=slot['range_low']<=value<=slot['range_high']:
            bounds=[slot['range_low'],slot['range_high']]
        else:
            weak['invalid_bound_geometry']+=1
        if value>0:
            by_id[pid].append(dict(pos=p,value=value,bounds=bounds))
    for k,ls in by_id.items():
        if len(ls)>1:
            weak['nonunique_canonical_id']+=len(ls)
    return {k:ls[0] for k,ls in by_id.items() if len(ls)==1},dict(weak)

def join(first,later):
    left,_=attach(first)
    right,_=attach(later)
    controls=('position_weight','role_mult','age_curve','qb_post_peak_floor','lb_post_peak_decay_power')
    stable=all(first['model'].get(k)==later['model'].get(k) for k in controls)
    data=[]
    for pid,a in left.items():
        other=right.get(pid)
        if not other or a['pos']!=other['pos'] or not a['bounds']:
            continue
        x=a['value']
        lo,hi=a['bounds']
        data.append(dict(id=pid,pos=a['pos'],stable_controls=stable,
            observed=(other['value']-x)/x, published=[(lo-x)/x,(hi-x)/x]))
    return data

def window(files):
    firsts={}
    for when0,name,blob in files:
        iso=when0.isocalendar()
        firsts.setdefault((iso.year,iso.week),(when0,name,blob))
    selection=[]
    for time0,name0,data0 in firsts.values():
        candidates=[x for x in files if timedelta(days=14)<=x[0]-time0<=timedelta(days=28)]
        if not candidates:
            continue
        time1,name1,data1=candidates[0]
        cohort='fit' if time1.date()<=date(2026,10,31) else 'holdout' if time0.date()>=date(2026,11,8) else 'gap'
        if cohort!='gap':
            selection.append(dict(left=name0,right=name1,left_time=time0.isoformat(),right_time=time1.isoformat(),
                cohort=cohort,rows=join(data0,data1)))
    return selection

def metrics(data,widths,kind):
    if not data:return None
    b=[r['published'] if kind=='existing' else [-min(1.,widths[r['pos']]),widths[r['pos']]] for r in data]
    return {'n':len(data),'coverage':mean(lo<=r['observed']<=hi for (lo,hi),r in zip(b,data)),
            'normalized_span':mean(hi-lo for lo,hi in b),
            'normalized_interval_score':mean(score_interval(lo,hi,r['observed']) for (lo,hi),r in zip(b,data))}

def compare(data,widths):
    return {m:metrics(data,widths,m) for m in ('existing','constant_position')}

def run(folder):
    files=[]
    for path in sorted(folder.glob('*.json')):
        raw=json.loads(path.read_text())
        files.append((when(raw['captured_at_utc']),path.name,raw))
    subset=window(sorted(files))
    dev=[r for a in subset if a['cohort']=='fit' for r in a['rows']]
    hold=[r for a in subset if a['cohort']=='holdout' for r in a['rows']]
    widths={p:conformal(abs(r['observed']) for r in dev if r['pos']==p) for p in POSITIONS}
    later_days={a['right_time'][:10] for a in subset if a['cohort']=='holdout'}
    return {'mode':'diagnostic; future calculator quote drift is not FV correctness',
            'trained_quote_rows':len(dev),'holdout_quote_rows':len(hold),
            'later_distinct_target_days':sorted(later_days),'threshold_at_least_four_later_dates_met':len(later_days)>=4,
            'constant_position_relative_halfwidth':widths,'holdout':compare(hold,widths),
            'holdout_stable_global_controls':compare([r for r in hold if r['stable_controls']],widths),
            'holdout_by_position':{p:compare([r for r in hold if r['pos']==p],widths) for p in POSITIONS},
            'time_pairs':[{k:v for k,v in a.items() if k!='rows'}|{'same_globals':sum(r['stable_controls'] for r in a['rows']),
                            'comparison':compare(a['rows'],widths)} for a in subset]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshots',type=Path,default=ARCHIVE)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(run(a.snapshots),sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
