import csv,gzip,json,pathlib,collections as C,random,statistics as S
import sys
root=pathlib.Path(sys.argv[1])
teams={}
with (root/'log-ranks/games.csv').open() as f:
 for x in csv.DictReader(f):
  if x['season'] not in ('2025','2026') or x['game_type']!='REG' or not(x['home_score'] and x['away_score']):continue
  for t in ('home_team','away_team'):
   k=(int(x['season']),int(x['week']),x[t]); 
   if k in teams:raise ValueError(k)
   teams[k]=1
def norm(t):return {'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t)
def load(y):
 b=(root/('log-2025' if y==2025 else 'log-ranks'))
 rs=C.defaultdict(set); cf=C.Counter()
 with gzip.open(b/('roster.csv.gz' if y==2025 else 'roster_weekly_2026.csv.gz'),'rt') as f:
  for x in csv.DictReader(f):
   if x['game_type']!='REG' or not x['sleeper_id'] or x['position'] not in ('QB','RB','WR','TE'):continue
   rs[x['sleeper_id'],int(x['week'])].add((norm(x['team']),x['position'],x['status'],x['status_description_abbr']))
 stats={int(p.stem):json.load(p.open()) for p in (b/'stats').glob('*.json') if p.stem.isdigit()}
 one={k:next(iter(v)) for k,v in rs.items() if len(v)==1}
 ys={}
 for (i,w), (t,p,st,ab) in one.items():
  if (y,w,t) not in teams or w not in stats:continue
  actual=stats[w].get(i,{})
  if actual.get('gp',0)>0 and st in ('INA','RES'):cf['conflicting_GP_positive_and_INA_RES']+=1;continue
  if actual.get('gp',0)>0:ys[i,w]=1
  elif st in ('INA','RES'):ys[i,w]=0
  else:cf['unknown_no_GP_without_INA_RES']+=1
 for (i,w), (t,p,st,ab) in one.items():
  if w not in range(6,14) or st not in ('ACT','INA','RES') or (y,w,t) not in teams:continue
  cf['known_prior_status']+=1
  if (i,w+1) not in ys:cf['unknown_target_excluded']+=1;continue
  current=one[i,w+1]
  if current[:2]!=(t,p):cf['changed_team_position_excluded']+=1;continue
  prev=[ys[i,j] for j in range(w,max(w-5,0),-1) if (i,j) in ys][:3]
  if len(prev)<3:cf['insufficient_recent_known_excluded']+=1;continue
  cf['evaluated']+=1
  yield (i,w+1,p,st,ys[i,w+1],sum(prev))
 print(y,dict(cf))
dev=list(load(2025));hold=list(load(2026))
m=C.defaultdict(list);g=C.defaultdict(list)
for i,w,p,st,y,n in dev:m[p,st].append(y);g[st].append(y)
def get(p,st):
 a=m[p,st];gp=(sum(g[st])+1)/(len(g[st])+2)
 return (sum(a)+20*gp)/(len(a)+20)
result=[]
for i,w,p,st,y,n in hold:
 a=get(p,st);b=(4*a+n)/7
 result.append((i,w,p,st,y,a,b))
rng=random.Random(1968)
def summarize(z,ci=True):
 d=C.defaultdict(list)
 for i,w,p,st,y,a,b in z:d[i].append((a-y)**2-(b-y)**2)
 ids=sorted(d)
 bs=sorted(S.mean(v for i in rng.choices(ids,k=len(ids)) for v in d[i]) for _ in range(1250)) if ci else []
 return dict(n=len(z),players=len(ids),played=S.mean(r[4] for r in z),brier=[S.mean((r[j]-r[4])**2 for r in z) for j in (5,6)],mae=[S.mean(abs(r[j]-r[4]) for r in z) for j in (5,6)],brier_improvement_95=[bs[31],bs[1218]] if ci else None)
print('train_cells',{str(k):(len(v),sum(v)) for k,v in m.items()})
print('all',summarize(result))
for p in ('QB','RB','WR','TE'): print(p,summarize([r for r in result if r[2]==p]))
for st in ('ACT','INA','RES'): print(st,summarize([r for r in result if r[3]==st]))
for a,b in [(7,10),(11,14)]:print((a,b),summarize([r for r in result if a<=r[1]<=b]))
