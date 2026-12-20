import csv,collections as C,statistics as S,math,sys,json,random
from pathlib import Path
p=Path(sys.argv[1]); draft=Path(sys.argv[2]); A=C.defaultdict(dict); candidate=C.defaultdict(list); npos=('WR','TE','RB')
for y in range(2012,2026):
 d=C.defaultdict(float);ws=set()
 for r in csv.DictReader(open(p/f'{y}.csv')):
  if r['season_type']!='REG':continue
  ws.add(int(r['week']))
  g=lambda k:float(r.get(k) or 0);b=lambda x:3 if x>=200 else 2 if x>=100 else 0
  if len(sys.argv)>3 and sys.argv[3]=="half":d[r["player_id"]]+=(g("fantasy_points")+g("fantasy_points_ppr"))/2
  else:d[r['player_id']]+=.5*g('receptions')+.1*(g('rushing_yards')+g('receiving_yards'))+.2*g('carries')+6*(g('rushing_tds')+g('receiving_tds')+g('special_teams_tds'))+2*(g('rushing_2pt_conversions')+g('receiving_2pt_conversions'))-2*(g('receiving_fumbles_lost')+g('rushing_fumbles_lost'))+b(g('rushing_yards'))+b(g('receiving_yards'))
 assert len(ws)==17+(y>=2021)
 A[y]=d
rawcounts=C.Counter(); exclusions=C.Counter()
for r in csv.DictReader(open(draft)):
 y=int(r['season']);pos=r['position']
 if y not in range(2012,2025) or pos not in npos:continue
 rawcounts[y,pos]+=1
 if not r['gsis_id'] or not r['age']:exclusions[y,pos,'missing-ID-or-age']+=1;continue
 if any(r['gsis_id'] in A[k] for k in range(2012,y)):exclusions[y,pos,'pre-draft-stats-present']+=1;continue
 candidate[y].append((r['gsis_id'],pos,int(r['pick']),int(r['round']),float(r['age'])))
assert len({r[0] for rr in candidate.values() for r in rr})==sum(map(len,candidate.values()))
def pava_nonincreasing(pred):
 # Unit-weight least squares projection onto nonincreasing draft-slot totals.
 blocks=[]
 for j,v in enumerate(pred):
  blocks.append([j,j+1,float(v),1])
  while len(blocks)>=2 and blocks[-2][2]/blocks[-2][3] < blocks[-1][2]/blocks[-1][3]:
   c=blocks.pop();b=blocks.pop();blocks.append([b[0],c[1],b[2]+c[2],b[3]+c[3]])
 out=list(pred)
 for start,stop,total,n in blocks:
  for j in range(start,stop):out[j]=total/n
 return out
def run(h):
 cohort0=[2012,2013,2014]; cohorts1=[2017,2019,2021,2023,2024] if h==1 else [2017,2019,2021,2023]
 rows=lambda y:[(*r,sum(A[k].get(r[0],0) for k in range(y,y+h)),all(r[0] not in A[k] for k in range(y,y+h))) for r in candidate[y]]
 base=[r for y in cohort0 for r in rows(y)]
 out=[]
 for y in cohorts1:
  for i,p,pick,round_,age,z,absent in rows(y):
   pp=[r for r in base if r[1]==p];band=min(round_,4);bb=[r for r in pp if min(r[3],4)==band]
   assert len(bb)>=2
   b=S.mean(r[5] for r in bb); x=[math.log(300/r[2]) for r in pp]; yy=[r[5] for r in pp]
   m=max(0,S.covariance(x,yy)/S.variance(x)); cont=max(0,S.mean(yy)+m*(math.log(300/pick)-S.mean(x)))
   blend=(len(bb)*b+12*cont)/(len(bb)+12)
   med=S.median(r[4] for r in pp);age_blend=blend*max(.76,min(1.24,1+.08*(med-age)))
   out.append((p,y,absent,z,b,blend,age_blend,pick))
 projections={}
 inversions={}
 for y in cohorts1:
  for pos in npos:
   g=sorted([r for r in out if r[0]==pos and r[1]==y],key=lambda r:r[7])
   raw=[r[5] for r in g]
   vals=pava_nonincreasing(raw)
   assert all(b<=a for a,b in zip(vals,vals[1:]))
   inversions[f'{y}/{pos}']=sum(b>a for a,b in zip(raw,raw[1:]))
   for r,v in zip(g,vals):projections[(y,pos,r[7])]=v
 def summary(rr):
  rng=random.Random(150);n=len(rr);vs=[]
  enhanced=[(r,projections[(r[1],r[0],r[7])]) for r in rr]
  for _ in range(2500):
   pick=rng.choices(enhanced,k=n)
   vs.append([S.mean(abs(r[5]-r[3])-abs(r[4]-r[3]) for r,_ in pick),
              S.mean(abs(v-r[3])-abs(r[5]-r[3]) for r,v in pick)])
  return {'n':n,'no_recorded_output':sum(r[2] for r in rr),
   'mae':[round(S.mean(abs(r[i]-r[3]) for r,_ in enhanced),2) for i in range(4,7)]+[round(S.mean(abs(v-r[3]) for r,v in enhanced),2)],
   'rmse':[round(S.mean((r[i]-r[3])**2 for r,_ in enhanced)**.5,2) for i in range(4,7)]+[round(S.mean((v-r[3])**2 for r,v in enhanced)**.5,2)],
   'paired_mae_ci_shrink_v_band_monotone_v_shrink':[[round(sorted(v)[62],2),round(sorted(v)[2437],2)] for v in zip(*vs)]}
 return {'train_n':len(base),'heldout':summary(out),'raw_adjacent_inversions':inversions,'by_position':{s:summary([r for r in out if r[0]==s]) for s in npos},'by_class':{y:summary([r for r in out if r[1]==y]) for y in cohorts1}}
print(json.dumps({'one_season':run(1),'two_seasons':run(2),'draft_census':{str(k):v for k,v in rawcounts.items()},'draft_exclusions':{str(k):v for k,v in exclusions.items()}},indent=2))
