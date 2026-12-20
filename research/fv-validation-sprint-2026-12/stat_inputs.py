#!/usr/bin/env python3
"""Laboratory-only score of a shrinkage candidate; never writes production FV."""
from __future__ import annotations
import argparse
import csv
from collections import Counter,defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean

ORIGIN=6
POSITIONS=('RB','WR')
ROUTES=('carry','target')
GRID=(0,5,10,25,50,100)
FIT=range(2014,2022)
YEARS=range(2014,2026)
FINAL=range(2023,2026)
TEST_WEEKS=(1,4,8,14)
CARRY={'carries':'rush_att','rushing_yards':'rush_yd','rushing_tds':'rush_td',
       'rushing_2pt_conversions':'rush_2pt','rushing_fumbles_lost':'fum_lost'}
TARGET={'receptions':'rec','receiving_yards':'rec_yd','receiving_tds':'rec_td',
        'receiving_2pt_conversions':'rec_2pt','receiving_fumbles_lost':'fum_lost'}


def total_weeks(y):
    return 17 if y<=2020 else 18


def value(row,k):
    token=row[k]
    if token in ('','NA'):
        return 0.
    n=float(token)
    assert math.isfinite(n),(row['player_id'],k,token)
    return n


def bands(yards,kind):
    return {f'bonus_{kind}_yd_100':float(100<=yards<200),f'bonus_{kind}_yd_200':float(yards>=200)}


def points(stats,weights):
    return sum(weights[k]*v for k,v in stats.items())


def game(row,weights):
    carry={to:value(row,source) for source,to in CARRY.items()}
    target={to:value(row,source) for source,to in TARGET.items()}
    carry.update(bands(carry['rush_yd'],'rush'))
    target.update(bands(target['rec_yd'],'rec'))
    n,r=int(carry['rush_att']),int(value(row,'targets'))
    assert n>=0 and r>=0 and target['rec']<=r,(row['player_id'],row['game_id'],n,r,target['rec'])
    return ((n,r),(points(carry,weights),points(target,weights)))


def empty():
    return {'opps':[0,0],'points':[0.,0.]}


def put(out,opps,pts):
    for i in range(2):
        out['opps'][i]+=opps[i]
        out['points'][i]+=pts[i]


def season(file,year,weights,cut=ORIGIN):
    early=defaultdict(empty)
    later=defaultdict(empty)
    labels=defaultdict(set)
    all_prior={p:empty() for p in POSITIONS}
    week_coverage=Counter()
    seen=set()
    with gzip.open(file,'rt') as f:
        for r in csv.DictReader(f):
            if r['season_type']!='REG':
                continue
            assert int(r['season'])==year
            w=int(r['week'])
            assert 1<=w<=total_weeks(year)
            week_coverage[w]+=1
            pos=r['position']
            if pos not in POSITIONS:
                continue
            pid=r['player_id']
            assert re.fullmatch(r'00-[0-9]{7}',pid)
            receipt=(pid,r['game_id'])
            assert receipt not in seen and r['game_id']
            seen.add(receipt)
            opps,pts=game(r,weights)
            put(all_prior[pos],opps,pts)
            if w<=cut:
                labels[pid].add(pos)
                put(early[pid],opps,pts)
            else:
                put(later[pid],opps,pts)
    assert set(week_coverage)==set(range(1,total_weeks(year)+1)) and min(week_coverage.values())>500
    return dict(early=early,later=later,labels=labels,prior=all_prior,week_coverage=dict(week_coverage))


def route_priors(seasons,yr):
    ans={}
    for p in POSITIONS:
        bins=empty()
        for y in range(yr-3,yr):
            found=seasons[y]['prior'][p]
            put(bins,found['opps'],found['points'])
        assert all(n>=100 for n in bins['opps'])
        ans[p]=[pts/n for pts,n in zip(bins['points'],bins['opps'])]
        assert min(ans[p])>0
    return ans


def forecast(early,prior,k):
    total=sum(early['opps'])
    assert total>0 and k>=0
    # Future workload not read here. Give zero routes zero weight.
    residual=0.
    for n,p,b in zip(early['opps'],early['points'],prior):
        if n:
            residual+=n*((p+k*b)/(n+k)-b)
    return residual/total


def local_baseline(early,prior):
    return sum(a*b for a,b in zip(early['opps'],prior))/sum(early['opps'])


def construct(seasons):
    out=[]
    unknown=Counter()
    for y in YEARS:
        s=seasons[y]
        prior=route_priors(seasons,y)
        for pid,e in sorted(s['early'].items()):
            n=sum(e['opps'])
            if n<15:
                continue
            positions=s['labels'][pid]
            if len(positions)!=1:
                unknown[y]+=1
                continue
            p=next(iter(positions))
            w=s['later'].get(pid,empty())
            count=sum(w['opps'])
            actual=sum(w['points'])
            role_adjusted=(actual-sum(n*b for n,b in zip(w['opps'],prior[p])))/count if count>=25 else None
            out.append(dict(y=y,id=pid,pos=p,n=n,future_n=count,small=15<=n<=50,
                expected_opps=n/ORIGIN*(total_weeks(y)-ORIGIN),actual_points=actual,
                residual=role_adjusted,base=local_baseline(e,prior[p]),
                estimates={k:forecast(e,prior[p],k) for k in GRID}))
    return out,dict(unknown)


def choose_k(rows):
    chosen={}
    candidates={}
    for p in POSITIONS:
        scope=[r for r in rows if r['y'] in FIT and r['pos']==p and r['small'] and r['residual'] is not None]
        errors={k:mean(abs(r['estimates'][k]-r['residual']) for r in scope) for k in GRID}
        chosen[p]=min(GRID,key=lambda k:(errors[k],k))
        candidates[p]={'cases':len(scope),'grid_mae':errors,'selected_k':chosen[p]}
    return chosen,candidates


def signals(rows,method,k):
    return [abs(lift(r,method,k)-r['residual']) for r in rows]


def lift(r,method,k):
    if method=='prior':
        return 0.
    return r['estimates'][0 if method=='raw' else k]


def is_real(row):
    assert row['residual'] is not None
    return row['residual']/row['base']>=.15


def confusion(rows,pred):
    tp,fp,fn,tn=0,0,0,0
    for r,b in zip(rows,pred,strict=True):
        real=is_real(r)
        if b and real: tp+=1
        if b and not real: fp+=1
        if not b and real: fn+=1
        if not b and not real: tn+=1
    return dict(true_alerts=tp,false_alerts=fp,misses=fn,nonbreakouts_not_flagged=tn,
                precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None)


def alerts(rows,k):
    raw=confusion(rows,[lift(r,'raw',k)/r['base']>=.15 for r in rows])
    fixed=confusion(rows,[lift(r,'candidate',k)/r['base']>=.15 for r in rows])
    return dict(raw=raw,candidate=fixed)


def matched_volume(full,scored,k):
    # Choose the review set before looking at realized workload.
    # Low-workload cases remain unresolved; do not replace them.
    raw_pick=set()
    cand_pick=set()
    for y in sorted({r['y'] for r in full}):
        scope=[r for r in full if r['y']==y]
        active=[r for r in scope if lift(r,'raw',k)/r['base']>=.15]
        raw_pick|={(y,r['id']) for r in active}
        ordered=sorted(scope,key=lambda r:(-lift(r,'candidate',k)/r['base'],r['id']))
        cand_pick|={(y,r['id']) for r in ordered[:len(active)]}
    assert len(raw_pick)==len(cand_pick)
    known=set((r['y'],r['id']) for r in scored)
    summary=lambda selection:confusion(scored,[(r['y'],r['id']) in selection for r in scored])|{
        'initial_alerts':len(selection),'unresolved_alerts':len(selection-known)}
    return dict(raw=summary(raw_pick),candidate=summary(cand_pick))


def evaluation(full,k):
    scored=[r for r in full if r['residual'] is not None]
    assert scored
    methods=('raw','prior','candidate')
    rate={m:mean(signals(scored,m,k)) for m in methods}
    total={m:mean(abs((r['base']+lift(r,m,k))*r['expected_opps']-r['actual_points']) for r in full) for m in methods}
    return dict(eligible=len(full),scored=len(scored),missing_future_work=len(full)-len(scored),
                rate_mae=rate,rest_of_season_points_mae=total,alerts=alerts(scored,k),
                equal_volume=matched_volume(full,scored,k))


def norms(s):
    return re.sub('[^a-z0-9]','',re.sub(r'\s+(?:jr|sr|ii|iii|iv)\.?$','',s.lower().strip()))


def scoring_audit(folder,weights):
    weeks={}
    for w in TEST_WEEKS:
        player_rows=json.loads((folder/f'sleeper-w{w}.json').read_text())
        names=defaultdict(list)
        for a in player_rows:
            p=a['player']
            if p['position'] in POSITIONS:
                names[p['position'],norms(p['first_name']+' '+p['last_name'])].append(a)
        official={k:v for m in json.loads((folder/f'log-w{w}.json').read_text()) for k,v in m['players_points'].items()}
        weeks[w]=(names,official)
    per_position={p:[] for p in POSITIONS}
    keys=(set(CARRY.values())|set(TARGET.values())|{f'bonus_{r}_yd_{k}' for r in ('rush','rec') for k in (100,200)})
    with gzip.open(folder/'week-2026.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            w=int(r['week'])
            p=r['position']
            if w not in TEST_WEEKS or p not in POSITIONS or r['season_type']!='REG':
                continue
            names,official=weeks[w]
            rows=names[p,norms(r['player_display_name'])]
            if len(rows)!=1:
                continue
            a=rows[0]
            if a['player_id'] not in official or a['team'] not in (r['team'],{'LA':'LAR','LAR':'LA'}.get(r['team'])):
                continue
            vals=a['stats']
            observed=sum(v*vals.get(k,0) for k,v in weights.items() if k in keys)
            modeled=sum(game(r,weights)[1])
            off_route_fumbles=(value(r,'fumbles_lost_total')-value(r,'rushing_fumbles_lost')
                               -value(r,'receiving_fumbles_lost'))
            bridge=modeled+off_route_fumbles*weights['fum_lost']  # audit only; not in the model
            per_position[p].append((abs(observed-modeled),abs(official[a['player_id']]-modeled),
                                    abs(observed-bridge)))
    assert min(len(x) for x in per_position.values())>=75
    return {p:{'checked':len(x),'same_fields_match':sum(a<=.01001 for a,b,c in x),
               'full_log_match':sum(b<=.01001 for a,b,c in x),
               'same_fields_max_abs_error':max(a for a,b,c in x),
               'same_fields_mean_abs_error':mean(a for a,b,c in x),
               'same_fields_match_after_explaining_off_route_fumbles':sum(c<=.01001 for a,b,c in x)} for p,x in per_position.items()}


def verdict(total,years):
    rate=total['rate_mae']
    rv=total['equal_volume']
    ar=total['alerts']
    tests={'rate_improved_5pct':rate['candidate']<=.95*rate['raw'],
           'rate_at_least_prior_only':rate['candidate']<=rate['prior'],
           'equal_volume_false_alerts_down_10pct':rv['raw']['false_alerts']>0 and
             rv['candidate']['false_alerts']<=.90*rv['raw']['false_alerts'],
           'equal_volume_true_alerts_not_lost':rv['candidate']['true_alerts']>=rv['raw']['true_alerts'],
           'threshold_recall_loss_at_most_5pp': ar['candidate']['recall'] is not None and
                 ar['raw']['recall'] is not None and ar['candidate']['recall']>=ar['raw']['recall']-.05,
           'rate_improves_in_two_of_three':sum(y['rate_mae']['candidate']<y['rate_mae']['raw'] for y in years)>=2}
    return {'eligible_for_quote_shadow':all(tests.values()),'tests':tests}


def run(folder):
    league=json.loads((folder/'league.json').read_text())
    assert league['league_id']=='1326679131051532288'
    weights=league['scoring_settings']
    all_data={y:season(folder/f'week-{y}.csv.gz',y,weights) for y in range(2011,2026)}
    rows,ambiguous=construct(all_data)
    selected,fit=choose_k(rows)
    by_pos={}
    for p,k in selected.items():
        small=[r for r in rows if r['small'] and r['pos']==p]
        full=[r for r in rows if r['pos']==p and r['y'] in FINAL]
        final=[r for r in small if r['y'] in FINAL]
        aggregate=evaluation(final,k)
        years={y:evaluation([r for r in final if r['y']==y],k) for y in FINAL}
        by_pos[p]={'development':fit[p],'intermediate_2022':evaluation([r for r in small if r['y']==2022],k),
                   'final_small_sample':aggregate,'final_by_year':years,
                   'final_all_eligible':evaluation(full,k),'gate':verdict(aggregate,years.values())}
    paths=[folder/'league.json',*[folder/f'week-{y}.csv.gz' for y in range(2011,2027)],
           *[folder/f'{key}-w{w}.json' for w in TEST_WEEKS for key in ('sleeper','log')]]
    return {'schema':'rb-wr-efficiency-shrink-v1','origin':ORIGIN,'results':by_pos,
            'score_receipt_audit_2026_only':scoring_audit(folder,weights),
            'conflicting_early_positions':ambiguous,
            'input_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    out=run(a.inputs)
    a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
    print(json.dumps({p:{'final':b['final_small_sample'],'gate':b['gate']}
                      for p,b in out['results'].items()},indent=2))

if __name__=='__main__':
    main()
