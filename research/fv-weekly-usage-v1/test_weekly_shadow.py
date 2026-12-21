import unittest
from datetime import datetime,timezone,timedelta
import numpy as np
import pandas as pd
from weekly_shadow_capture import ALGORITHM,BelowGate,calendar_preflight,previous_bands

class CaptureTests(unittest.TestCase):
    def cal(self):
        # Synthetic all-final list with 16 game IDs for each of the 17 weeks.
        base=pd.Timestamp('2026-09-13')
        return pd.DataFrame([dict(season=2026,game_type='REG',week=w,game_id=f'{w}_{i}',
            home_score=1,away_score=2,gameday=(base+pd.Timedelta(days=(w-1)*7)).strftime('%Y-%m-%d'),
            gametime='13:00') for w in range(1,18) for i in range(16)])

    def test_partial_game_fail_closed(self):
        d=self.cal()
        d.loc[0,'home_score']=np.nan
        with self.assertRaisesRegex(BelowGate,'missing final scores'):
            calendar_preflight(d,4,datetime.now(timezone.utc),False)
    def test_complete_replay_can_never_masquerade_as_timely_live(self):
        d=self.cal();late=datetime(2026,12,20,tzinfo=timezone.utc)
        self.assertEqual(calendar_preflight(d,4,late,False)['included_games'],64)
        with self.assertRaisesRegex(BelowGate,'use labelled replay'):
            calendar_preflight(d,4,late,True)
        before_next=datetime(2026,10,6,tzinfo=timezone.utc)
        self.assertEqual(calendar_preflight(d,4,before_next,True)['week_games'],16)
    def test_replay_cannot_seed_live_and_unknown_gap_is_refused(self):
        p={'season':2026,'week':13,'algorithm':ALGORITHM,'mode':'replay','forecasts':[
            {'id':'x','pos':'DL','smoothed_two_year_points':104.}]}
        self.assertEqual(previous_bands(p,'replay',14),{('x','DL'):104.})
        with self.assertRaisesRegex(BelowGate,'must not seed'):
            previous_bands(p,'live',14)
        with self.assertRaisesRegex(BelowGate,'preceding week'):
            previous_bands(p,'replay',15)
    def test_duplicate_anchors_in_previous_file_are_unusable(self):
        p={'season':2026,'week':13,'algorithm':ALGORITHM,'mode':'replay','forecasts':[
            {'id':'x','pos':'DL','smoothed_two_year_points':1.},
            {'id':'x','pos':'DL','smoothed_two_year_points':2.}]}
        with self.assertRaisesRegex(BelowGate,'Ambiguous'):
            previous_bands(p,'replay',14)
if __name__=='__main__':unittest.main()
