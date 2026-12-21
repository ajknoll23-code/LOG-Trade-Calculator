"""Re-score the backtest using official Sleeper raw categories and exact schedule IDs."""
import argparse
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from backtest import TEAM_MAP, POS
from score_check import identity
from sources import read_inputs
from multi import arrange, predict, score_report

def prep_schedule(path,current_cut=14):
    d=pd.read_csv(path,low_memory=False)
    d=d[d.game_type.eq('REG')&d.season.between(2013,2026)&(d.season.lt(2026)|d.week.le(current_cut))]
    assert d[['gameday','home_score','away_score']].notna().all().all()
    clubs={}
    for r in d.itertuples():
        a,h=(team(x) for x in (r.away_team,r.home_team))
        for t,o in ((a,h),(h,a)):
            k=(int(r.season),int(r.week),t)
            assert k not in clubs
            clubs[k]=(o,r.gameday,r.game_id)
    return clubs

def team(s):
    return TEAM_MAP.get(s,s)

def stale_fixture(y,w,t,o,date,game):
    known={ (2017,1,frozenset(('TB','MIA')),'2017-09-10','201710119'),
            (2022,17,frozenset(('BUF','CIN')),'2023-01-02','202211707') }
    return (y,w,frozenset((t,o)),date,str(game)) in known

def fetch_archived_raw(raw,source,scoring,current_cut=14):
    sched=prep_schedule(source/'games.csv',current_cut)
    pairs=identity(source)
    exact_ids=dict(zip(pairs.sleeper_id,pairs.gsis_id,strict=True))
    exact_gsis=set(pairs.gsis_id)
    seen, all_bad = {}, {}
    totals, cases = {}, {}
    hashes={}
    for y in range(2013,2027):
        n=17 if y<=2020 else current_cut if y==2026 else 18
        tally=Counter()
        club_coverage=Counter()
        obs={}
        uncertain=set()
        for w in range(1,n+1):
            f=raw/f'{y}-{w}.json.gz'
            with gzip.open(f,'rb') as h:
                blob=h.read()
            hashes[f.name]=hashlib.sha256(blob).hexdigest()
            for r in json.loads(blob):
                if str(r.get('season'))!=str(y) or r.get('week')!=w or r.get('category')!='stat' or r.get('season_type')!='regular':
                    tally['scope_rejected']+=1
                    continue
                t=team(r.get('team'));o=team(r.get('opponent'));game=sched.get((y,w,t))
                sleeper=str(r.get('player_id'))
                st=r.get('stats') or {}
                p=sum(st.get(k,0)*v for k,v in scoring.items())
                if not game or game[:2]!=(o,r.get('date')) or not r.get('game_id'):
                    if stale_fixture(y,w,t,o,r.get('date'),r.get('game_id')):
                        tally['officially_cancelled_or_moved_rows']+=1
                        continue
                    tally['bad_schedule_rows']+=1
                    if sleeper in exact_ids and abs(p)>.011:
                        tally['bad_schedule_scoring_rows']+=1
                        uncertain.add(exact_ids[sleeper])
                    continue
                club_coverage[w,t]+=1
                i=exact_ids.get(sleeper)
                if not i:
                    tally['unmapped_raw_rows']+=1
                    continue
                key=(w,i)
                value=(p,t,game[2])
                if key in obs:
                    tally['duplicate_rows']+=1
                    if obs[key]!=value:
                        tally['conflicting_rows']+=1
                        uncertain.add(i)
                    continue
                obs[key]=value
        want={(w,t) for sy,w,t in sched if sy==y}
        assert set(club_coverage)==want and min(club_coverage.values())>=16, f'{y} incomplete official stats: {want-set(club_coverage)}'
        tally['club_game_receipts']=len(want)
        tally['exact_game_rows']=len(obs)
        seen[y]=obs
        all_bad[y]=uncertain
        result=defaultdict(float)
        for (_,i),(p,t,_) in obs.items():
            result[i]+=p
        totals[y]=dict(result)
        cases[y]=dict(tally)
    return seen,all_bad,totals,cases,hashes,exact_gsis

def merge_official(use,proxy,exact,raw,uncertain,gsis):
    s=Counter()
    missing={}
    new={}
    for y in use:
        season=use[y]
        table=raw[y]
        new[y]={}
        dropped=set(uncertain[y])
        for i,fr in season.items():
            if i not in gsis or i in dropped:
                s['no_safe_identity']+=1
                continue
            fr=fr.copy()
            points=[]
            for w,t,game,v in zip(fr.week,fr.team,fr.game_id,fr.points,strict=True):
                item=table.get((int(w),i))
                if item and (t,game)!=(item[1],item[2]):
                    s['stat_snap_fixtures_disagree']+=1
                    dropped.add(i)
                elif item is None and abs(v)>.011:
                    s['unexplained_missing_scoring_row']+=1
                    dropped.add(i)
                else:
                    # Source-backed zero on a fully covered schedule with zero proxy score.
                    s['points_rows']+=1
                    p=item[0] if item else 0.
                    s['identical_points_rows']+=int(abs(v-p)<=.011)
                    points.append(p)
            if i not in dropped:
                assert len(points)==len(fr)
                new[y][i]=fr.assign(points=points)
        # Also reject nontrivial season-level omissions even when snap data had no row.
        for i,p in proxy[y].items():
            if i in gsis and abs(p)>.011 and i not in exact[y]:
                dropped.add(i);s['unmatched_season_scoring']+=1
        for i in dropped:
            new[y].pop(i,None)
        missing[y]=dropped
    return new,missing,s

def filter_unsafe(f,missing):
    # Because prior season, current cutoff and both outcomes are inputs, ensure a
    # known source conflict does not turn a positive point into an inferred zero.
    bad=np.fromiter((any(i in missing.get(y+k,set()) for k in (-1,0,1,2))
                     for y,i in zip(f.year,f.id,strict=True)),dtype=bool,count=len(f))
    return f[~bad].copy(),int(bad.sum())

def equivalent(rows):
    return json.loads(rows.to_json(orient='records',double_precision=10))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path);p.add_argument('raw',type=Path)
    p.add_argument('--features',type=Path,required=True);p.add_argument('--proxy-forecasts',type=Path,required=True)
    p.add_argument('--exact-features',type=Path);p.add_argument('--detail',type=Path);p.add_argument('--shadow',type=Path)
    p.add_argument('--out',type=Path,default=Path('exact-receipt.json')); a=p.parse_args()
    f=a.data/'scoring.json'
    weights=json.loads(f.read_text())['scoring_settings']
    raw,bad,exact,counts,hashes,gsis=fetch_archived_raw(a.raw,a.data,weights)
    avail,coverage=pd.read_pickle(a.features)
    proxy=pd.read_csv(a.proxy_forecasts,dtype={'id':str})
    # Rerank untouched forecasts on observed Sleeper point totals. The holdout
    # shares players/years with the original test, not independent replication.
    proxy=proxy[proxy.id.isin(gsis)].copy()
    for t in (1,2):
        seasons=proxy.year+t
        # Align with the original 17-game normalization for 2019/20.
        proxy['future'+str(t)]=[exact[y].get(i,0.)*(17/16 if y<=2020 else 1.) for y,i in zip(seasons,proxy.id,strict=True)]
    proxy,rejected=filter_unsafe(proxy,bad)
    rescored=score_report(proxy)
    if a.exact_features and a.exact_features.exists():
        exact_frame,unused,dropped,align=pd.read_pickle(a.exact_features)
    else:
        date,born,proxy_totals,use,_=read_inputs(a.data,weights,True)
        amended,dropped,align=merge_official(use,proxy_totals,exact,raw,bad,gsis)
        exact_frame=arrange(date,born,exact,amended,True)
        exact_frame,unused=filter_unsafe(exact_frame,dropped)
        if a.exact_features:pd.to_pickle((exact_frame,unused,dropped,align),a.exact_features)
    # Same names, dates and model specification. Different receipts, not tuning.
    p2=predict(exact_frame)
    if a.detail:p2.to_csv(a.detail,index=False)
    both=score_report(p2)
    blob={'coverage':counts,'hashes_of_uncompressed_files':hashes,'score_aligned_counts':dict(align),
          'proxy_forecasts_bad_id_rows_excluded':rejected,'exact_row_cohorts_removed_known_conflicts':unused,
          'proxy_forecasts_exact_scoring':equivalent(rescored),'exact_retrain':equivalent(both)}
    if a.shadow:
        x=predict(exact_frame,(2026,))
        assert x[['future1','future2']].isna().all().all()
        cols=['year','week','id','pos','age','prior_games','current_games']+[c for c in x if c.endswith(('_1','_2'))]
        x[cols].sort_values(['pos','id']).to_csv(a.shadow,index=False,float_format='%.6f')
        blob['shadow']={'rows':len(x),'sha256':hashlib.sha256(a.shadow.read_bytes()).hexdigest()}
    a.out.write_text(json.dumps(blob,indent=2)+'\n')

if __name__=='__main__':
    main()
