import copy
import unittest
from check_targeted_runtime_fv_delta import assert_runtime_scope

class ExactRuntimeGate(unittest.TestCase):
    def setUp(self):
        self.canon={'priced':{'value':3400,'raw':.65,'id':'7','pos':'DL','age':26,
                              'role':'Starter','team':'NO','fallback_team':'NO'}}
        self.p0={'unpriced_raw_lineage':{'example one':.30,'untouched':.4},'owner_controls':{},'same_picks':'test'}
        self.p1=copy.deepcopy(self.p0);self.p1['unpriced_raw_lineage']['example one']=.33
        self.network={'full_name':'Example One','active':True,'team':'KC','birth_date':'1998-12-21','fantasy_positions':['DL','LB']}
        self.cache={'players':{'123':self.network}}
        self.rosters={'rosters':[{'bench':[{'player_id':'123','name':'Example One','age':27,
                      'team':'KC','birth_date':'1998-12-21','fantasy_positions':['LB','DL']}]}]}
        self.spec={'maximum_exact_quote_delta':.15,'players':{'example one':
                   {'id':'123','age':27,'team':'KC','birth_date':'1998-12-21','pos':'DL','eligibility':['DL','LB'],
                    'incumbent_raw':.30,'proposed_raw':.33,'baseline_trade_quote':1000,'proposed_trade_quote':1100}}}
    def gate(self,after=None):
        return assert_runtime_scope(self.canon,self.canon if after is None else after,self.p0,self.p1,
                                    self.cache,self.rosters,self.spec)
    def test_verified_runtime_only_row(self):
        self.assertEqual(self.gate()['status'],'PASS')
        self.assertEqual(self.p0['unpriced_raw_lineage']['example one'],.30)
    def test_other_raw_remains_protected(self):
        self.p1['unpriced_raw_lineage']['untouched']=.5
        with self.assertRaisesRegex(ValueError,'protected'):self.gate()
    def test_no_static_quote_changes(self):
        broken=copy.deepcopy(self.canon);broken['priced']['value']+=1
        with self.assertRaisesRegex(ValueError,'Unexpected change'):self.gate(broken)
    def test_no_ambiguous_name(self):
        self.cache['players']['456']=dict(self.network)
        with self.assertRaisesRegex(ValueError,'Nonunique'):self.gate()
    def test_two_roster_rows_fail_closed(self):
        self.rosters['rosters'][0]['taxi']=list(self.rosters['rosters'][0]['bench'])
        with self.assertRaisesRegex(ValueError,'Nonunique'):self.gate()
    def test_id_and_current_team_must_align(self):
        self.rosters['rosters'][0]['bench'][0]['team']='MIN'
        with self.assertRaisesRegex(ValueError,'activity/team'):self.gate()
    def test_wrong_pos_rejected(self):
        self.spec['players']['example one']['pos']='RB'
        with self.assertRaisesRegex(ValueError,'Eligibility drift'):self.gate()
    def test_outlier_scope_limited(self):
        self.spec['players']['example one']['proposed_trade_quote']=1330
        with self.assertRaisesRegex(ValueError,'outside control'):self.gate()
if __name__=='__main__':unittest.main()
