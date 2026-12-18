#!/usr/bin/env python3
"""Read-only, strictly prospective LOG 1-player/1-pick calibration diagnostic."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from statistics import median


def utc(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.astimezone(timezone.utc) if result.tzinfo else None
    except ValueError:
        return None


def positive_fv(asset):
    value = asset.get("fv")
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def eligible(row):
    if not row.get("eligible_for_numeric_package_research"):
        return None
    traded, captured = utc(row.get("created_at_utc")), utc((row.get("pretrade_snapshot") or {}).get("captured_at_utc"))
    if not traded or not captured or captured >= traded:
        return None
    sides = row.get("sides") or []
    if len(sides) != 2 or any(x.get("unresolved_assets") or len(x.get("received_assets") or []) != 1 for x in sides):
        return None
    assets = [side["received_assets"][0] for side in sides]
    if sorted(a.get("type", "") for a in assets) != ["pick", "player"] or not all(positive_fv(a) for a in assets):
        return None
    player = next(a for a in assets if a["type"] == "player")
    pick = next(a for a in assets if a["type"] == "pick")
    day = traded.date().isoformat()
    ratio = player["fv"] / pick["fv"]
    return dict(day=day, player=player.get("name"), position=player.get("pos"), player_fv=player["fv"],
                pick_fv=pick["fv"], pick_year=pick.get("season"), pick_round=pick.get("round"),
                pick_tier=pick.get("tier"), pick_tier_source=pick.get("tier_source"), ratio=ratio,
                log_ratio=math.log(ratio))


def audit(ledger):
    rows = [y for row in ledger["trades"].values() if (y := eligible(row)) is not None]
    hist, tested = [], []
    for day in sorted({y["day"] for y in rows}):
        day_rows = [y for y in rows if y["day"] == day]
        if hist:
            offset = median(hist)
            for r in day_rows:
                tested.append(dict(day=day, prior_count=len(hist), player=r["player"],
                                   no_recalibration_error=abs(r["log_ratio"]),
                                   prior_scalar_error=abs(r["log_ratio"] - offset)))
        hist.extend(r["log_ratio"] for r in day_rows)
    return dict(ledger_counts=ledger.get("counts"), direct_matches=len(rows),
                pick_tier_source_counts=dict(Counter(r["pick_tier_source"] or "missing" for r in rows)),
                rows=sorted(rows, key=lambda r: r["day"]), date_ordered_tests=tested,
                out_of_sample_wins=sum(r["prior_scalar_error"] < r["no_recalibration_error"] for r in tested),
                decision="research_only_no_repricing",
                note="An accepted deal is not proof of equal fair value. Earlier dates only. Never replace a historical fallback with today's locked tier.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ledger", type=Path)
    args = ap.parse_args()
    print(json.dumps(audit(json.loads(args.ledger.read_text())), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
