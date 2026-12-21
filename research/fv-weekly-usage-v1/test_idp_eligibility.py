import unittest
import numpy as np
import pandas as pd
from idp_eligibility_bridge import select

class ExactEligibilityTest(unittest.TestCase):
    def test_current_eligibility_not_inferred_from_depth_label(self):
        q=[{'id':'1','pos':'DL','key':'valid','fv':1000},
           {'id':'2','pos':'DL','key':'depth-only','fv':2000},
           {'id':'3','pos':'DL','key':'incumbent','fv':3000},
           {'id':'4','pos':'LB','key':'ambiguous a','fv':4000},
           {'id':'4','pos':'LB','key':'ambiguous b','fv':5000}]
        x=pd.DataFrame([{'id':f'g{i}','pos':'DL' if i==3 else 'LB',**{f'{k}_{y}':100. for k in ('fixed','weekly','two_stage') for y in (1,2)}} for i in range(1,5)])
        b=pd.DataFrame({'sleeper_id':['1','2','3','4'],'gsis_id':['g1','g2','g3','g4']})
        current={'1':{'player_id':'1','fantasy_positions':['DL','LB']},
                 '2':{'player_id':'2','fantasy_positions':['LB'],'depth_chart_position':'EDGE'},
                 '4':{'player_id':'4','fantasy_positions':['DL','LB']}}
        out,counts=select(q,x,b,current,{'3'})
        self.assertEqual(set(out.id),{'1','3'})
        self.assertEqual(out.set_index('id').loc['1','two_stage_2y'],165)
        self.assertEqual(dict(zip(out.id,out.fv)),{'1':1000,'3':3000})
        self.assertEqual(counts['verified_cross_role'],1)
        self.assertEqual(counts['no_explicit_fantasy_eligibility'],1)
if __name__=='__main__':unittest.main()
