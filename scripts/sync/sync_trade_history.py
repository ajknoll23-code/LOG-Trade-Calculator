#!/usr/bin/env python3
"""
Walks the league's dynasty history (via previous_league_id) back as far as
it goes, and pulls completed trades from every available transaction week.
The legacy pick-trade list is preserved for existing research consumers.
Trade comps additionally retains player-only receipts and completion dates.

Each season's scoring_settings and roster_positions get recorded alongside
its trades, since this league's IDP scoring and starting-lineup size have
both changed across seasons (see README note below) — a trade from a season
with different scarcity/scoring isn't directly comparable to one from today
without that context.
"""
import json
import os
import time
import urllib.request
import urllib.error

BASE = "https://api.sleeper.app/v1"
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS_DIR)
DATA_DIR = os.path.join(ROOT, "data")
CONFIG_PATH = os.path.join(ROOT, "config.json")

MAX_WEEK = 18

def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)

def fetch_json(url, retries=3, backoff=2, allow_404=False):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "loyal-dynasty-sync/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if allow_404 and e.code == 404:
                return None
            last_err = e
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
        if attempt < retries - 1:
            time.sleep(backoff * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}")

def walk_season_chain(start_league_id):
    seasons = []
    league_id = start_league_id
    seen = set()
    while league_id and league_id not in seen:
        seen.add(league_id)
        info = fetch_json(f"{BASE}/league/{league_id}")
        seasons.append((league_id, info))
        league_id = info.get("previous_league_id")
    seasons.reverse()
    return seasons

def load_players_cache():
    path = os.path.join(DATA_DIR, "players_cache.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path) as f:
            return json.load(f).get("players", {})
    except (json.JSONDecodeError, OSError):
        return {}

def resolve_player_name(pid, players_pool):
    p = players_pool.get(pid)
    if not p:
        if pid and pid.isalpha() and len(pid) <= 3:
            return f"{pid} DEF"
        return f"Unknown ({pid})"
    name = (f"{p.get('first_name','')} {p.get('last_name','')}").strip()
    return name or p.get("full_name") or f"Player {pid}"

def pull_season_trades(league_id, season, players_pool, owner_map):
    trades = []
    seen_ids = set()
    for week in range(1, MAX_WEEK + 1):
        txns = fetch_json(f"{BASE}/league/{league_id}/transactions/{week}", allow_404=True)
        if not txns:
            continue
        for t in txns:
            if t.get("type") != "trade" or t.get("status") != "complete":
                continue
            tid = t.get("transaction_id")
            if not isinstance(tid, str) or not tid.isdecimal():
                raise ValueError(f"Missing Sleeper transaction ID for {season} week {week}")
            if tid in seen_ids:
                continue
            seen_ids.add(tid)
            picks = t.get("draft_picks") or []
            budgets = t.get("waiver_budget") or []

            adds = t.get("adds") or {}
            roster_ids = t.get("roster_ids") or []
            players_by_roster = {rid: [] for rid in roster_ids}
            for pid, rid in adds.items():
                if rid in players_by_roster:
                    players_by_roster[rid].append({
                        "player_id": pid,
                        "name": resolve_player_name(pid, players_pool),
                    })

            picks_by_roster = {rid: [] for rid in roster_ids}
            for pk in picks:
                receiving_roster = pk.get("owner_id")
                if receiving_roster in picks_by_roster:
                    picks_by_roster[receiving_roster].append({
                        "season": pk.get("season"),
                        "round": pk.get("round"),
                        "original_roster_id": pk.get("roster_id"),
                    })

            trades.append({
                "transaction_id": tid,
                "league_season": season,
                "week": week,
                "created": t.get("created"),
                "completed": t.get("status_updated"),
                "received_faab": [
                    {"roster_id": b.get("receiver"), "amount": b.get("amount")}
                    for b in budgets
                ],
                "has_draft_picks": bool(picks),
                "sides": [
                    {
                        "roster_id": rid,
                        "team_name": owner_map.get(rid, {}).get("team_name"),
                        "received_players": players_by_roster.get(rid, []),
                        "received_picks": picks_by_roster.get(rid, []),
                    }
                    for rid in roster_ids
                ],
            })
    return trades

def build_owner_map(league_id):
    users = fetch_json(f"{BASE}/league/{league_id}/users")
    rosters = fetch_json(f"{BASE}/league/{league_id}/rosters")
    user_by_id = {u["user_id"]: u for u in users}
    owner_map = {}
    for r in rosters:
        u = user_by_id.get(r.get("owner_id"), {})
        owner_map[r["roster_id"]] = {
            "owner_username": u.get("display_name"),
            "team_name": (u.get("metadata") or {}).get("team_name") or u.get("display_name"),
        }
    return owner_map

def team_labels(owner_map):
    """Season-specific public team labels; no owner IDs or contact metadata."""
    return {
        str(rid): row["team_name"].strip()
        for rid, row in owner_map.items()
        if isinstance(rid, int) and 1 <= rid <= 100 and
        isinstance(row.get("team_name"), str) and 0 < len(row["team_name"].strip()) <= 120
    }


def build_archive(seasons, trades, synced_at=None, team_labels_by_season=None):
    legacy_fields = ("transaction_id", "league_season", "week", "created", "sides")
    comps = []
    for trade in trades:
        comps.append({
            "transaction_id": trade["transaction_id"],
            "league_season": trade["league_season"],
            "week": trade["week"],
            "completed": trade["completed"],
            "created": trade["created"],
            "sides": [
                {
                    "roster_id": side["roster_id"],
                    "received_players": side["received_players"],
                    "received_picks": side["received_picks"],
                    "received_faab": [
                        b["amount"] for b in trade["received_faab"]
                        if b["roster_id"] == side["roster_id"]
                    ],
                }
                for side in trade["sides"]
            ],
        })
    return {
        "synced_at": time.time() if synced_at is None else synced_at,
        "seasons": seasons,
        "trades_with_picks": [
            {key: trade[key] for key in legacy_fields}
            for trade in trades if trade["has_draft_picks"]
        ],
        "trade_comps": comps,
        "team_labels_by_season": team_labels_by_season or {},
        "note": ("Scoring settings and roster_positions differ across seasons — "
                 "see the 'seasons' array for each trade's league_season before "
                 "comparing pick values across years."),
    }


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    config = load_config()
    players_pool = load_players_cache()

    print("Walking season history chain...")
    seasons = walk_season_chain(config["league_id"])
    print(f"Found {len(seasons)} season(s): " +
          ", ".join(f"{info.get('season')} ({lid})" for lid, info in seasons))

    all_trades = []
    season_meta = []
    try:
        with open(os.path.join(DATA_DIR, "trade_history.json")) as f:
            old_labels = json.load(f).get("team_labels_by_season", {})
    except (OSError, ValueError, AttributeError):
        old_labels = {}
    labels_by_season = {}
    for league_id, info in seasons:
        season = info.get("season")
        print(f"Pulling trades for {season} ({league_id})...")
        owner_map = build_owner_map(league_id)
        # Sleeper can remove a historical league profile after a manager leaves.
        # Keep its already verified archived name if the current season record is blank.
        prior = old_labels.get(season, {}) if isinstance(old_labels, dict) else {}
        saved = {key: value.strip() for key, value in prior.items()
                 if key.isdecimal() and 1 <= int(key) <= 100 and isinstance(value, str)
                 and 0 < len(value.strip()) <= 120} if isinstance(prior, dict) else {}
        labels_by_season[season] = {**saved, **team_labels(owner_map)}
        trades = pull_season_trades(league_id, season, players_pool, owner_map)
        print(f"  {len(trades)} completed trade(s) found")
        all_trades.extend(trades)
        season_meta.append({
            "season": season,
            "league_id": league_id,
            "scoring_settings": info.get("scoring_settings"),
            "roster_positions": info.get("roster_positions"),
        })

    output = build_archive(season_meta, all_trades, team_labels_by_season=labels_by_season)

    with open(os.path.join(DATA_DIR, "trade_history.json"), "w") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote trade_history.json — {len(all_trades)} total completed trades "
          f"across {len(seasons)} season(s).")

if __name__ == "__main__":
    main()
