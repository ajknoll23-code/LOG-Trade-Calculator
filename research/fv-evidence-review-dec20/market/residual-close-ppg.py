import json,glob,collections as C,datetime as D,statistics as S,itertools,random,csv
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve(); inputs=Path(sys.argv[2]).resolve()
J=lambda p:json.load(open(p))
H=root/'research/model-history'
res=J(H/'outcomes/2026.json')['weeks']; snapshots=[J(x) for x in (H/'snapshots').glob('*.json')]
keys=C.defaultdict(set)
for t in res.values():
 for x in t['players']:
  for k in x['model_keys']:keys[k].add(x['sleeper_id'])
sched={}; ends={}
for x in csv.DictReader((inputs/'games.csv').open()):
 if x['season']=='2026' and x['game_type']=='REG':
  w=int(x['week']);sched[w]=min(sched.get(w,x['gameday']),x['gameday']); ends[w]=max(ends.get(w,x['gameday']),x['gameday'])
def pr(y):
 n=len(y);return {k:sum((v<u)+.5*(v==u) for v in y.values() if True)/(n-1)-.5/(n-1) for k,u in y.items()}
def sign(x):return (x>0)-(x<0)
for young in [False,True]:
 for h in [1,4]:
  for split in [(7,10),(11,14)]:
   allrows=[]
   for w in range(split[0],split[1]+1):
    if w+h-1>14 or (split[0]==7 and w+h-1>10):continue
    marker=sched[w]+'T00:00:00'
    d=(D.date.fromisoformat(sched[w])-D.timedelta(days=1)).isoformat()
    m=J(inputs/('sg-'+d+'.json'));assert m['asOf'][:10]==d and m['total']==len(m['rankings'])
    snap=max((x for x in snapshots if x['captured_at_utc'][:19]<marker),key=lambda x:x['captured_at_utc'])
    target=C.defaultdict(list); observed=C.defaultdict(list)
    for k in range(1,w):
     if ends[k]>=d:continue
     for r in res[str(k)]['players']:
      if r['raw_stats_used'].get('gp',0)>0:observed[r['sleeper_id']].append(r['fantasy_points'])
    for k in range(w,w+h):
     for r in res[str(k)]['players']:
      if r['raw_stats_used'].get('gp',0)>0:target[r['sleeper_id']].append(r['fantasy_points'])
    ext={r['id']:r for r in m['rankings'] if sum(x['id']==r['id'] for x in m['rankings'])==1}
    rows=[]
    for pos in ['QB','RB','WR','TE']:
     bb={};mm={}
     for key,r in snap['model']['calculator_values'].items():
      if r['pos']!=pos or young and not 18<=r['age']<=25 or len(keys[key])!=1:continue
      i=next(iter(keys[key]))
      if i in ext and ext[i]['position']==pos and len(observed[i])>=2:bb[i]=r['value'];mm[i]=ext[i]['value']
     if len(bb)<5:continue
     a,b=pr(bb),pr(mm); c=pr({i:S.mean(observed[i]) for i in bb}); eligible=[i for i in bb if len(target[i])>=max(1,h-1)]
     for i,j in itertools.combinations(eligible,2):
      # Predeclared exploratory niche: recent production nearly tied,
      # but market has a meaningful pregame directional preference.
      if abs(c[i]-c[j])>.10 or abs(b[i]-b[j])<.20:continue
      diff=S.mean(target[i])-S.mean(target[j])
      if not diff:continue
      gap=lambda k:max(-.05,min(.05,.25*(b[k]-a[k])))
      gap2=lambda k:max(-.05,min(.05,.25*(b[k]-c[k])))
      rows.append((i,j,*[sign(d)*sign(diff)/2+.5 for d in (a[i]-a[j],a[i]+gap(i)-a[j]-gap(j),b[i]-b[j],c[i]-c[j],c[i]+gap2(i)-c[j]-gap2(j))]))
    allrows+=rows
    print(young,h,w,d,snap['captured_at_utc'],len(rows),len({i for a,b,*_ in rows for i in [a,b]}),*[round(S.mean(r[k] for r in rows),4) for k in [2,3,4,5,6]],flush=True)
   if not allrows:continue
   p=sorted({i for a,b,*_ in allrows for i in [a,b]});rng=random.Random(514);ds=[]
   for _ in range(400):
    n=C.Counter(rng.choices(p,k=len(p))); tot=sum(n[i]*n[j] for i,j,*_ in allrows)
    ds.append(sum(n[i]*n[j]*(v-b) for i,j,_,_,_,b,v in allrows)/tot)
   print('aggregate',young,h,split,len(allrows),len(p),*[round(S.mean(r[k] for r in allrows),4) for k in [2,3,4,5,6]],sorted(ds)[9],sorted(ds)[389],flush=True)
