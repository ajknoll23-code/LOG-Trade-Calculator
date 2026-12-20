import unittest
from collections import Counter
from study import category_names, category_values, fit, historical_rows, points, predict, season_games


class StudyTests(unittest.TestCase):
    def test_calendar_shift_and_state_threshold(self):
        mock={2019:{'starts':Counter({'a':8})},2020:{'starts':Counter({'a':12,'b':1}),
              'late':Counter({'a':3})},2021:{'starts':Counter({'a':8,'z':17})}}
        a,b=list(historical_rows(mock,2021))
        self.assertEqual(a['role'],'established')
        self.assertTrue(a['finish'] and a['tenure'])
        self.assertEqual(a['state'],'partial')
        self.assertEqual(a['actual_share'],8/17)
        self.assertEqual(b['state'],'out')
        self.assertNotIn('z',[a['player'],b['player']])
        self.assertEqual((season_games(2020),season_games(2021)),(16,17))

    def test_prior_and_cell_smoothing_freeze(self):
        rows=[{'role':'split','finish':True,'tenure':False,'actual_share':1,'state':'majority'}]*12
        rows += [{'role':'split','finish':False,'tenure':False,'actual_share':0,'state':'out'}]*12
        model=fit(rows)
        parent,challenge=predict(model,rows[0])
        self.assertEqual(parent['share'],.5)
        self.assertEqual(challenge['share'],.75)
        self.assertEqual(challenge['states']['out'],.25)
        self.assertEqual(sum(challenge['states'].values()),1)
        self.assertEqual(predict(model,rows[0]|{'tenure':True}),(parent,parent))

    def test_bonus_tiers_are_not_cumulative(self):
        weights={k:0 for k in category_names()}
        weights.update(bonus_pass_yd_300=2,bonus_pass_yd_400=3,fum_lost=-2,rush_att=.2)
        from study import MAPPED
        box={k:'0' for k in MAPPED}
        box.update(passing_yards='400',fumbles_lost_total='1',carries='5')
        self.assertEqual(category_values(box)['bonus_pass_yd_300'],0)
        self.assertEqual(points(box,weights),2)
        self.assertEqual(points(box|{'passing_yards':'300'},weights),1)
        self.assertEqual(points(box|{'passing_yards':'299'},weights),-1)

if __name__=='__main__':
    unittest.main()
