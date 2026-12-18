from datetime import datetime, timedelta, timezone
import unittest
from qb_advisory import chart_before, exact_current_team, freeze, grade, waiver, FORMAT

U=timezone.utc
def ts(d,h):
    return datetime(2026,12,d,h,tzinfo=U)

def player(id="17",g="GS-17",team="DAL",status="Active",injury=None):
    return dict(player_id=id,gsis_id=g,team=team,position="QB",active=True,status=status,injury_status=injury)

K={(16,"DAL"):ts(24,20),(17,"DAL"):ts(27,20),(18,"DAL"):datetime(2027,1,3,20,tzinfo=U)}
CUT=ts(23,5)
T={"qb1":{"expected_major_snap_games":2.6},"backup":{"expected_major_snap_games":.2}}
B={"yes":{"expected_major_snap_games":2.5},"no":{"expected_major_snap_games":.3}}


class Advisory(unittest.TestCase):
    def test_waiver_utc_accounts_for_pacific_season(self):
        self.assertEqual(waiver(K,16),CUT)
        self.assertEqual(waiver({(6,"DAL"):datetime(2026,10,15,20,tzinfo=U)},6).hour,4)

    def test_future_stale_and_ambiguous_charts(self):
        base={ts(22,20):{"GS-17":{1}},ts(23,6):{"GS-18":{1}}}
        self.assertEqual(chart_before(base,CUT)[0][0],ts(22,20))
        self.assertEqual(chart_before({ts(10,20):{"GS-17":{1}}},CUT)[1],"no_recent_dated_chart")
        base[CUT]={"GS-17":{1},"GS-18":{1}}
        self.assertEqual(chart_before(base,CUT)[1],"no_unique_qb1")
        base[CUT]={"GS-17":{1,2}}
        self.assertEqual(chart_before(base,CUT)[1],"conflicting_depth_rows")

    def test_only_exact_unambiguous_healthy_qb(self):
        self.assertEqual(exact_current_team({"17":player()},"GS-17","DAL")[0][0],"17")
        for p in (player(team="CHI"), player(status="Practice Squad"), player(injury="Questionable"),player(id="18")):
            self.assertIsNone(exact_current_team({"17":p},"GS-17","DAL")[0])
        self.assertIsNone(exact_current_team({"17":player(),"18":player(id="18")},"GS-17","DAL")[0])

    def test_prospective_cutoff_and_last_team_games(self):
        depth={"DAL":{ts(22,20):{"GS-17":{1}}}}
        for t in (CUT+timedelta(seconds=1),CUT-timedelta(hours=1)):
            with self.assertRaises(ValueError):freeze(K,depth,{"17":player()},{},T,B,16,t,True)
        with self.assertRaises(ValueError):freeze(K,depth,{"17":player()},{},T,B,16,CUT,False)
        r=freeze(K,depth,{"17":player()},{},T,B,16,CUT-timedelta(minutes=10),True)
        self.assertEqual(r["schema"],FORMAT)
        self.assertEqual(len(r["rows"]),1)
        self.assertEqual(r["rows"][0]["expected_major_snap_games"],2.6)
        self.assertEqual(len(r["rows"][0]["games"]),3)
        self.assertEqual(len(freeze(K,depth,{"17":player()},{},T,B,17,waiver(K,17),True)["rows"]),0)

    def test_grading_distinguishes_censored_from_zero_and_pairs(self):
        depth={"DAL":{ts(22,20):{"GS-17":{1}}}}
        upcoming=freeze(K,depth,{"17":player()},{},T,B,16,CUT,True)
        upcoming["rows"][0]["incumbent_baseline_major_snap_games"]=2.5
        actual={(16,"DAL"):("GS-17",1.0,50),(17,"DAL"):("GS-18",1.0,50)}
        self.assertEqual(grade(upcoming,actual)["unverified_or_unfinished"],1)
        actual[18,"DAL"]=("GS-17",1.0,50)
        got=grade(upcoming,actual)
        self.assertEqual(got["scored"],1)
        self.assertAlmostEqual(got["mae_by_group"]["qb1"],.6)
        self.assertAlmostEqual(got["paired_mae_delta"],.1)


if __name__=="__main__":
    unittest.main()
