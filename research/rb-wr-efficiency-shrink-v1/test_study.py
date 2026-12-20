import unittest
from study import GRID, POSITIONS, bands, choose_k, forecast, local_baseline, matched_volume


def example(y,id,n,actual,pred,pos='WR'):
    return dict(y=y,id=id,pos=pos,n=n,small=True,residual=actual,base=1.,estimates=pred)


class StudyTests(unittest.TestCase):
    def test_same_efficiency_gets_more_weight_as_work_accumulates(self):
        prior=(1.,2.)
        few={'opps':[10,0],'points':[20.,0.]}
        plenty={'opps':[100,0],'points':[200.,0.]}
        self.assertEqual(forecast(few,prior,0),forecast(plenty,prior,0))
        self.assertAlmostEqual(forecast(few,prior,25),10/35)
        self.assertAlmostEqual(forecast(plenty,prior,25),100/125)
        self.assertEqual(local_baseline(few,prior),1.)

    def test_carry_and_target_rates_keep_their_separate_prior(self):
        snap={'opps':[20,5],'points':[20.,10.]}
        self.assertAlmostEqual(local_baseline(snap,[1.,2.]),1.2)
        for k in GRID:
            self.assertEqual(forecast(snap,[1.,2.],k),0.)

    def test_no_holdout_leak_in_fit(self):
        def cohort(y,actual):
            return [example(y,p,25,actual,{k:k/100 for k in GRID},p) for p in POSITIONS]
        prior=cohort(2019,.25)
        for a in [0,.05,1,1000]:
            k,_=choose_k(prior+cohort(2024,a))
            self.assertEqual(k,{'RB':25,'WR':25})

    def test_fewer_alerts_is_not_better_equal_volume_unresolved_stays(self):
        rows=[example(2023,'a',25,.21,{0:.2,25:.10}),
              example(2023,'b',25,None,{0:.4,25:.09}),
              example(2023,'c',25,0.,{0:.10,25:.15})]
        got=matched_volume(rows,[rows[0],rows[2]],25)
        self.assertEqual(got['raw']['initial_alerts'],got['candidate']['initial_alerts'])
        self.assertEqual(got['raw']['unresolved_alerts'],1)
        self.assertEqual(got['candidate']['false_alerts'],1)
        self.assertEqual(got['candidate']['true_alerts'],1)

    def test_bonus_tier_is_not_double_counted(self):
        self.assertEqual(bands(199.,'rec'),{'bonus_rec_yd_100':1,'bonus_rec_yd_200':0})
        self.assertEqual(bands(200.,'rec'),{'bonus_rec_yd_100':0,'bonus_rec_yd_200':1})


if __name__=='__main__':
    unittest.main()
