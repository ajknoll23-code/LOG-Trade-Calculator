import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from propose_full_reprice import validate_closed_bundle
from compare_weekly_books import compare
G='a'*64;P='b'*64
class WeekChecks(unittest.TestCase):
 def setUp(self):
  self.b={'season':2026,'through_completed_week':15,'quote_identity_revision':'prior','input_content_hashes':{'games.csv':G,'snap-2026.csv':P}}
  self.w={'season':2026,'week':15,'official_results_present':16,'scheduled_games':16,'consistent_closed_week':True,'source_sha256':{'games':G,'snaps':P}}
  self.book={'status':'review_only_not_a_release','baseline_main':'prior','ascertainment':'completed_week_14_only',
   'rows':[{'key':'a','id':'123','pos':'WR','baseline':1000,'proposal':1180,'reason':'matched','unbalanced':1200}]}
 def test_reject_missing_fixture_before_price(self):
  with self.assertRaisesRegex(ValueError,'coverage'):validate_closed_bundle(self.b,self.w|{'official_results_present':15},15,'prior')
 def test_reject_snaps_mismatch_even_if_fixture_count_matches(self):
  w=self.w|{'source_sha256':{'games':G,'snaps':G}}
  with self.assertRaisesRegex(ValueError,'sources?|input'):validate_closed_bundle(self.b,w,15,'prior')
 def test_reject_quote_epoch_drift(self):
  with self.assertRaisesRegex(ValueError,'same exact'):validate_closed_bundle(self.b,self.w,15,'different')
 def test_closed_receipt_validates_but_does_not_establish_price(self):
  self.assertIsNone(validate_closed_bundle(self.b,self.w,15,'prior'))
 def test_stale_reallocation_is_not_new_player_data(self):
  n=copy.deepcopy(self.book);n['ascertainment']='completed_week_15_only';n['rows'][0]['proposal']=1200
  z=compare(self.book,n);self.assertEqual(z['rows'][0]['source_receipt'],'position_budget_reallocation_not_new_player_signal')
 def test_existing_case_is_not_a_new_calibration(self):
  o=copy.deepcopy(self.book);o['rows'][0]['reason']='individual_offense_review_market_and_model'
  n=copy.deepcopy(o);n['ascertainment']='completed_week_15_only'
  self.assertEqual(compare(o,n)['rows'][0]['source_receipt'],'same_frozen_named_policy_target_not_reestimated')
 def test_reject_live_price_changed(self):
  n=copy.deepcopy(self.book);n['ascertainment']='completed_week_15_only';n['rows'][0]['baseline']=99
  with self.assertRaisesRegex(ValueError,'live price'):compare(self.book,n)
if __name__=='__main__':unittest.main()
