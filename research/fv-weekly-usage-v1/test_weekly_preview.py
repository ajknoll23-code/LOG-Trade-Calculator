import unittest
from datetime import datetime,timezone
import pandas as pd
from weekly_preview import combine,validate_stamp
from weekly_shadow_capture import ALGORITHM

class WeeklyPreviewTests(unittest.TestCase):
    def test_missing_forecast_does_not_create_value_or_rank(self):
        quote=[{'id':'1','key':'edge','pos':'DL','fv':2300,'anchor':None},
               {'id':'2','key':'others','pos':'QB','fv':3400,'anchor':None},
               {'id':'3','key':'unclear','pos':'DL','fv':2200,'anchor':None}]
        map_=pd.DataFrame({'sleeper_id':['1','2','3'],'gsis_id':['g1','g2','g3']})
        meta={'id':'g1','pos':'LB','unsmoothed_two_year_points':110.0,'smoothed_two_year_points':109.0,
                     'weekly_scoring_only_two_year_points':111.0,'smoothing':'prior_week'}
        forecast={'forecasts':[meta,meta|{'id':'g3'}]}
        data=combine(forecast,quote,map_,{'1':{'fantasy_positions':['DL','LB']},'3':{'fantasy_positions':['LB']}})
        z=data.set_index('id')
        self.assertEqual(z.loc['1','forecast_status'],'verified_fantasy_eligibility')
        self.assertEqual(z.loc['1','fv'],2300)
        self.assertEqual(z.loc['2','fv'],3400)
        self.assertTrue(pd.isna(z.loc['2','shadow_rank_matched_pool']))
        self.assertEqual(z.loc['3','forecast_status'],'position_not_confirmed')
        self.assertTrue(pd.isna(z.loc['3','smoothed_two_year_points']))
    def test_live_archive_requires_explicit_timezone(self):
        pref={'mode':'live','season':2026,'algorithm':ALGORITHM,'captured_at_utc':'2026-12-15T12:00:00',
              'last_included_kickoff':'2026-12-15T01:15:00+00:00','first_excluded_kickoff':'2026-12-17T01:15:00+00:00'}
        with self.assertRaisesRegex(ValueError,'explicit timezone'):
            validate_stamp(pref,datetime(2026,12,16,tzinfo=timezone.utc))
if __name__=='__main__':unittest.main()
