import unittest
import numpy as np
import pandas as pd
from wr_price_translation import models,safe_current
from wr_tier_triage import evaluate,CONTROLS
from wr_focused_price_shadow import scenario,valid_cut
from wr_rank_boundary import run as rank_bound

class ShadowCases(unittest.TestCase):
    def test_integer_conserving_full_and_moderate_modes(self):
        d=pd.DataFrame({'id':['1','2','3','4'],'fv':[1000,1250,1500,2000],
                        'fixed':[10.,20.,30.,40.],'weekly':[45.,25.,30.,20.],'stage':[46.,25.,35.,15.]})
        out=models(d)
        self.assertListEqual(sorted(out['rank100']),sorted(d['fv']))
        self.assertListEqual(sorted(out['rank50']),sorted(d['fv']))
        self.assertEqual(out['ratio50'].sum(),d['fv'].sum())
        self.assertTrue(np.less_equal(abs(out['ratio50']-d.fv),np.floor(d.fv*.25)).all())
        self.assertEqual(out.iloc[0]['rank100'],2000)
        with self.assertRaises(AssertionError):models(pd.concat([d,d]))

    def test_availability_never_treats_unknown_as_active(self):
        base={'active':True,'status':'Active','team':'PIT','injury_status':None}
        role=type('Receipt',(),{'recency':1})()
        self.assertTrue(safe_current(role,base))
        for status in ('Ques','Questionable','OUT','IR','DOUBTFUL','SUSPENDED','Inactive'):
            self.assertFalse(safe_current(role,{**base,'injury_status':status}))
        self.assertFalse(safe_current(role,{}))
        self.assertFalse(safe_current(role,{**base,'team':'FA'}))
        role.recency=3
        self.assertFalse(safe_current(role,base))

    def test_stress_disagreement_does_not_enter_clear_gap_group(self):
        base=pd.DataFrame({'id':list('ABCDEFGHIJKL'),'baseline':list(range(100,1300,100))})
        for k in CONTROLS:base[k]=base.baseline[::-1].to_numpy()
        sure=evaluate(base)
        self.assertEqual(sure.loc[sure.id.eq('A'),'clear_gap'].item(),'higher')
        base[CONTROLS[-1]]=base.baseline
        now=evaluate(base)
        self.assertEqual(now.loc[now.id.eq('A'),'clear_gap'].item(),'mixed')
        base.loc[0,CONTROLS[0]]=np.nan
        with self.assertRaises(AssertionError):evaluate(base)

    def test_case_bound_is_the_nearest_supported_edge_and_not_a_vendor_raw_point(self):
        c={'id':'1','key':'receiver','baseline':3400,'both_agree':True,'clear_gap':'lower',
            'peer_quote_at_leading_rank':900,'peer_quote_at_trailing_rank':875}
        check={'id':'1','quote':3400,'key':'receiver','rank_equivalent_log':1640,'monotone_fit_on_old_LOG':1800}
        check2={**check,'rank_equivalent_log':2100.2}
        self.assertEqual(valid_cut(c,[check,check2]),2101)
        self.assertIsNone(valid_cut(c,[check,{**check2,'quote':1}]))
        b=[{'id':'1','key':'receiver','pos':'WR','baseline':3400},{'id':'2','key':'other','pos':'QB','baseline':8000}]
        src={'FantasyCalc':{'cases':[check]},'StatChasers':{'cases':[check2]}}
        out,changes,tags=scenario(b,pd.DataFrame([c]),src)
        self.assertEqual(list(changes),['1'])
        self.assertEqual(out[0]['pilot_35'],2210)
        self.assertTrue(all(out[1][k]==8000 for k in tags))
        self.assertEqual(b[0],{'id':'1','key':'receiver','pos':'WR','baseline':3400})
        with self.assertRaises(ValueError):scenario([{**b[0],'baseline':3401},b[1]],pd.DataFrame([c]),src)

    def test_mathematical_inversion_lower_bound(self):
        d=pd.DataFrame({'id':['a','b','c','d'],'baseline':[3663,5490,2000,4000],
                        'weekly':[255.,225.,100.,190.],'stage':[248.,214.,110.,200.]})
        r=rank_bound(d,'a','b')
        self.assertAlmostEqual(r['min_equal_bilateral_percentage_for_a_tie'],19.960668633,delta=1e-8)
        self.assertGreater(r['scenario_moves_at_first_strict_inversion']['up_quote'],
                           r['scenario_moves_at_first_strict_inversion']['down_quote'])

if __name__=='__main__':
    unittest.main()
