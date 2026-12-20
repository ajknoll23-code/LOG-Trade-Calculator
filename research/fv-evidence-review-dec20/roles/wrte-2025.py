import csv,collections as C,math,random,statistics as S,json
from pathlib import Path
from hashlib import sha256
import sys
base=Path(sys.argv[1])
def load(year):
 d=C.defaultdict(dict)
 with (base/f'{year}.csv').open() as f:
  for r in csv.DictReader(f):
   p=r['position'];w=int(r['week'])
   if p not in ('WR','TE') or r['season_type']!='REG' or w>17:continue
   def n(k): return float(r.get(k) or 0)
   t=n('targets');c=n('carries')
   if t+c+n('attempts')==0:continue
   fp=.5*n('receptions')+.1*(n('receiving_yards')+n('rushing_yards'))+.2*c+6*(n('receiving_tds')+n('rushing_tds')+n('special_teams_tds'))+2*(n('receiving_2pt_conversions')+n('rushing_2pt_conversions')+n('passing_2pt_conversions'))-.0*n('receiving_fumbles')-2*(n('receiving_fumbles_lost')+n('rushing_fumbles_lost')+n('sack_fumbles_lost'))+.04*n('passing_yards')+4*n('passing_tds')-2*n('passing_interceptions' if 'passing_interceptions' in r else 'interceptions')+sum(3 if n(k)>=200 else 2 if n(k)>=100 else 0 for k in ('receiving_yards','rushing_yards'))+(3 if n('passing_yards')>=400 else 2 if n('passing_yards')>=300 else 0)
   key=(r['player_id'],p)
   if w in d[key]:raise ValueError((year,key,w))
   d[key][w]=(fp,t)
 return d
d=load(2024)
def weighted(a,j):
 wt=[1,2,3,4][-len(a):]
 return sum(w*x[j] for w,x in zip(wt,a))/sum(wt)
def rows(d, prior):
 for w in range(5,18):
  for (i,p),h in d.items():
   if w not in h:continue
   old=[h[j] for j in sorted(h) if j<w]
   if len(old)<3:continue
   f=weighted(old[-4:],0); t=weighted(old[-4:],1)
   v=prior[p] if isinstance(prior[p],float) else prior[p][w]
   per=(sum(x[0] for x in old)+20*v)/(sum(x[1] for x in old)+20)
   yield i,p,w,h[w][0],f,t*per,S.mean(x[0] for x in old)
pos=['WR','TE']
allpri={}; pre={p:{} for p in pos}
for p in pos:
 for w in range(5,19):
  z=[v for (_,q),h in d.items() if q==p for j,v in h.items() if j<w]
  pre[p][w]=sum(x[0] for x in z)/sum(x[1] for x in z)
 allpri[p]=pre[p][18]
dev=list(rows(d,pre))
weights={}
def score(z,weight):
 return S.mean(abs(y-((1-weight)*b+weight*c)) for _,_,_,y,b,c,_ in z)
for p in pos:
 z=[r for r in dev if r[1]==p];m=[(score(z,k/4),k/4) for k in range(5)]
 weights[p]=min(m)[1]
 print('dev',p,len(z),m,'chosen',weights[p])
d25=load(2025);z25=list(rows(d25,allpri))
rgn=random.Random(2341)
for p in ['WR','TE','overall']:
 for ref in ('recent','season'):
  z=[r for r in z25 if p=='overall' or r[1]==p]
  ds=[(i,w,abs(y-((1-weights[q])*b+weights[q]*c))-abs(y-(b if ref=='recent' else s))) for i,q,w,y,b,c,s in z]
  ids=sorted({x[0] for x in ds});bd=C.defaultdict(list)
  for i,w,v in ds:bd[i].append(v)
  bp=[]
  for k in range(1500):bp.append(S.mean(x for i in rgn.choices(ids,k=len(ids)) for x in bd[i]))
  bp.sort();byweek={w:round(S.mean(v for _,j,v in ds if j==w),3) for w in range(5,18)}
  print(ref,p,len(ids),len(z),'RECENT',score(z,0),'BLEND',S.mean(abs(y-((1-weights[q])*b+weights[q]*c)) for _,q,_,y,b,c,_ in z),'SEASON',S.mean(abs(y-s) for _,_,_,y,b,c,s in z),'delta95',bp[37],bp[1462],'weeks',byweek)
print('sha',*[sha256((base/f'{yr}.csv').read_bytes()).hexdigest() for yr in (2024,2025)])
