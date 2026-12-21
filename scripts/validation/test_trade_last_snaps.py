import csv
import json
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'maintenance'))
from build_trade_last_snaps import build, verified_offensive_actions

def csv_bytes(columns, rows):
    text=StringIO(); write=csv.writer(text)
    write.writerow(columns);write.writerows(rows)
    return text.getvalue().encode()

def inputs(variant='normal'):
    clubs=['X'+chr(65+i) for i in range(26)]+['Y'+chr(65+i) for i in range(6)]
    schedule=[]; plays=[]; ids=[]
    start=datetime(2026,9,1)
    for w in range(1,19):
        available=clubs if w<=16 else (clubs[:16] if w==17 else clubs[16:])
        for i in range(0,len(available),2):
            a,b=available[i:i+2];key=f'g{w}_{i}'; pfr=f'p{w}_{i}'
            stamp=start+timedelta(days=w*7)
            finished=w<3
            schedule.append([key,2026,'REG',w,stamp.date().isoformat(),'13:00',a,0 if finished else '',b,20 if finished else '',pfr])
            if w>3 or (w==2 and i>0):continue
            for team,opp in [(a,b),(b,a)]:
                for row in range(35):
                    n=clubs.index(team)*35+row+1000
                    person=f'Pl{n:06d}'
                    if w==1:ids.append([person,n])
                    if w==2 and i==0 and variant=='one-team' and team==b:continue
                    if w==2 and i==0 and variant=='duplicate' and team==a and row==1:person=f'Pl{n-1:06d}'
                    if w==2 and i==0 and variant=='wrong-game' and team==a and row==1:
                        play_pfr='wrong'
                    else:play_pfr=pfr
                    plays.append([key,play_pfr,2026,'REG',w,team,opp,person,45 if row<15 else 0,35 if 15<=row<30 else 0,4 if row>=30 else 0])
    if variant=='conflict':ids.append(['Another1',1000])
    return csv_bytes('game_id season game_type week gameday gametime away_team away_score home_team home_score pfr'.split(),schedule),csv_bytes('game_id pfr_game_id season game_type week team opponent pfr_player_id offense_snaps defense_snaps st_snaps'.split(),plays),csv_bytes(['pfr_id','sleeper_id'],ids)

def test_doc(variant='normal'):
    return build(*inputs(variant),datetime(2026,9,24,tzinfo=timezone.utc))

class TestLastSnap(unittest.TestCase):
    def test_only_official_completed_joined_games_and_positive_actual_snaps(self):
        d=test_doc()
        self.assertEqual((d['full_week'],d['latest_week'],d['latest_games'],d['verified_games']),(1,2,1,17))
        self.assertEqual(d['rows']['1000'],[2,'XA',45,0,0])
        self.assertEqual(d['rows']['1030'],[2,'XA',0,0,4])
        self.assertEqual(d['rows']['1070'],[1,'XC',45,0,0])
    def test_hold_incomplete_or_wrong_schedule_game(self):
        for variant in ('one-team','wrong-game','duplicate'):
            with self.subTest(variant=variant):
                d=test_doc(variant)
                self.assertEqual(d['verified_games'],16)
                self.assertEqual(d['rows']['1000'],[1,'XA',45,0,0])
    def test_box_evidence_requires_newer_positive_action_and_independent_game_receipt(self):
        doc=test_doc()
        games,*_=inputs()
        now=datetime(2026,9,24,tzinfo=timezone.utc)
        update=datetime(2026,9,15,23,tzinfo=timezone.utc).timestamp()*1000
        row=dict(player_id='1070',week=2,season='2026',season_type='regular',category='stat',
                 team='XC',opponent='XD',date='2026-09-15',game_id='SleeperEvent',
                 stats={'pass_att':15.0},updated_at=update)
        def replay(*extra):
            return verified_offensive_actions(json.dumps([None]*500+list(extra)).encode(),games,doc,now,2)
        self.assertEqual(replay(row),{'1070':[2,'XC']})
        for changed in (dict(team='XE'),dict(opponent='XA'),dict(updated_at=0),
                        dict(date='2026-09-14'),dict(stats={'gms_active':1}),dict(player_id='1000')):
            with self.subTest(changed=changed):
                self.assertEqual(replay({**row,**changed}),{})
        self.assertEqual(replay(row,row),{})

    def test_ambiguous_crosswalk_never_returns_identity(self):
        d=test_doc('conflict')
        self.assertNotIn('1000',d['rows'])
        self.assertIn('1001',d['rows'])

if __name__=='__main__':unittest.main()
