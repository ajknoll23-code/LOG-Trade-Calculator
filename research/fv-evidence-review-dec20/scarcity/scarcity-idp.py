"""Audit-only. Compare verified pregame LOG IDP waiver depth across two seasons."""
import argparse,csv,datetime as D,gzip,json,statistics as S
from collections import defaultdict,Counter
from pathlib import Path
from zoneinfo import ZoneInfo
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('root25',type=Path);parser.add_argument('root26',type=Path)
a=parser.parse_args()
R={2025:a.root25,2026:a.root26}
J=lambda p:json.loads(p.read_text())
def C(p):
 with p.open() as f:yield from csv.DictReader(f)
def name(p):return sorted(labels[p],key=lambda x:(len(x),x),reverse=True)[0] if labels[p] else p
def alias(t):return {'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t)
h=J(a.root26/'repo/data/trade_history.json')
leagues={int(s['season']):s for s in h['seasons']}
labels=defaultdict(set);sp=defaultdict(set); ps=defaultdict(set)
positions=('DL','LB','DB')
def pos_group(s):
 if s in ('DL','DE','DT','NT'):return 'DL'
 if s in ('LB','ILB','OLB','MLB','LILB','RILB','LOLB','ROLB'):return 'LB'
 if s in ('CB','DB','S','FS','SS'):return 'DB'
 return None
for p in C(a.root26/'ids.csv'):
 i=p['sleeper_id'];j=p['pfr_id'];pos=p['position'];label=p['name']
 if i and label:labels[i].add(label)
 if i and j:sp[i].add(j);ps[j].add(i)

ET=ZoneInfo('America/New_York');H=3600000
G=defaultdict(dict)
for g in C(a.root26/'games.csv'):
 y=int(g['season'])
 if y not in R or g['game_type']!='REG' or not g['gametime']:continue
 d=int(D.datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ET).timestamp()*1000)
 k=(y,int(g['week']))
 G[k][alias(g['away_team'])]=d;G[k][alias(g['home_team'])]=d
def year(y):
 r=R[y]; league=leagues[y];weights=league['scoring_settings']
 rosters=J(r/'owner/rosters.json')
 assert len(rosters)==12 and {x['roster_id'] for x in rosters}==set(range(1,13)) and all(x['league_id']==league['league_id'] for x in rosters)
 now={}
 for x in rosters:
  for p in set(x['players'] or [])|set(x['reserve'] or [])|set(x['taxi'] or []):
   assert p not in now;now[p]=x['roster_id']
 tx={}
 for w in range(1,19):
  for t in J(r/f'owner/tx-{w}.json'):
   if t['status']=='complete' and (t.get('adds') or t.get('drops')):
    k=t['transaction_id'];assert k not in tx or tx[k]==t;tx[k]=t
 history=sorted(tx.values(),key=lambda t:(t['status_updated'],int(t['transaction_id'])))
 drop=defaultdict(list)
 for t in history:
  for i in (t['drops'] or {}):
   if i not in (t['adds'] or {}):drop[i].append(t['status_updated'])
 def own_at(ms):
  hold=now.copy()
  for t in reversed(history):
   if t['status_updated']<=ms:break
   d=t.get('drops') or {}; a=t.get('adds') or {}
   for i in set(d)|set(a):
    assert hold.get(i)==a.get(i),('owner reverse contradiction',y,i,t['transaction_id'])
    hold.pop(i,None)
    if i in d:hold[i]=d[i]
  return hold
 snap=defaultdict(dict); dup=set()
 for x in C(r/'snaps.csv'):
  k=x['pfr_player_id'];w=int(x['week'])
  if x.get('game_type')!='REG' or not 3<=w<=14 or len(ps[k])!=1:continue
  i=next(iter(ps[k]))
  if len(sp[i])!=1:continue
  if w in snap[i]:dup.add((i,w))
  snap[i][w]=(float(x['defense_pct']),alias(x['team']))
 for i,w in dup:del snap[i][w]
 nfl=defaultdict(set)
 with gzip.open(r/('roster.csv.gz' if y==2025 else 'roster_weekly_2026.csv.gz'),'rt') as f:
  for x in csv.DictReader(f):
   if int(x['season'])==y and x['game_type']=='REG' and x['sleeper_id']:
    nfl[x['sleeper_id'],int(x['week'])].add((x['status'],alias(x['team']),pos_group(x['position'])))
 stats={w:J(r/f'stats/{w}.json') for w in range(3,15)}
 assert all(len(v)>=900 for v in stats.values())
 def score(i,w,require_gp=True):
  v=stats[w].get(i,{})
  if not v or (require_gp and v.get('gp',0)<=0):return None
  return round(sum(x*weights.get(k,0) for k,x in v.items() if type(x) in (int,float)),4)
 result=[];scorechecks=0
 for w in range(7,15):
  boundary=min(G[y,w].values())-6*H
  pairs=J(r/f'owner/match-{w}.json')
  membership={p for x in pairs for p in x['players'] if p and p!='0'}
  reconciled=len(set(own_at(max(G[y,w].values())+8*H))^membership)
  score_error=0
  for t in pairs:
   for i,f in (t.get('players_points') or {}).items():
    if i not in stats[w] or type(f) not in (int,float):continue
    scorechecks+=1
    score_error+=int(abs(score(i,w,False)-f)>.011)
  if reconciled or score_error:
   result.append(dict(week=w,state='withheld',membership_diff=reconciled,scoring_mismatches=score_error));continue
  ownership=own_at(boundary)
  included={}
  for p in positions:
   pool=[]
   for i in snap:
    if i in ownership or any(boundary-72*H<=d<=boundary for d in drop[i]):continue
    prior=[(k,score(i,k),snap[i][k]) for k in range(w-4,w) if k in snap[i] and snap[i][k][0]>0 and score(i,k) is not None]
    if len(prior)<2:continue
    team=prior[-1][2][1]
    if team not in G[y,w] or nfl[i,w-1]!={('ACT',team,p)}:continue
    est=(sum(j for _,j,_ in prior)+4)/(len(prior)+2)
    pool.append((est,i))
   pool.sort(key=lambda v:(-v[0],v[1]))
   s=[score(i,w) for _,i in pool[:3]]
   observed=[v for v in s if v is not None]
   top5=[score(i,w) for _,i in pool[:5]]; known5=[z for z in top5 if z is not None]
   included[p]=dict(candidates=len(pool),known_top3=len(observed),actual_median=S.median(observed) if len(observed)>=2 and len(pool)>=3 else None,
       actual_median_top5=S.median(known5) if len(known5)>=3 and len(pool)>=5 else None)
  result.append(dict(week=w,state='verified',roster_membership=len(membership),position=included))
 return dict(season=y,number_of_ownership_moves=len(tx),official_score_checks=scorechecks,receipts=result)
out={y:year(y) for y in (2025,2026)}
for y,x in out.items():
 x['summary']={}
 for p in positions:
  q=[w['position'][p] for w in x['receipts'] if w['state']=='verified']
  m=[z['actual_median'] for z in q if z['actual_median'] is not None]
  m5=[z['actual_median_top5'] for z in q if z['actual_median_top5'] is not None]
  x['summary'][p]={'median_of_weekly_pts_top5':S.median(m5) if m5 else None,'weeks':len(q),'pool_min':min((z['candidates'] for z in q),default=None),'pool_max':max((z['candidates'] for z in q),default=None),
                   'medium_pool':S.median([z['candidates'] for z in q]) if q else None,'scorable_top_three_weeks':len(m),'median_of_weekly_pts':S.median(m) if m else None}
print(json.dumps(out,indent=2,allow_nan=False))
