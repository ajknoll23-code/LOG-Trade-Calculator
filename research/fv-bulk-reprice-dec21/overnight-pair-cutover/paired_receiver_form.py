"""Freeze two exact 2026 receivers at W14; audit relative usage and scoring."""
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import mean
import hashlib
import json
import sys

P = Path(__file__).resolve().parent
SRC = P.parent / "overnight-prior-retirement" / "PROVISIONAL_CASES_DEC21.json"
DATA = json.loads(SRC.read_text())
assert DATA["cut"] == 14
IDS = ["13285", "13333"]
players = {r["case"]["id"]: r for r in DATA["players"]}
assert [players[x]["case"]["key"] for x in IDS] == ["malachi fields", "deion burks"]
assert all(players[x]["case"]["pos"] == "WR" for x in IDS)
dec = lambda x: Decimal(str(x))
values = lambda x: float(round(x, 6))

def checked(x):
    rows = players[x]["games_before_cutoff"]
    assert len({g["week"] for g in rows}) == len(rows)
    assert all(1 <= g["week"] <= 14 and g["snaps"] > 0 for g in rows)
    return {g["week"]: g for g in rows}

a, b = map(checked, IDS)
weeks = sorted(set(a) & set(b))
deltas = {w: dec(a[w]["points"]) - dec(b[w]["points"]) for w in weeks}
no_td = {w: deltas[w] - 6*(dec(a[w]["rec_td"]) - dec(b[w]["rec_td"])) for w in weeks}

def weighted(series, half_life):
    ws = {w: 0.5**((14-w)/half_life) for w in series}
    return values(sum(float(series[k])*w for k,w in ws.items())/sum(ws.values()))

def tail(series, drop):
    return values(min(mean(series[w] for w in weeks if w not in remove)
        for remove in combinations(weeks, drop)))

def receipt(row):
    aligned = [row[w] for w in weeks]
    report = {"active_games":len(row),"matched_snaps": sum(x["snaps"] for x in aligned),
              "matched_targets":sum(x["targets"] for x in aligned)}
    report["targets_per_100_offensive_snaps"] = values(100*report["matched_targets"]/report["matched_snaps"])
    report["matched_ppg"] = values(mean(dec(x["points"]) for x in aligned))
    report["matched_snap_pct_mean"] = values(mean(dec(x["snap_pct"]) for x in aligned))
    for bound in (8, 12):
        tail_rows = [row[w] for w in weeks if w >= bound]
        report[f"w{bound}_onward"] = {
            "n": len(tail_rows), "ppg": values(mean(dec(x["points"]) for x in tail_rows)),
            "snap_pct_mean": values(mean(dec(x["snap_pct"]) for x in tail_rows)),
        }
    return report

payload = {
    "cut": "2026 W14",
    "source_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
    "omission_rule": "Use only same numbered weeks with exact observed offensive snaps for both. Do not infer missing or zero for unmatched weeks.",
    "n":len(weeks), "unmatched_fields": sorted(set(a)-set(b)), "unmatched_burks": sorted(set(b)-set(a)),
    "points_diff_by_week": {w: values(deltas[w]) for w in weeks},
    "head_to_head_if_same_nfl_game": [w for w in weeks if a[w]["game"] == b[w]["game"]],
    "fields_win_tie_loss": [sum(x>0 for x in deltas.values()),sum(x==0 for x in deltas.values()),sum(x<0 for x in deltas.values())],
    "ppg_edge":values(mean(deltas.values())),
    "no_receiving_td_ppg_edge":values(mean(no_td.values())),
    "remove_any_two_worst_case_ppg_edge":tail(deltas,2),
    "remove_any_two_worst_case_no_receiving_td_ppg_edge":tail(no_td,2),
    "recent_weighted_edges": {k:{"raw":weighted(deltas,k),"without_receiving_td":weighted(no_td,k)} for k in (2,3,5,8)},
    "exact_id_summary":dict(zip(IDS,(receipt(a),receipt(b)))),
    "claim": "Descriptive directional evidence only; correlated team/player weeks, schedule, QB and health confounding are not controlled. No probability, price level or job persistence claim."
}
assert payload["n"] >= 8 and sum(payload["fields_win_tie_loss"])==payload["n"]
assert payload["head_to_head_if_same_nfl_game"] == [12]
assert abs(payload["ppg_edge"]-(payload["exact_id_summary"][IDS[0]]["matched_ppg"]-payload["exact_id_summary"][IDS[1]]["matched_ppg"])) <= 2e-6
Path(sys.argv[1]).write_text(json.dumps(payload, indent=2)+"\n")
