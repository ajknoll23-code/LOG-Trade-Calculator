import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from backtest import USAGE
from multi import ADV, max_train_origin, norm, vector
from exact import stale_fixture,filter_unsafe
from cadence import rolling_policy
from dynasty_board import stress
from forward_grade_two import season_scores
from promotion_gate import one_checkpoint

def rows(w,p,rate):
    a=np.asarray(w)
    return {'week':a,'points':np.asarray(p),'share':np.full(len(a),rate),'role':np.full(len(a),rate),
            'second':np.full(len(a),0.2),'team':np.asarray(['SF']*len(a)),
            'pos':np.asarray(['QB']*len(a))}

class HorizonTests(unittest.TestCase):
    def test_training_labels_are_fully_mature(self):
        for y in range(2018,2027):
            self.assertEqual(max_train_origin(y)+2,y-1)
        self.assertAlmostEqual(16*norm(2019),17)
        self.assertEqual(norm(2021),1)

    def test_recent_share_and_health_proxy(self):
        prior=rows([1,2,3,4,5],[10]*5,.3)
        current=rows([1,2,3,4,6,7],[10,10,10,15,15,15],.7)
        x=vector(prior,current,prior,25,7)
        keys=USAGE+[c for c in ADV if c not in USAGE]
        f=dict(zip(keys,x,strict=True))
        self.assertEqual(f['current_games'],6)
        self.assertEqual(f['recency'],0)
        self.assertGreater(f['recent_ppg'],f['prior_ppg'])

    def test_officially_removed_game_whitelist_is_exact(self):
        self.assertTrue(stale_fixture(2022,17,'BUF','CIN','2023-01-02',202211707))
        self.assertTrue(stale_fixture(2017,1,'MIA','TB','2017-09-10',201710119))
        for weeks,date,sid in [(16,'2023-01-02',202211707),(17,'2023-01-03',202211707),(17,'2023-01-02',123)]:
            self.assertFalse(stale_fixture(2022,weeks,'BUF','CIN',date,sid))

    def test_filter_unsafe_preserves_true_source_backed_absence(self):
        a=pd.DataFrame({'year':[2022,2022,2022],'id':['valid','bad_after','other']})
        r,n=filter_unsafe(a,{2024:{'bad_after'},2025:{'other'}})
        self.assertEqual(r.id.tolist(),['valid','other'])
        self.assertEqual(n,1)

    def test_prefix_forecast_does_not_depend_on_future_week(self):
        a=np.array([[100,130,160,999],[70,55,40,0]],dtype=float)
        w=(4,5,6,7)
        preview=rolling_policy(a,w,'QB')
        a[:,-1]=[0,9999]
        changed=rolling_policy(a,w,'QB')
        for m in preview:
            np.testing.assert_allclose(preview[m][:,:-1],changed[m][:,:-1])
        self.assertAlmostEqual(preview['weekly_ewma'][0,1],112.)
        self.assertAlmostEqual(preview['weekly_2confirm'][0,1],100.)
        self.assertAlmostEqual(preview['weekly_2confirm'][0,2],130.)

    def test_pin_and_price_bound_not_released(self):
        x=pd.DataFrame({'published_fv':[1000,2000,3000,5000],'weekly_two_year':[400,300,200,100],
            'two_stage_two_year':[390,290,190,120],'two_stage_second_year':[390,290,190,120],
            'owner_pin':[True,False,False,False]})
        r=stress(x)
        self.assertEqual(r['unprotected_half_rank_interpolation']['pins_moved'],1)
        self.assertEqual(r['protected_agreement_stress']['pins_moved'],0)
        self.assertLessEqual(r['protected_agreement_stress']['max'],400)

    def test_gate_requires_same_direction_earlier(self):
        x=pd.DataFrame({'id':[str(i) for i in range(12)],'weekly_1':np.arange(12),
             'weekly_2':np.arange(12),'two_stage_1':np.arange(12)[::-1],
             'two_stage_2':np.arange(12)[::-1],'future1':np.arange(12)[::-1],
             'future2':np.arange(12)[::-1]})
        initial,prev=one_checkpoint(x,{})
        self.assertEqual(initial['flagged'],0)
        repeated,_=one_checkpoint(x,prev)
        self.assertGreater(repeated['flagged'],0)
        self.assertGreater(repeated['avg_review_shift'],0)
        self.assertLessEqual(repeated['avg_review_shift'],.05+1e-12)
        # In a sparse 12-player board, a fixed five-point cap need not reorder anyone.
        self.assertAlmostEqual(repeated['persistent_gate']['rho'],repeated['weekly']['rho'])

    def test_forward_grader_rejects_incomplete_future(self):
        panel=pd.DataFrame()
        a=pd.DataFrame([{'season':2027,'game_type':'REG','game_id':'x'}])
        with self.assertRaisesRegex(ValueError,'not final'):
            season_scores(panel,a,{},Path('.'),pd.DataFrame(),2027)

if __name__=='__main__':unittest.main()
