"""Exact offensive role-fallback cases, including unfavorable recent role evidence."""
import argparse,csv,json,math
from collections import defaultdict
from pathlib import Path
from statistics import median
import numpy as np
from sparse_offense_replay import cut_source,load,mean
CASES={'13337','13285','13421','13322'} # Emmett Johnson, Malachi Fields, Eli Raridon, Sam Roush
def analysis(repo,sources,cur,at='2026-W14'):
 study=repo/'research/fv-bulk-reprice-dec21'
 with (study/'ROLE_SNAP_CENSUS_W14.csv').open() as f:rows=list(csv.DictReader(f))
 eligible={r['sleeper_id']:r for r in rows if r['participation_receipt']=='exact_crosswalk_verified'}
 assert len(eligible)==647
 _,_,ids,snaps,raw,bad,receipts=cut_source(sources,study)
 by_id={v[0]:p for p,v in ids.items()}
 for r in rows:
  if r['key']=='ted hurst':CASES.add(r['sleeper_id'])
 cases={}
 for r in rows:
  if r['pos'] not in ('RB','WR','TE') or not r['pricing_dependency'].startswith('active_'):continue
  i=r['sleeper_id'];curc=cur.get(i)
  use=snaps[2026].get(by_id.get(i),{})
  old=int(r['old_FV'])
  games=[]
  if i in eligible and i not in bad[2026]:
   off=raw[2026].get(i,{})
   for week,(team,p,n,pct) in sorted(use.items()):
    if n<=0 or p!=r['pos']:continue
    rec=off.get(week)
    if not rec or rec[0]!=team:
     games=[];break
    games.append({'week':week,'club':team,'snaps':n,'actual_share':pct,'points':round(rec[1],3),
       'carries':int(rec[2]),'targets':int(rec[3])})
  n=len(games)
  if n!=int(r['n_2026_games_with_unit_snaps'] or 0):games=[];n=0
  if not n:
   proof='no_current_exact_and_complete_offensive_participation_scoring_join'
   q={}
  else:
   proof='official_season_sleeper_points_and_PFR_snaps_exact'
   vals=sorted([g['points'] for g in games])
   rx=games[-2:]
   prior=games[:-2]
   q={'matched_offensive_games':n,'full_point_rate':round(mean(vals),4),
      'minus_best_two_game_rate':round(mean(vals[:-2]),4) if n>=8 else None,
      'most_recent_two_games':rx,
      'previous_opportunities':round(mean([g['carries']+g['targets'] for g in prior]),4) if prior else None,
      'recent_opportunities':round(mean([g['carries']+g['targets'] for g in rx]),4),
      'most_recent_two_per_game':round(mean([g['points'] for g in rx]),4),
      'earlier_opportunities_and_scoring':games[:-2],
      'one_year_research_points_per_scheduled_game':curc['next_year_points_per_team_game'] if curc else None}
  cases[r['key']]={'id_if_verified':i if i in eligible else None,'position':r['pos'],'current_FV':old,
                   'current_display_role':r['live_role'],'price_path':r['pricing_dependency'],'verification':proof,**q}
 def peers(position, id):
  x=cur[id]; target=x['next_year_points_per_team_game']['combined']
  rc=eligible[id]
  desc=float(rc['pts_per_active_game']);usage=float(rc['mean_pct_active_games'])/100
  out=[]
  for pid,r in eligible.items():
   if pid not in cur or pid==id or r['pos']!=position or r['pricing_dependency'].startswith(('active_','owner_pin','runtime_floor')):continue
   if int(r['n_2026_games_with_unit_snaps'] or 0)<8 or not r['pts_per_active_game']:continue
   y=cur[pid]; fut=y['next_year_points_per_team_game']['combined']; ppg=float(r['pts_per_active_game']); vol=float(r['mean_pct_active_games'])/100
   if not (.70*target<=fut<=1.30*target and .80*desc<=ppg<=1.50*desc and abs(vol-usage)<=.25):continue
   out.append({'id':pid,'key':r['key'],'FV':int(r['old_FV']),'points_game':ppg,'season_snap_share':vol,'combined_prediction':fut})
  return sorted(out,key=lambda x:x['FV'])
 em=peers('RB','13337')
 ceiling=round(median([p['FV'] for p in em])) if len(em)>=2 else None
 return {'status':'research_only_may_not_be_released','at':at,'all_label_dependent_RB_WR_TE':cases,
      'focus':{k:v for k,v in cases.items() if v['id_if_verified'] in CASES},
      'emmett_peer_scenario':{'scope':'Position match, positive measured production quote, at least eight games, combined forecast ±30%, PPG 0.8–1.5× and snap share ±25 points.',
       'cases':em,'candidate_FV_for_native_stress_only':ceiling,
       'decision':'Hold live change; the recent role and exchange-scale calibration are not established.'}}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for f in ('repo','sources','current_estimates','out'):p.add_argument(f,type=Path)
 a=p.parse_args();z=analysis(a.repo,a.sources,load(a.current_estimates));a.out.write_text(json.dumps(z,indent=2,allow_nan=False)+'\n')
 print(z['emmett_peer_scenario'])
 for k,c in z['focus'].items():
  print(k,{q:c.get(q) for q in ('current_FV','matched_offensive_games','full_point_rate','minus_best_two_game_rate','most_recent_two_per_game','recent_opportunities')})
