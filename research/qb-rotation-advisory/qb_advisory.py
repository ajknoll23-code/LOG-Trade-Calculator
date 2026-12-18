#!/usr/bin/env python3
"""Read-only LOG three-team-game major-snap advisory. No code path writes player prices."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import mean
from zoneinfo import ZoneInfo
import replay_inputs as data

UTC=timezone.utc
PAC=ZoneInfo("America/Los_Angeles")
FORMAT="log-qb-major-snap-advisory-v1"
ACTIVE={"Active","ACT"}
MAX_AGE=timedelta(days=10)
FOLDS=((6,8),(9,12))


def waiver(kickoff, week):
    """Current LOG weekly decision convention: Tuesday 21:00 Pacific."""
    date=min(t for (w,_),t in kickoff.items() if w==week).astimezone(PAC).date()
    days=(date.weekday()-1)%7 or 7
    return datetime.combine(date-timedelta(days=days),time(21),PAC).astimezone(UTC)


def chart_before(charts,cutoff):
    # Newer malformed evidence cannot be silently replaced with an older chart.
    seen=[t for t in charts if cutoff-MAX_AGE<=t<=cutoff]
    if not seen:
        return None,"no_recent_dated_chart"
    t=max(seen)
    rows=charts[t]
    if any(len(ranks)!=1 for ranks in rows.values()):
        return None,"conflicting_depth_rows"
    ranks={player:next(iter(r)) for player,r in rows.items()}
    if sum(v==1 for v in ranks.values())!=1:
        return None,"no_unique_qb1"
    return (t,ranks),None


def horizon(kickoff,week,club):
    return sorted((w,t) for (w,c),t in kickoff.items() if c==club and w>=week)[:3]


def replay_rows(kickoff,depth,actual,identity,latest):
    records=[]; coverage={}
    for week in sorted({w for w,_ in kickoff if 2<=w<=latest}):
        cutoff=waiver(kickoff,week); reason=Counter(); candidates=Counter()
        for (w,club),when in sorted(kickoff.items()):
            if w!=week:continue
            reason["scheduled_team_origins"]+=1
            games=horizon(kickoff,week,club)
            if len(games)!=3 or games[-1][0]>latest:
                reason["outcome_window_not_mature"]+=1;continue
            # Outcomes are never used to build the predictor; missing outcomes are counted, not called zero.
            chart,err=chart_before(depth.get(club,{}),cutoff)
            if err:reason[err]+=1;continue
            prior=next((actual[j,club][0] for j in range(week-1,max(0,week-4),-1)
                        if (j,club) in actual and kickoff[j,club]+timedelta(hours=5)<cutoff),None)
            if not prior:reason["no_verifiable_prior_primary"]+=1;continue
            _,ranks=chart
            usable={g:k for g,k in ranks.items() if g in identity}
            candidates["listed"]+=len(ranks)
            candidates["unmapped"]+=len(ranks)-len(usable)
            if any((j,club) not in actual for j,_ in games):
                reason["no_unique_actual_in_one_or_more_games"]+=1
                candidates["missing_three_game_outcome"]+=len(usable);continue
            reason["scored_team_origins"]+=1
            for g,k in usable.items():
                y=sum(actual[j,club][0]==g for j,_ in games)
                records.append(dict(week=week,club=club,role="qb1" if k==1 else "backup",
                                    incumbent="yes" if prior==g else "no",y=y,
                                    matured=max(t for _,t in games)+timedelta(hours=5)))
        coverage[str(week)]={"cutoff_utc":cutoff.isoformat(),"team_origins":dict(reason),"candidates":dict(candidates)}
    return records,coverage


def fit(rows,field):
    out={}
    for k in sorted({r[field] for r in rows}):
        ys=[r["y"] for r in rows if r[field]==k]
        out[k]={"n":len(ys),"expected_major_snap_games":(sum(ys)+1)/(len(ys)+2)}
    return out


def group_bootstrap(recs,draws=3000):
    clubs=defaultdict(list)
    for club,val in recs:clubs[club].append(val)
    roster=sorted(clubs)
    if len(roster)<2:return None
    summaries={k:(sum(clubs[k]),len(clubs[k])) for k in roster}
    rng=Random(51); pool=[]
    for _ in range(draws):
        batch=rng.choices(roster,k=len(roster))
        pool.append(sum(summaries[k][0] for k in batch)/sum(summaries[k][1] for k in batch))
    pool.sort()
    return [pool[int(draws*.025)],pool[int(draws*.975)-1]]


def validate(rows,coverage,kickoff):
    results=[]
    for lo,hi in FOLDS:
        cut=waiver(kickoff,lo)
        train=[r for r in rows if r["matured"]<cut and r["week"]<lo]
        hold=[r for r in rows if lo<=r["week"]<=hi]
        pred,b0=fit(train,"role"),fit(train,"incumbent")
        if set(pred)!={"qb1","backup"} or set(b0)!={"yes","no"} or not hold:
            results.append({"weeks":[lo,hi],"status":"insufficient"});continue
        error=lambda r: abs(pred[r["role"]]["expected_major_snap_games"]-r["y"])
        base=lambda r: abs(b0[r["incumbent"]]["expected_major_snap_games"]-r["y"])
        diffs=[(r["club"],error(r)-base(r)) for r in hold]
        by_role={k:mean(error(r)-base(r) for r in hold if r["role"]==k)
                 for k in pred if any(r["role"]==k for r in hold)}
        results.append(dict(weeks=[lo,hi],train=len(train),test=len(hold),
                            clubs=len({r["club"] for r in hold}),candidate_mae=mean(map(error,hold)),
                            incumbent_mae=mean(map(base,hold)),delta_by_role=by_role,
                            club_cluster_95=group_bootstrap(diffs),status="evaluated"))
    qualified=all(w["status"]=="evaluated" and w["test"]>=100 and w["clubs"]>=20 and
                  w["club_cluster_95"][1]<0 and len(w["delta_by_role"])==2 and
                  max(w["delta_by_role"].values())<=0 for w in results)
    return {"waiver_time_gate":qualified,"holdouts":results,"weekly_coverage":coverage}


def exact_current_team(sleeper,gsis_id,club):
    ids=[(sid,p) for sid,p in sleeper.items() if p.get("gsis_id", "").strip()==gsis_id]
    if len(ids)!=1:return None,"no_unique_stable_id"
    sid,p=ids[0]
    if str(p.get("player_id"))!=sid or p.get("position")!="QB" or data.team(p.get("team"))!=club:
        return None,"identity_team_or_position_disagrees"
    if p.get("status") not in ACTIVE or p.get("active") is not True or p.get("injury_status"):
        return None,"current_health_or_roster_status_not_clear"
    return (sid,str(p.get("full_name") or p.get("first_name") or sid)),None


def freeze(kickoff,depth,sleeper,actual,trained,prior_fit,week,captured,gate):
    cutoff=waiver(kickoff,week)
    if not cutoff-timedelta(minutes=45)<=captured<=cutoff:
        raise ValueError("Capture must be inside the final 45 minutes before the weekly cutoff; never backfill.")
    if not gate:
        raise ValueError("Historical qualification gate did not pass; no advisory can be frozen.")
    if set(trained)!={"qb1","backup"} or set(prior_fit)!={"yes","no"}:
        raise ValueError("Training receipts lack both roles or incumbent groups.")
    expected_teams={club for w,club in kickoff if w==week}
    rows=[]; counters=Counter()
    safe_sleeper={sid:dict(p,gsis_id=str(p.get("gsis_id") or "")) for sid,p in sleeper.items() if isinstance(p,dict)}
    for club in sorted(expected_teams):
        games=horizon(kickoff,week,club)
        if len(games)!=3 or min(t for _,t in games)<=cutoff:
            counters["incomplete_future_schedule"]+=1;continue
        chart,err=chart_before(depth.get(club,{}),captured)
        if err:counters[err]+=1;continue
        stamp,ranks=chart
        prior=next((actual[j,club][0] for j in range(week-1,max(0,week-4),-1)
                    if (j,club) in actual and kickoff[j,club]+timedelta(hours=5)<captured),None)
        counters["usable_dated_team_chart"]+=1
        for g,k in sorted(ranks.items()):
            identity,why=exact_current_team(safe_sleeper,g,club)
            if why:counters[why]+=1;continue
            sid,name=identity; group="qb1" if k==1 else "backup"
            rows.append(dict(id=sid,name=name,team=club,group=group,chart_utc=stamp.isoformat(),
                      gsis_id=g,games=[{"week":w,"kickoff_utc":t.isoformat()} for w,t in games],
                      expected_major_snap_games=trained[group]["expected_major_snap_games"],
                      incumbent_baseline_major_snap_games=(prior_fit["yes" if g==prior else "no"]["expected_major_snap_games"]
                                                          if prior else None)))
    if len({r["id"] for r in rows})!=len(rows):
        raise ValueError("Nonunique candidate across team charts.")
    return dict(schema=FORMAT,week=week,status="prospective_advisory_not_live",
                captured_utc=captured.isoformat(),waiver_cutoff_utc=cutoff.isoformat(),rows=rows,
                coverage={"scheduled_teams":len(expected_teams),"published_candidates":len(rows),**dict(counters)},
                methodology="Team games with a verified unique QB playing at least 50% of offense snaps; not actual announced starts or FV.")


def grade(receipt,actual):
    errors=defaultdict(list); unknown=Counter(); paired=[]
    for row in receipt["rows"]:
        keys=[(g["week"],row["team"]) for g in row["games"]]
        if not all(k in actual for k in keys):
            unknown[row["group"]]+=1;continue
        y=sum(actual[k][0]==row["gsis_id"] for k in keys)
        err=abs(y-row["expected_major_snap_games"])
        errors[row["group"]].append(err)
        base=row.get("incumbent_baseline_major_snap_games")
        if base is not None:paired.append((row["team"],err-abs(y-base)))
    n=sum(map(len,errors.values()))
    return {"candidates":len(receipt["rows"]),"scored":n,"unverified_or_unfinished":sum(unknown.values()),
            "mae_by_group":{g:mean(vals) for g,vals in errors.items()},"unknown_by_group":dict(unknown),
            "paired_incumbent_cases":len(paired),"paired_mae_delta":mean(v for _,v in paired) if paired else None,
            "paired_club_cluster_95":group_bootstrap(paired) if paired else None}


def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("mode",choices=["replay","freeze","grade"])
    for n in ("games","depth","rosters","snaps","players","receipt"):ap.add_argument("--"+n,type=Path)
    ap.add_argument("--week",type=int);ap.add_argument("--through",type=int,default=14)
    a=ap.parse_args()
    _,link,identity=data.read_roster(a.rosters); actual=data.read_snap(a.snaps,link)
    if a.mode=="grade":
        receipt=json.loads(a.receipt.read_text())
        if receipt["schema"]!=FORMAT: raise ValueError("Unsupported receipt.")
        result=grade(receipt,actual)
    else:
        k=data.read_kickoff(a.games); d=data.read_depth(a.depth)
        rows,coverage=replay_rows(k,d,actual,identity,a.through)
        report=validate(rows,coverage,k)
        if a.mode=="replay":result=report
        else:
            if not a.week:ap.error("--week is required")
            captured=datetime.now(UTC)
            age=captured-datetime.fromtimestamp(a.players.stat().st_mtime,UTC)
            if not timedelta(0)<=age<=timedelta(minutes=15):
                raise ValueError("Recapture current official Sleeper roster status first.")
            train=[r for r in rows if r["matured"]<waiver(k,a.week)]
            result=freeze(k,d,json.loads(a.players.read_text()),actual,fit(train,"role"),fit(train,"incumbent"),
                          a.week,captured,report["waiver_time_gate"])
            result["source_sha256"]={key:sha256(getattr(a,key).read_bytes()).hexdigest()
                                     for key in ("games","depth","rosters","snaps","players")}
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
