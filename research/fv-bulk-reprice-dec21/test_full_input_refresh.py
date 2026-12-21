"""Research output invariants; no live prices, network, or forecast model writes."""
import json,unittest
from pathlib import Path
from collections import Counter
import pandas as pd
from apply_verified_identity_overlay import transform

HERE=Path(__file__).resolve().parent
class FullBoardTests(unittest.TestCase):
    def setUp(self):
        self.proof=json.loads((HERE/'W14_IDENTITY_OVERLAY_DEC21.json').read_text())
        self.report=json.loads((HERE/'ALL_PLAYER_INPUTS_W14_DEC21.json').read_text())
        self.rows=self.report['football_inputs']+self.report['other_verified_actuals_no_forecast']+self.report['kicker_actuals']
    def test_refresh_excludes_quote_amounts_and_does_not_drop_rostered_identities(self):
        a=self.report
        self.assertEqual(a['status'],'draft_football_inputs_no_price_changes')
        self.assertEqual(a['through_completed_week'],14)
        self.assertEqual(len(self.rows),629)
        self.assertEqual(len({x['sleeper_id'] for x in self.rows}),629)
        held=a['excluded_with_reason']
        self.assertEqual(len(held),24)
        self.assertEqual(len({x['sleeper_id'] for x in held+self.rows}),653)
        self.assertEqual(a['runtime_quotes']-len(self.rows)-len(held),8)
        self.assertEqual(Counter(x['LOG_position'] for x in self.rows),
                         Counter({'QB':63,'RB':101,'WR':127,'TE':45,'DL':98,'LB':84,'DB':87,'K':24}))
        self.assertTrue(all(k not in x for k in ['fv','fundamental_value','value'] for x in self.rows))
    def test_nfl_role_is_not_silently_overwritten(self):
        case=next(x for x in self.rows if x['sleeper_id']=='12530')
        self.assertEqual(case['LOG_position'],'WR')
        self.assertEqual(case['NFL_model_position'],'DB')
        self.assertNotIn('next_two_season_LOG_point_forecasts_not_prices',case)
        for r in self.report['football_inputs']:
            if r['LOG_position']!=r['NFL_model_position']:
                self.assertTrue(r['role_receipt'].startswith('explicit_Sleeper'))
                self.assertTrue(r['LOG_position'] in {'DL','LB','DB'})
                self.assertTrue(r['NFL_model_position'] in {'DL','LB','DB'})
    def test_proof_accepted_source_rows_only_and_keep_conflicts_unmodified(self):
        p=self.proof
        self.assertEqual(p['recovered'],20)
        added={x['sleeper_id'] for x in p['admitted']}
        self.assertTrue(added<={x['sleeper_id'] for x in self.rows})
        test=pd.DataFrame([{'sleeper_id':'990000','gsis_id':'00-7654321','pfr_id':'MetaTest1','notes':'keep'}])
        out,blocked=transform(test,p)
        self.assertEqual(blocked,[])
        self.assertEqual(len(out),21)
        self.assertEqual(out.iloc[0]['notes'],'keep')
        oldest=p['admitted'][0]
        clash=pd.DataFrame([{**{k:oldest[k] for k in ('sleeper_id','gsis_id','pfr_id')},'gsis_id':'00-7777777'}])
        guarded,blocked=transform(clash,p)
        self.assertEqual(blocked,[oldest['sleeper_id']])
        self.assertEqual(guarded.loc[guarded.sleeper_id.eq(oldest['sleeper_id']),'gsis_id'].tolist(),['00-7777777'])
        affirmed=pd.DataFrame([{k:oldest[k] for k in ('sleeper_id','gsis_id','pfr_id')}])
        same,held=transform(affirmed,p)
        self.assertEqual(held,[])
        self.assertEqual(len(same),20)

if __name__=='__main__':
    unittest.main()
