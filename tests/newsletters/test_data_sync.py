import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from log_newsletter_data_sync_v1 import pairs,partition_matchups

class MatchupTopologyTests(unittest.TestCase):
    ids=set(range(1,13))
    @staticmethod
    def rows(groups):
        return [{"roster_id":i,"matchup_id":mid,"points":0} for i,mid in enumerate(groups,1)]
    def test_regular_season_six_pairs(self):
        self.assertEqual(len(pairs(self.rows([1,1,2,2,3,3,4,4,5,5,6,6]),self.ids)),6)
    def test_regular_season_null_fails(self):
        with self.assertRaisesRegex(ValueError,"Missing matchup ID"):
            pairs(self.rows([1,1,2,2,3,3,4,4,5,5,None,None]),self.ids)
    def test_playoffs_keep_null_teams_without_making_up_opponent(self):
        grouped,unassigned=partition_matchups(self.rows([1,1,2,2,3,3,4,4,5,5,None,None]),self.ids,allow_unassigned=True)
        self.assertEqual(len(grouped),5)
        self.assertEqual([r["roster_id"] for r in unassigned],[11,12])
    def test_playoff_assignment_may_be_entirely_pending(self):
        grouped,unassigned=partition_matchups(self.rows([None]*12),self.ids,allow_unassigned=True)
        self.assertEqual(grouped,[])
        self.assertEqual({r["roster_id"] for r in unassigned},self.ids)
    def test_partial_or_oversized_nonnull_group_fails(self):
        for group in ([1,1,2,2,3,3,4,4,5,None,None,None],[1,1,1,2,2,3,3,4,4,None,None,None]):
            with self.subTest(group=group),self.assertRaisesRegex(ValueError,"complete pairs"):
                partition_matchups(self.rows(group),self.ids,allow_unassigned=True)
    def test_duplicate_roster_fails(self):
        rows=self.rows([None]*12)
        rows[-1]["roster_id"]=11
        with self.assertRaisesRegex(ValueError,"Roster coverage mismatch"):
            partition_matchups(rows,self.ids,allow_unassigned=True)

if __name__=="__main__": unittest.main()
