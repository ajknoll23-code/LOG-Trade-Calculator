"""Read-only Sleeper snapshot; no valuation or publication mutations."""
import json, time, statistics, math
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen, Request
from collections import defaultdict

IDS = {2024:"1050962800828358656",2025:"1203490193437360128",2026:"1326679131051532288"}
BASE = "https://api.sleeper.app/v1/"
OUT = Path("newsletter-output")
sources = {}
def get(path):
    for attempt in range(3):
        try:
            with urlopen(Request(BASE+path, headers={"User-Agent":"LOG-newsletter/1.0"}), timeout=30) as response:
                data=json.load(response)
            if data is None: raise ValueError("null response")
            sources[path]=datetime.now(timezone.utc).isoformat()
            return data
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)
def require(ok, message):
    if not ok: raise ValueError(message)
def partition_matchups(rows, ids, *, allow_unassigned=False):
    """Keep all 12 rows; distinguish official pairs from unassigned playoff rows.

    Regular-season historical results still require six complete pairs. Only
    a null matchup_id after the league's playoff start can be unassigned.
    A non-null incomplete or oversized group is an inconsistent feed, not a
    bye; never fabricate an opponent from it.
    """
    groups=defaultdict(list)
    unassigned=[]
    require(isinstance(rows,list) and len(rows)==12, "Expected 12 matchup rows")
    require({r["roster_id"] for r in rows}==ids, "Roster coverage mismatch")
    for r in rows:
        mid=r.get("matchup_id")
        if mid is None:
            require(allow_unassigned,"Missing matchup ID")
            unassigned.append(r)
        else:
            groups[mid].append(r)
    require(all(len(g)==2 for g in groups.values()),"Expected complete pairs")
    require(2*len(groups)+len(unassigned)==12,"Incomplete roster accounting")
    if not allow_unassigned:
        require(len(groups)==6,"Expected six pairs")
    return list(groups.values()),unassigned

def pairs(rows, ids):
    """Strict regular-season wrapper for historical results."""
    return partition_matchups(rows,ids)[0]

def score(r):
    p=r.get("points")
    require(isinstance(p,(int,float)) and math.isfinite(p),"Missing score")
    return p
def main():
    state=get("state/nfl")
    year=int(state["season"]); week=int(state["week"])
    require(year in IDS and state.get("season_type")=="regular","Unsupported season")
    require(1<=week<=18,"Invalid week")
    seasons={}; history=[]; transactions=[]
    for y,lid in IDS.items():
        if y>year: continue
        prefix="league/"+lid
        league=get(prefix)
        require(int(league["season"])==y and league["total_rosters"]==12,"League mismatch")
        rosters=get(prefix+"/rosters"); users=get(prefix+"/users")
        ids={r["roster_id"] for r in rosters}
        owners={u["user_id"]:u for u in users}
        require(len(rosters)==len(ids)==12,"Invalid rosters")
        if y==year:
            require(all(r.get("owner_id") in owners for r in rosters),f"Unmapped current owner in {y}")
        if y==year:
            require(len({r["owner_id"] for r in rosters})==12,"Duplicate current owner")
        byid={r["roster_id"]:r for r in rosters}
        names={i:owners.get(r.get("owner_id"),{}).get("metadata",{}).get("team_name") or owners.get(r.get("owner_id"),{}).get("display_name") for i,r in byid.items()}
        end=int(league["settings"].get("playoff_week_start",15))-1
        require(1<=end<=18,"Invalid regular season boundary")
        last=min(week-1,end) if y==year else end
        games=[]
        for w in range(1,last+1):
            rows=get(prefix+"/matchups/"+str(w))
            grouped=pairs(rows,ids)
            median=statistics.median(score(r) for r in rows)
            for a,b in grouped:
                game={"season":y,"week":w,"owners":[byid[a["roster_id"]].get("owner_id"),byid[b["roster_id"]].get("owner_id")],"roster_ids":[a["roster_id"],b["roster_id"]],"scores":[score(a),score(b)],"median":median,"rows":[a,b]}
                games.append(game); history.append(game)
        seasons[y]={"league":league,"rosters":rosters,"users":users,"names":names,"games":games}
        if y==year:
            current,current_unassigned=partition_matchups(
                get(prefix+"/matchups/"+str(week)),ids,allow_unassigned=week>end)
            current_regular_season_end=end
            for w in range(max(1,week-2),week+1):
                tx=get(prefix+"/transactions/"+str(w))
                require(isinstance(tx,list),"Invalid transactions")
                transactions.extend(t for t in tx if t.get("status")=="complete")
    s=seasons[year]; rosters=s["rosters"]; byid={r["roster_id"]:r for r in rosters}
    standings=[]
    for r in rosters:
        i=r["roster_id"]; settings=r["settings"]; form=[]; h=[0,0,0]; m=[0,0,0]
        for g in s["games"]:
            if i not in g["roster_ids"]: continue
            j=g["roster_ids"].index(i); p=g["scores"][j]; q=g["scores"][1-j]
            h[0 if p>q else 1 if p<q else 2]+=1
            med=g["median"]; m[0 if p>med else 1 if p<med else 2]+=1
            form.append({"week":g["week"],"points":p,"opponent_points":q})
        def decimal(key):
            return settings[key]+settings.get(key+"_decimal",0)/100 if key in settings else None
        standings.append({"roster_id":i,"team":s["names"][i],"sleeper_record":{k:settings.get(k) for k in ("wins","losses","ties")},"h2h_wlt":h,"median_wlt":m,"points_for":decimal("fpts"),"max_points_for":decimal("ppts"),"last_three":form[-3:]})
    matchups=[]
    for a,b in current:
        ia,ib=a["roster_id"],b["roster_id"]; oa,ob=byid[ia]["owner_id"],byid[ib]["owner_id"]
        series=[0,0,0]; meetings=[]
        for g in history:
            if None in g["owners"] or set(g["owners"])!={oa,ob}: continue
            j=g["owners"].index(oa); p,q=g["scores"][j],g["scores"][1-j]
            series[0 if p>q else 1 if p<q else 2]+=1
            meetings.append({"season":g["season"],"week":g["week"],"scores":[p,q]})
        matchups.append({"teams":[s["names"][ia],s["names"][ib]],"roster_ids":[ia,ib],"lineups":[a,b],"historical_regular_season_wlt":series,"meetings":meetings,"projection":None})
    unassigned=[{"team":s["names"][r["roster_id"]],"roster_id":r["roster_id"],
                 "lineup":r,"status":"no Sleeper-assigned matchup; bye not confirmed"}
                for r in current_unassigned]
    owned=sorted({str(p) for r in rosters for key in ("players","reserve","taxi") for p in (r.get(key) or [])})
    payload={"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),"season":year,"week":week,"sources":sources,"standings":standings,"matchups":matchups,"unassigned_teams":unassigned,"regular_season_end":current_regular_season_end,
             "current_matchup_status":("no assigned matchups yet" if not matchups else "partial assigned playoff matchups" if unassigned else "all assigned"),"transactions":transactions,"owned_player_ids":owned,"rosters":rosters,"users":s["users"],"league":s["league"],"previous_results":s["games"],"historical_identity_method":"Sleeper owner ID at snapshot, regular season only; ownership changes not linked; missing owners excluded from series", "historical_unmapped_rosters":{str(y):[r["roster_id"] for r in v["rosters"] if r.get("owner_id") not in {u["user_id"] for u in v["users"]}] for y,v in seasons.items()},"limitations":["Consensus projections, ranked free agents, NFL news, and award calculations not integrated; do not infer them.","Historical regular season only; prior playoff games excluded.","Scores for prior weeks assumed completed based on NFL week; stat corrections may follow."],"core_validation":"passed","publication_ready":False}
    (OUT/"snapshot.json").write_text(json.dumps(payload,indent=2,allow_nan=False))
    print(f"Validated {len(matchups)} matchups and {len(unassigned)} explicitly unassigned teams for {year} week {week}")
if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    try:
        main()
    except Exception as exc:
        (OUT/"validation-error.json").write_text(json.dumps({"error":str(exc),"sources":sources,"publication_ready":False},indent=2))
        raise
