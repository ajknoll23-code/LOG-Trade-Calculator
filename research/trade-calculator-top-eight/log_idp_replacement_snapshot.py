"""LOG IDP replacement study, current snapshot only. Prints JSON; changes no values."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean, median
from log_2026_scoring_shadow import score_player, assert_settings

IDP = frozenset(("DL", "LB", "DB"))
ALIASES = {"DE":"DL","DT":"DL","CB":"DB","S":"DB","FS":"DB","SS":"DB","ILB":"LB","OLB":"LB"}
EXPECTED_SLOTS = Counter(DL=2, LB=2, DB=2, IDP_FLEX=2)

def read(path):
    return json.loads(path.read_text())

def slots(positions):
    found = Counter(p for p in positions if p in IDP or p == "IDP_FLEX")
    if found != EXPECTED_SLOTS:
        raise ValueError("Not the reviewed eight-slot LOG IDP lineup")
    return found

def owned(rosters):
    keys = set()
    if len(rosters) != 12:
        raise ValueError("Expected complete 12-team LOG roster snapshot")
    for r in rosters:
        roster_ids = set()
        for group in ("players", "reserve", "taxi", "starters"):
            roster_ids.update(str(k) for k in (r.get(group) or ()) if str(k) not in {"0", "None", ""})
        if keys & roster_ids:
            raise ValueError("Duplicate player ID in different fantasy rosters")
        keys |= roster_ids
    return keys

def eligible(player):
    listed = player.get("fantasy_positions") or [player.get("position")]
    return frozenset(ALIASES.get(p, p) for p in listed) & IDP

def defensive_snaps(row):
    snaps = row.get("def_snp")
    if isinstance(snaps, (int, float)) and not isinstance(snaps, bool) and 0 < snaps <= 150:
        return snaps
    return None

def candidates(players, excluded, weeks, settings, minimum_games=4, latest_required=True):
    for k, p in players.items():
        positions = eligible(p)
        if not positions or k in excluded or not p.get("active") or not p.get("team"):
            continue
        games = [(n, float(score_player(w[k], settings))) for w in weeks
                 if k in w and (n := defensive_snaps(w[k])) is not None]
        if len(games) < minimum_games or (latest_required and
                not any(k in w and defensive_snaps(w[k]) for w in weeks[-2:])):
            continue
        yield dict(id=k, name=p.get("full_name"), eligibility=sorted(positions),
                   primary=ALIASES.get(p.get("position"), p.get("position")),
                   defensive_games=len(games), points_per_active_game=round(mean(g[1] for g in games), 3),
                   snaps_per_active_game=round(mean(g[0] for g in games), 2))

def quantile(values, p):
    values = sorted(values)
    if not values:
        return None
    index = (len(values)-1) * p
    lo = int(index)
    hi = min(lo+1, len(values)-1)
    return round(values[lo] + (index-lo)*(values[hi]-values[lo]), 3)

def measure(root, first, last):
    cache = read(root / "log/data/players_cache.json")
    players = cache["players"]
    league = read(root / "inputs/log-league.json")
    pos = [p for p in league["roster_positions"] if p != "BN"]
    idp_slots = slots(pos)
    current = owned(read(root / "inputs/log-rosters-current.json"))
    settings = league["scoring_settings"]
    assert_settings(settings)
    weeks = [read(root / f"inputs/sleeper-week/{w}.json") for w in range(first, last+1)]
    summary = {}
    for w, stats in zip(range(first,last+1), weeks):
        for r in read(root / f"inputs/sleeper-matchups/{w}.json"):
            starters = r["starters"]
            if len(starters) != len(pos):
                raise ValueError("Starter receipt layout does not match LOG league slots")
            for k, slot in zip(starters, pos):
                if slot not in idp_slots or k not in stats or defensive_snaps(stats[k]) is None:
                    continue
                summary.setdefault(slot, []).append(float(score_player(stats[k], settings)))
    free = list(candidates(players, current, weeks, settings))
    broad = list(candidates(players, current, weeks, settings, minimum_games=3, latest_required=False))
    out = {}
    for p in sorted(idp_slots):
        def bucket(rows):
            matches = sorted((r for r in rows if p in r["eligibility"] or p == "IDP_FLEX"),
                            key=lambda r: (-r["points_per_active_game"], -r["snaps_per_active_game"], r["id"]))
            top = matches[:5]
            return dict(pool=len(matches), best_three_median_ppg=round(median(
                r["points_per_active_game"] for r in matches[:3]),3) if len(matches)>=3 else None,
                fifth_ppg=top[4]["points_per_active_game"] if len(top)==5 else None, top_five=top)
        values = summary.get(p, [])
        out[p] = dict(active_starter_receipts=len(values), starter_p25_ppg=quantile(values,.25),
                      starter_median_ppg=quantile(values,.5), waiver_strict=bucket(free), waiver_broad=bucket(broad),
                      waiver_workload=bucket([r for r in free if r["snaps_per_active_game"] >= 35]),
                      waiver_primary_workload=bucket([r for r in free if r["snaps_per_active_game"] >= 35
                           and (p == "IDP_FLEX" or r["primary"] == p)]))
    return dict(label="current snapshot only; descriptive, not a time-purged backtest",
                window=[first,last], players_cache_epoch=cache.get("_fetched_at"), teams=12,
                idp_slots_per_team=dict(idp_slots), owned_count=len(current),
                strict="4+ positive defensive-snap games and played defense in at least 1 of last 2 completed weeks",
                broad="3+ positive defensive-snap games, no late participation requirement",
                notes=["Additional sensitivities require 35 mean defensive snaps or both 35 snaps and primary-platform position.",
                       "Ownership, platform eligibility and NFL-team/active filters are current, not historical.",
                       "Unrostered does not mean immediate claim: current waiver/lock status was not encoded.",
                       "Dual-eligible players can appear in multiple per-position option lists; financing a whole lineup is not modeled.",
                       "The starter comparison conditions on playing defense and does not capture byes, injuries or empty slots.",
                       "No direct mapping from these PPG observations to trade premiums."], positions=out)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Audit root containing inputs/ and log/")
    parser.add_argument("--first", type=int, default=8)
    parser.add_argument("--last", type=int, default=14)
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= 14 or args.last-args.first < 3:
        parser.error("Use at least four completed 2026 weeks from audited weeks 1–14")
    print(json.dumps(measure(args.source, args.first, args.last), indent=2, allow_nan=False))

