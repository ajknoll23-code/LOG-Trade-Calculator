"""Read public historical schedule, PFR snaps and weekly roster CSVs only."""
import csv
from datetime import date
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean
import sys

TRAIN=range(2013,2019)
TEST=range(2019,2026)
YEARS=range(2012,2027)
team=lambda t:{'LAR':'LA','STL':'LA','SD':'LAC','OAK':'LV','JAC':'JAX','WSH':'WAS'}.get(t,t)

def load(p,cut):
    games={}; teams=defaultdict(list); wfinal={}
    for r in csv.DictReader((p/'games.csv').open()):
        y=int(r['season'])
        if y not in YEARS or r['game_type']!='REG':continue
        gid=r['game_id']; a,h=team(r['away_team']),team(r['home_team'])
        assert (y,gid) not in games and a!=h
        games[y,gid]=(int(r['week']),a,h,r['pfr'],r['gameday'])
        for t in (a,h):teams[y,t].append(gid)
        wfinal[y,int(r['week'])]=max(wfinal.get((y,int(r['week'])),'01'),r['gameday'])
    assert all(len({g for y,g in games if y==year})== (271 if year==2022 else 272 if year>=2021 else 256) for year in YEARS)
    by_season=defaultdict(list); by_game=defaultdict(dict); ready=set(); excluded=Counter()
    for y in YEARS:
        players=defaultdict(dict); bad=set()
        for r in csv.DictReader((p/f's{y}.csv').open()):
            if r['game_type']!='REG' or r['season']!=str(y):continue
            g=r['game_id']; k=(y,g); t=team(r['team']); o=team(r['opponent']); i=r['pfr_player_id']; b=games.get(k)
            if not b:raise ValueError('Unknown game '+g)
            if not i or str(b[0])!=r['week'] or b[3]!=r['pfr_game_id'] or {b[1],b[2]}!={t,o} or i in players[g]:
                bad.add(g);continue
            players[g][i]=r
        for g,a in players.items():
            k=y,g
            if g in bad or not all(sum(team(r['team'])==t for r in a.values())>=30 for t in games[k][1:3]):
                excluded['unverified snap game']+=1;continue
            ready.add(k)
            for i,r in a.items():
                if r['offense_pct'] and float(r['offense_pct'])>=cut and int(r['offense_snaps'] or '0')>0 and r['position']=='QB':
                    by_game[k][i]=team(r['team'])
                    by_season[y,i].append(g)
    return games,teams,wfinal,by_season,by_game,ready,excluded

def cohort(p,cut):
    games,teams,last,started,by_game,ready,excluded=load(p,cut)
    dataset=[]
    for y in range(2013,2027):
        byid=defaultdict(set); pfr_map=defaultdict(set); sid_map=defaultdict(set)
        with gzip.open(p/f'r{y}.gz','rt') as f:
            for r in csv.DictReader(f):
                if r['game_type']!='REG' or r['week']!='14' or r['position']!='QB':continue
                sid=r['gsis_id'];i=r['pfr_id'];td=team(r['team'])
                if not (sid and i and (y,td) in teams):continue
                byid[i].add((r['full_name'],td,r['birth_date'],r['status']))
                pfr_map[sid].add(i);sid_map[i].add(sid)
        for i,records in byid.items():
            if len(records)!=1 or len(sid_map[i])!=1 or len(pfr_map[next(iter(sid_map[i]))])!=1:
                excluded['ambiguous roster/ID']+=1;continue
            name,td,dob,status=next(iter(records))
            try: dob=date.fromisoformat(dob); asof=date.fromisoformat(last[y,14])
            except ValueError:
                excluded['no exact DOB']+=1;continue
            age=asof.year-dob.year-((asof.month,asof.day)<(dob.month,dob.day))
            if age<32:continue
            team_games=sorted(teams[y,td],key=lambda gid:games[y,gid][0])
            previous=[g for g in team_games if games[y,g][0]<=14]
            recent=previous[-4:]
            tail=[g for g in team_games if games[y,g][0]>14][:3]
            if not (len(recent)==4 and len(tail)==3 and all((y,g) in ready for g in recent)):
                excluded['recent team-game coverage']+=1;continue
            cur=sum(games[y,g][0]<=14 for g in started[y,i]); prior=len(started[y-1,i])
            if cur+prior==0:continue
            nrec=sum(by_game[y,g].get(i)==td for g in recent)
            if nrec>cur:raise ValueError('Impossible role count')
            ros=(sum(by_game[y,g].get(i)==td for g in tail)/3 if y<2026 and all((y,g) in ready for g in tail) else None)
            season_y1=[g for yr,g in games if yr==y+1]
            # All teams matter when a QB can sign with another franchise.
            y1=(len(started[y+1,i])/(17 if y+1>=2021 else 16) if y<2025 and season_y1 and
                all((y+1,g) in ready for g in season_y1) else None)
            dataset.append(dict(year=y,name=name,team=td,age=age,active=status=='ACT',status=status,
                                nrec=nrec,cy=cur/max(cur,len(previous)),py=prior/(17 if y-1>=2021 else 16),ros=ros,next=y1))
    return dataset,excluded

def groups(row):
    return (row['nrec']//2,row['active'])
def age_bucket(row):
    return min(2,(row['age']-32)//3)
def empirical(train,key,group,row):
    global_avg=mean(x[key] for x in train)
    groupavg=[x[key] for x in train if group(x)==group(row)]
    return (sum(groupavg)+4*global_avg)/(len(groupavg)+4)
def forecasts(train,key):
    return {
       'current_share':lambda row:row['cy'],
       'recent_share':lambda row:row['nrec']/4,
       'prior_share':lambda row:row['py'],
       'recent_and_roster':lambda row:empirical(train,key,groups,row),
       'age_and_recent_roster':lambda row:empirical(train,key,lambda x:(groups(x),age_bucket(x)),row),
    }

def evaluate(rows,key):
    train=[r for r in rows if r['year'] in TRAIN and r[key] is not None]
    test=[r for r in rows if r['year'] in TEST and r[key] is not None]
    assert len({r['year'] for r in train})>=5 and len({r['year'] for r in test})>=5,(key,len(train),len(test))
    pred=forecasts(train,key)
    scored=[]
    for r in test:
        scored.append((r,{name:abs(r[key]-fn(r)) for name,fn in pred.items()}))
    def summary(batch):
        return dict(n=len(batch),mae={k:round(mean(a[k] for r,a in batch),4) for k in pred})
    years=sorted(set(r['year'] for r,a in scored))
    vs='recent_share' if key=='ros' else 'current_share'
    deltas={y:[a['age_and_recent_roster']-a[vs] for r,a in scored if r['year']==y] for y in years}
    gen=Random(490); rep=sorted(mean(x for y in gen.choices(years,k=len(years)) for x in deltas[y]) for _ in range(6000))
    return {'train_n':len(train),'pooled':summary(scored),'age_35_plus':summary([(r,a) for r,a in scored if r['age']>=35]),
            'by_year':{y:summary([(r,a) for r,a in scored if r['year']==y]) for y in years},
            'block95':{f'age_and_recent_roster vs {vs}':[round(rep[150],4),round(rep[5849],4)]},
            'open_2026':[{**{k:r[k] for k in ('name','team','age','status','nrec')},'forecast':{n:round(f(r),3) for n,f in pred.items()}}
                         for r in rows if r['year']==2026 and r['name']=='Kirk Cousins']}

if __name__=='__main__':
    threshold=float(sys.argv[2]) if len(sys.argv)>2 else .55
    rows,excluded=cohort(Path(sys.argv[1]),threshold)
    print(json.dumps({'majority_threshold':threshold,'exclusions':excluded,**{key:evaluate(rows,key) for key in ('ros','next')}},indent=2))
