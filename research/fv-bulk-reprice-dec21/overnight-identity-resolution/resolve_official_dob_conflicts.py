"""Research-only: resolve explicit official identity conflicts, never edit crosswalk or quotes."""
import argparse,csv,gzip,json,re
from collections import defaultdict
from pathlib import Path

PRIMARY={
 '13395':{'official_dob':'2004-09-07','draft_pick':31,'club':'TEN','url':'https://www.tennesseetitans.com/team/players-roster/keldric-faulk/'},
 '13545':{'official_dob':'2003-07-12','draft_pick':216,'club':'GB','url':'https://static.clubs.nfl.com/image/upload/packers/fuopgmpyrj6hqmtkoatm#page=173'},
}
METRIC={
 'DL':('defense_snaps','def_snp',{'idp_tkl_solo':'def_tackles_solo','idp_tkl_ast':'def_tackle_assists',
    'idp_sack':'def_sacks','idp_pass_def':'def_pass_defended','idp_qb_hit':'def_qb_hits','idp_int':'def_interceptions'}),
 'K':('st_snaps','st_snp',{'fgm':'fg_made','fga':'fg_att','xpm':'pat_made','xpa':'pat_att'})
}
def tbl(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def norm(x):return re.sub("[^a-z0-9]",'',x.casefold())
def team(x):return {'LA':'LAR','JAC':'JAX','WSH':'WAS'}.get(x,x)
def number(s):return float(s) if s is not None and s!='' else 0.
def main():
 p=argparse.ArgumentParser()
 for k in ('directory','cache','bundle','out'):p.add_argument(k,type=Path)
 a=p.parse_args();d=a.directory
 c=json.loads(a.cache.read_text())['players'];v=json.loads(a.bundle.read_text())
 assert v['through_completed_week']==14
 rows=[r for r in v['excluded_with_reason'] if r['reason']=='missing_exact_Sleeper_to_NFL_identity']
 people=tbl(d/'players.csv'); existing=tbl(d/'identity.csv')
 weeks={}
 for x in tbl(d/'games.csv'):
  if x['season']!='2026' or x['game_type']!='REG' or int(x['week'])>14:continue
  assert x['away_score'] and x['home_score']
  for j,k in [('away_team','home_team'),('home_team','away_team')]:
   weeks[(int(x['week']),team(x[j]))]=(team(x[k]),x['gameday'],x['game_id'],x['pfr'])
 people_ids=defaultdict(list);names=defaultdict(list)
 for x in people:
  if x['gsis_id'] and x['pfr_id']:
   people_ids[x['gsis_id']].append(x)
   names[norm(x['display_name'])].append(x)
 by_s={}
 for x in tbl(d/'snap-2026.csv'):
  if x['season']!='2026' or x['game_type']!='REG' or int(x['week'])>14:continue
  w=int(x['week']);t=team(x['team'])
  if weeks[w,t]!=(team(x['opponent']),weeks[w,t][1],x['game_id'],x['pfr_game_id']):continue
  key=(x['pfr_player_id'],w,t,x['game_id']);assert key not in by_s;by_s[key]=x
 by_n={}
 for x in tbl(d/'stats-player-2026.csv'):
  if x['season']!='2026' or x['season_type']!='REG' or int(x['week'])>14:continue
  w=int(x['week']);t=team(x['team'])
  if weeks[w,t][2]!=x['game_id']:continue
  key=(x['player_id'],w,t,x['game_id']);assert key not in by_n;by_n[key]=x
 raw={}
 for w in range(1,15):
  with gzip.open(d/'raw'/f'2026-{w}.json.gz','rt') as f:
   for x in json.load(f):
    if (str(x.get('season')),x.get('week'),x.get('season_type'),x.get('category'))!=('2026',w,'regular','stat'):continue
    t=team(x.get('team'));chart=weeks.get((w,t));i=str(x.get('player_id') or '')
    if i not in {r['sleeper_id'] for r in rows} or chart is None or chart[:2]!=(team(x.get('opponent')),x.get('date')):continue
    key=(i,w,t,chart[2]);assert key not in raw;raw[key]=x.get('stats') or {}
 cases=[]
 for r in rows:
  i=r['sleeper_id'];label=r['key'];pos=r['LOG_position'];x=c.get(i,{});p=PRIMARY.get(i)
  list_p=names.get(norm(x.get('full_name','')),[])
  b={'id':i,'key':label,'LOG_pos':pos,'sleeper_dob':x.get('birth_date'),'sleeper_club':x.get('team'),
     'matching_nfl_rows':[{k:z[k] for k in ('display_name','birth_date','latest_team','gsis_id','pfr_id')} for z in list_p]}
  if not p:
   cases.append(b|{'status':'still_held','reason':'lack of a sufficient official triangulation for this conflict'});continue
  if len(list_p)!=1 or str(x.get('player_id'))!=i or team(x.get('team'))!=p['club']:
   cases.append(b|p|{'status':'still_held','reason':'cross-source name/club disagreement'});continue
  y=list_p[0];g,pfr=y['gsis_id'],y['pfr_id']
  if len(people_ids[g])!=1 or sum(t['pfr_id']==pfr for t in people)!=1 or int(y['draft_pick'])!=p['draft_pick'] or team(y['draft_team'])!=p['club']:
   cases.append(b|p|{'status':'still_held','reason':'one-to-one or official draft metadata mismatch'});continue
  matches=[]; incompatible=[]; aligned=[]; unit,snapkey,mapping=METRIC[pos]
  for (id,w,t,gid),values in sorted(raw.items()):
   if id!=i:continue
   nflstat=by_n.get((g,w,t,gid));snap=by_s.get((pfr,w,t,gid))
   if not nflstat or not snap or number(snap[unit])<=0:continue
   version={k:(number(values.get(k)),number(nflstat.get(nfl))) for k,nfl in mapping.items()}
   if i=='13395' and w==8 and pos=='DL' and gid=='2026_08_TEN_CIN':
    # This specific receipt compares two coding schemes for tackle ownership.
    # Do not treat the bridge as direct LOG scoring or apply it to other weeks.
    raw_solo,direct=version['idp_tkl_solo']
    primary_assisted=number(nflstat.get('def_tackles_with_assist'))
    if (raw_solo,direct,primary_assisted)==(1.,0.,1.) and number(values.get('idp_tkl_loss'))==number(nflstat.get('def_tackles_for_loss'))==1.:
      version['idp_tkl_solo']=(raw_solo,direct+primary_assisted)
      aligned.append({'week':w,'NFLverse_unassisted':direct,'NFLverse_primary_with_assist':primary_assisted,
        'Sleeper_primary_solo':raw_solo,'TFL_agrees':True,'usage':'identity fingerprint only; never a public scoring transform'})
   if any(abs(a-b)>.001 for a,b in version.values()):
    incompatible.append({'week':w,'why':'different mapped stat value','differences':{k:v for k,v in version.items() if abs(v[0]-v[1])>.001}});continue
   posv={k:a for k,(a,b) in version.items() if a>0}
   if not posv:continue
   if values.get(snapkey) is not None and number(values.get(snapkey))!=number(snap[unit]):
    incompatible.append({'week':w,'why':'conflicting exact snap receipt'});continue
   matches.append({'week':w,'game_id':gid,'team':t,'PFR_unit_snaps':int(snap[unit]),'exact_positive_actions':posv})
  collision=any((o['sleeper_id']==i and (o['gsis_id'] not in ('', 'NA',g) or o['pfr_id'] not in ('', 'NA',pfr)))
      or (o['gsis_id']==g or o['pfr_id']==pfr) and o['sleeper_id'] not in ('', 'NA',i) for o in existing)
  good=not collision and not incompatible and len(matches)>=4 and len(set(g for row in matches for g in row['exact_positive_actions']))>=2
  cases.append(b|p|{'gsis_id':g,'pfr_id':pfr,'status':'research_only_reconciled_identity' if good else 'still_held',
                  'confirmed_weeks':len(matches),'exact_games':matches,'incompatible_or_different_stat_weeks':incompatible,'explicit_semantics_receipts':aligned,'crosswalk_collision':collision})
 a.out.write_text(json.dumps({'status':'no_production_quote_age_or_model_change','through_week':14,'cases':cases},indent=2)+'\n')
 print([(x['key'],x['status'],x.get('confirmed_weeks'),len(x.get('incompatible_or_different_stat_weeks',[]))) for x in cases])
if __name__=='__main__':main()
