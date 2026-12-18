"""Use dated QB depth to forecast primary snaps in 3 future team games; read-only."""
import json
from statistics import mean
import quarterback_role_replay as q


def main():
    _, link, identity = q.read_roster(q.WORK/'roster_weekly_2026.csv.gz')
    depth = q.read_depth(q.WORK/'depth_charts_2026.csv.gz')
    kickoff = q.read_kickoff(q.SOURCE/'games.csv')
    actual = q.read_snap(q.SOURCE/'snap_counts_2026.csv.gz',link)
    rows=[]
    for (week,team),when in sorted(kickoff.items()):
        if not 2<=week<=12:
            continue
        weeks=[j for j in range(week,15) if (j,team) in kickoff][:3]
        if len(weeks)!=3 or any((j,team) not in actual for j in weeks):
            continue
        chart=q.charts(depth.get(team,{}),when)
        prior=next((actual[j,team][0] for j in range(week-1,max(0,week-4),-1) if (j,team) in actual),None)
        if not chart or not prior:
            continue
        _,ranks=chart
        for player in sorted(set(ranks)|{prior}):
            if player in identity:
                rows.append(dict(week=week,label_matured=max(weeks),depth='QB1' if ranks.get(player)==1 else 'other',
                                 prior='incumbent' if player==prior else 'other',unlisted=player not in ranks,
                                 starts=sum(actual[j,team][0]==player for j in weeks)))
    train=[r for r in rows if r["label_matured"]<=8]
    test=[r for r in rows if r["week"]>=9]
    if not train or not test:
        raise ValueError("Missing complete pre-holdout outcomes or holdout.")
    result={"train":len(train),"test":len(test),"unlisted_training":sum(r["unlisted"] for r in train),
            "unlisted_holdout":sum(r["unlisted"] for r in test),
            "decision":"shadow_only_no_fv_change",
            "target":"Primary QB at >=50% offense snaps; three scheduled games for the team, not calendar weeks or announced starts."}
    for field in ("depth","prior"):
        levels=sorted({r[field] for r in train})
        fit={k:[r["starts"] for r in train if r[field]==k] for k in levels}
        pred={k:(sum(v)+1)/(len(v)+2) for k,v in fit.items()}
        err=lambda r: abs(pred[r[field]]-r["starts"])
        result[field]={"predicted":pred,"mae":mean(err(r) for r in test),"mse":mean(err(r)**2 for r in test),
                       "mae_by_week":{w:mean(err(r) for r in test if r["week"]==w) for w in sorted({r["week"] for r in test})}}
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
