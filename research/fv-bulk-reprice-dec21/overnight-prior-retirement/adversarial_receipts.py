"""Validate six scoped provisional cases. Market rank is an external check, not a formula."""
import argparse,csv,gzip,json
from collections import defaultdict
from pathlib import Path
from statistics import mean,median
from itertools import combinations
ALIASES={'LA':'LAR','JAC':'JAX','WSH':'WAS'}
def tm(x):return ALIASES.get(x,x)
def t(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def digest(p):
 import hashlib
 return hashlib.sha256(p.read_bytes()).hexdigest()
def build(src,census,triage,scoring,market,bundle,expected):
 weights=json.loads(scoring.read_text())['scoring_settings']
 stat_keys=set(weights)
 assert 'rec_td' in stat_keys and weights['rec_td']==6
 assert 'rec' in stat_keys and weights['rec']==.5
 cases={r['id']:r for r in triage['rows'] if r['route'].endswith('price not established')}
 assert len(cases)==6
 cand={r['sleeper_id']:r for r in bundle['football_inputs'] if r['sleeper_id'] in cases}
 assert set(cand)==set(cases)
 id_to_census={r['sleeper_id']:r for r in census if r['sleeper_id'] in cases}
 assert len(id_to_census)==len(cases)
 games={}
 for r in t(src/'games.csv'):
  if not (r['season']=='2026' and r['game_type']=='REG' and int(r['week'])<=14):continue
  assert r['away_score'] and r['home_score']
  w=int(r['week'])
  for a,b in (('away','home'),('home','away')):games[w,tm(r[a+'_team'])]=(r['game_id'],r['pfr'],tm(r[b+'_team']),r['gameday'])
 assert len(games)==416
 by_name={r['gsis_id']:r for r in t(src/'players.csv') if r['gsis_id'] in {z['gsis_id'] for z in cand.values()}}
 assert len(by_name)==len(cand)
 pfr={r['pfr_id']:i for i,z in cand.items() for r in [by_name[z['gsis_id']]]}
 assert len(pfr)==len(cand)
 snaps={}
 for r in t(src/'snap-2026.csv'):
  if r['pfr_player_id'] not in pfr or r['game_type']!='REG' or int(r['week'])>14 or int(r['offense_snaps'])==0:continue
  w=int(r['week']); g=games[w,tm(r['team'])]
  assert g[:3]==(r['game_id'],r['pfr_game_id'],tm(r['opponent']))
  key=(pfr[r['pfr_player_id']],w,tm(r['team']))
  assert key not in snaps;snaps[key]=(int(r['offense_snaps']),float(r['offense_pct']),g[0])
 ledger=defaultdict(list); seat={}
 for w in range(1,15):
  with gzip.open(src/'raw'/f'2026-{w}.json.gz','rt') as f:raw=json.load(f)
  for r in raw:
   if (str(r.get('season')),r.get('week'),r.get('season_type'),r.get('category'))!=('2026',w,'regular','stat'):continue
   i=str(r.get('player_id')); team=tm(r.get('team')); g=games.get((w,team))
   if not g or g[2:]!=(tm(r.get('opponent')),r.get('date')):continue
   stats=r.get('stats',{}); k=(i,w,team)
   if k not in snaps:continue
   assert k not in seat;seat[k]=True
   amount,share,game=snaps[k]
   if 'off_snp' in stats:assert amount==int(stats['off_snp'])
   pt=sum(v*stats.get(j,0.) for j,v in weights.items())
   ledger[i].append({'week':w,'game':game,'team':team,'snaps':amount,'snap_pct':share*100,
     'targets':stats.get('rec_tgt',0),'rec_yards':stats.get('rec_yd',0),'rec_td':stats.get('rec_td',0),'points':round(pt,5)})
 assert set(seat)==set(snaps)
 vendors={}; all_fv=defaultdict(list)
 for r in census:
  if r['sleeper_id']:all_fv[r['pos']].append(int(r['old_FV']))
 for r in market:
  q=r['player']; key=str(q.get('sleeperId')),q['position']
  if key in vendors:raise ValueError('duplicate vendor position/ID')
  if q.get('sleeperId') is not None:vendors[key]=r
 out=[]
 for i,case in sorted(cases.items()):
  z=sorted(ledger[i],key=lambda x:x['week'])
  assert len(z)==case['active_games'] and abs(mean(g['points'] for g in z)-case['current_LOG_PPG'])<1e-4
  s=case['pos']; own=case['current']; fvs=all_fv[s]; ranks=sum(v>own for v in fvs)+1
  no_games=sorted(z,key=lambda x:x['points'])[:-2]
  market_row=vendors.get((i,s)); check=None if not market_row else {'rank':market_row['positionRank'],
   'provider_value_not_LOG':market_row['value'],'matched_by_exact_Sleeper_id_and_position':True}
  out.append({'case':case|{'observed_LOG_rank_at_position':ranks,'LOG_position_pool':len(fvs)},
    'no_best_two_ppg':round(mean(x['points'] for x in no_games),5),
    'no_receiving_TD_ppg':round(mean(x['points']-6*x['rec_td'] for x in z),5),
    'half_receiving_TD_ppg':round(mean(x['points']-3*x['rec_td'] for x in z),5),
    'worst_leave_any_two_ppg':round(min(mean(x['points'] for j,x in enumerate(z) if j not in (a,b))
        for a,b in combinations(range(len(z)),2)),5),
    'FantasyCalc_12_team_SF_half_PPR':check,'games_before_cutoff':z})
 assert {r['case']['key'] for r in out}==expected
 return {'cut':14,'purpose':'independent direction and opportunity audit, no price release','players':out}
def main():
 p=argparse.ArgumentParser()
 for k in ('src','census','triage','scoring','market','bundle','out'):p.add_argument(k,type=Path)
 a=p.parse_args(); x=build(a.src,t(a.census),json.loads(a.triage.read_text()),a.scoring,json.loads(a.market.read_text()),
   json.loads(a.bundle.read_text()),{'malachi fields','ted hurst','deion burks','malik benson','eli raridon','oscar delp'})
 x['source_SHA256']={k:digest(getattr(a,k)) for k in ('census','triage','scoring','market','bundle')}
 a.out.write_text(json.dumps(x,indent=2)+'\n')
 for r in x['players']: print(r['case']['key'],r['case']['current'],r['case']['current_LOG_PPG'],r['no_best_two_ppg'],r['no_receiving_TD_ppg'],
    r['case']['observed_LOG_rank_at_position'],r['FantasyCalc_12_team_SF_half_PPR'])
if __name__=='__main__':main()
