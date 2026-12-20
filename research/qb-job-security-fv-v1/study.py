#!/usr/bin/env python3
"""Read-only season-ahead QB starts study. No production imports or price outputs."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import re
from statistics import mean

FIT = range(2005,2019)
HOLD = range(2019,2026)
SCORED_WEEKS = (1,4,8,14)
PRIOR_SIZE = 12
STATES = ('out','partial','majority')
MAPPED = {'passing_yards':'pass_yd','passing_tds':'pass_td','passing_interceptions':'pass_int',
    'passing_2pt_conversions':'pass_2pt','carries':'rush_att','rushing_yards':'rush_yd',
    'rushing_tds':'rush_td','rushing_2pt_conversions':'rush_2pt','receptions':'rec',
    'receiving_yards':'rec_yd','receiving_tds':'rec_td','receiving_2pt_conversions':'rec_2pt',
    'fumbles_lost_total':'fum_lost'}
MODELS = ('carry_forward','role_only','role_security')
ID = r'00-[0-9]{7}'


def season_games(y):
    return 16 if y<=2020 else 17


def load_schedule(path):
    s=defaultdict(lambda:dict(starts=Counter(),late=Counter(),receipts={},team_games={},last_week=0,games=0))
    with path.open() as f:
        for g in csv.DictReader(f):
            y=int(g['season'])
            if y<2003 or y>2026 or g['game_type']!='REG' or not g['result']:
                continue
            w=int(g['week'])
            s[y]['last_week']=max(s[y]['last_week'],w)
            s[y]['games']+=1
            for side in ('home','away'):
                pid=g[side+'_qb_id']
                assert re.fullmatch(ID,pid),('missing starter',g['game_id'],side)
                key=(g['game_id'],pid)
                assert key not in s[y]['receipts']
                s[y]['receipts'][key]=(w,g[side+'_qb_name'])
                s[y]['starts'][pid]+=1
                s[y]['team_games'][w,abbrev(g[side+'_team'])]=(g['game_id'],pid,g[side+'_qb_name'])
    assert set(s)==set(range(2003,2027))
    for y,t in s.items():
        if y<2026:
            assert t['games']==(32*season_games(y))//2-(y==2022),(y,t['games'])
        for (gid,pid),(w,n) in t['receipts'].items():
            if w>t['last_week']-6:
                t['late'][pid]+=1
        assert max(t['starts'].values())<=season_games(y)
    return s



def abbrev(team):
    return {'LA':'LAR','OAK':'LV','SD':'LAC','STL':'LAR'}.get(team,team)


def norm(name):
    name=re.sub(r'\s+(?:jr|sr|ii|iii|iv)\.?$','',name.lower().strip())
    return re.sub(r'[^a-z0-9]+','',name)


def verified_2024_25(folder,schedule,cache_file):
    # Official GS receipts supersede forecast-like schedule fields only when
    # one unique QB on the exact team/week joins exact GSIS and a real game.
    cache=load_json(cache_file)['players']
    names=defaultdict(set)
    for year in (2024,2025):
        with gzip.open(folder/f'week-{year}.csv.gz','rt') as f:
            for r in csv.DictReader(f):
                if r['position_group']=='QB' and r['season_type']=='REG' and re.fullmatch(ID,r['player_id']):
                    names[norm(r['player_display_name'])].add(r['player_id'])
        for (_,pid,full) in schedule[year]['team_games'].values():
            names[norm(full)].add(pid)
    manifest={}
    for year in (2024,2025):
        year_data=schedule[year]
        gps=year_data['team_games']
        got={}
        for w in range(1,19):
            rows=load_json(folder/f'gs-{year}-{w}.json')
            for r in rows:
                if r['player']['position']!='QB' or r['stats'].get('gs',0)!=1:
                    continue
                assert int(r['season'])==year and int(r['week'])==w
                k=(w,abbrev(r['team']))
                assert k in gps and k not in got
                voter=r['player']
                n=voter['first_name']+' '+voter['last_name']
                options=names[norm(n)]
                from_cache=(cache.get(str(r['player_id']),{}).get('gsis_id') or '').strip().replace('–','-')
                if len(options)==1:
                    pid=next(iter(options))
                    assert not from_cache or pid==from_cache,(year,w,k,n,options,from_cache)
                else:
                    assert from_cache and re.fullmatch(ID,from_cache) and (not options or from_cache in options),(year,w,n,options)
                    pid=from_cache
                got[k]=(pid,n)
        supplemental=[]
        if year==2025 and (18,'PIT') not in got:
            # Official gamebook page 1, Pittsburgh offensive starting lineup.
            assert gps[18,'PIT']==('2025_18_BAL_PIT','00-0023459','Aaron Rodgers')
            got[18,'PIT']=('00-0023459','Aaron Rodgers')
            supplemental.append({'week':18,'team':'PIT','starter':'Aaron Rodgers',
              'source':'https://static.www.nfl.com/image/upload/v1767612378/gamecenter/f95ae036-311e-11f0-b670-ae1250fadad1.pdf#page=1'})
        new={}
        changed=[]
        missing=[]
        for k,(game,pid,full) in gps.items():
            if k not in got:
                missing.append({'week':k[0],'team':k[1],'nominal':full})
                continue
            other,other_name=got[k]
            if pid!=other:
                changed.append({'week':k[0],'team':k[1],'nominal':full,'credited':other_name})
            assert (game,other) not in new
            new[game,other]=(k[0],other_name)
        assert len(new)==len(gps),(year,missing)
        year_data['receipts']=new
        year_data['starts']=Counter(pid for _,pid in new)
        year_data['late']=Counter(pid for (_,pid),(w,_) in new.items() if w>year_data['last_week']-6)
        manifest[year]={'nominal_slots':len(gps),'verified_slots':len(new),'corrected':changed,
                        'missing':missing,'official_gamebook':supplemental}
    return manifest

def historical_rows(s,outcome_year):
    anchor=outcome_year-1
    a,b,t=s[anchor],s[anchor-1],s[outcome_year]
    for pid in sorted(set(a['starts'])|set(b['starts'])):
        current=a['starts'][pid]/season_games(anchor)
        prior=b['starts'][pid]/season_games(anchor-1)
        tag='established' if current>=.75 else 'split' if current>=.25 else 'reserve'
        actual=t['starts'][pid]/season_games(outcome_year)
        yield dict(player=pid,year=outcome_year,anchor=anchor,
            prior_share=current,role=tag,finish=a['late'][pid]>=3,tenure=prior>=.5,
            actual_share=actual,
            state='majority' if actual>=.5 else 'partial' if actual>0 else 'out')


def aggregate(rows):
    assert rows
    return dict(n=len(rows),share=mean(r['actual_share'] for r in rows),
                states={c:sum(r['state']==c for r in rows)/len(rows) for c in STATES})


def fit(rows):
    roles=defaultdict(list)
    cells=defaultdict(list)
    for r in rows:
        roles[r['role']].append(r)
        cells[(r['role'],r['finish'],r['tenure'])].append(r)
    return {r:aggregate(rows) for r,rows in roles.items()},{c:aggregate(rows) for c,rows in cells.items()}


def predict(model,row):
    roles,cells=model
    parent=roles[row['role']]
    cell=cells.get((row['role'],row['finish'],row['tenure']))
    if not cell:
        return parent,parent
    n=cell['n']
    mix=lambda a,b:(n*a+PRIOR_SIZE*b)/(n+PRIOR_SIZE)
    candidate={'n':n,'share':mix(cell['share'],parent['share']),
               'states':{k:mix(cell['states'][k],parent['states'][k]) for k in STATES}}
    assert 0<=candidate['share']<=1 and abs(sum(candidate['states'].values())-1)<1e-10
    return parent,candidate


def num(r,k):
    s=r[k]
    if s in ('','NA'):
        return 0.
    x=float(s)
    assert math.isfinite(x),(k,r.get('player_id'))
    return x


def category_values(row):
    out={to:num(row,orig) for orig,to in MAPPED.items()}
    for prefix,metric,low,high in [('pass','pass_yd',300,400),('rush','rush_yd',100,200),('rec','rec_yd',100,200)]:
        out[f'bonus_{prefix}_yd_{low}']=float(low<=out[metric]<high)
        out[f'bonus_{prefix}_yd_{high}']=float(out[metric]>=high)
    return out


def points(row,weights):
    return sum(x*weights[k] for k,x in category_values(row).items())


def weekly_stats(path,schedule,y,weights):
    result={}
    with gzip.open(path,'rt') as f:
        for r in csv.DictReader(f):
            key=(r['game_id'],r['player_id'])
            if r['season_type']=='REG' and key in schedule[y]['receipts']:
                assert key not in result and int(r['season'])==y
                result[key]=round(points(r,weights),6)
    return result


def fppg_and_totals(receipts,schedule):
    totals={}
    games={}
    averages={}
    coverage={}
    for y,v in receipts.items():
        expected=schedule[y]['receipts']
        missing=set(expected)-v.keys()
        assert len(v)>=.98*len(expected),(y,len(v),len(expected),sorted(missing))
        coverage[y]={'matched':len(v),'expected':len(expected),'unjoined':sorted(missing)}
        averages[y]=mean(v.values())
        for (gid,pid),pt in v.items():
            totals[y,pid]=totals.get((y,pid),0)+pt
            games[y,pid]=games.get((y,pid),0)+1
    return totals,games,averages,coverage


def point_experiment(row,stats,schedule):
    totals,counts,avg,_=stats
    idx=row['player']
    y=row['year']
    past=(y-2,y-1)
    if any(counts.get((x,idx),0)!=schedule[x]['starts'][idx] for x in (*past,y)):
        return None
    n=sum(counts.get((x,idx),0) for x in past)
    rate=(sum(totals.get((x,idx),0) for x in past)+6*avg[y-1])/(n+6)
    return dict(real=17*totals.get((y,idx),0)/season_games(y),rate=rate)


def load_json(path):
    return json.loads(path.read_text())


def verify_scoring(folder,schedule,stats,weights,cache_file):
    cache=load_json(cache_file)['players']
    mapping=defaultdict(list)
    for pid,r in cache.items():
        sid=(r.get('gsis_id') or '').strip().replace('–','-')
        if r.get('position')=='QB' and re.fullmatch(ID,sid):
            mapping[sid].append(pid)
    checks=[]
    for w in SCORED_WEEKS:
        fields=load_json(folder/f'sleeper-w{w}.json')
        raw={str(r['player_id']):r['stats'] for r in fields}
        names=defaultdict(list)
        for a in fields:
            r=a['player']
            if r['position']=='QB':
                names[norm(r['first_name']+' '+r['last_name'])].append(str(a['player_id']))
        official={p:v for k in load_json(folder/f'log-w{w}.json') for p,v in k['players_points'].items()}
        for (game,p),value in stats.items():
            week,n=schedule[2026]['receipts'][(game,p)]
            compatible=names[norm(n)]
            if week!=w or len(compatible)!=1:
                continue
            pid=compatible[0]
            if mapping[p] and pid not in mapping[p]:
                continue
            if pid not in raw or pid not in official:
                continue
            implied=sum(weights[k]*raw[pid].get(k,0) for k in category_names())
            outside=sum(v*raw[pid].get(k,0) for k,v in weights.items() if k not in category_names())
            checks.append(dict(week=w,id=p,modeled=value,official=official[pid],same_categories=round(implied,6),
                               unmapped_actual_points=round(outside,6),
                               difference=round(value-official[pid],6),same_categories_error=round(value-implied,6)))
    assert len(checks)>=90,len(checks)
    return checks


def category_names():
    return set(MAPPED.values())|{f'bonus_{p}_yd_{n}' for p,v in
        [('pass',(300,400)),('rush',(100,200)),('rec',(100,200))] for n in v}


def metric(rows):
    assert rows
    return {'rows':len(rows),'points_rows':sum(z['point_companion'] is not None for z in rows),
        **{m:{'starts_mae':mean(z[m+'_starts_error'] for z in rows),
            'points_mae':mean([e for z in rows if (e:=z[m+'_points_error']) is not None]),
            'brier_majority':None if m=='carry_forward' else mean(z[m+'_brier'] for z in rows)} for m in MODELS}}


def interval(delta_by_season):
    rng=random.Random(190126)
    years=sorted(delta_by_season)
    x=[]
    for _ in range(10000):
        sample=rng.choices(years,k=len(years))
        x.append(mean(d for y in sample for d in delta_by_season[y]))
    x.sort()
    return [x[249],x[9749]]


def run(folder,cache):
    schedule=load_schedule(folder/'games.csv')
    league=load_json(folder/'league.json')
    assert league['league_id']=='1326679131051532288'
    weights=league['scoring_settings']
    source_audit=verified_2024_25(folder,schedule,cache)
    by_season={y:weekly_stats(folder/f'week-{y}.csv.gz',schedule,y,weights) for y in range(2017,2027)}
    stats=fppg_and_totals({y:r for y,r in by_season.items() if y<2026},schedule)
    scoring=verify_scoring(folder,schedule,by_season[2026],weights,cache)
    train=[r for y in FIT for r in historical_rows(schedule,y)]
    model=fit(train)
    predictions=[]
    diffs=defaultdict(list)
    for y in HOLD:
        for r in historical_rows(schedule,y):
            base,role=predict(model,r)
            comp=point_experiment(r,stats,schedule)
            estimates=dict(carry_forward=r['prior_share'],role_only=base['share'],role_security=role['share'])
            row=r|dict(point_companion=comp,role_security_group_count=role['n'],
                predicted_starts={m:17*p for m,p in estimates.items()},
                incumbent_state_probabilities=base['states'],challenger_state_probabilities=role['states'])
            for m,p in estimates.items():
                row[m+'_starts_error']=17*abs(p-r['actual_share'])
                row[m+'_points_error']=None if comp is None else abs(17*p*comp['rate']-comp['real'])
            for m,dist in [('role_only',base['states']),('role_security',role['states'])]:
                row[m+'_brier']=(dist['majority']-(r['state']=='majority'))**2
            diffs[y].append(row['role_security_starts_error']-row['role_only_starts_error'])
            predictions.append(row)
    block=lambda lo,hi:metric([r for r in predictions if lo<=r['year']<=hi])
    pooled=metric(predictions)
    blocks={'2019–2021':block(2019,2021),'2022–2025':block(2022,2025)}
    by_role={c:metric([r for r in predictions if r['role']==c]) for c in ('established','split','reserve')}
    def delta(g,k):
        return g['role_security'][k]-g['role_only'][k]
    promote=delta(pooled,'starts_mae')<=-.5 and all(delta(g,'starts_mae')<0 and delta(g,'points_mae')<=0
                                                  for g in blocks.values())
    report={'schema':'qb-job-security-fv-v1','training_player_seasons':len(train),
      'pooled':pooled,'holdout_blocks':blocks,'by_outcome_year':{y:block(y,y) for y in HOLD},
      'by_anchor_role':by_role,'start_error_delta_95pct_whole_season_resample':interval(diffs),
      'history_gate_passed':promote,'starter_stat_coverage':stats[3],
      'scoring_crosscheck':scoring,'starter_source_audit':source_audit,
      'points_mapped_categories':sorted(category_names()),
      'input_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [folder/'games.csv',folder/'league.json',cache,*[folder/f'week-{y}.csv.gz' for y in range(2017,2027)],
         *[folder/f'{k}-w{w}.json' for k in ('sleeper','log') for w in SCORED_WEEKS],
         *[folder/f'gs-{y}-{w}.json' for y in (2024,2025) for w in range(1,19)]]},
      'training_roles':model[0],
      'training_cells':[{ 'role':r,'finishes_as_starter':f,'prior_tenure':t,**v}
                        for (r,f,t),v in sorted(model[1].items())]}
    return report,predictions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',required=True,type=Path)
    p.add_argument('--sleeper-cache',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--predictions',type=Path)
    a=p.parse_args()
    report,predictions=run(a.inputs,a.sleeper_cache)
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    if a.predictions:
        a.predictions.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in predictions))
    print(json.dumps({k:report[k] for k in ('history_gate_passed','pooled','holdout_blocks','start_error_delta_95pct_whole_season_resample')},indent=2))

if __name__=='__main__':
    main()
