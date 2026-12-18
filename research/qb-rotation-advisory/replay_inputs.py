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
