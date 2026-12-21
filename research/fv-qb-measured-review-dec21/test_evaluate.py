import importlib.util
import pathlib
import unittest
import math

spec = importlib.util.spec_from_file_location('audit', pathlib.Path(__file__).with_name('evaluate.py'))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class TestQB(unittest.TestCase):
    def test_scoring_300_and_interception_tackle(self):
        row={'passing_yards':'315','passing_tds':'2','passing_interceptions':'1','idp_tkl_solo':'ignored',
             'def_tackles_solo':'1','rushing_yards':'10','carries':'2'}
        self.assertAlmostEqual(audit.points(row), 23.5)
        self.assertAlmostEqual(audit.points(row,.5), 19.5)

    def test_opportunity_denominator_not_played_games(self):
        old=[(w,1.0,10.,'CAR',8.,32.) for w in range(1,11)]
        curr=[(w,.8,20.,'CAR',16.,35.) for w in range(6,14)] + [(14,.4,40.,'CAR',35.,5.)]
        f=audit.features(old,curr,{'CAR':set(range(1,18))},{'CAR':set(range(1,14))},14)
        self.assertEqual(f['n_current'],8)
        self.assertAlmostEqual(f['current_share'],8/13)
        self.assertAlmostEqual(f['current_ppg'],20.)

    def test_fail_closed_on_team_change(self):
        old=[(w,1.0,10.,'CAR',8.,32.) for w in range(1,11)]
        curr=[(w,.8,20.,'CAR' if w<13 else 'IND',16.,35.) for w in range(6,14)]
        self.assertIsNone(audit.features(old,curr,{'CAR':set(range(1,18))},{'CAR':set(range(1,14))},14))

    def test_conservative_adjust_and_cap(self):
        f={'forecast_blend':175.,'forecast_prior':100.,'forecast_trim2':121.,
           'forecast_half_td':102.,'forecast_prior_half_td':80.}
        self.assertAlmostEqual(audit.adjust(f)[0],.10)
        f.update(forecast_trim2=150.)
        self.assertAlmostEqual(audit.adjust(f)[0],.12)

    def test_fc_has_no_role_dependency_and_disagreement_is_a_hold(self):
        f={'forecast_blend':175.,'forecast_prior':100.,'forecast_trim2':90.,
           'forecast_half_td':102.,'forecast_prior_half_td':80.}
        self.assertEqual(audit.adjust(f)[0],0.)

if __name__=='__main__':unittest.main()
