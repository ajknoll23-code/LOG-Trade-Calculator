#!/usr/bin/env python3
"""Read-only retrospective LOG production by received asset. Never compute FV."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import io
import json
import math
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

BASE = "https://api.sleeper.app/v1"
DETAIL = "https://api.sleeper.com/stats/nfl"
SCHEDULE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[2]
ALIASES = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}

def team(value):
    return ALIASES.get(value, value)

def fetch(url, cache, name, is_json=True):
    path = cache / name if cache else None
    if path and path.exists():
        return json.loads(path.read_text()) if is_json else path.read_text()
    for i in range(3):
        try:
            data = subprocess.check_output(
                ["curl", "-fgsSL", "--retry", "1", "--max-time", "20", url], stderr=subprocess.PIPE)
            text = data.decode()
            out = json.loads(text) if is_json else text
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            return out
        except (ValueError, OSError, subprocess.CalledProcessError) as e:
            if i == 2:
                raise RuntimeError(f"Source unavailable: {url}") from e
            time.sleep(i+1)

def use_weeks(schedule, seasons, now_ms):
    """Only complete NFL regular-season weeks, never a partial current week."""
    by_week = defaultdict(list)
    for r in csv.DictReader(io.StringIO(schedule)):
        y = r["season"]
        if y not in seasons or r["game_type"] != "REG":
            continue
        wk = int(r["week"])
        tip = int(datetime.fromisoformat(r["gameday"]+"T"+r["gametime"]).replace(tzinfo=ET).timestamp()*1000)
        by_week[y,wk].append((tip, team(r["home_team"]), team(r["away_team"]),
                               bool(r["home_score"] and r["away_score"])))
    out = {}
    for y in sorted(seasons):
        for w in range(1,19):
            games = by_week.get((y,w))
            if not games:
                raise ValueError(f"Missing NFL schedule {y} W{w}")
            if not all(x[-1] and x[0]+5*3600000<=now_ms for x in games):
                break
            teams = {}
            for start, home, away, _ in games:
                if home==away or home in teams or away in teams:
                    raise ValueError(f"Duplicate NFL game {y} W{w}")
                teams[home]=(start,away)
                teams[away]=(start,home)
            out[y,w]={"min":min(t[0] for t in games),"max":max(t[0] for t in games),"teams":teams}
        if not any(k[0]==y for k in out) and y<max(seasons):
            raise ValueError(f"No completed historical NFL week for {y}")
    return out

def make_pick_map(season, draft, rosters, picks, moves):
    """Independently check origin-slot identity against every eventual selection owner."""
    n = draft["settings"]["teams"]; rounds = draft["settings"]["rounds"]
    slots = set(range(1,n+1))
    if n!=12 or len(picks)!=n*rounds or {r["roster_id"] for r in rosters}!=slots:
        raise ValueError(f"Incomplete {season} draft/rosters")
    if set(draft["draft_order"].values())!=slots:
        raise ValueError(f"Incomplete {season} draft order")
    owners = {r["owner_id"]:r["roster_id"] for r in rosters if r["owner_id"]}
    known = {slot:owners[user] for user,slot in draft["draft_order"].items() if user in owners}
    final = {}
    for row in moves:
        key=(row["round"],row["roster_id"])
        val=row["owner_id"]
        if key in final or not 1<=key[0]<=rounds or key[1] not in slots or val not in slots:
            raise ValueError(f"Conflicting {season} draft custody")
        final[key]=val
    actual = {}
    for p in picks:
        key=(p["round"],p["draft_slot"])
        if key in actual or not 1<=key[0]<=rounds or key[1] not in slots or p["roster_id"] not in slots:
            raise ValueError(f"Conflicting {season} draft results")
        actual[key]=p
    candidates={slot:[origin for origin in slots if
                     (slot not in known or known[slot]==origin) and
                     all(actual[r,slot]["roster_id"]==final.get((r,origin),origin) for r in range(1,rounds+1))]
                for slot in slots}
    solutions=[]
    def assign(mapping, unused):
        if len(solutions)>1:return
        if not unused:
            solutions.append(mapping.copy());return
        slot=min(slots-mapping.keys(),key=lambda key:len(set(candidates[key])&unused))
        for origin in sorted(set(candidates[slot])&unused):
            mapping[slot]=origin
            assign(mapping,unused-{origin})
            mapping.pop(slot)
    assign({},slots)
    if len(solutions)!=1:
        raise ValueError(f"Ambiguous {season} original draft slots")
    mapping=solutions[0]
    out={}
    for (rnd,slot),p in actual.items():
        name=" ".join(p["metadata"].get(k,"") for k in ("first_name","last_name")).strip()
        if not name or not p.get("player_id"):
            raise ValueError(f"Missing {season} draftee")
        out[season,rnd,mapping[slot]]={
            "player_id":p["player_id"],"name":name,"overall":p["pick_no"],
            "drafted_by":p["roster_id"],"draft_type":"startup" if draft["settings"]["player_type"]==0 else "rookie",
            "draft_done":draft["last_picked"]
        }
    return out

def point_rows(raw, matchups, weights):
    if not isinstance(raw,dict) or len(raw)<300 or not isinstance(matchups,list) or len(matchups)!=12:
        raise ValueError("Incomplete weekly score receipt")
    official=defaultdict(set)
    for r in matchups:
        for pid,v in (r.get("players_points") or {}).items():
            if isinstance(v,(int,float)) and math.isfinite(v):
                official[pid].add(round(v*100))
    if len(official)<250:
        raise ValueError("Sleeper matchup score coverage unexpectedly low")
    def cents(pid):
        vals=official.get(pid,set())
        if len(vals)==1:
            return next(iter(vals))
        row=raw.get(pid,{})
        return round(100*sum(weights.get(k,0)*v for k,v in row.items()
                             if type(v) in (int,float) and math.isfinite(v)))
    return cents, set(raw)|set(official)

def partial_kickoffs(rows, week, season, number):
    if not isinstance(rows,list) or len(rows)<300:
        raise ValueError("Incomplete detailed NFL stat receipt")
    out={}
    for r in rows:
        if r.get("season")!=season or r.get("week")!=number or r.get("season_type")!="regular":
            raise ValueError("Detailed NFL stat receipt is for the wrong week")
        pid=r.get("player_id")
        g=week["teams"].get(team(r.get("team")))
        if g and r.get("game_id") and g[1]==team(r.get("opponent")):
            if pid in out and out[pid]!=g[0]:
                raise ValueError("Conflicting same-week player kickoff")
            out[pid]=g[0]
    return out

def points_after(pid, cutoff, weeks, receipts, kickoffs):
    cents, omitted = 0, 0
    for key,w in weeks.items():
        if cutoff>=w["max"]:
            continue
        points, present=receipts[key]
        if pid not in present:
            continue   # no recorded production in a complete league + NFL week receipt
        p=points(pid)
        if not p:
            continue
        if cutoff<w["min"]:
            cents+=p
        else:
            start=kickoffs.get(key,{}).get(pid)
            if start is None:
                omitted+=1
            elif start>cutoff:
                cents+=p
    return cents,omitted

def trade_grade(trade, picks, weeks, receipts, kickoffs, played_drafts):
    when=trade.get("completed")
    submitted=trade.get("created")
    legitimate=isinstance(when,int) and isinstance(submitted,int) and when>=submitted>0
    def score_asset(data, cutoff):
        if not legitimate:
            return {**data,"points":None,"status":"unverified_time"}
        cents,miss=points_after(str(data["player_id"]),cutoff,weeks,receipts,kickoffs)
        return {**data,"points":cents/100,"status":"incomplete" if miss else "scored","unplaced_games":miss}
    sides=[]
    for s in trade["sides"]:
        assets=[]
        for p in s["received_players"]:
            assets.append(score_asset({"type":"player","player_id":p["player_id"],"name":p["name"]}, when))
        for p in s["received_picks"]:
            key=(str(p["season"]),p["round"],p["original_roster_id"])
            entry={"type":"pick","season":key[0],"round":key[1],"original_roster_id":key[2]}
            d=picks.get(key)
            if not d:
                status="unverified_pick" if key[0] in played_drafts else "pending_pick"
                assets.append({**entry,"points":None,"status":status})
            elif legitimate and when>d["draft_done"]:
                assets.append({**entry,"points":None,"status":"unverified_pick"})
            else:
                assets.append(score_asset({**entry,**{k:v for k,v in d.items() if k!="draft_done"}},
                                          max(when or 0,d["draft_done"])))
        if s["received_faab"]:
            assets.append({"type":"faab","status":"not_scored","amount":sum(s["received_faab"]),"points":None})
        identities=[str(a["player_id"]) for a in assets if a.get("player_id")]
        if len(set(identities))!=len(identities):
            raise ValueError(f"Same player twice on a trade side: {trade['transaction_id']}")
        sides.append({"roster_id":s["roster_id"],"points":round(sum(a["points"] or 0 for a in assets),2),
                      "assets":assets})
    states={a["status"] for s in sides for a in s["assets"]}
    status="incomplete" if states-{"scored","pending_pick","not_scored"} else (
        "open_picks" if "pending_pick" in states else "graded")
    margin=None; leaders=[]
    if legitimate and sides:
        leading=max(s["points"] for s in sides); leaders=[s["roster_id"] for s in sides if s["points"]==leading]
        margin=round(leading-sorted((s["points"] for s in sides),reverse=True)[1],2)
    return {"trade_id":trade["transaction_id"],"season":trade["league_season"],
            "status":status,"margin":margin,"leaders":leaders,"sides":sides}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache-dir",type=Path,help="Optional immutable source receipts for local replay")
    p.add_argument("--output",type=Path,default=ROOT/"data/trade_grades.json")
    args=p.parse_args()
    c=args.cache_dir
    archive=json.loads((ROOT/"data/trade_history.json").read_text())
    seasons={s["season"]:s for s in archive["seasons"]}
    now=int(datetime.now(timezone.utc).timestamp()*1000)
    weeks=use_weeks(fetch(SCHEDULE,c,"schedule",False),seasons,now)
    pick_index={}; drafted=set()
    for y,s in sorted(seasons.items()):
        lid=s["league_id"]
        ds=fetch(f"{BASE}/league/{lid}/drafts",c,"draft"+y[-2:])
        done=[d for d in ds if d["status"]=="complete" and d["season"]==y]
        if not done:
            continue
        if len(done)!=1:raise ValueError(f"Unverified primary LOG draft for {y}")
        d=done[0]; did=d["draft_id"]
        pick_index.update(make_pick_map(y,d,fetch(f"{BASE}/league/{lid}/rosters",c,"rosters-"+y),
            fetch(f"{BASE}/draft/{did}/picks",c,"picks-"+y),
            fetch(f"{BASE}/draft/{did}/traded_picks",c,"draft-trades-"+y)))
        drafted.add(y)
    trade_ms=[t["completed"] for t in archive["trade_comps"] if isinstance(t.get("completed"),int)]
    needs_partial={k for k,w in weeks.items() if any(w["min"]<=ts<w["max"] for ts in trade_ms)}
    def load_week(key):
        y,n=key; lid=seasons[y]["league_id"]
        raw=fetch(f"{BASE}/stats/nfl/regular/{y}/{n}",c,f"raw-{y}-{n}")
        mu=fetch(f"{BASE}/league/{lid}/matchups/{n}",c,f"mu-{y}-{n}")
        rec=point_rows(raw,mu,seasons[y]["scoring_settings"])
        ko={}
        if key in needs_partial:
            try:
                rows=fetch(f"{DETAIL}/{y}/{n}?season_type=regular",c,f"detail-{y}-{n}")
                ko=partial_kickoffs(rows,weeks[key],y,n)
            except (RuntimeError,ValueError) as e:
                print(f"Unavailable same-week kickoffs {y} W{n}: {e}",flush=True)
        return key,rec,ko
    receipts={};kickoffs={}
    with ThreadPoolExecutor(8) as pool:
        for k,points,ko in pool.map(load_week, weeks):
            receipts[k]=points
            if ko:kickoffs[k]=ko
    grades={f"{t['league_season']}:{t['transaction_id']}":trade_grade(t,pick_index,weeks,receipts,kickoffs,drafted)
            for t in archive["trade_comps"]}
    out={"schema_version":1,"generated_at":now,
         "through":{y:max((n for yr,n in weeks if yr==y),default=0) for y in sorted(seasons)},
         "grades":grades}
    if len(grades)!=len(archive["trade_comps"]):
        raise ValueError("Duplicate transaction ID in archive")
    if args.output.exists():
        prior=json.loads(args.output.read_text())
        for y,w in prior.get("through",{}).items():
            if out["through"].get(y,0)<w:
                raise ValueError(f"Completed games regressed for {y}")
        for key,row in prior.get("grades",{}).items():
            if key not in grades or (row["status"]!="incomplete" and grades[key]["status"]=="incomplete"):
                raise ValueError(f"Verified historical grade regressed: {key}")
        if all(prior.get(k)==out[k] for k in ("schema_version","through","grades")):
            print("Trade grades unchanged.")
            return
    contents=json.dumps(out,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n"
    temp=args.output.with_suffix(".tmp")
    temp.write_text(contents,encoding="utf-8")
    temp.replace(args.output)
    from collections import Counter
    print(f"{len(grades)} grades; {dict(Counter(g['status'] for g in grades.values()))}; through {out['through']}")

if __name__=="__main__":
    main()
