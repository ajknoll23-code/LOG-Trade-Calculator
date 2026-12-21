"""Close-week preflight; computes receipts only, never updates the review or live board."""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path

TEAM={'LA':'LAR','JAC':'JAX','WSH':'WAS','OAK':'LV','SD':'LAC'}
CASES={'9228':'Bryce Young','11752':'Jeremiah Trotter Jr.','4118':'Alex Anzalone','13337':'Emmett Johnson'}
def t(x):return TEAM.get(x,x)
def rows(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def checksum(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(a):
 all_games=[r for r in rows(a.games) if r['season']==str(a.season) and r['game_type']=='REG']
 g=[r for r in all_games if r['week']==str(a.week)]
 cumulative=sum(int(r['week'])<=a.week and bool(r['home_score'] and r['away_score']) for r in all_games)
 expected=a.expected_games or {(2026,14):15,(2026,15):16}.get((a.season,a.week))
 assert expected and len(g)==expected and len({r['game_id'] for r in g})==expected, 'Scheduled slate is incomplete or lacks an independent expected count'
 sides={}
 for x in g:
  for h,o in [('home_team','away_team'),('away_team','home_team')]:
   k=t(x[h]);assert k and k not in sides
   sides[k]=(t(x[o]),x['gameday'],x['game_id'],x['pfr'],bool(x['home_score'] and x['away_score']))
 assert len(sides)==2*expected
 counts=Counter()
 snap=Counter()
 dedup={}
 conflicting=[]
 sstats=json.loads(a.scoring.read_text())['scoring_settings']
 for r in json.loads(a.raw.read_text()):
  if (str(r.get('season')),r.get('week'),r.get('season_type'),r.get('category'))!=(str(a.season),a.week,'regular','stat'):continue
  club=t(r.get('team')); v=sides.get(club); id=str(r.get('player_id') or '')
  if not v or not v[4] or v[:2]!=(t(r.get('opponent')),r.get('date')) or not r.get('game_id'):continue
  if not id:continue
  st=r.get('stats') or {}
  x=(club,v[2],round(sum(st.get(k,0.)*q for k,q in sstats.items()),5))
  if id in dedup:
   if dedup[id]!=x:conflicting.append(id)
   continue
  dedup[id]=x;counts[club]+=1
 snap_seen={}
 for r in rows(a.snaps):
  if (r['season'],r['game_type'],r['week'])!=(str(a.season),'REG',str(a.week)):continue
  club=t(r['team']);v=sides.get(club)
  if not v or not v[4] or (t(r['opponent']),r['game_id'],r['pfr_game_id'])!=(v[0],v[2],v[3]):continue
  k=(club,r['pfr_player_id'])
  if not k[1]:continue
  z=(r['offense_snaps'],r['defense_snaps'],r['st_snaps'])
  if k in snap_seen:
   if snap_seen[k]!=z:conflicting.append('pfr:'+r['pfr_player_id'])
   continue
  snap_seen[k]=z;snap[club]+=1
 missing_games=[r['game_id'] for r in g if not(r['home_score'] and r['away_score'])]
 missing_score=[k for k,v in sorted(sides.items()) if v[4] and counts[k]<16]
 missing_snap=[k for k,v in sorted(sides.items()) if v[4] and snap[k]<30]
 accept=not (missing_games or missing_score or missing_snap or conflicting)
 c={k:{'name':name,'completed_club':dedup[k][0],'fixture':dedup[k][1],'official_LOG_actual':dedup[k][2],
        'scope':'named game receipt only; not a complete-week price update'} for k,name in CASES.items()
    if k in dedup and k not in conflicting}
 return {'season':a.season,'week':a.week,'consistent_closed_week':accept,'scheduled_games':len(g),
         'official_results_present':len(g)-len(missing_games),'cumulative_completed_regular_games':cumulative,'missing_official_result':missing_games,
         'completed_club_games_missing_scoring_coverage':missing_score,
         'completed_club_games_missing_PFR_coverage':missing_snap,
         'conflict_count':len(conflicting),'conflicts':sorted(set(conflicting)),
         'case_outcomes_context_only':c,'source_sha256':{k:checksum(getattr(a,k)) for k in ('games','raw','snaps','scoring')}}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('games','raw','snaps','scoring','out'):p.add_argument(k,type=Path)
 p.add_argument('--season',type=int,default=2026);p.add_argument('--week',type=int,default=15)
 p.add_argument('--require-complete',action='store_true')
 p.add_argument('--expected-games',type=int)
 a=p.parse_args();d=run(a);a.out.write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
 if a.require_complete and not d['consistent_closed_week']:raise SystemExit(4)
