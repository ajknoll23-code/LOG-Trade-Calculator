from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"/"sync"))
from build_trade_grades import (make_pick_map, points_after, trade_grade,
                                 official_starters, team_points_for, index_departures, validate_grade_refresh)
EMPTY={"pick":{},"player":{}}


class Grades(unittest.TestCase):
    def test_exact_origin_joins_final_draftee_when_retraded_and_owner_changed(self):
        owners=[{"roster_id":i,"owner_id":str(i)} for i in range(1,13)]
        order={str(i):13-i for i in range(1,13)}
        owners[0]["owner_id"]="new"
        d={"settings":{"teams":12,"rounds":2,"player_type":1},"draft_order":order,"last_picked":600}
        moved=[{"round":1,"roster_id":1,"owner_id":5}]
        actual=[{"round":r,"draft_slot":13-i,"roster_id":5 if (r,i)==(1,1) else i,
                 "player_id":f"{r}{i}","pick_no":(r-1)*12+13-i,
                 "metadata":{"first_name":"Prospect","last_name":str(i)}} for r in (1,2) for i in range(1,13)]
        p=make_pick_map("2026",d,owners,actual,moved)
        self.assertEqual(p["2026",1,1]["player_id"],"11")
        self.assertEqual(p["2026",1,1]["drafted_by"],5)
        self.assertEqual(p["2026",2,1]["drafted_by"],1)
        with self.assertRaises(ValueError):
            make_pick_map("2026",d,owners,actual,[{"round":1,"roster_id":1,"owner_id":3}])
        for wrong in (actual[1]["pick_no"],13,True,None):
            corrupt=[{**actual[0],"pick_no":wrong},*actual[1:]]
            with self.assertRaisesRegex(ValueError,"overall pick number"):
                make_pick_map("2026",d,owners,corrupt,moved)

    def test_kickoff_not_trade_week_controls_earned_points(self):
        weeks={("2026",1):{"min":100,"max":200},("2026",2):{"min":300,"max":400}}
        points={("2026",1):(lambda pid:660,{"x"}),("2026",2):(lambda pid:1440,{"x"})}
        self.assertEqual(points_after("x",149,weeks,points,{("2026",1):{"x":150}}),(2100,0))
        self.assertEqual(points_after("x",150,weeks,points,{("2026",1):{"x":150}}),(1440,0))
        self.assertEqual(points_after("x",149,weeks,points,{}),(1440,1))
        self.assertEqual(points_after("other",200,weeks,points,{}),(0,0))

    def test_unknown_future_pick_never_becomes_zero_value_receipt(self):
        t={"transaction_id":"1","league_season":"2026","created":100,"completed":101,"sides":[
            {"roster_id":1,"received_players":[{"player_id":"1","name":"A"}],"received_picks":[],"received_faab":[]},
            {"roster_id":2,"received_players":[],"received_picks":[{"season":"2027","round":1,"original_roster_id":1}],"received_faab":[]}]}
        g=trade_grade(t,{}, {("2026",1):{"min":200,"max":300}},
                      {("2026",1):(lambda pid:500,{"1"})},{},{"2026"},
                      {("2026",1):{1:{"1":450},2:{}}},EMPTY)
        self.assertEqual(g["status"],"open_picks")
        self.assertEqual(g["sides"][0]["points"],5)
        self.assertEqual(g["sides"][0]["team_points"],4.5)
        self.assertIsNone(g["sides"][1]["assets"][0]["points"])
        t["completed"]=None
        self.assertEqual(trade_grade(t,{}, {},{},{},{"2026"},{},EMPTY)["status"],"incomplete")

    def test_partial_career_points_cannot_close_a_future_pick_trade(self):
        trade={"transaction_id":"10","league_season":"2026","created":100,"completed":150,"sides":[
            {"roster_id":1,"received_players":[{"player_id":"1","name":"A"}],"received_picks":[],"received_faab":[]},
            {"roster_id":2,"received_players":[],"received_picks":[{"season":"2027","round":1,"original_roster_id":1}],"received_faab":[]}]}
        week=("2026",1)
        for exits in ({},{("2027",1,1,2):[(250,11)]}):
            g=trade_grade(trade,{}, {week:{"min":100,"max":200}},
                          {week:(lambda pid:500,{"1"})},{},{"2026"},
                          {week:{1:{},2:{}}},{"pick":exits,"player":{}})
            self.assertEqual(g["status"],"incomplete")
            self.assertEqual(g["team_status"],"open_picks")

    def test_official_lineup_ignores_bench_and_weeks_without_a_matchup(self):
        rows=[{"roster_id":i,"matchup_id":(1 if i in (1,2) else None),
               "starters":[str(i)],"starters_points":[float(i)],"players_points":{"bench":99}}
              for i in range(1,13)]
        live=official_starters(rows,1)
        self.assertEqual(live[1],{"1":100})
        self.assertEqual(live[3],{})
        self.assertNotIn("bench",live[1])
        rows[1]["starters"]=["1"]
        with self.assertRaises(ValueError):
            official_starters(rows,1)

    def test_team_cutoffs_stop_at_departure_and_do_not_pick_up_a_return(self):
        weeks={("2026",1):{"min":100,"max":200},("2026",2):{"min":300,"max":400},
               ("2026",3):{"min":500,"max":600}}
        scores={("2026",1):{5:{"a":500}},("2026",2):{5:{"a":1500}},
                ("2026",3):{5:{"a":2500}}}
        self.assertEqual(team_points_for("a",5,105,350,weeks,scores,
                         {("2026",1):{"a":150},("2026",2):{"a":351}}),(500,0))
        self.assertEqual(team_points_for("a",5,105,350,weeks,scores,
                         {("2026",1):{"a":150},("2026",2):{"a":349}}),(2000,0))
        self.assertEqual(team_points_for("a",5,105,350,weeks,scores,
                         {("2026",1):{"a":150}}),(500,1))

    def test_custody_uses_completed_drops_and_exact_pick_custody(self):
        move={"season":"2027","round":1,"roster_id":8,"previous_owner_id":2,"owner_id":3}
        trade={"transaction_id":"31","status":"complete","status_updated":201,"type":"trade","draft_picks":[move]}
        drop={"transaction_id":"30","status":"complete","status_updated":200,"type":"waiver","drops":{"a":2}}
        not_done={**drop,"status":"failed","transaction_id":"29","status_updated":199}
        i=index_departures([[not_done,drop,trade]],[{"transaction_id":"31","completed":201}])
        self.assertEqual(i["player"]["a",2],[(200,30)])
        self.assertEqual(i["pick"]["2027",1,8,2],[(201,31)])

    def test_grade_refresh_rejects_draft_source_regression_but_allows_new_points(self):
        prior=json.loads((ROOT/"data/trade_grades.json").read_text())
        fresh=deepcopy(prior)
        key="2024:1112871152503861248"
        old=fresh["grades"][key]
        self.assertEqual(old["team_status"],"graded")
        old["team_status"]="open_picks"
        with self.assertRaisesRegex(ValueError,"team_status regressed"):
            validate_grade_refresh(prior,fresh)
        old["team_status"]="graded"
        next(a for s in old["sides"] for a in s["assets"] if a.get("name")=="Jahmyr Gibbs")["overall"]=23
        with self.assertRaisesRegex(ValueError,"draft identity changed"):
            validate_grade_refresh(prior,fresh)
        fresh=deepcopy(prior)
        fresh["grades"][key]["sides"][0]["team_points"]+=12
        validate_grade_refresh(prior,fresh)
        open_key,open_row=next((k,g) for k,g in fresh["grades"].items()
            if g["status"]=="open_picks" and any(a.get("player_id") and a["type"]=="pick"
                for s in g["sides"] for a in s["assets"]))
        source=next(a for s in open_row["sides"] for a in s["assets"] if a["type"]=="pick" and a.get("player_id"))
        del source["player_id"]
        with self.assertRaisesRegex(ValueError,"draft identity changed"):
            validate_grade_refresh(prior,fresh)

    def test_committed_receipts_and_first_trade_regression(self):
        archive=json.loads((ROOT/"data/trade_history.json").read_text())["trade_comps"]
        g=json.loads((ROOT/"data/trade_grades.json").read_text())
        # The archive updates more often than grades. Every grade must match a receipt;
        # fresh trades may be awaiting the weekly score refresh.
        self.assertTrue(set(g["grades"]) <= {t["league_season"]+":"+t["transaction_id"] for t in archive})
        self.assertGreaterEqual(len(g["grades"]),95)
        first=min(archive,key=lambda t:t["completed"])
        a=g["grades"][first["league_season"]+":"+first["transaction_id"]]
        self.assertEqual(a["trade_id"],"1111360850427785216")
        self.assertEqual(g["schema_version"],2)
        self.assertEqual([s["team_points"] for s in a["sides"]],[0,0])
        self.assertTrue(all(s["assets"][0]["team_status"]=="pick_moved" for s in a["sides"]))
        self.assertEqual([s["assets"][0]["overall"] for s in a["sides"]],[386,385])
        self.assertEqual([s["assets"][0]["name"] for s in a["sides"]],["Dontayvion Wicks","Carl Granderson"])
        if g["through"]=={"2024":18,"2025":18,"2026":14}:
            self.assertEqual([s["points"] for s in a["sides"]],[198.90,415.75])
            self.assertEqual(a["margin"],216.85)
            if len(g["grades"])==95:
                self.assertEqual(sum(t["status"]=="open_picks" for t in g["grades"].values()),35)
            rev=g["grades"]["2024:1114249640074932224"]
            self.assertEqual([s["team_points"] for s in rev["sides"]],[96.80,324.35])
            self.assertEqual([s["points"] for s in rev["sides"]],[923.20,453.95])
            self.assertNotEqual(rev["team_leaders"],rev["leaders"])

if __name__=="__main__":
    unittest.main()
