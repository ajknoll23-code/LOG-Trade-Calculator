from datetime import datetime, timezone
import unittest

from weekly_outlier_report import build, classify, fresh, ranks, unique


class OutlierTests(unittest.TestCase):
    def test_cutoffs(self):
        self.assertEqual(classify([25, 25, -14.999]), "consensus-high")
        self.assertEqual(classify([-25, -25, 14.999]), "consensus-low")
        self.assertEqual(classify([25, 30, -15]), "watch-only")
        self.assertEqual(classify([-50]), "watch-only")
        self.assertIsNone(classify([24.999, -24.999]))

    def test_duplicate_and_invalid_id_exclusion(self):
        ix, bad = unique([
            {"id":"7","position":"WR","fv":150},
            {"id":"7","position":"TE","fv":None},
            {"id":"0","position":"WR","fv":100},
            {"id":"WR Jane","position":"WR","fv":99},
            {"id":"8","position":"WR","fv":101},
        ], "fv")
        self.assertEqual(set(ix), {"8"})
        self.assertEqual(bad, {"7"})

    def test_positions_and_sample_size(self):
        log = {str(i):{"position":"WR","fv":i} for i in range(1,9)}
        board = {str(i):{"position":"WR","value":9-i} for i in range(1,9)}
        board["1"]["position"] = "TE"
        out = build(log,{"one":(board,set()),"two":(board,set())})
        self.assertEqual(out["comparable_players"],0)
        self.assertEqual(out["providers"]["one"]["position_conflict_ids"],["1"])
        board["1"]["position"] = "WR"
        out = build(log,{"one":(board,set()),"two":(board,set())})
        self.assertEqual(out["comparable_players"],8)
        self.assertTrue(any(x["classification"] == "consensus-high" for x in out["cases"]))
        self.assertTrue(any(x["classification"] == "consensus-low" for x in out["cases"]))

    def test_midrank_and_freshness(self):
        self.assertEqual(ranks({"a":{"fv":1},"b":{"fv":2},"c":{"fv":2}},"fv"),
                         {"a":3,"b":1.5,"c":1.5})
        now = datetime(2026,12,18,tzinfo=timezone.utc)
        self.assertEqual(fresh("2026-12-11T00:00:00Z",now,7),"2026-12-11T00:00:00Z")
        for timestamp in ("2026-12-10T23:59:59Z","2026-12-19T00:00:00Z","2026-12-17"):
            with self.assertRaises(ValueError):
                fresh(timestamp,now,7)

if __name__ == "__main__":
    unittest.main()
