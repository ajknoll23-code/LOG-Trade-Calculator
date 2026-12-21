"""Cross-schema comparison; never replace LOG scoring or a source player ID."""
import argparse,csv,gzip,json
from collections import Counter,defaultdict
from pathlib import Path

def tbl(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def tm(x):return {'LA':'LAR','JAC':'JAX','WSH':'WAS'}.get(x,x)
def num(x):return 0. if x in (None,'') else float(x)
def main():
 p=argparse.ArgumentParser()
 for k in ('sources','bundle','out'):p.add_argument(k,type=Path)
 a=p.parse_args();d=a.sources;b=json.loads(a.bundle.read_text())
 assert b['through_completed_week']==14
 players={r['sleeper_id']:r for k in ('football_inputs','other_verified_actuals_no_forecast') for r in b[k] if r['LOG_position'] in ('DL','LB','DB')}
 assert len(players)==len({r['gsis_id'] for r in players.values()})
 people={q['gsis_id']:q['pfr_id'] for q in tbl(d/'players.csv') if q['gsis_id']}
 idp={i:(q['gsis_id'],people[q['gsis_id']],q['LOG_position']) for i,q in players.items() if q['gsis_id'] in people and people[q['gsis_id']]}
 def_s={}
 for s in tbl(d/'snap-2026.csv'):
  if s['season']=='2026' and s['game_type']=='REG' and int(s['week'])<=14 and int(s['defense_snaps'])>0:
   k=(s['pfr_player_id'],int(s['week']),s['game_id'],tm(s['team']))
   assert k not in def_s;def_s[k]=s
 g={}
 for r in tbl(d/'games.csv'):
  if r['season']!='2026' or r['game_type']!='REG' or int(r['week'])>14:continue
  assert r['home_score'] and r['away_score']
  for aa,bb in [('home','away'),('away','home')]:
   g[int(r['week']),tm(r[aa+'_team'])]=(r['game_id'],r['pfr'],tm(r[bb+'_team']),r['gameday'])
 nfl={}
 for r in tbl(d/'stats-player-2026.csv'):
  if r['season']!='2026' or r['season_type']!='REG' or int(r['week'])>14:continue
  k=(r['player_id'],int(r['week']),r['game_id'],tm(r['team']))
  assert k not in nfl;nfl[k]=r
 bins=defaultdict(Counter); playerweeks=set()
 for w in range(1,15):
  with gzip.open(d/'raw'/f'2026-{w}.json.gz','rt') as f: rr=json.load(f)
  for x in rr:
   if (str(x.get('season')),x.get('week'),x.get('season_type'),x.get('category'))!=('2026',w,'regular','stat'):continue
   i=str(x.get('player_id'));team=tm(x.get('team'));e=g.get((w,team))
   if i not in idp or not e or e[2:]!=(tm(x.get('opponent')),x.get('date')):continue
   gs,pfr,lp=idp[i]
   s=def_s.get((pfr,w,e[0],team));n=nfl.get((gs,w,e[0],team))
   if not s or not n or s['pfr_game_id']!=e[1] or tm(s['opponent'])!=e[2]:continue
   data=x.get('stats') or {}
   if data.get('def_snp') is not None and int(data['def_snp'])!=int(s['defense_snaps']):continue
   assert (i,w) not in playerweeks
   playerweeks.add((i,w))
   solo,with_assist,assist=[num(n.get(k)) for k in ('def_tackles_solo','def_tackles_with_assist','def_tackle_assists')]
   raw,ar=num(data.get('idp_tkl_solo')),num(data.get('idp_tkl_ast'))
   for label in ('all',lp,'W1–9' if w<10 else 'W10–14'):
    t=bins[label];t['games']+=1;t['with_primary_assisted_tackle']+=with_assist>0
    for key,v in (('solo_only',solo),('solo_plus_primary_with_assist',solo+with_assist)):
     t[key+'_matched']+=raw==v
     t[key+'_scored_points_absolute_difference']+=1.5*abs(raw-v)
    t['assist_matched']+=ar==assist
    t['total_primary_plus_assist_matched']+=raw+ar==solo+with_assist+assist
    if raw==solo+with_assist and raw!=solo:t['resolved_by_additive_schema']+=1
    if raw==solo and raw!=solo+with_assist:t['worsened_by_additive_schema']+=1
 out={'status':'cross-provider semantics audit, official LOG source unchanged',
  'eligible_players':len(idp),'matched_scoring_players':len({r[0] for r in playerweeks}),
  'coverage':'exact 2026 W1–14 club, opponent, date, NFL game, PFR and Sleeper ids and positive defense snaps',
  'comparison':{k:dict(v) for k,v in bins.items()}}
 a.out.write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps(out,indent=2))
if __name__=='__main__':main()
