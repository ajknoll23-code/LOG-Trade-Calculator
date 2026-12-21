"""Descriptive order audit: football forecasts are not independent trade-value labels."""
import argparse,csv,json
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path

STRENGTH=(0.00,.25,.50,.75,1.00)
BROAD='matched_forecast_bounded_test_only'

def score(row):
 f=row['next_two_season_LOG_point_forecasts_not_prices']
 return {k:f[k][0]+.65*f[k][1] for k in ('fixed','weekly','two_stage')}

def side(x):return (x>0)-(x<0)

def balanced(rows,numer):
 """Scale existing broad changes together, preserving sign, scope and position budgets."""
 z={}
 for pos in sorted({r['pos'] for r in rows}):
  g=[r for r in rows if r['pos']==pos and r['reason']==BROAD]
  up=[r for r in g if r['proposal']>r['baseline']]
  dn=[r for r in g if r['proposal']<r['baseline']]
  sums=[sum(abs(r['proposal']-r['baseline']) for r in v) for v in (up,dn)]
  assert sums[0]==sums[1]
  target=sums[0]*numer//4
  for direction,subset in ((1,up),(-1,dn)):
   exact=[(abs(r['proposal']-r['baseline'])*numer,r['key']) for r in subset]
   floors={k:x//4 for x,k in exact}
   remain=target-sum(floors.values()); assert 0<=remain<=len(subset)
   for _,k in sorted(exact,key=lambda q:(-(q[0]%4),q[1]))[:remain]:floors[k]+=1
   assert sum(floors.values())==target
   for r in subset:
    k=r['key'];assert floors[k]<=abs(r['proposal']-r['baseline'])
    z[k]=r['baseline']+direction*floors[k]
 return {r['key']:z.get(r['key'],r['proposal']) for r in rows}

def posterior(table,fut,strength,near=25,age_distance=3):
 candidates=defaultdict(list)
 for r in table:
  m=fut.get(r['id'])
  if not m or (m['key'],m['LOG_position'])!=(r['key'],r['pos']):continue
  if m['role_receipt']!='exact_LOG_position_matches_NFL_model':continue
  if m['active_games']['prior_season']<6 or m['active_games']['completed_weeks_to_date']<8 or m['weeks_since_verified_game']>2:continue
  candidates[r['pos']].append((r,m,score(m)))
 book=balanced(table,strength)
 counts=Counter()
 by_position=defaultdict(Counter)
 examples=[]
 for pos,rows in candidates.items():
  for (a,x,u),(b,y,v) in combinations(rows,2):
   if a['reason']!=BROAD and b['reason']!=BROAD:continue
   if abs(x['age_years_at_checkpoint']-y['age_years_at_checkpoint'])>age_distance:continue
   va,vb=a['baseline'],b['baseline']
   if abs(va-vb)*100>min(va,vb)*near or va==vb:continue
   old,new=side(va-vb),side(book[a['key']]-book[b['key']])
   g=by_position[pos]
   def add(k):
    counts[k]+=1;g[k]+=1
   add('nearby_comparable_pairs')
   if not new:add('new_tie');continue
   if old==new:continue
   add('strict_order_flips')
   dirs=[side(u[k]-v[k]) for k in ('weekly','two_stage')]
   if dirs==[new,new]:add('both_point_models_favor_proposed_order'); tag='supports'
   elif dirs==[old,old]:add('both_point_models_favor_old_order');tag='opposes'
   else:add('point_models_split_on_order');tag='split'
   examples.append({'pos':pos,'a':a['key'],'b':b['key'],'a_id':a['id'],'b_id':b['id'],'a_old':va,'b_old':vb,
    'a_test':book[a['key']],'b_test':book[b['key']],
    'a_age':x['age_years_at_checkpoint'],'b_age':y['age_years_at_checkpoint'],
    'forecast_margin_points_a_minus_b':{k:round(u[k]-v[k],3) for k in u},'verdict':tag,
    'a_reason':a['reason'],'b_reason':b['reason']})
 return {'counts':dict(counts),'by_position':{p:dict(g) for p,g in by_position.items()},'examples':
   sorted(examples,key=lambda r:(r['verdict']!='opposes',-abs(r['forecast_margin_points_a_minus_b']['weekly']),r['a'],r['b']))[:10]}
def main():
 ap=argparse.ArgumentParser()
 for k in ('board','bundle','out'):ap.add_argument(k,type=Path)
 a=ap.parse_args()
 with a.board.open(newline='') as f:table=list(csv.DictReader(f))
 for r in table:
  for k in ('baseline','proposal'):r[k]=int(r[k])
 bundle=json.loads(a.bundle.read_text());assert bundle['through_completed_week']==14 and len(table)==661
 model={r['sleeper_id']:r for r in bundle['football_inputs']}
 results={str(s):posterior(table,model,i) for i,s in enumerate(STRENGTH)}
 robust={'tight_price_15pct_and_two_year_age_band':posterior(table,model,4,15,2),
         'wider_price_35pct_and_four_year_age_band':posterior(table,model,4,35,4)}
 z={'purpose':'W14 hypothetical order audit, not a market or outcome backtest','scale':results,'scope_sensitivity':robust}
 a.out.write_text(json.dumps(z,indent=2)+'\n')
 print(json.dumps({k:x['counts'] for k,x in results.items()},indent=2))
 print('scope variants',[(k,v['counts']) for k,v in robust.items()])
if __name__=='__main__':main()
