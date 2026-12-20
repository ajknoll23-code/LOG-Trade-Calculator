import csv,collections as C,statistics as S,math,sys,json,random
from pathlib import Path
p=Path(sys.argv[1]); draft=Path(sys.argv[2]); A=C.defaultdict(dict); candidate=C.defaultdict(list); npos=('WR','TE','RB')
for y in range(2018,2025):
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
 if y not in range(2018,2025) or pos not in npos:continue
 rawcounts[y,pos]+=1
 if not r['gsis_id'] or not r['age']:exclusions[y,pos,'missing-ID-or-age']+=1;continue
 if any(r['gsis_id'] in A[k] for k in range(2018,y)):exclusions[y,pos,'pre-draft-stats-present']+=1;continue
 candidate[y].append((r['gsis_id'],pos,int(r['pick']),int(r['round']),float(r['age'])))
assert len({r[0] for rr in candidate.values() for r in rr})==sum(map(len,candidate.values()))
def run(h):
 cohort0=[2018,2019]; cohorts1=[2021,2022,2023] if h==1 else [2021,2022]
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
   out.append((p,y,absent,z,b,blend,age_blend))
 def summary(rr):
  rng=random.Random(150);n=len(rr);vs=[]
  for k in range(2500):
   s=rng.choices(rr,k=n)
   vs.append([S.mean(abs(r[5]-r[3])-abs(r[4]-r[3]) for r in s),S.mean(abs(r[6]-r[3])-abs(r[5]-r[3]) for r in s)])
  return {'n':n,'no_recorded_output':sum(r[2] for r in rr),'mae':[round(S.mean(abs(r[i]-r[3]) for r in rr),2) for i in range(4,7)],'rmse':[round(S.mean((r[i]-r[3])**2 for r in rr)**.5,2) for i in range(4,7)],'paired_mae_ci_shrink_v_base_age_v_shrink':[[round(sorted(v)[62],2),round(sorted(v)[2437],2)] for v in zip(*vs)]}
 return {'train_n':len(base),'heldout':summary(out),'by_position':{s:summary([r for r in out if r[0]==s]) for s in npos},'by_class':{y:summary([r for r in out if r[1]==y]) for y in cohorts1}}
print(json.dumps({'one_season':run(1),'two_seasons':run(2),'draft_census':{str(k):v for k,v in rawcounts.items()},'draft_exclusions':{str(k):v for k,v in exclusions.items()}},indent=2))
