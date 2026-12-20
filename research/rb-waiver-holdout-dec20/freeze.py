#!/usr/bin/env python3
"""Pregame, read-only, young RB versus LOG waiver baseline registration."""
import argparse, csv, datetime as dt, gzip, hashlib, io, json, math, os, statistics as ss, subprocess, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

PROTOCOL='log-young-rb-waiver-v1'
LEAGUE='1326679131051532288'
PUBLISHED_GAMES='https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'
PUBLISHED_SNAPS='https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_2026.csv'
PUBLISHED_WEEKLY_ROSTERS='https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.csv.gz'
PUBLISHED_CROSSWALK='https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv'
API='https://api.sleeper.app/v1'
UTC=dt.timezone.utc
ET=ZoneInfo('America/New_York')
SEASON=2026
# Historic W7–10 only; fixed before registration. No re-fitting during W16–17.
CAL={'fv':(5.824559123841075,14.28553752701626),
     'blend':(4.276218734331149,17.174148392629224),
     'recent_ppg':(2.5730468913803737,0.9253870935224746)}
def clean(t):return {'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t)
def utc():return dt.datetime.now(UTC)
def iso(x):return x.astimezone(UTC).isoformat(timespec='milliseconds').replace('+00:00','Z')
def digest(x):return hashlib.sha256(x).hexdigest()
def csvrows(raw):return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
def fetch(url):
    with urlopen(url,timeout=35) as f:
        x=f.read(45_000_001)
        if not x or len(x)>45_000_000:raise ValueError('Missing or oversized '+url)
        return x
def scheduled(raw):
    weeks=defaultdict(dict)
    for g in csvrows(raw):
        if g['season']!=str(SEASON) or g['game_type']!='REG':continue
        if not g['gameday'] or not g['gametime']:continue
        tm=dt.datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ET).astimezone(UTC)
        w=int(g['week']); a,h=clean(g['away_team']),clean(g['home_team'])
        if a in weeks[w] or h in weeks[w]:raise ValueError(f'Conflicting team schedule W{w}')
        final=bool(g['home_score'] and g['away_score'])
        weeks[w][a]=(tm,h,final);weeks[w][h]=(tm,a,final)
    return weeks
def eligible_clock(weeks,w,asof,near_start_minutes=20):
    if w not in (16,17):raise ValueError('Only preregistered W16 or W17 accepted')
    if not weeks[w] or len(weeks[w])!=32:raise ValueError('Not all target NFL game times available')
    kickoff=min(x[0] for x in weeks[w].values())
    if not dt.timedelta(minutes=near_start_minutes)<=kickoff-asof<=dt.timedelta(days=3):
        raise ValueError('Outside allowed pre-kickoff window; no backfill')
    if not weeks[w-1] or len(weeks[w-1])!=32 or not all(x[2] for x in weeks[w-1].values()):
        raise ValueError('Previous NFL week is not fully final; no backfill')
    if max(x[0] for x in weeks[w-1].values())+dt.timedelta(hours=6)>=asof:
        raise ValueError('Previous final week is too recent to freeze')
    return kickoff
def owned(raw):
    a=json.loads(raw)
    if {x['roster_id'] for x in a}!=set(range(1,13)) or len(a)!=12 or any(str(x.get('league_id'))!=LEAGUE for x in a):
        raise ValueError('Incomplete or wrong LOG rosters')
    out=set()
    for x in a:
        ps=set(x['players'] or [])|set(x['reserve'] or [])|set(x['taxi'] or [])
        if not ps or out&ps or any(not str(p).isdigit() or str(p)=='0' for p in ps):raise ValueError('Invalid or overlapping roster membership')
        out.update(ps)
    if not 480<=len(out)<=600:raise ValueError('Implausible full-league membership')
    return out
def drops(raw_pages,asof):
    out=set(); seen=set()
    for page in raw_pages:
        a=json.loads(page)
        if not isinstance(a,list):raise ValueError('Malformed transaction page')
        for t in a:
            if t['status']!='complete' or t['transaction_id'] in seen:continue
            seen.add(t['transaction_id'])
            if not t.get('drops'):continue
            stamp=dt.datetime.fromtimestamp(t['status_updated']/1000,UTC)
            if stamp>asof:raise ValueError('Future completed LOG transaction')
            if asof-stamp<=dt.timedelta(hours=72):
                out.update(p for p in t['drops'] if p not in (t['adds'] or {}))
    return out
def ranks(d):
    n=len(d)
    if n<2:raise ValueError('Sparse frozen cohort')
    a=sorted(d.values())
    from bisect import bisect_left,bisect_right
    return {p:(bisect_left(a,v)+bisect_right(a,v)-1)/(2*(n-1)) for p,v in d.items()}
def prepare(raw,w,now,quotes):
    weeks=scheduled(raw['games']);kick=eligible_clock(weeks,w,now)
    o=owned(raw['rosters'])
    excluded=drops([raw['tx_prior'],raw['tx_target']],now)
    scoring=json.loads(raw['league'])
    if scoring['league_id']!=LEAGUE or str(scoring['season'])!=str(SEASON) or not scoring['scoring_settings']:
        raise ValueError('Wrong LOG scoring source')
    weights=scoring['scoring_settings']
    sid=defaultdict(set);rev=defaultdict(set); rb={}
    for x in csvrows(raw['crosswalk']):
        i=x['sleeper_id'];p=x['pfr_id']
        if i and p:sid[i].add(p);rev[p].add(i)
        if i and x['position']=='RB':rb.setdefault(i,x['name'])
    snaps=defaultdict(dict); dup=set()
    for x in csvrows(raw['snaps']):
        p=x['pfr_player_id'];j=int(x['week'])
        if j not in range(w-4,w) or len(rev[p])!=1:continue
        i=next(iter(rev[p]))
        if len(sid[i])!=1:continue
        v=float(x['offense_pct'])
        if not 0<=v<=1:raise ValueError('Invalid snap share')
        if j in snaps[i]:dup.add((i,j))
        snaps[i][j]=(v,clean(x['team']))
    for i,j in dup:del snaps[i][j]
    nfl=defaultdict(set)
    for x in csvrows(gzip.decompress(raw['nfl_rosters'])):
        if x['sleeper_id'] and x['season']==str(SEASON) and x['week']==str(w-1):
            nfl[x['sleeper_id']].add((x['status'],clean(x['team'])))
    if len(nfl)<1000 or sum(w-1 in s for s in snaps.values())<500:
        raise ValueError('Prior-week roster or snap release not yet complete')
    stats={j:json.loads(raw[f'stats_{j}']) for j in range(w-4,w)}
    if any(not isinstance(y,dict) or len(y)<1400 for y in stats.values()):
        raise ValueError('Incomplete historical stats')
    def points(i,j):
        r=stats[j].get(i,{})
        if r.get('gp',0)<=0:return None
        return sum(v*weights.get(k,0) for k,v in r.items() if type(v) in (float,int))
    def recent(i):return [(j,points(i,j),snaps[i].get(j)) for j in range(w-4,w) if (points(i,j) is not None and j in snaps[i] and snaps[i][j][0]>0)]
    survivors=[]
    for i,name in rb.items():
        if i in o or i in excluded:continue
        prev=recent(i)
        if len(prev)<2:continue
        t=prev[-1][2][1]
        if t not in weeks[w] or nfl.get(i)!=set([('ACT',t)]):continue
        expected=(sum(x[1] for x in prev)+4)/(len(prev)+2)
        survivors.append(dict(id=i,name=name,team_prior=t,prior_gp=len(prev),estimated_points=expected))
    survivors.sort(key=lambda x:(-x['estimated_points'],x['id']))
    if len(survivors)<5:raise ValueError('Fewer than five verifiable pregame waiver options')
    sel=survivors[:5]
    mid=ss.median(x['estimated_points'] for x in sel[:3])
    counts=Counter(r['id'] for r in quotes)
    pop={}
    for r in quotes:
        i=r['id']
        if (r['pos']=='RB' and 18<=r['age']<=25 and r['fv']>0 and counts[i]==1 and i in o and
            all(j in snaps[i] for j in range(w-3,w))):
            hist=[points(i,j) for j in range(w-4,w)]
            hist=[v for v in hist if v is not None]
            if not hist:continue
            pop[i]=(r['fv'],min(snaps[i][j][0] for j in range(w-3,w)),ss.mean(hist),r['age'])
    if len(pop)<10:raise ValueError('Fewer than ten fully observed young rostered RBs')
    fv=ranks({i:x[0] for i,x in pop.items()});role=ranks({i:x[1] for i,x in pop.items()})
    out=[]
    for i,(value,snap,ppg,age) in sorted(pop.items()):
        forecast={'fv':fv[i],'blend':.75*fv[i]+.25*role[i],'recent_ppg':ppg}
        estimates={k:round(CAL[k][0]+CAL[k][1]*v-mid,5) for k,v in forecast.items()}
        out.append(dict(id=i,name=rb.get(i,i),fv=value,age=age,min_3wk_offense_share=snap,recent_ppg=round(ppg,5),predicted_surplus_top3=estimates))
    return dict(protocol=PROTOCOL,season=SEASON,week=w,rounded_calibration=CAL,capture_asof_utc=iso(now),kickoff_utc=iso(kick),
        exact_roster_player_count=len(o),frozen_eligible_waiver_options=len(survivors),protected_recent_drops=len(excluded),
        top5_replacements=[dict(x,estimated_points=round(x['estimated_points'],5)) for x in sel],
        expected_replacement_top3=round(mid,5),predictions=out,scoring=weights,
        inputs_sha256={k:digest(v) for k,v in sorted(raw.items())})
def capture(week,root):
    mapping={
      'games':PUBLISHED_GAMES,'snaps':PUBLISHED_SNAPS,'nfl_rosters':PUBLISHED_WEEKLY_ROSTERS,'crosswalk':PUBLISHED_CROSSWALK,
      'league':f'{API}/league/{LEAGUE}','rosters':f'{API}/league/{LEAGUE}/rosters',
      'tx_prior':f'{API}/league/{LEAGUE}/transactions/{week-1}','tx_target':f'{API}/league/{LEAGUE}/transactions/{week}',
      **{f'stats_{w}':f'{API}/stats/nfl/regular/{SEASON}/{w}' for w in range(week-4,week)}}
    first=fetch(mapping['games'])
    eligible_clock(scheduled(first),week,utc())
    with ThreadPoolExecutor(max_workers=6) as ex:raw=dict(zip(mapping,ex.map(fetch,mapping.values())))
    check={k:fetch(mapping[k]) for k in ('rosters','tx_prior','tx_target')}
    if owned(raw['rosters'])!=owned(check['rosters']) or any(json.loads(raw[k])!=json.loads(check[k]) for k in ('tx_prior','tx_target')):
        raise ValueError('Waiver membership changed during capture; retry before kickoff only')
    now=utc()
    eligible_clock(scheduled(raw['games']),week,now)
    cmd=("const m=require('./scripts/validation/trade_release_gate/check_quote_release.cjs');"
         "console.log(JSON.stringify(m.replay(process.cwd(),process.argv[1],process.argv[2])['league-first']));")
    expected=iso(now)
    quotes_raw=subprocess.check_output(['node','-e',cmd,expected[:10],expected],cwd=root)
    out=prepare(raw,week,now,json.loads(quotes_raw))
    if utc()>=dt.datetime.fromisoformat(out['kickoff_utc']):raise ValueError('Crossed kickoff during calculation; discard')
    out['captured_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    out['workflow_run_id']=os.environ.get('GITHUB_RUN_ID')
    out['quotes_sha256']=digest(quotes_raw)
    out['completed_utc']=iso(utc())
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--week',type=int,choices=(16,17),required=True)
    p.add_argument('--repo',type=Path,default=Path.cwd())
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise SystemExit('Refusing to overwrite a forecast receipt')
    result=capture(a.week,a.repo.resolve())
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
