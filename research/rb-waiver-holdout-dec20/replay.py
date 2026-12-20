#!/usr/bin/env python3
"""Read-only source replay: young RBs, LOG outcomes, actual unrostered options."""
import csv, datetime as dt, gzip, json, math, random, statistics as ss, sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo
R=Path(sys.argv[1]); J=lambda p:json.loads((R/p).read_text())
def CSV(p):
    with (R/p).open() as f: yield from csv.DictReader(f)
WEEKS=tuple(range(7,15)); LEAGUE='1326679131051532288'
core=J('owner/league.json')
assert core['league_id']==LEAGUE and core['season']=='2026' and core['settings']['num_teams']==12
weights=core['scoring_settings']
clean=lambda t:{'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t)
schedule=defaultdict(dict)
starts,end={},{}
for g in CSV('games.csv'):
    if g['season']=='2026' and g['game_type']=='REG' and g['gametime']:
        w=int(g['week']); tm=int(dt.datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ZoneInfo('America/New_York')).timestamp()*1000)
        starts[w]=min(tm,starts.get(w,tm));end[w]=max(tm,end.get(w,tm))
        assert g['away_team'] not in schedule[w] and g['home_team'] not in schedule[w]
        schedule[w][g['away_team']]=g['home_team'];schedule[w][g['home_team']]=g['away_team']
        if w<=14:assert g['home_score'] and g['away_score'],('unfinished',w,g['game_id'])
rosters=J('owner/rosters.json');assert {r['roster_id'] for r in rosters}==set(range(1,13))
current={}
for r in rosters:
    for p in set(r['players'] or [])|set(r['reserve'] or [])|set(r['taxi'] or []):
        assert p not in current
        current[p]=r['roster_id']
seen={}
for week in range(1,19):
    for t in J(f'owner/tx-{week}.json'):
        if t['status']=='complete' and (t.get('adds') or t.get('drops')):
            i=t['transaction_id']
            assert i not in seen or seen[i]==t
            assert isinstance(t['status_updated'],int) and t['status_updated']>=t['created']>0
            seen[i]=t
tx=sorted(seen.values(),key=lambda x:(x['status_updated'],int(x['transaction_id'])))
owner_decline=defaultdict(list)
for t in tx:
    a=t.get('adds') or {}
    for p in (t.get('drops') or {}):
        if p not in a: owner_decline[p].append(t['status_updated'])
def owner_at(ms):
    state=current.copy()
    for t in reversed(tx):
        if t['status_updated']<=ms: break
        a=t.get('adds') or {};d=t.get('drops') or {}
        for p in set(a)|set(d):
            assert state.get(p)==a.get(p),('custody mismatch',p,t['transaction_id'])
            state.pop(p,None)
            if p in d:state[p]=d[p]
    return state
def matches(w):
    out=J(f'owner/match-{w}.json')
    assert {x['roster_id'] for x in out}==set(range(1,13))
    ms=end[w]+8*3600000
    target={p for x in out for p in x['players'] if p and p!='0'}
    recon=owner_at(ms)
    m=set(recon)^target
    # Matchup snapshots are roster membership, not immutable owner receipts.
    assert not m,('Independent membership difference',w,len(m))
    return len(target)
direct={w:J(f'stats/{w}.json') for w in range(1,15)}
assert all(len(x)>500 for x in direct.values())
matched_scores=0
for w in WEEKS:
    for m in J(f'owner/match-{w}.json'):
        for i,v in (m.get('players_points') or {}).items():
            if i not in direct[w] or type(v) not in (int,float):continue
            calculated=sum(x*weights.get(k,0) for k,x in direct[w][i].items() if type(x) in (int,float))
            if abs(calculated-v)>.011:raise ValueError(f'Week {w} official scoring mismatch for {i}')
            matched_scores+=1
assert matched_scores>=3000
def score(p,w):
    s=direct[w].get(p,{})
    if s.get('gp',0)<=0: return None
    return round(sum(k*weights.get(c,0) for c,k in s.items() if type(k) in (int,float)),4)
rb=defaultdict(set); sid=defaultdict(set); rev=defaultdict(set); nm=defaultdict(set)
for p in CSV('ids.csv'):
    if p['position']=='RB' and p['sleeper_id']:
        rb[p['sleeper_id']].add(p['name'])
    if p['sleeper_id'] and p['pfr_id']:sid[p['sleeper_id']].add(p['pfr_id']);rev[p['pfr_id']].add(p['sleeper_id'])
    if p['sleeper_id']:nm[p['sleeper_id']].add(p['name'])
sn=defaultdict(dict);dup=set()
for s in CSV('snaps.csv'):
    k=s['pfr_player_id']; w=int(s['week'])
    if len(rev[k])!=1:continue
    p=next(iter(rev[k]))
    if len(sid[p])!=1:continue
    if w in sn[p]:dup.add((p,w))
    pct=float(s['offense_pct']);assert 0<=pct<=1
    sn[p][w]=(pct,clean(s['team']))
for p,w in dup:del sn[p][w]
nfl=defaultdict(set)
with gzip.open(R/'roster_weekly_2026.csv.gz','rt') as ff:
    for q in csv.DictReader(ff):
        if q['sleeper_id'] and q['season']=='2026' and q['game_type']=='REG':
            nfl[(q['sleeper_id'],int(q['week']))].add((q['status'],clean(q['team'])))
status_screen='--prior-active' in sys.argv[2:]
def name(p): return sorted(nm[p],key=lambda n:(len(n),n),reverse=True)[0] if nm[p] else p
model=R/'repo/research/model-history'
snap=[]
for f in (model/'snapshots').glob('*.json'):
    o=json.loads(f.read_text())
    stamp=int(dt.datetime.fromisoformat(o['captured_at_utc']).timestamp()*1000)
    snap.append((stamp,f.name,o))
from_model=defaultdict(set)
for row in J('repo/research/model-history/outcomes/2026.json')['weeks'].values():
    for p in row['players']:
        for k in p['model_keys']:from_model[k].add(str(p['sleeper_id']))
def ranks(data):
    a=sorted(data.values());n=len(a)
    return {p:(bisect_left(a,v)+bisect_right(a,v)-1)/(2*(n-1)) for p,v in data.items()}
def fmt(x):return dt.datetime.fromtimestamp(x/1000,dt.timezone.utc).isoformat()
HOUR=3600000
rows=[];receipts=[]
for w in WEEKS:
    verified_n=matches(w)
    cutoff=starts[w]-6*HOUR
    vintage,f,_=v=max((x for x in snap if x[0]<=cutoff),key=lambda x:(x[0],x[1]))
    assert vintage<starts[w]
    own=owner_at(cutoff)
    before=[k for k in range(1,w) if end[k]+6*HOUR<vintage][-3:]
    recent=[k for k in range(1,w) if end[k]+6*HOUR<cutoff][-4:]
    pops={}
    for k,r in v[2]['model']['calculator_values'].items():
        if r['pos']=='RB' and 18<=r['age']<=25 and len(from_model[k])==1:
            p=next(iter(from_model[k]))
            if p in own and len(before)==3 and all(j in sn[p] for j in before):pops[p]=(r['value'],min(sn[p][j][0] for j in before))
    assert len(pops)>5
    b=ranks({p:v[0] for p,v in pops.items()}); s=ranks({p:v[1] for p,v in pops.items()})
    available=[]
    excluded_recent=0; excluded_nfl_status=0
    for p in rb:
        if p in own:continue
        if any(cutoff-72*HOUR<=t<=cutoff for t in owner_decline[p]):
            excluded_recent+=1;continue
        games=[(j,score(p,j),sn[p].get(j)) for j in recent]
        appearances=[(j,v,x) for j,v,x in games if v is not None and x is not None and x[0]>0]
        if len(appearances)<2:continue
        # Only players with a recent observed NFL team on this week's schedule.
        observed_team=appearances[-1][2][1]
        if status_screen:
            prior_status=nfl.get((p,recent[-1]),set())
            if len(prior_status)!=1 or next(iter(prior_status))!=('ACT',observed_team):
                excluded_nfl_status+=1;continue
        if observed_team not in schedule[w]:continue
        # Evidence-only estimate: blend two games of position-neutral prior into average.
        points=(sum(v for j,v,x in appearances)+2*2.0)/(len(appearances)+2)
        available.append((p,points,observed_team,len(appearances)))
    available.sort(key=lambda x:(-x[1],x[0]))
    assert len(available)>=5,('regularly used available RBs scarce',w,len(available))
    chosen=available[:5]
    actuals=[score(p,w) for p,*_ in chosen]
    a3=[x for x in actuals[:3] if x is not None];a5=[x for x in actuals[:5] if x is not None]
    r3=ss.median(a3) if len(a3)>=2 else None
    r5=ss.median(a5) if len(a5)>=3 else None
    est=ss.median(x[1] for x in chosen[:3])
    receipt=dict(week=w,cutoff_utc=fmt(cutoff),frozen_quote_at_utc=fmt(vintage),frozen_quote_receipt=f,prior_snap_weeks=before,prior_waiver_weeks=recent,forecast_cohort=len(pops),
                 owned_count=len(own),postweek_membership_verified=verified_n,eligible_unrostered=len(available),recent_drop_exclusions=excluded_recent,prior_roster_status_exclusions=excluded_nfl_status,
                 waiver_top5=[dict(name=name(p),id=p,prior_expected_pts=round(pv,4),observed_team=t,prior_games=n,actual_pts=a) for (p,pv,t,n),a in zip(chosen,actuals)],
                 realized_replacement3=r3,realized_replacement5=r5,expected_replacement3=round(est,4))
    receipts.append(receipt)
    for p in pops:
        y=score(p,w)
        if y is None:continue
        prior=[score(p,j) for j in recent]; prior=[x for x in prior if x is not None]
        if not prior:continue
        rows.append(dict(w=w,id=p,name=name(p),fv=pops[p][0],min_snap_share=pops[p][1],base=b[p],role=s[p],blend=.75*b[p]+.25*s[p],
            last_ppg=ss.mean(prior),actual=y,r3=r3,r5=r5,est=est,zero=0))
def fit(dataset, key, replacement):
    x=[p[key] for p in dataset]; y=[p['actual']-p[replacement] for p in dataset]
    mean=ss.mean(x); dy=ss.mean(y); slope=sum((a-mean)*(b-dy) for a,b in zip(x,y))/sum((a-mean)**2 for a in x)
    return (dy-slope*mean,slope)
def compare(sub, train, replacement, dynamic=False):
    cols=('base','blend','last_ppg')
    train=[r for r in train if r[replacement] is not None]
    sub=[r for r in sub if r[replacement] is not None]
    if not sub:return None
    fits={k:fit(train,k,'zero' if dynamic else replacement) for k in cols}
    losses=[]
    for p in sub:
        y=p['actual']-p[replacement]
        expected=ss.median(d['prior_expected_pts'] for d in next(r for r in receipts if r['week']==p['w'])['waiver_top5'][:(5 if replacement=='r5' else 3)])
        pred={k:fits[k][0]+fits[k][1]*p[k]-(expected if dynamic else 0) for k in cols}
        losses.append((p['id'],p['w'],y,pred,{k:abs(v-y) for k,v in pred.items()}))
    actual_mae={k:ss.mean(l[4][k] for l in losses) for k in cols}
    simple={k:sum((l[3][k]>0)==(l[2]>0) for l in losses)/len(losses) for k in cols}
    p=sorted({l[0] for l in losses});g=defaultdict(list)
    for a,_,_,_,x in losses:g[a].append(x['blend']-x['base'])
    rng=random.Random(917); hyp=[]
    for _ in range(2500):
        q=[v for i in rng.choices(p,k=len(p)) for v in g[i]]
        hyp.append(ss.mean(q))
    hyp.sort()
    return dict(player_weeks=len(sub),train_weeks=sorted({r['w'] for r in train}),test_weeks=sorted({r['w'] for r in sub}),unique_players=len(p),mae={k:round(v,4) for k,v in actual_mae.items()},accuracy_above_replacement={k:round(v,4) for k,v in simple.items()},
        blend_minus_fv_mae=round(actual_mae['blend']-actual_mae['base'],4),
        paired_player_cluster_ci95=[round(hyp[62],4),round(hyp[2437],4)],calibration={k:[round(v,5) for v in vs] for k,vs in fits.items()})
dev=[r for r in rows if r['w']<=10];hold=[r for r in rows if r['w']>=11]
rep={'mode':'prior-status screened' if status_screen else 'unrostered and prior usage', 'independent_log_scoring_checks':matched_scores,'completed_ownership_transactions':len(tx),'rosters':len(rosters),'settings_observed':{x:core['settings'][x] for x in ('waiver_clear_days','daily_waivers','daily_waivers_hour')},'snap_duplicate_player_weeks_excluded':len(dup),
     'receipts':receipts,'development_rows':len(dev),'holdout':compare(hold,dev,'r3'),'holdout_five_waiver_sensitivity':compare(hold,dev,'r5'),
     'holdout_dynamic_waiver_forecast':compare(hold,dev,'r3',dynamic=True),
     'holdout_dynamic_waiver_forecast_five':compare(hold,dev,'r5',dynamic=True),
     'holdout_weekly':{w:compare([r for r in hold if r['w']==w],dev,'r3') for w in range(11,15)},'rows':rows}
print(json.dumps(rep,indent=2))
