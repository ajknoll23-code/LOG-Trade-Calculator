"""Infer an integer team snap count from all PFR rows when uniquely supported."""
import argparse,csv,json,sys,hashlib
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean

UNITS=('offense','defense','st')
ROLE={'QB':'offense','RB':'offense','WR':'offense','TE':'offense','DL':'defense','LB':'defense','DB':'defense','K':'st'}
def table(p):
 with p.open() as f:return list(csv.DictReader(f))
def team(x):return {'LA':'LAR','JAC':'JAX','WSH':'WAS','OAK':'LV','SD':'LAC'}.get(x,x)
def solve(rows):
 # PFR stores percentages in integer percentage points. Admit either
 # half-percent rounding tie convention. No guessed largest-player rule.
 evidence=[(n,p) for n,p in rows if n>0 or p>0]
 if not evidence:return ()
 if any(n<0 or not 0<=p<=100 or n==0 for n,p in evidence):return ()
 lower=max(n for n,p in evidence)
 hi_for_pct=[(200*n)//(2*p-1) for n,p in evidence if p>0]
 if not hi_for_pct:return ()
 upper=min(hi_for_pct)
 return tuple(d for d in range(lower,upper+1)
              if all(2*abs(100*n-p*d)<=d for n,p in evidence))

def replay(sources,study,measurement,cut):
 sys.path.insert(0,str(study))
 from audit_role_snap_census import crosswalk
 b=json.loads((study/'ALL_PLAYER_INPUTS_W14_DEC21.json').read_text())
 exact={i:p for i,(g,p) in crosswalk(sources,study,b)}
 schedule={}
 for r in table(sources/'games.csv'):
  if r['season']!='2026' or r['game_type']!='REG' or int(r['week'])>cut:continue
  assert r['home_score'] and r['away_score'],r
  k=r['game_id'];assert k not in schedule
  schedule[k]=(int(r['week']),r['pfr'],tuple(sorted((team(r['away_team']),team(r['home_team'])))))
 expected={(g,club) for g,e in schedule.items() for club in e[2]}
 by=defaultdict(list);players=defaultdict(dict)
 for r in table(measurement):
  if r['season']!='2026' or r['game_type']!='REG' or int(r['week'])>cut:continue
  g=r['game_id'];w=int(r['week']);club=team(r['team']);opp=team(r['opponent'])
  assert schedule.get(g)==(w,r['pfr_game_id'],tuple(sorted((club,opp)))) and club!=opp
  counts=[]
  for u in UNITS:
   n=int(r[u+'_snaps']); d=Decimal(r[u+'_pct'])*100;pct=int(d)
   assert d==pct and n>=0 and 0<=pct<=100 and (n!=0 or pct==0),(g,club,u)
   counts.append((n,pct))
  by[g,club].append(counts)
  id=r['pfr_player_id'];assert id and w not in players[id];players[id][w]=(g,club,counts)
 assert set(by)==expected and min(map(len,by.values()))>=30
 denoms={};sizes={u:Counter() for u in UNITS}; cross_counts=Counter()
 for (g,club),recs in by.items():
  for j,u in enumerate(UNITS):
   d=solve([r[j] for r in recs])
   if len(d)==1:denoms[g,club,u]=d[0];sizes[u]['unique']+=1
   elif not d:sizes[u]['no_solution']+=1
   else:sizes[u]['multiple_solutions']+=1
 for g,(w,_,(a,b)) in schedule.items():
  for club,opp in ((a,b),(b,a)):
   o,d=denoms.get((g,club,'offense')),denoms.get((g,opp,'defense'))
   if o is None or d is None:cross_counts['both_unambiguous_unavailable']+=1
   elif o==d:cross_counts['independent_units_equal']+=1
   else:
    cross_counts['definition_conflict_pair_held']+=1
    del denoms[g,club,'offense'];del denoms[g,opp,'defense']
 def wshare(r,j,u,active):
  x=[(n,denoms.get((g,club,u))) for w,(g,club,z) in r for n,p in [z[j]] if n>0 or not active]
  if not x:return (None,len(x),0)
  count=sum(den is not None and n<=den for n,den in x)
  if count!=len(x):return (None,len(x),count)
  return (round(100*sum(n for n,_ in x)/sum(d for _,d in x),4),len(x),count)
 source=table(study/'ROLE_SNAP_CENSUS_W14.csv')
 assert len(source)==661 and cut==14
 out={}
 for r in source:
  p=r['pos'];u=ROLE[p];j=UNITS.index(u); id=r['sleeper_id'];k=r['key']
  # No rescue based on a guessed alias. Match positive weekly denominators
  # only when the same quote ID was an admitted one-to-one NFL case.
  pid=exact.get(id) if r['participation_receipt']=='exact_crosswalk_verified' else None
  g=sorted(players.get(pid,{}).items()) if pid else []
  assert len(g)==int(r['n_2026_observed_game_rows'] or 0),(k,len(g),r['n_2026_observed_game_rows'])
  all_p,all_n,all_cov=wshare(g,j,u,False)
  act,n,cov=wshare(g,j,u,True)
  last,last_n,last_cov=wshare([row for row in g if row[1][2][j][0]>0][-3:],j,u,True)
  a=float(r['mean_pct_active_games']) if r['mean_pct_active_games'] else None
  out[k]={'pos':p,'active_pct_published_simple':a,'active_pct_reconciled_weighted':act,
       'delta_points':round(act-a,3) if act is not None and a is not None else None,
       'all_observed_pct_weighted_including_explicit_zero_rows':all_p,'last_3_active_pct_weighted':last,
       'active_games':n,'active_games_with_exact_denominator':cov,'observed_games':all_n,
       'observed_games_with_exact_denominator':all_cov,'last3_count':last_n,'last3_exact_denominator':last_cov}
 return {'source_sha256':hashlib.sha256(Path(measurement).read_bytes()).hexdigest(),'season':2026,'week':cut,
  'team_games':len(expected),'resolution_by_unit':{k:dict(v) for k,v in sizes.items()},
  'paired_offense_defense_checks':dict(cross_counts)},out
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('sources','study','snap_file','out'):p.add_argument(k,type=Path)
 a=p.parse_args()
 m,r=replay(a.sources,a.study,a.snap_file,14)
 h=[(k,x) for k,x in r.items() if x['delta_points'] is not None]
 m['positive_snap_quotes_with_exact_weighted_denominator_for_all_active_games']=len(h)
 m['largest_abs_difference_pp']=[dict(key=k,**q) for k,q in sorted(h,key=lambda z:abs(z[1]['delta_points']),reverse=True)[:12]]
 m['selected']={k:r[k] for k in ('alex anzalone','bryce young','jeremiah trotter jr','emmett johnson','travis hunter','brandon aubrey')}
 a.out.write_text(json.dumps({'summary':m,'per_quote':r},indent=2,allow_nan=False)+'\n')
 print(json.dumps(m,indent=2))
