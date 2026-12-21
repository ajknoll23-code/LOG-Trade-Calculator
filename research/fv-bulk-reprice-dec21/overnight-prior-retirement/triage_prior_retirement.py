"""Read-only inventory of next evidence needed for the new provisional inputs."""
import argparse,csv,json,math
from collections import Counter
from pathlib import Path
from statistics import mean
IDP={'DL','LB','DB'}
def table(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def read(p):return json.loads(p.read_text())
def quantile(value,c):
 return (sum(x<value for x in c)+(sum(x==value for x in c)-1)*.5)/(len(c)-1)
def qual(row):
 return int(row['n_2026_games_with_unit_snaps'] or 0)>=8 and row['points_receipt']=='frozen_W14_LOG_points_same_active_unit_games'
def pp(row,key):return float(row[key]) if row.get(key) not in ('',None) else None
def score15(model):
 t=model['next_two_season_LOG_point_forecasts_not_prices']
 return {k:t[k][0]+.65*t[k][1] for k in ('fixed','weekly','two_stage')}
def main():
 c=argparse.ArgumentParser()
 for k in ('audit','bundle','priors','player_cache','dest'):c.add_argument(k,type=Path)
 a=c.parse_args()
 census=table(a.audit); b=read(a.bundle); priors=read(a.priors); cache=read(a.player_cache)['players']
 assert b['through_completed_week']==14 and len(census)==661
 models={q['sleeper_id']:q for q in b['football_inputs']}
 idx={(r['key'],r['sleeper_id'],r['pos']):r for r in census}
 assert len(idx)==len(census)
 pool=[]
 for r in census:
  m=models.get(r['sleeper_id'])
  if not m or not qual(r) or r['key']!=m['key'] or r['pos']!=m['LOG_position']:continue
  pp0=float(r['pts_per_active_game'])
  pool.append((r['sleeper_id'],r['pos'],m['age_years_at_checkpoint'],int(r['old_FV']),pp0,score15(m)))
 assert len({x[0] for x in pool})==len(pool)
 result=[]
 for p in priors['rows']:
  prior=p['prior']; key=p['key']; sp=prior['pos']; i=prior['id']; state=p['state']; stamp=cache.get(i,{})
  row=idx.get((key,i,sp),{})
  m=models.get(i,{})
  if (m.get('key'),m.get('LOG_position'))!=(key,sp):m={}
  n=int(row.get('n_2026_games_with_unit_snaps') or 0)
  held='needs exact quote ID or free-agent-only guard' if state=='not_exact_on_canonical_board' else None
  recency=pp(row,'latest_observed_week'); status=stamp.get('injury_status')
  peer_n=0; cmp=None
  if not held and m and row and qual(row):
   peers=[x for x in pool if x[1]==sp and abs(x[2]-m['age_years_at_checkpoint'])<=2.5]
   peer_n=len(peers)
   if peer_n>=8:
    points=float(row['pts_per_active_game']); f=score15(m); fv=p['fv']
    q=lambda v,arr:round(100*quantile(v,arr),2)
    cmp={'same_position_age_2_5_years_count':peer_n,'ppg_pct':q(points,[x[4] for x in peers]),
      'fv_pct':q(fv,[x[3] for x in peers]),'weekly_model_pct':q(f['weekly'],[x[5]['weekly'] for x in peers]),
      'two_stage_pct':q(f['two_stage'],[x[5]['two_stage'] for x in peers])}
  if held:route=held
  elif state=='owner_pinned':route='owner decision; not a price update'
  elif prior['youth']:route='historical young-RB policy; separate holdout'
  elif sp=='K':route='actual kicker points; no validated trade price mapping'
  elif n==0:route='no verified relevant unit snaps; keep estimated'
  elif n<8:route='thin actual sample; watch upcoming depth'
  elif recency is None or recency<12 or status in ('Out','IR','PUP','Sus','Doubtful','Questionable'):
   route='availability or recency review first'
  elif not cmp:route='fact review; no safe same-position/age comparison'
  # Alert only when both production models disagree in same direction by
  # 20pp, and recent scoring is at least adequate for candidate increases.
  elif min(cmp['weekly_model_pct'],cmp['two_stage_pct'])-cmp['fv_pct']>=20 and cmp['ppg_pct']>=40:
   route='strong input-refresh lead; exact price not established'
  elif cmp['fv_pct']-max(cmp['weekly_model_pct'],cmp['two_stage_pct'])>=20 and cmp['ppg_pct']<=50:
   route='shrink or decrease lead; exact price not established'
  else:route='observed usage; no consistent conversion signal'
  if p.get('fv') is not None and row:assert p['fv']==int(row['old_FV'])
  result.append({'key':key,'id':i,'pos':sp,'route':route,'current':p.get('fv'),
   'diagnostic_without_prior':p.get('without_this_prior_for_diagnostic_only'),
   'evidence_state':state,'as_of_status':status,'active_games':n,
   'last_game_week':recency,'current_snap_pct':pp(row,'mean_pct_active_games'),
   'last3_snap_pct':pp(row,'recent3_active_pct'),'current_LOG_PPG':pp(row,'pts_per_active_game'),
   'recent_LOG_PPG':pp(row,'recent_pts_per_active_game'),'compared_peers':peer_n,'age_peer_percentiles':cmp})
 receipt={'purpose':'audit_only_no_prior_can_be_retired_by_this_report','week':14,'n':len(result),
     'scoped_peer_pool':len(pool),'route_counts':dict(Counter(z['route'] for z in result)),'rows':result}
 a.dest.write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({**receipt,'rows':[r for r in result if r['route'].endswith('price not established')]},indent=2))
if __name__=='__main__':main()
