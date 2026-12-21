"""Kicking opportunity, independent of starter label/ST snap percentage. Review only."""
import argparse,csv,gzip,json,math
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import numpy as np
from scipy.stats import spearmanr

Y=range(2019,2027)
def tbl(p):
 with p.open() as f:return list(csv.DictReader(f))
def mkdate(y):return 14 if y==2026 else 17 if y<2021 else 18
def team(x):return {'LA':'LAR','JAC':'JAX','WSH':'WAS','OAK':'LV'}.get(x,x)
def gameidx(root):
 out={}
 for r in tbl(root/'games.csv'):
  y=int(r['season']);w=int(r['week'])
  if y not in Y or w>mkdate(y) or r['game_type']!='REG':continue
  if not r['home_score'] or not r['away_score']:
   assert (y,w,team(r['away_team']),team(r['home_team']))==(2022,17,'BUF','CIN')
   continue
  for x,z in [('home_team','away_team'),('away_team','home_team')]:
   k=(y,w,team(r[x]))
   assert k not in out
   out[k]=(team(r[z]),r['gameday'],r['game_id'],r['pfr'])
 return out
def build(root,repo):
 game=gameidx(root)
 src=json.loads((repo/'research/player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json').read_text())['scoring_settings']
 a=defaultdict(set);b=defaultdict(set)
 for x in tbl(root/'identity.csv'):
  i,p=x['sleeper_id'],x['pfr_id']
  if i.isdigit() and p:a[i].add(p);b[p].add(i)
 exact={i:next(iter(p)) for i,p in a.items() if len(p)==1 and b[next(iter(p))]=={i}}
 scopes={}; led={}; kickers={}; league={}
 # Kicking columns have overlapping 50+ and 60+ buckets. Use total attempts
 # and actual LOG score; never add the breakdown to the totals a second time.
 for y in Y:
  pd=defaultdict(dict);rr=defaultdict(dict);received=Counter();bad=set();factor=[]
  for x in tbl(root/f'snap-{y}.csv'):
   if x['game_type']!='REG' or x['position']!='K' or int(x['week'])>mkdate(y):continue
   w=int(x['week']);t=team(x['team']);p=x['pfr_player_id'];receipt=game.get((y,w,t))
   assert x['season']==str(y) and receipt and receipt[:1]==(team(x['opponent']),) and receipt[2:]==(x['game_id'],x['pfr_game_id'])
   q=(t,int(x['st_snaps']),float(x['st_pct']))
   if w in pd[p] and pd[p][w]!=q:bad.add(p)
   pd[p][w]=q
  for w in range(1,mkdate(y)+1):
   with gzip.open(root/'raw'/f'{y}-{w}.json.gz','rt') as f:
    for x in json.load(f):
     if (str(x.get('season')),x.get('week'),x.get('season_type'),x.get('category'))!=(str(y),w,'regular','stat'):continue
     t=team(x.get('team'));r=game.get((y,w,t))
     if not r or r[:2]!=(team(x.get('opponent')),x.get('date')):continue
     received[w,t]+=1
     i=str(x.get('player_id') or '')
     if i not in exact or exact[i] not in pd or exact[i] in bad:continue
     s=x.get('stats') or {}
     v={'team':t,'game':r[2],'fga':float(s.get('fga',0)),'xpa':float(s.get('xpa',0)),
       'fgm':float(s.get('fgm',0)),'xpm':float(s.get('xpm',0)),'pts':sum(s.get(k,0)*v for k,v in src.items())}
     if w in rr[i] and rr[i][w]!=v:bad.add(exact[i]);continue
     rr[i][w]=v
  assert set(received)=={(w,t) for yy,w,t in game if yy==y} and min(received.values())>=16
  led[y]={i:{w:v for w,v in r.items() if w in pd[exact[i]] and pd[exact[i]][w][0]==v['team']}
          for i,r in rr.items() if exact[i] not in bad}
  kickers[y]={i:p for i,p0 in exact.items() if p0 not in bad and (p:=pd.get(p0))}
  scopes[y]=dict(verified_team_games=len(received),exact_K=len(led[y]),scoring_games=sum(map(len,led[y].values())))
  vals=[v for t in led[y].values() for v in t.values()]
  # Non-kick categories in some rare rows remain in original points.
  xpr=sum(v['xpm'] for v in vals)/sum(v['xpa'] for v in vals)
  fg=sum(v['fgm'] for v in vals)/sum(v['fga'] for v in vals)
  unitfg=sum(v["pts"]-(2*v["xpm"]-v["xpa"]) for v in vals)/sum(v["fga"] for v in vals)
  league[y]=(fg,xpr,unitfg)
 return game,scopes,led,kickers,league

def feature(z,y,i,w):
 game,_,led,kickers,l=z
 ss=kickers[y].get(i,{})
 offs=led[y].get(i,{})
 rows=[(week,r) for week,r in sorted(offs.items()) if week<=w]
 pfr=[(week,r) for week,r in sorted(ss.items()) if week<=w]
 plays=[(week,r) for week,r in rows if r['fga']+r['xpa']>0]
 if len(plays)<5 or not pfr:return
 club=plays[-1][1]['team']
 team_weeks={ww for yy,ww,t in game if yy==y and t==club and ww<=w}
 if not team_weeks:return
 denom=max(len(team_weeks),len(plays))
 # Remain in role beyond W14 not guaranteed; same hold weights for all.
 # ST share is solely a competing visual signal, not an input to opportunity.
 fg_rate,xp_rate,fg_unit=l[y-1]
 fga=mean([r['fga'] for _,r in plays])
 xpa=mean([r['xpa'] for _,r in plays])
 makes=sum(r['fgm'] for _,r in plays)
 attempts=sum(r['fga'] for _,r in plays)
 xmade=sum(r['xpm'] for _,r in plays)
 xtotal=sum(r['xpa'] for _,r in plays)
 fg_multiplier=min(1.2,max(.75,((makes+25*fg_rate)/(attempts+25))/fg_rate))
 xpv=2*(xmade+25*xp_rate)/(xtotal+25)-1
 share=len(plays)/denom;availability=.75*share+.25*.75
 opp=availability*(fga*fg_unit*fg_multiplier+xpa*xpv)
 return {'id':i,'year':y,'W':w,'last_club':club,'games_with_attempt':len(plays),'fga_per_active':fga,
         'xpa_per_active':xpa,'LOG_points_per_scheduled_game':sum(r['pts'] for _,r in rows)/denom,
         'ST_pct':mean(r[2] for _,r in pfr),'kicking_opportunity':opp}
def metric(guess,true):
 g=np.array(guess);y=np.array(true)
 rho=spearmanr(g,y).statistic if len(set(g))>1 else np.nan
 return {'MAE':float(abs(g-y).mean()),'rho':float(rho) if math.isfinite(rho) else None,'n':len(y)}
def main():
 p=argparse.ArgumentParser()
 for k in ('sources','repo','out'):p.add_argument(k,type=Path)
 a=p.parse_args();data=build(a.sources,a.repo)
 _,receipt,led,kickers,l=data
 cases={}
 for y in range(2020,2025):
  hist=[q for i in kickers[y] if (q:=feature(data,y,i,14))]
  truth=[sum(x['pts'] for x in led[y+1].get(r['id'],{}).values())/(16 if y+1<=2020 else 17) for r in hist]
  # A uniform full-time starter prior predicts the prior completed season's
  # mean K scoring; convert ST share to the same units without using outcomes.
  overall=mean([sum(z['pts'] for z in v.values())/(16 if y-1<=2020 else 17) for v in led[y-1].values() if len(v)>=8])
  stmean=mean([r['ST_pct'] for r in hist])
  z={'uniform':metric([overall for r in hist],truth),
     'current_points':metric([r['LOG_points_per_scheduled_game'] for r in hist],truth),
     'attempt_opportunity':metric([r['kicking_opportunity'] for r in hist],truth),
     'special_teams_pct_only':metric([overall*r['ST_pct']/stmean for r in hist],truth)}
  cases[str(y)]={'followed_next_complete_year':y+1,'estimators':z,'missing_future_attempt_ledger':sum(r['id'] not in led[y+1] for r in hist)}
 current={i:q for i in kickers[2026] if (q:=feature(data,2026,i,14))}
 census={r['sleeper_id']:r for r in tbl(a.repo/'research/fv-bulk-reprice-dec21/ROLE_SNAP_CENSUS_W14.csv')
         if r['pos']=='K' and r['participation_receipt']=='exact_crosswalk_verified'}
 match={k:c|{'name':census[k]['key'],'incumbent_FV':int(census[k]['old_FV']),
      'price_path':census[k]['pricing_dependency']} for k,c in current.items() if k in census}
 a.out.write_text(json.dumps({'scope':'research only; K values and ST tags unchanged','coverage':receipt,'full_future_tests':cases,
             'case_inputs_as_of_W14':match},indent=2,allow_nan=False)+'\n')
 print(json.dumps(cases,indent=2));print('matched exact current board kicker diagnostics',len(match))
if __name__=='__main__':main()
