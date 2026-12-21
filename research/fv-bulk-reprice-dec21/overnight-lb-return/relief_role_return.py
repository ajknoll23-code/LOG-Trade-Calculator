"""Conditional roster-usage research, not an injury claim or a dynasty valuation."""
import argparse,csv,json,math,random
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean,median
ALIASES={'LA':'LAR','OAK':'LV','SD':'LAC','WSH':'WAS','JAC':'JAX'}
def club(a):return ALIASES.get(a,a)
def table(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def fixture_data(root,y,cut):
 official={}
 for r in table(root/'games.csv'):
  if (r['season'],r['game_type'])!=(str(y),'REG') or int(r['week'])>cut:continue
  assert r['home_score'] and r['away_score']
  k=r['game_id']; assert k not in official
  official[k]=(int(r['week']),r['pfr'],club(r['home_team']),club(r['away_team']))
 assert len(official)==({2018:256,2019:256,2020:256,2022:271,2026:208}.get(y,272))
 teams=defaultdict(list)
 for g,(w,ident,a,b) in sorted(official.items(),key=lambda x:(x[1][0],x[0])):
  for a0,b0 in [(a,b),(b,a)]:teams[a0].append((w,g))
 ledger=defaultdict(dict);league_ident=defaultdict(lambda:defaultdict(set))
 for r in table(root/f'snap-{y}.csv'):
  if (r['season'],r['game_type'])!=(str(y),'REG') or int(r['week'])>cut:continue
  g,tid,other,p=r['game_id'],club(r['team']),club(r['opponent']),r['pfr_player_id']; w=int(r['week'])
  assert p and g in official
  week,pfr,t1,t2=official[g]
  assert w==week and r['pfr_game_id']==pfr and tid!=other and {tid,other}=={t1,t2}
  assert p not in ledger[(tid,g)]
  share=float(r['defense_pct'])
  assert 0<=share<=1 and int(r['defense_snaps'])>=0
  ledger[tid,g][p]=(share,r['position'],r['player'])
  league_ident[p][w].add(tid)
 assert len(ledger)==2*len(official) and min(map(len,ledger.values()))>=30
 return teams,ledger,league_ident
def episodes(y,team,times,ledger,league_ident,early=.80,relief=.70,low=.35,block=6,back=3,baseline=5,high_needed=4,awaymax=.10,min_return=.60):
 used=set(); episodes=[]; all_eligible=0; positions={'LB','ILB','MLB','WLB','SLB'}
 games=[ledger[team,k] for _,k in times]
 def share(i,p):return games[i].get(p,(0.,None,None))[0]
 def elsewhere(i,p):return league_ident[p].get(times[i][0],{team})!={team}
 for i in range(baseline,len(games)-1):
  history=range(i-baseline,i)
  prior={}
  for b in history:
   for p,(s,pos,n) in games[b].items():prior.setdefault(p,[]).append(pos)
  known=[p for p,labels in prior.items() if sum(v in positions for v in labels)>=min(3,baseline-1)]
  for incumbent in known:
   if sum(share(j,incumbent)>=early for j in history)<high_needed:continue
   if any(share(j,incumbent)>awaymax or elsewhere(j,incumbent) for j in (i,i+1)):continue
   if share(i-1,incumbent)<early:continue
   for backup in known:
    if backup==incumbent or (incumbent,backup) in used or any(elsewhere(j,backup) for j in history):continue
    if mean(share(j,backup) for j in history)>low or max(share(j,backup) for j in history)>=early:continue
    if any(share(j,backup)<relief for j in (i,i+1)):continue
    used.add((incumbent,backup));all_eligible+=1
    later=[j for j in range(i+2,min(i+2+block,len(games))) if share(j,incumbent)>=min_return]
    if not later:continue
    ret=later[0]
    # Wait three same-club games and keep them even if the relief LB then
    # records zero defensive snaps. Report separately if he had a snap row.
    if ret+back>len(games):continue
    if any(elsewhere(j,incumbent) or elsewhere(j,backup) for j in range(i,ret+back)):continue
    g=range(ret,ret+back)
    if sum(share(j,incumbent)>=min_return for j in g)<2:continue
    e={'season':y,'team':team,'incumbent_id':incumbent,'backup_id':backup,'start':times[i][0],
       'return':times[ret][0],'outcome_weeks':[times[j][0] for j in g],
       'baseline_backup':mean(share(j,backup) for j in history),
       'relief_pair_mean':mean(share(j,backup) for j in (i,i+1)),
       'returned_first_share':share(ret,backup),'returned_mean':mean(share(j,backup) for j in g),
       'returned_mean_positive':None,'all_three_observed':all(backup in games[j] for j in g),
       'first_name':games[i][backup][2],'starter_name':games[ret][incumbent][2]}
    positive=[share(j,backup) for j in g if share(j,backup)>0]
    if positive:e['returned_mean_positive']=mean(positive)
    episodes.append(e)
 return episodes,all_eligible
def summaries(rows):
 if not rows:return {'n':0}
 paired=[(r['returned_mean']-r['relief_pair_mean'])*100 for r in rows]
 y=defaultdict(list)
 for x,d in zip(rows,paired):y[(x['season'],x['team'])].append(d)
 a=list(y.values()); rng=random.Random(96)
 sim=sorted(mean(v for drawn in rng.choices(a,k=len(a)) for v in drawn) for _ in range(4000)) if len(a)>1 else []
 always=[r for r in rows if r['all_three_observed']]
 return {'n':len(rows),'team_season_groups':len(a),'unique_backups':len({x['backup_id'] for x in rows}),
  'mean_pre_relief_pct':round(100*mean(r['baseline_backup'] for r in rows),2),
  'mean_relief_pct':round(100*mean(r['relief_pair_mean'] for r in rows),2),
  'mean_first_club_game_pct':round(100*mean(r['returned_first_share'] for r in rows),2),
  'mean_three_club_games_pct':round(100*mean(r['returned_mean'] for r in rows),2),
  'median_three_club_games_pct':round(100*median(r['returned_mean'] for r in rows),2),
  'mean_paired_shift_pct':round(mean(paired),2),
  'mean_paired_shift_95pct_team_season_bootstrap':None if not sim else [round(sim[100],2),round(sim[3899],2)],
  'post_return_at_least_60pct':sum(r['returned_mean']>=.60-1e-10 for r in rows),'all_three_observed':len(always),
  'all_three_observed_mean_pct':None if not always else round(100*mean(r['returned_mean'] for r in always),2)}
def item(x):return {k:(round(v,5) if isinstance(v,float) else v) for k,v in x.items()}
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 seasons={y:fixture_data(a.source,y,14 if y==2026 else 17 if y<=2020 else 18) for y in range(2018,2027)}
 configs={'primary':(.80,.70,.35,6,3,5,4,.10,.60),'lenient':(.75,.65,.40,6,3,5,4,.10,.60),
  'strict':(.85,.75,.30,6,3,5,4,.10,.60),'broader_scope_sensitivity':(.70,.60,.45,8,3,4,3,.20,.55)}
 receipt={}
 for label,parameters in configs.items():
  details=[]; counts=Counter()
  for y,(teams,ledger,identity) in seasons.items():
   for team,times in sorted(teams.items()):
    cohort,n=episodes(y,team,times,ledger,identity,*parameters)
    counts[y]+=n
    details.extend(cohort)
  receipt[label]={'eligible_before_return_assessment':dict(counts),
    '2018_2022':summaries([x for x in details if x['season']<=2022]),
    '2023_2025':summaries([x for x in details if 2023<=x['season']<=2025]),
    '2026_partial_through_14_context':summaries([x for x in details if x['season']==2026]),
    'all_historical':summaries([x for x in details if x['season']<2026]),
    '2023_2025_no_week17_or18_outcomes':summaries([x for x in details if 2023<=x['season']<=2025 and max(x['outcome_weeks'])<=16]),
    'events': [item(x) for x in details] if label=='primary' else []}
 a.out.write_text(json.dumps({'role_only_conditional_on_known_return':True,'cohort':receipt},indent=2)+'\n')
 print(json.dumps({k:{w:z for w,z in v.items() if w!='events'} for k,v in receipt.items()},indent=2))
if __name__=='__main__':main()
