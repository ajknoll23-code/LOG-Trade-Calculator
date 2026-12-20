import csv,collections as C,math,statistics as S,datetime as D,random,json,sys,bisect
from pathlib import Path
data=Path(sys.argv[1]); cross=Path(sys.argv[2])
birth=C.defaultdict(set)
for r in csv.DictReader(open(cross)):
 if r['gsis_id'] and r['birthdate']:
  try:birth[r['gsis_id']].add(D.date.fromisoformat(r['birthdate']))
  except ValueError:pass
posns=('QB','RB','WR','TE')
seasons={}
for yr in range(2013,2026):
 agg=C.defaultdict(float);positions=C.defaultdict(set);work=C.defaultdict(float); weeks=set()
 for r in csv.DictReader(open(data/f'{yr}.csv')):
  if int(r['season'])!=yr or r['season_type']!='REG':continue
  weeks.add(int(r['week']))
  if r['position'] not in posns:continue
  a=lambda k:float(r.get(k) or 0)
  bonus=lambda v,low,high:3 if v>=high else 2 if v>=low else 0
  points=.04*a('passing_yards')+4*a('passing_tds')-2*(a('interceptions') if 'interceptions' in r else a('passing_interceptions'))+2*a('passing_2pt_conversions')+.20*a('carries')+.10*a('rushing_yards')+6*a('rushing_tds')+2*a('rushing_2pt_conversions')+.5*a('receptions')+.10*a('receiving_yards')+6*a('receiving_tds')+2*a('receiving_2pt_conversions')-2*sum(a(k) for k in ['sack_fumbles_lost','rushing_fumbles_lost','receiving_fumbles_lost'])+6*a('special_teams_tds')+bonus(a('passing_yards'),300,400)+bonus(a('rushing_yards'),100,200)+bonus(a('receiving_yards'),100,200)
  i=r['player_id'];positions[i].add(r['position']);agg[i]+=points;work[i]+=a('attempts')+a('carries')+a('targets')
 assert weeks==set(range(1,18+(yr>=2021))), (yr,weeks)
 seasons[yr]=(agg,positions,work)
def remap(yr):
 agg,positions,work=seasons[yr]; out=[]
 for p in posns:
  pool=[(i,x) for i,x in agg.items() if positions[i]=={p} and work[i]>=40 and x>0]
  values=sorted(x for _,x in pool)
  for i,x in pool:
   if len(birth[i])!=1:continue
   b=next(iter(birth[i]));d=D.date(yr+1,1,1)
   age0=d.year-b.year-((d.month,d.day)<(b.month,b.day))
   day=D.date(b.year+age0,b.month,min(b.day,28 if b.month==2 else 31));age=age0+(d-day).days/365.25
   if not 18<=age<50:continue
   pct=(bisect.bisect_left(values,x)+bisect.bisect_right(values,x)-1)/(2*(len(values)-1))
   y1=seasons[yr+1][0].get(i,0);y2=seasons[yr+2][0].get(i,0) if yr+2 in seasons else None
   out.append((i,p,x,age,pct,y1,y2))
 return out
# Counterfactual helper; same live curve shape, surrogate production solely to populate its inputs.
def prod_age(p,age,pct):
 start,end,floor={'QB':(26,33,35),'RB':(23,25,30),'WR':(24,28,33),'TE':(25,29,34)}[p]
 raw=.15+1.4*pct
 def g(a):
  if a>end:return 1-min(1,(a-end)/(floor-end))*(.454 if p=='QB' else .38)
  pre=.55+.43*pct
  if p=='RB' and pct>=.8 and raw>=.65:
   return min(1.5,(.725 if a<=start else 1)+.384*math.sqrt(min(4,max(0,end-a))))
  return pre+max(0,(a-21)/(start-21))*(1-pre) if a<=start else 1
 a=math.floor(age)
 if p!='RB':return g(a) # legacy whole-year variant; no current-name DOB cohort retroactive gate
 def rb(k):return (g(23)+g(24))/2 if pct>=.8 and k in [23,24] else g(k)
 return rb(a)+(age-a)*(rb(a+1)-rb(a))
def midpoint_age(p,age,pct):
 if p=='RB':return prod_age(p,age,pct)
 x=max(18,age-.5);lo=math.floor(x)
 return prod_age(p,lo,pct)+(x-lo)*(prod_age(p,lo+1,pct)-prod_age(p,lo,pct))
def bucket(a):return bisect.bisect_right((23,26,29,32),a)
train=remap(2013)+remap(2014)
def fit(h):
 def fitset(rr,lambda_):
  return (sum(x*(y1+(y2 if h==2 else 0)) for _,_,x,_,_,y1,y2 in rr)+lambda_)/(sum(x*x for _,_,x,_,_,_,_ in rr)+lambda_)
 out={}
 for p in posns:
  rr=[r for r in train if r[1]==p]; base=fitset(rr,0)
  for b in range(5):
   subset=[r for r in rr if bucket(r[3])==b]; lam=25*S.median(r[2]**2 for r in rr)
   k=fitset([(i,pp,x,a,q,y1/base,y2/base) for i,pp,x,a,q,y1,y2 in subset],lam)
   out[p,b]=(k,len(subset))
 return out
def rank(d):
 a=sorted(d);n=len(a);return [(bisect.bisect_left(a,x)+bisect.bisect_right(a,x)-1)/(2*(n-1)) for x in d]
def evaluate(h,cohorts):
 empirical=fit(h); results={}; measures=[]
 for year in cohorts:
  for p in posns:
   rr=[r for r in remap(year) if r[1]==p];x=[r[2] for r in rr]
   y=rank([r[5]+(r[6] if h==2 else 0) for r in rr]); now=rank([r[2]*prod_age(p,r[3],r[4]) for r in rr]);emp=rank([r[2]*empirical[p,bucket(r[3])][0] for r in rr])
   mid=rank([r[2]*midpoint_age(p,r[3],r[4]) for r in rr])
   err=[[i,p,year,*[abs(q-t) for q in [b,c,d,e]]] for (i,*_),t,b,c,d,e in zip(rr,y,rank(x),now,emp,mid)];measures+=err
   results[f'{year}:{p}']={'n':len(rr),'mean_abs_pct_error':[round(S.mean(r[k] for r in err),4) for k in [3,4,5,6]],'no_next_stat':sum(r[0] not in seasons[year+1][0] for r in rr),'no_second_stat':sum(r[0] not in seasons[year+2][0] for r in rr) if year+2 in seasons else None}
 def aggregate(rows):
  rng=random.Random(74); by=C.defaultdict(list)
  for i,*v in rows:by[i].append(v)
  players=list(by);ds=[]
  for i in range(2000):
   q=[r for j in rng.choices(players,k=len(players)) for r in by[j]]
   ds.append([S.mean(r[3]-r[2] for r in q),S.mean(r[4]-r[2] for r in q),S.mean(r[4]-r[3] for r in q),S.mean(r[5]-r[3] for r in q)])
  ci=[[round(sorted(t)[49],4),round(sorted(t)[1949],4)] for t in zip(*ds)]
  return {'rows':len(rows),'players':len(players),'mae':[round(S.mean(r[k] for r in rows),4) for k in (3,4,5,6)],'ci_current_vs_none_empirical_vs_none_empirical_vs_current_midpoint_vs_current':ci}
 origins=sorted({r[2] for r in measures})
 by_origin={y:[round(S.mean(r[k] for r in measures if r[2]==y),4) for k in (3,4,5,6)] for y in origins}
 by_era={p:{y:[round(S.mean(r[k] for r in measures if r[2]==y and r[1]==p),4)
                  for k in (3,4,5,6)] for y in origins} for p in posns}
 return dict(origins=origins,columns=['no age','current-style','empirical','all midpoint proxy'],by_origin=by_origin,by_position_origin=by_era,age_fit={p:[tuple(round(v,4) for v in empirical[p,b]) for b in range(5)] for p in posns},cohorts=results,overall=aggregate(measures),positions={p:aggregate([r for r in measures if r[1]==p]) for p in posns})
print(json.dumps({'one_future_season':evaluate(1,[2017,2019,2021,2023,2024]),'two_future_seasons':evaluate(2,[2017,2019,2021,2023])},indent=2))
