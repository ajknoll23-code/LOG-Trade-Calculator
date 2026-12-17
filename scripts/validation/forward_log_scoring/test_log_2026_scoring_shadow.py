import unittest
from decimal import Decimal
from log_2026_scoring_shadow import score_player, EXPECTED

class ShadowScoring(unittest.TestCase):
    def test_exact_td_safety_blocked_keys_without_dst_double_count(self):
        stats={'idp_def_td':1,'idp_safe':1,'idp_blk_kick':1,'idp_sack':1,'idp_int':1,
               'def_td':1,'safe':1,'blk_kick':1,'sack':1,'int':1}
        self.assertEqual(score_player(stats,EXPECTED),Decimal('24'))
    def test_cumulative_guard_and_genuine_zero(self):
        self.assertEqual(score_player({'pass_yd':400,'bonus_pass_yd_300':1},EXPECTED),Decimal('19'))
        self.assertEqual(score_player({'idp_tkl_solo':6,'idp_tkl_ast':4,'idp_pass_def':3},EXPECTED),Decimal('25'))
        self.assertEqual(score_player({},EXPECTED),0)
    def test_changed_setting_including_tep_fails_closed(self):
        for fixture in ({**EXPECTED,'idp_blk_kick':2},{**EXPECTED,'bonus_rec_te':0.5}):
            with self.assertRaises(ValueError):
                score_player({},fixture)
    def test_non_finite_rejected(self):
        with self.assertRaises(ValueError):
            score_player({'rec':'NaN'},EXPECTED)
