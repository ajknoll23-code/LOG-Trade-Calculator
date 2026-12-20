"""Behavioral invariants for research transforms, frozen sources, and safety bounds."""
from __future__ import annotations
import json
from pathlib import Path
import random
import unittest

from intervals import factor,conformal,interval,score_interval
from long_horizon import KNOTS,interp,retention,weighted_median,spearman
from idp_splash import rate
from rookie import monotonize
from workload import trend,with_slope
from trade_coverage import shape
from market_signal import confidence
from datetime import datetime,UTC
from score_forward_idp import eligible_schedule,evaluate

HERE=Path(__file__).resolve().parent
def read(name):
    return json.loads((HERE/name).read_text())

class NumericalInvariants(unittest.TestCase):
    def test_interval_center_preserved_and_sample_width_monotone(self):
        lo,hi=interval(2.2,100.)
        self.assertAlmostEqual((lo+hi)*.5,100.)
        self.assertTrue(all(factor(x)>=factor(x+1)>=1 for x in range(15,2000)))
        self.assertAlmostEqual(conformal(range(1,101)),81)
        self.assertAlmostEqual(score_interval(-1,1,0),2)
        self.assertAlmostEqual(score_interval(-1,1,2),12)

    def test_age_continuity_and_post_peak_monotonicity(self):
        pack=read('long-horizon-results.json')
        for pos,peak in (('RB',27),('WR',29)):
            seq=[pack['positions'][pos]['age_knots'][str(k)] for k in KNOTS]
            for a in KNOTS:
                center=interp(KNOTS,seq,a)
                self.assertLessEqual(abs(center-interp(KNOTS,seq,a-1e-7)),1e-7)
                self.assertLessEqual(abs(center-interp(KNOTS,seq,a+1e-7)),1e-7)
            x=[interp(KNOTS,seq,peak+step/100) for step in range(2001)]
            self.assertTrue(all(.699999999<=y<=1.250000001 for y in x))
            self.assertTrue(all(a>=b-1e-12 for a,b in zip(x,x[1:])))

    def test_rank_math_ignores_positive_scale_with_ties(self):
        x=[4.,4.,1.,8.,8.,10.]
        y=[2.,1.,2.,6.,5.,4.]
        self.assertEqual(spearman(x,y),spearman([a*5 for a in x],y))
        self.assertEqual(spearman([a*2 for a in x],x),1)

    def test_robust_scale_and_retention_anchor(self):
        self.assertEqual(weighted_median([(1,1),(2,5),(100,1)]),2)
        self.assertAlmostEqual(retention(12,16),1.)
        self.assertGreaterEqual(retention(0,32),.70)
        self.assertLessEqual(retention(34,34),1.25)

    def test_rookie_monotone_projection_and_weighted_mean_conservation(self):
        self.assertEqual(monotonize([3,1,5,0],[1,1,1,1]),[3,3,3,0])
        rng=random.Random(2013)
        for _ in range(100):
            x=[rng.random() for _ in range(31)]
            w=[rng.randint(1,15) for _ in x]
            y=monotonize(x,w)
            self.assertTrue(all(a>=b-1e-12 for a,b in zip(y,y[1:])))
            self.assertAlmostEqual(sum(a*b for a,b in zip(x,w)),sum(a*b for a,b in zip(y,w)))

    def test_whole_and_late_workload_are_separate_and_bounded(self):
        self.assertEqual(trend(80,100,18),0)
        self.assertGreater(trend(30,120,18),0)
        self.assertEqual(with_slope(100,1,.30),130)
        self.assertEqual(with_slope(100,-1,.30),70)

    def test_splash_convex_combination_preserves_tackle_rate(self):
        for n in (200,400,800,1200):
            for x in (0,2,40):
                a={'snaps':n,'tackles':50.,'splash':x}
                prior=.03
                raw=x/n
                observed=rate(a,prior,800)-a['tackles']/n
                self.assertAlmostEqual(rate(a,prior,0),(50.+x)/n)
                self.assertAlmostEqual(observed,(n/(n+800))*raw+(800/(n+800))*prior)
                self.assertTrue(min(raw,prior)-1e-12<=observed<=max(raw,prior)+1e-12)

class EvidenceAndSafety(unittest.TestCase):
    def test_frozen_position_quote_parity_and_bounds(self):
        full=read('position-results.json')
        tiny=read('position-quarter-results.json')
        self.assertTrue(full['quote_replay']['math_invariants_passed'])
        self.assertTrue(tiny['quote_replay']['math_invariants_passed'])
        self.assertEqual(set(full['quote_replay']['boards']),{'static','league','personal-first','league-first'})
        self.assertGreater(full['quote_replay']['boards']['league-first']['over_10pct'],0)
        self.assertEqual(tiny['quote_replay']['boards']['league-first']['over_10pct'],0)
        self.assertFalse(tiny['eligible_for_price_review'])
        self.assertFalse(full['eligible_for_price_review'])

    def test_main_age_holdouts_do_not_overlap_and_risk_is_visible(self):
        ref=read('long-horizon-results.json')
        anchor=ref['holdout_anchor_years']
        windows=[{i+1,i+2} for i in anchor]
        self.assertEqual(len(windows[0]&windows[1]),0)
        self.assertGreater(min(windows[0]),max(ref['development_anchor_years'])+2)
        wr=read('wr-shadow-results.json')
        self.assertEqual(wr['checked']+wr['retained_manual_anchors']+wr['unresolved'],131)
        self.assertGreater(wr['quote_changes_over_10pct'],0)
        self.assertFalse(wr['promoted'])

    def test_trade_categories_do_not_mix_cash_with_clean_players(self):
        side=lambda p,k,f:dict(received_players=[{}]*p,received_picks=[{}]*k,received_faab=[{}]*f)
        self.assertEqual(shape([side(1,0,0),side(1,0,0)]),'one_for_one_player')
        self.assertEqual(shape([side(1,0,0),side(2,0,0)]),'other_player_only')
        self.assertEqual(shape([side(1,0,0),side(0,1,0)]),'mixed_players_picks')
        self.assertEqual(shape([side(1,0,0),side(1,0,1)]),'faab_involved')
        cov=read('trade-coverage-results.json')
        self.assertFalse(cov['fit_performed'])
        self.assertEqual(cov['admissible_pre_creation_shape_counts']['one_for_one_player'],0)

    def test_market_v2_flag_is_not_legacy_vote_sample(self):
        old={'method_version':'league-market-value-v1'}
        new={'method_version':'market-value-v2-balanced-blended-v1'}
        sample={'evidence':{'same_position_enough_data':True}}
        robust={'evidence':{'phase2_robustness_passed':True}}
        self.assertEqual(confidence(old,sample),'legacy_same_position_flag')
        self.assertEqual(confidence(new,robust),'v2_robustness_flag')
        self.assertIsNone(confidence(old,robust))
        self.assertIsNone(confidence(new,sample))
        self.assertFalse(read('market-results.json')['passed'])

    def test_forward_receipt_excludes_already_started_weeks(self):
        fixture=read('idp-forward-freeze.json')
        self.assertEqual(fixture['weeks_in_features'],list(range(1,15)))
        self.assertEqual(fixture['first_eligible_followup_weeks'],[16,17])
        self.assertEqual(fixture['coverage_by_pos'],{'DB':197,'LB':142})
        self.assertFalse(fixture['new_prices_or_game_scoring_changed'])
        capture=datetime(2026,12,20,3,tzinfo=UTC)
        games=[dict(season='2026',game_type='REG',week=str(w),game_id=f'{w}-{i}',
                    gameday='2026-12-24' if w==16 else '2026-12-31',gametime='20:15',result='1')
               for w in (16,17) for i in range(16)]
        self.assertEqual(len(eligible_schedule(games,[16,17],capture)),32)
        with self.assertRaises(ValueError):
            eligible_schedule(games,[15,16],capture)
        with self.assertRaises(ValueError):
            eligible_schedule(games[:-1],[16,17],capture)
        with self.assertRaises(ValueError):
            eligible_schedule(games,[16,17],datetime(2027,1,2,tzinfo=UTC))
        games[0]['result']=''
        with self.assertRaises(ValueError):
            eligible_schedule(games,[16,17],capture)

    def test_forward_missing_snap_sample_is_not_a_zero_score(self):
        projections=[dict(gsis_id='a',position='DB',raw_selected_log_points_per_100=10,
                     smoothed_selected_log_points_per_100=9,raw_full_log_points_per_100=12,
                     smoothed_full_log_points_per_100=11),
                     dict(gsis_id='b',position='DB',raw_selected_log_points_per_100=10,
                          smoothed_selected_log_points_per_100=9,raw_full_log_points_per_100=12,
                          smoothed_full_log_points_per_100=11)]
        measured={'a':dict(snaps=100,tackles=5,splash=4,full_points=11),
                  'b':dict(snaps=4,tackles=0,splash=0,full_points=0)}
        r=evaluate(projections,measured)['DB']
        self.assertEqual((r['frozen'],r['rated'],r['unrated']),(2,1,1))
        self.assertEqual(r['mapped_rate_mae_per_100'],{'raw':1,'smoothed':0})
        self.assertEqual(r['full_log_rate_mae_per_100'],{'raw':1,'smoothed':0})

    def test_coverage_never_converts_rates_to_fv(self):
        observed=read('idp-quote-coverage-results.json')
        self.assertEqual(observed['board_rows'],660)
        self.assertEqual(observed['price_updates'],0)
        self.assertEqual(sum(p['matched_diagnostic_signal'] for p in observed['results'].values()),137)
        for x in observed['results'].values():
            self.assertEqual(x['matched_diagnostic_signal'],x['rate_up']+x['rate_down'])
            self.assertEqual(x['current_quotes'],x['matched_diagnostic_signal']+x['uncertain_identity']+
                             x['position_mismatch']+x['not_in_forward_signal'])

    def test_idp_rate_gate_not_misdescribed_as_all_positions(self):
        r=read('idp-splash-results.json')
        self.assertEqual(r['score_check']['official_comparisons'],804)
        self.assertEqual(r['score_check']['within_0_01'],804)
        self.assertTrue(r['positions']['DB']['passed'])
        self.assertTrue(r['positions']['LB']['passed'])
        self.assertFalse(r['positions']['DL']['passed'])

if __name__=='__main__':
    unittest.main()
