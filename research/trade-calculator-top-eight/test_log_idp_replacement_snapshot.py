import unittest
from log_idp_replacement_snapshot import candidates, defensive_snaps, eligible, owned, quantile, slots
from log_2026_scoring_shadow import EXPECTED

class SnapshotTests(unittest.TestCase):
    def test_eight_slots_exact(self):
        self.assertEqual(sum(slots(["DL","LB","DB","IDP_FLEX"]*2).values()), 8)
        with self.assertRaises(ValueError):
            slots(["DL","LB","DB","IDP_FLEX"]*3)
    def test_all_owned_categories_and_duplicates(self):
        rows = [{"players":["a"],"reserve":["b"],"taxi":["c"],"starters":["a","0"]}]+[{} for _ in range(11)]
        self.assertEqual(owned(rows), {"a","b","c"})
        rows[1] = {"taxi":["b"]}
        with self.assertRaises(ValueError):
            owned(rows)
    def test_edge_eligibility_and_wrong_snap_evidence(self):
        self.assertEqual(eligible({"fantasy_positions":["DE","OLB","WR"]}), {"DL","LB"})
        self.assertIsNone(defensive_snaps({"def_snp":0, "gms_active":1, "st_snp":10}))
        self.assertIsNone(defensive_snaps({"def_snp":True}))
    def test_filters_and_exact_stat(self):
        players = {k:dict(position="LB",active=True,team="BUF") for k in "abc"}
        events = {k:dict(def_snp=38,idp_safe=1,safe=1) for k in players}
        weeks=[events]*3+[{"a":events["a"],"b":events["b"]}, {}]
        found=list(candidates(players, {"b"}, weeks, EXPECTED))
        self.assertEqual([(x["id"], x["points_per_active_game"]) for x in found], [("a",3)])
        self.assertEqual(len(list(candidates(players,set(),[events]*4+[{},{}],EXPECTED))),0)
    def test_quantile(self):
        self.assertEqual(quantile([0,10],.25), 2.5)
        self.assertIsNone(quantile([], .5))

if __name__ == "__main__":
    unittest.main()
