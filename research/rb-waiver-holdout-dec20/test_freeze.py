import copy,csv,datetime as dt,gzip,io,json,unittest
import freeze,grade
T=dt.datetime.fromisoformat('2026-12-24T16:00:00+00:00')
def csvb(rows):
 b=io.StringIO(); f=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n');f.writeheader();f.writerows(rows);return b.getvalue().encode()
def jb(x):return json.dumps(x).encode()
def fixture():
 ts=[f'T{i:02}' for i in range(32)]
 out=[]
 for w,day in [(15,'2026-12-21'),(16,'2026-12-24')]:
  for k in range(16):
   out.append(dict(season='2026',week=w,game_type='REG',gameday=day,gametime='20:15',home_team=ts[k*2],away_team=ts[k*2+1],home_score='17' if w==15 else '',away_score='10' if w==15 else ''))
 raw={'games':csvb(out)}
 roster=[dict(roster_id=k,league_id=freeze.LEAGUE,players=[str((k-1)*42+i) for i in range(1,43)],reserve=[],taxi=[]) for k in range(1,13)]
 raw.update(rosters=jb(roster),tx_prior=jb([]),tx_target=jb([]),league=jb(dict(league_id=freeze.LEAGUE,season='2026',scoring_settings={'rush_yd':.1})))
 ids=list(range(1,21))+list(range(900,1505))
 raw['crosswalk']=csvb([dict(sleeper_id=i,pfr_id=f'P{i}',position='RB',name=f'Name{i}') for i in ids])
 raw['nfl_rosters']=gzip.compress(csvb([dict(sleeper_id=i,season=2026,game_type='REG',week=15,status='ACT',team=ts[0]) for i in range(1,1700)]))
 raw['snaps']=csvb([dict(pfr_player_id=f'P{i}',week=w,team=ts[0],offense_pct=.5+(i%10)/100) for i in ids for w in range(12,16)])
 for w in range(12,16):raw[f'stats_{w}']=jb({str(i):dict(gp=1,rush_yd=i%50) for i in range(1,1800)})
 quotes=[dict(id=str(i),pos='RB',fv=2000+i,age=23) for i in range(1,21)]
 return raw,quotes
class FreezeTests(unittest.TestCase):
 def test_clock_never_accepts_future_unfinal_or_postkickoff_context(self):
  r,q=fixture(); w=freeze.scheduled(r['games'])
  self.assertGreater(freeze.eligible_clock(w,16,T),T)
  for x in (T-dt.timedelta(days=4),T+dt.timedelta(days=1)):
   with self.assertRaises(ValueError):freeze.eligible_clock(w,16,x)
  bad=copy.deepcopy(w);b=bad[15]['T00'];bad[15]['T00']=(b[0],b[1],False)
  with self.assertRaisesRegex(ValueError,'not fully final'):freeze.eligible_clock(bad,16,T)
 def test_freeze_uses_complete_rosters_and_blocks_fresh_drop(self):
  raw,quotes=fixture();out=freeze.prepare(raw,16,T,quotes)
  self.assertEqual(len(out['predictions']),20)
  first=out['top5_replacements'][0]['id']
  raw['tx_prior']=jb([dict(transaction_id='10',status='complete',drops={first:2},adds=None,status_updated=int(T.timestamp()*1000)-60*1000)])
  new=freeze.prepare(raw,16,T,quotes)
  self.assertNotIn(first,{x['id'] for x in new['top5_replacements']})
  self.assertEqual(new['protected_recent_drops'],1)
  self.assertEqual(new['exact_roster_player_count'],504)
  self.assertEqual(freeze.prepare(raw,16,T,quotes),new)
 def test_refuse_absent_prior_snaps_and_wrong_league(self):
  raw,quotes=fixture()
  original=raw['rosters']; raw['rosters']=jb(json.loads(original)[:-1])
  with self.assertRaisesRegex(ValueError,'Incomplete or wrong'):freeze.prepare(raw,16,T,quotes)
  raw['rosters']=original; raw['snaps']=b'pfr_player_id,week,team,offense_pct\n'
  with self.assertRaisesRegex(ValueError,'snap release'):freeze.prepare(raw,16,T,quotes)
 def test_grade_uses_only_independently_bound_pregame_receipt(self):
  raw,quotes=fixture();out=freeze.prepare(raw,16,T,quotes)
  out.update(workflow_run_id='41',captured_revision='f'*40,completed_utc=freeze.iso(T+dt.timedelta(minutes=1)))
  run={'id':41,'conclusion':'success','run_started_at':freeze.iso(T-dt.timedelta(minutes=1)),'updated_at':freeze.iso(T+dt.timedelta(minutes=2)),'head_sha':'f'*40}
  games=freeze.csvrows(raw['games'])
  for g in games:
   g['home_score']='17';g['away_score']='10'
  status=csvb(games)
  now=T+dt.timedelta(days=2)
  z=grade.grade(out,run,status,raw['stats_15'],now)
  self.assertEqual(z['state'],'graded')
  self.assertEqual(z['player_weeks'],20)
  with self.assertRaisesRegex(ValueError,'not fully complete before kickoff'):
   grade.grade(out,{**run,'updated_at':freeze.iso(now)},status,raw['stats_15'],now)
  with self.assertRaisesRegex(ValueError,'revision differs'):
   grade.grade(out,{**run,'head_sha':'f'*39},status,raw['stats_15'],now)
  incomplete=json.loads(raw['stats_15'])
  for x in out['top5_replacements'][:2]:incomplete.pop(x['id'])
  self.assertEqual(grade.grade(out,run,status,jb(incomplete),now)['state'],'not_graded')
if __name__=='__main__':unittest.main()
