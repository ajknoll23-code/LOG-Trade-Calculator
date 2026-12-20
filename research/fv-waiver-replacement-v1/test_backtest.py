from datetime import datetime, timedelta, UTC
import unittest

from backtest import availability, categories, ownership, ranked, rho


class BacktestTests(unittest.TestCase):
    def test_rank_ties_and_correlation(self):
        self.assertEqual(ranked([6,2,3,3,9]),[3,0,1.5,1.5,4])
        self.assertEqual(rho([1,2,3,4,5],[5,4,3,2,1]),-1)
        self.assertIsNone(rho([1]*8,list(range(8))))

    def test_constant_subtraction_never_improves_within_position_order(self):
        forecast=[10,9,8,7,6]
        actual=[10,5,7,8,6]
        self.assertEqual(rho(forecast,actual),rho([p-4 for p in forecast],[p-3 for p in actual]))

    def test_replacement_excludes_all_owned_slots_and_handles_ties(self):
        fit={'5':('DB',16,'CHI','a'),'6':('DB',16,'NYG','b'),'7':('DB',30,'ATL','c'),
             '8':('DB',20,'CHI','d'),'9':('LB',12,'NYG','e')}
        pools=availability(fit,{'8':2},{'CHI','NYG'})
        self.assertEqual([x[0] for x in pools['DB']],['5','6'])
        self.assertEqual([x[0] for x in pools['LB']],['9'])

    def test_pregame_moves_only_and_empty_starters_ignored(self):
        kickoff=datetime(2026,12,10,tzinfo=UTC)
        before=kickoff-timedelta(hours=3)
        teams=[dict(roster_id=i, starters=[{'player_id':'0'}],bench=[],reserve_ir=[],taxi=[]) for i in range(1,13)]
        teams[0]['taxi']=[{'player_id':'12'}]
        move=lambda i,m,s,adds,drops:dict(status=s,transaction_id=str(i),
            status_updated=int((kickoff+timedelta(minutes=m)).timestamp()*1000),adds=adds,drops=drops)
        moves=[move(1,-10,'complete',{'14':1},{'12':1}),move(2,0,'complete',{'15':1},{'14':1}),
               move(3,-5,'failed',{'16':1},{'14':1}),move(4,-185,'complete',{'17':1},{'14':1})]
        owners,_,n=ownership(dict(synced_at=before.timestamp(),rosters=teams),moves,kickoff)
        self.assertEqual(owners,{'14':1})
        self.assertEqual(n,1)
        with self.assertRaises(AssertionError):
            ownership(dict(synced_at=before.timestamp(),rosters=teams),
                      [move(5,-5,'complete',None,{'99':1})],kickoff)

    def test_projected_categories_not_precomputed_provider_points(self):
        self.assertAlmostEqual(categories({'rec':3,'rec_yd':34.5,'pts_ppr':500},{'rec':.5,'rec_yd':.1}),4.95)

if __name__=='__main__':
    unittest.main()
