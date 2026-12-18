"""Chronological pregame depth validation and practice-squad transition evidence."""
import csv,gzip,json,math
from collections import defaultdict,Counter
from datetime import datetime,timedelta,timezone
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo
WORK=Path('.')
SOURCE=WORK/'../rowdy-trade-market-hour/inputs'
ET=ZoneInfo('America/New_York')
T={"LA":"LAR","STL":"LAR","OAK":"LV","SD":"LAC"}
def team(key):return T.get(key,key)
def ok(x):return x and x not in ('NA','N/A','null')
def csvread(p):return csv.DictReader(gzip.open(p,'rt') if str(p).endswith('.gz') else p.open())
def amount(x):
    try:return float(x)
    except (ValueError,TypeError):return None

def read_roster(p):
    status=defaultdict(set);link=defaultdict(set);ids=defaultdict(set)
    for r in csvread(p):
        if r['season']!='2026' or r['game_type']!='REG' or r['position']!='QB':continue
        g=r['gsis_id'];pfr=r['pfr_id'];sid=r['sleeper_id'];club=team(r['team']);w=int(r['week'])
        if not ok(g):continue
        if ok(pfr):link[pfr].add(g)
        if ok(pfr) and ok(sid):ids[g].add(sid)
        if ok(r['status']) and ok(club):status[w,g].add((club,r['status']))
    return ({k:next(iter(v)) for k,v in status.items() if len(v)==1},
            {k:next(iter(v)) for k,v in link.items() if len(v)==1},
            {k:next(iter(v)) for k,v in ids.items() if len(v)==1})
def read_depth(p):
    d=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    for r in csvread(p):
        if r['pos_abb']!='QB' or r['pos_grp']!='3WR 1TE' or not ok(r['gsis_id']):continue
        try:rank=int(r['pos_rank']);dt=datetime.fromisoformat(r['dt'])
        except ValueError:continue
        if dt.tzinfo is None or rank<1:continue
        d[team(r['team'])][dt][r['gsis_id']].add(rank)
    return d
def charts(ds,at):
    available=[]
    for ts,grp in ds.items():
        if not at-timedelta(days=10)<=ts<=at-timedelta(hours=24):continue
        if any(len(v)!=1 for v in grp.values()):continue
        entries={g:next(iter(r)) for g,r in grp.items()}
        if sum(v==1 for v in entries.values())!=1:continue
        available.append((ts,entries))
    return max(available,key=lambda t:t[0]) if available else None
def read_kickoff(p):
    d={}
    for r in csvread(p):
        if r['season']!='2026' or r['game_type']!='REG':continue
        try:
            w=int(r['week'])
            when=datetime.fromisoformat(r['gameday']+' '+r['gametime']).replace(tzinfo=ET).astimezone(timezone.utc)
        except (ValueError,KeyError):continue
        for key in ('home_team','away_team'):
            k=w,team(r[key]); assert k not in d,k
            d[k]=when
    return d
def read_snap(p,links):
    d=defaultdict(list)
    for r in csvread(p):
        if r['season']!='2026' or r['game_type']!='REG' or r['position']!='QB':continue
        pct=amount(r['offense_pct']);n=amount(r['offense_snaps']);g=links.get(r['pfr_player_id'])
        if not g or pct is None or n is None or n<=0 or pct<.5:continue
        d[int(r['week']),team(r['team'])].append((g,pct,n))
    # Exclude tied team snapshots and games with unable-to-verify primary QB.
    return {k:v[0] for k,v in d.items() if len(v)==1}
def metrics(rows,fn):
    p=[(float(fn(r)),r['y']) for r in rows]
    return {"n":len(p),"actual_starts":sum(y for q,y in p),"brier":mean((q-y)**2 for q,y in p),
            "logloss":-mean(y*math.log(max(q,1e-7))+(1-y)*math.log(max(1-q,1e-7)) for q,y in p)}
def beta(d,key):
    n,y=d.get(key,(0,0));return (1+y)/(2+n)
def main():
    statuses,links,ids=read_roster(WORK/'roster_weekly_2026.csv.gz')
    depth=read_depth(WORK/'depth_charts_2026.csv.gz')
    kick=read_kickoff(SOURCE/'games.csv')
    actual=read_snap(SOURCE/'snap_counts_2026.csv.gz',links)
    samples=[]; team_status=Counter(); qbgroups=defaultdict(Counter)
    for (w,club),when in sorted(kick.items()):
        if not 1<=w<=14:continue
        latest=charts(depth.get(club,{}),when)
        prev=next((actual.get((j,club)) for j in range(w-1,max(0,w-4),-1) if (j,club) in actual),None)
        if (w,club) not in actual:
            team_status['no_exact_actual']+=1;continue
        if latest is None or prev is None:
            team_status['no_pregame_depth_or_prior_game']+=1;continue
        ts,rank=latest;winner=actual[w,club][0]
        team_status['usable']+=1
        if winner not in rank:team_status['winner_unlisted']+=1
        # Compare both models on the same union. Prior starter absent from the chart is still a real predictor.
        cohort=set(rank)|{prev[0]}
        for g in cohort:
            samples.append(dict(w=w,team=club,g=g,depth=('1' if rank.get(g)==1 else 'back' if g in rank else 'none'),
                                incumbent=('prior' if prev[0]==g else 'other'),y=int(g==winner)))
        for g in cohort:
            who=statuses.get((w-1,g))
            if not who or who[0]!=club:continue
            qbgroups[who[1]]['cohort_rows']+=1;qbgroups[who[1]]['cohort_starts']+=int(g==winner)
    def train(key):
        cfg=defaultdict(lambda:[0,0])
        for r in samples:
            if r['w']<=8:
                cfg[r[key]][0]+=1;cfg[r[key]][1]+=r['y']
        return dict(cfg)
    model=train('depth');control=train('incumbent')
    hold=[r for r in samples if r['w']>=9]
    p1=lambda r:beta(model,r['depth']);p2=lambda r:beta(control,r['incumbent'])
    results=dict(train_depth=model,train_incumbent=control,team_week_status=dict(team_status),
      hold_depth=metrics(hold,p1),hold_incumbent=metrics(hold,p2),
      hold_depth_group={k:metrics([r for r in hold if r['depth']==k],p1) for k in model if any(r['depth']==k for r in hold)})
    # Full prior-week DEV cohorts (not just chart-listed) and their next game.
    # A player may change clubs: hold unknown or ambiguous instead of assuming no future start.
    dev=Counter();dev_examples=[]
    actual_by_week_g={(w,row[0]) for (w,club),row in actual.items()}
    for (w,g),(club,status) in sorted(statuses.items()):
        if status!='DEV' or not 1<=w<=13:continue
        week=w+1
        now=statuses.get((week,g))
        if not now:dev['next_status_unverified']+=1;continue
        dest=now[0]
        if (week,dest) not in kick:dev['bye']+=1;continue
        if (week,dest) not in actual:dev['starter_unverified']+=1;continue
        y=(week,g) in actual_by_week_g
        dev['verified_role_transitions']+=1;dev['new_primary_starts']+=int(y)
        if y:dev_examples.append((week,ids.get(g),dest))
    results['prior_week_DEV']={**dev,'confirmed_start_examples':dev_examples}
    now=datetime.fromisoformat('2026-12-17T19:55:00+00:00')
    cur={}
    for g,i in ids.items():
        if i not in ('5870','6770','1166','6768','13269'):continue
        status=statuses.get((15,g))
        if not status:continue
        club,roster=status
        when=kick.get((15,club))
        chart=charts(depth.get(club,{}),min(now+timedelta(hours=24),when)) if when else None
        cur[i]=dict(team=club,status=roster,when=(str(when) if when else None),
                   depth_rank=(chart[1].get(g) if chart else None),depth_observed_at=(str(chart[0]) if chart else None))
    results['week15_proof']=cur
    print(json.dumps(results,indent=2))
    (WORK/'QB-Role-Validation.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
