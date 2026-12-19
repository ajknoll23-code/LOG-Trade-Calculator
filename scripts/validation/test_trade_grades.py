import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"/"sync"))
from build_trade_grades import make_pick_map, points_after, trade_grade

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
                      {("2026",1):(lambda pid:500,{"1"})},{},{"2026"})
        self.assertEqual(g["status"],"open_picks")
        self.assertEqual(g["sides"][0]["points"],5)
        self.assertIsNone(g["sides"][1]["assets"][0]["points"])
        t["completed"]=None
        self.assertEqual(trade_grade(t,{}, {},{},{},{"2026"})["status"],"incomplete")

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
        self.assertEqual([s["assets"][0]["overall"] for s in a["sides"]],[386,385])
        self.assertEqual([s["assets"][0]["name"] for s in a["sides"]],["Dontayvion Wicks","Carl Granderson"])
        if g["through"]=={"2024":18,"2025":18,"2026":14}:
            self.assertEqual([s["points"] for s in a["sides"]],[198.90,415.75])
            self.assertEqual(a["margin"],216.85)
            self.assertEqual(sum(t["status"]=="open_picks" for t in g["grades"].values()),35)

if __name__=="__main__":
    unittest.main()
