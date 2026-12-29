import json, statistics, math
from pathlib import Path
from collections import defaultdict
out=Path("newsletter-output")
s=json.loads((out/"snapshot.json").read_text())
assert s["core_validation"]=="passed"
slots=[p for p in s["league"]["roster_positions"] if p not in ("BN","IR","TAXI")]
defense={"DL","LB","DB","IDP_FLEX","DE","DT","CB","S","EDGE"}
teams={r["roster_id"]:r for r in s["standings"]}
totals=defaultdict(lambda:[0.,0.,0.])
weekly=defaultdict(list)
player_totals=defaultdict(float)
for g in s["previous_results"]:
    for r in g["rows"]:
        i=r["roster_id"]; pts=r.get("starters_points"); starters=r.get("starters")
        if not isinstance(pts,list) or not isinstance(starters,list) or len(pts)!=len(slots) or len(starters)!=len(slots) or any(not isinstance(p,(int,float)) or not math.isfinite(p) for p in pts):
            raise ValueError(f"Invalid starter breakdown week {g['week']} roster {i}")
        off=sum(p for p,slot in zip(pts,slots) if slot not in defense)
        de=sum(p for p,slot in zip(pts,slots) if slot in defense)
        adj=r["points"]-off-de
        for j,v in enumerate((off,de,adj)): totals[i][j]+=v
        weekly[g["week"]].append((r["points"],i))
        for p,slot,v in zip(starters,slots,pts):
            if p and p!="0": player_totals[(str(p),"defense" if slot in defense else "offense")]+=v
def name(i): return teams[i]["team"].strip().replace("<","").replace(">","")
def record(t): return "-".join(str(t["sleeper_record"][k]) for k in ("wins","losses","ties"))
rank=sorted(teams,key=lambda i:(teams[i]["sleeper_record"]["wins"],teams[i]["points_for"]),reverse=True)
lines=[f"# LOG War Room | Week {s['week']}", "", "Data brief — editorial and external projections pending.", "", "## Season overview", "", f"{name(rank[0])} leads the standings at {record(teams[rank[0]])}.", "", "## Standings", "", "| Team | Record | PF | Max PF | Offense incl. K | Defense | Adjustments |","|---|---|---:|---:|---:|---:|---:|"]
for i in rank:
    t=teams[i]; a,b,c=totals[i]
    lines.append(f"| {name(i)} | {record(t)} | {t['points_for']:.2f} | {t['max_points_for']:.2f} | {a:.2f} | {b:.2f} | {c:.2f} |")
lines+=["","## Weekly overview",""]
last_label="in the latest completed regular-season week" if s["week"]>s.get("regular_season_end",18) else "last week"
for p,i in sorted(weekly[max(weekly)],reverse=True)[:3]: lines.append(f"- {name(i)}: {p:.2f} points {last_label}.")
lines+=["","## Matchups",""]
for m in s["matchups"]:
    a,b=m["roster_ids"]; h=m["historical_regular_season_wlt"]
    lines += [f"### {name(a)} vs. {name(b)}",f"Historical regular-season H2H: {h[0]}–{h[1]}–{h[2]}.",""]
    for i in (a,b):
        t=teams[i]; avg=statistics.mean(x["points"] for x in t["last_three"])
        lines.append(f"- {name(i)}: {record(t)}, last-three average {avg:.2f}.")
    lines+=["- Consensus projection: unavailable.",""]
if s.get("unassigned_teams"):
    lines+=["### Teams without a Sleeper-assigned matchup", "",
            "No opponent is assigned in the retrieved playoff feed. This does not establish a bye or a completed matchup.", ""]
    for team in s["unassigned_teams"]:
        lines.append(f"- {name(team['roster_id'])}: assignment pending or independent.")
    lines.append("")
lines+=["## Weekly high-score awards",""]
awards=[]
for w,rows in sorted(weekly.items()):
    best=max(p for p,i in rows); winners=[i for p,i in rows if p==best]
    awards.append({"week":w,"points":best,"roster_ids":winners,"prize_pool":25})
    lines.append(f"- Week {w}: {', '.join(name(i) for i in winners)} — {best:.2f} ($25 prize pool; tie policy unverified).")
lines+=["","## Transactions","",f"{len(s['transactions'])} completed transactions in the retrieved three-week window.","","## Publication limitations","","Historical ownership gaps, external news, consensus projections, rookie/MVP awards and editorial review remain unresolved. No private free-agent rankings included."]
(out/"war-room-data-brief.md").write_text("\n".join(lines)+"\n")
(out/"report-metrics.json").write_text(json.dumps({"scoring_splits":dict(totals),"weekly_awards":awards,"starter_player_totals":[{"player_id":p,"side":side,"points":v} for (p,side),v in player_totals.items()],"publication_ready":False},indent=2,allow_nan=False))
print("Newsletter data brief generated")
