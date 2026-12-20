import json,csv,glob,sys,collections as C,datetime as D,itertools,random,statistics as S
from pathlib import Path
root=Path(sys.argv[1]); J=lambda p:json.load(open(p)); csvs=lambda p:csv.DictReader(open(p))
H=root/'repo/research/model-history'
stats={int(w):{r['sleeper_id']:r for r in t['players'] if r['raw_stats_used'].get('gp',0)>0} for w,t in J(H/'outcomes/2026.json')['weeks'].items()}
ids=C.defaultdict(set); rev=C.defaultdict(set)
for r in csvs(root/'ids.csv'):
 if r['sleeper_id'] and r['pfr_id']:ids[r['sleeper_id']].add(r['pfr_id']);rev[r['pfr_id']].add(r['sleeper_id'])
sn=C.defaultdict(dict); duplicate_snaps=set()
for r in csvs(root/'snaps.csv'):
 k=r['pfr_player_id'];w=int(r['week'])
 if len(rev[k])==1 and len(ids[next(iter(rev[k]))])==1:
  i=next(iter(rev[k]));v=float(r['offense_pct'])
  if not 0<=v<=1:raise ValueError(f'Out-of-range snap share {i} W{w}')
  if w in sn[i]:duplicate_snaps.add((i,w))
  sn[i][w]=v
for i,w in duplicate_snaps:del sn[i][w]
cross=C.defaultdict(set)
for w,tt in stats.items():
 for pid,r in tt.items():
  for k in r['model_keys']:cross[k].add(pid)
snapshots=[J(p) for p in H.glob('snapshots/*.json')]
sched=C.defaultdict(list)
from zoneinfo import ZoneInfo
for g in csvs(root/'games.csv'):
 if g['season']=='2026' and g['game_type']=='REG' and g['gametime']:
  sched[int(g['week'])].append(D.datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ZoneInfo('America/New_York')))
def ranks(d):
 vals=sorted(d.values());n=len(vals)
 from bisect import bisect_left,bisect_right
 return {i:(bisect_left(vals,x)+bisect_right(vals,x)-1)/(2*(n-1)) for i,x in d.items()}
def cmp(x,y):return (x>y)-(x<y)
details=[]
for w in range(7,15):
 start=min(sched[w]);cand=[z for z in snapshots if D.datetime.fromisoformat(z['captured_at_utc'])<start]
 if not cand:continue
 z=max(cand,key=lambda x:x['captured_at_utc']); vintage=D.datetime.fromisoformat(z['captured_at_utc'])
 endweeks=[k for k in range(1,w) if max(sched[k])+D.timedelta(hours=6)<vintage]
 if len(endweeks)<3:continue
 prior=endweeks[-3:]
 for pos in ('QB','RB','WR','TE'):
  b={};usage={};out={}
  for key,r in z['model']['calculator_values'].items():
   if r['pos']!=pos or not 18<=r['age']<=25 or len(cross[key])!=1:continue
   i=next(iter(cross[key]))
   if not all(k in sn[i] for k in prior):continue
   b[i]=r['value']; usage[i]=min(sn[i][k] for k in prior)
   if i in stats[w]:out[i]=stats[w][i]['fantasy_points']
  if len(out)<5:continue
  base=ranks(b);role=ranks(usage);chall={i:0.75*base[i]+0.25*role[i] for i in b}
  rows=[]
  for i,j in itertools.combinations(out,2):
   truth=cmp(out[i],out[j])
   if truth:rows.append([i,j,0.5+cmp(b[i],b[j])*truth/2,0.5+cmp(chall[i],chall[j])*truth/2])
  details.append(dict(week=w,pos=pos,prior=prior,snapshot=z['captured_at_utc'],n=len(out),forecast_n=len(b),rows=rows))
def report(ds):
 rows=[r for x in ds for r in x['rows']]
 if not rows:return None
 p=sorted({i for a,b,_,_ in rows for i in (a,b)}); rng=random.Random(148)
 bs=[]
 for k in range(1250):
  wei=C.Counter(rng.choices(p,k=len(p)))
  total=sum(wei[i]*wei[j] for i,j,b,c in rows)
  if total:bs.append(sum(wei[i]*wei[j]*(c-b) for i,j,b,c in rows)/total)
 bs.sort()
 return dict(weeks=sorted({x['week'] for x in ds}), players=len(p), player_weeks=sum(x['n'] for x in ds), pairs=len(rows),before=round(S.mean(r[2] for r in rows),4),after=round(S.mean(r[3] for r in rows),4),delta95=[round(bs[int((len(bs)-1)*q)],4) for q in (.025,.975)])
result={}
for name,sel in [('development',lambda w:w<=10),('holdout',lambda w:w>=11)]:
 ds=[d for d in details if sel(d['week'])]
 result[name]={'overall':report(ds),'positions':{p:report([d for d in ds if d['pos']==p]) for p in ('QB','RB','WR','TE')},'by_week':{w:report([d for d in ds if d['week']==w]) for w in sorted({d['week'] for d in ds})}}
result['receipts']=[{k:v for k,v in d.items() if k!='rows'} for d in details]
print(json.dumps(result,indent=2))
