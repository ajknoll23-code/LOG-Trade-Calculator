import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location('review', pathlib.Path(__file__).with_name('evaluate.py'))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

def row(w,targets,points=12,muted=10):
    return dict(week=w,team='MIN',targets=targets,p=points,muted=muted,teamT=32,snapN=55,snapShare=.90)

class ReceiverReviewTests(unittest.TestCase):
    def test_mutes_receiving_td_and_yard_bonus_only(self):
        keep,mute=review.pts(dict(receptions='7',receiving_yards='100',receiving_tds='1',rushing_tds='1'))
        self.assertAlmostEqual(keep,27.5)
        self.assertAlmostEqual(mute,19.5)

    def test_opportunity_share_is_ratio_of_totals(self):
        a=row(1,5); b=dict(row(2,5),teamT=64,snapN=40)
        f=review.rec([a,b])
        self.assertAlmostEqual(f['target_share'],10/96)
        self.assertAlmostEqual(f['targets_per_100_offense_snaps'],1000/95)

    def test_delete_scoring_outlier_preserves_availability(self):
        old=[row(w,8) for w in range(1,18)]
        cur=[row(w,8) for w in range(1,14)]+[row(14,16,35)]
        before=review.mixed(old,cur,17,14,1.4,17)
        after=review.mixed(old,cur[:-1],17,14,1.4,17,active_now=len(cur))
        self.assertAlmostEqual(before['availability'],after['availability'])
        self.assertLess(after['season_points_expected'],before['season_points_expected'])

    def test_healthy_override_changes_only_availability(self):
        old=[row(w,8) for w in range(1,16)]
        cur=[row(w,8) for w in range(5,12)]
        a=review.mixed(old,cur,17,13,1.4,17,neutral=32)
        b=review.mixed(old,cur,17,13,1.4,17,neutral=32,healthy=True)
        self.assertLess(a['availability'],b['availability'])
        self.assertAlmostEqual(a['ppg_given_active'],b['ppg_given_active'])
        self.assertEqual(b['availability'],1.)

    def test_pair_scoring_tie_gets_half(self):
        data=[dict(actual=1,a=2),dict(actual=3,a=2)]
        self.assertEqual(review.comparisons(data,'a'),(.5,1))

if __name__=='__main__':unittest.main()
