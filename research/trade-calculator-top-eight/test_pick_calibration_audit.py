from copy import deepcopy
import unittest
from pick_calibration_audit import audit, eligible


def row(day, player_value=200, pick_value=100):
    return {"created_at_utc":f"2026-12-{day:02}T14:00:00Z",
            "pretrade_snapshot":{"captured_at_utc":f"2026-12-{day:02}T11:00:00Z"},
            "eligible_for_numeric_package_research":True,
            "sides":[{"received_assets":[{"type":"pick","fv":pick_value,"tier_source":"future_pick_default_mid"}]},
                     {"received_assets":[{"type":"player","name":"Fixture","fv":player_value}]}]}


class PickAudit(unittest.TestCase):
    def test_strict_before_and_timezones(self):
        base=row(10)
        self.assertIsNotNone(eligible(base))
        for stamp in ("2026-12-10T14:01:00Z","2026-12-10T11:00:00-03:00","2026-12-10T11:00:00"):
            changed=deepcopy(base)
            changed["pretrade_snapshot"]["captured_at_utc"]=stamp
            self.assertIsNone(eligible(changed))

    def test_only_direct_genuine_numeric_deals(self):
        for value in (False,0,float("nan"),float("inf"),"20"):
            self.assertIsNone(eligible(row(10,value)))
        changed=row(10)
        changed["sides"][1]["received_assets"].append({"type":"pick","fv":200})
        self.assertIsNone(eligible(changed))
        self.assertEqual(eligible(row(10))["pick_tier_source"],"future_pick_default_mid")

    def test_no_mixing_same_day_or_future_data(self):
        result=audit({"trades": {str(i):r for i,r in enumerate([row(11,20),row(10),row(11,300)])}})
        self.assertEqual(result["direct_matches"],3)
        self.assertEqual(len(result["date_ordered_tests"]),2)
        self.assertTrue(all(x["prior_count"]==1 for x in result["date_ordered_tests"]))
        self.assertEqual(result["decision"],"research_only_no_repricing")


if __name__=="__main__":
    unittest.main()
