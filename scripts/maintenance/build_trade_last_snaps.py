"""Display-only, exact-ID verified NFL snap receipts. Not valuation inputs."""
from __future__ import annotations
from collections import defaultdict
from csv import DictReader
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo
import argparse
import hashlib
import json
import re
import sys
import tempfile

SEASON=2026
ET=ZoneInfo('America/New_York')
UTC=timezone.utc
URLS={
    'games':'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv',
    'snaps':f'https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{SEASON}.csv',
    'ids':'https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv',
}
FIELDS=('offense_snaps','defense_snaps','st_snaps')
MAX_FILE=32_000_000
PLAYER_ID=re.compile(r'[1-9][0-9]{0,11}')
PFR_ID=re.compile(r'[A-Za-z0-9.-]{6,12}')
TEAM=re.compile(r'[A-Z]{2,3}')

def fetch(url):
    with urlopen(url,timeout=18) as fp:
        return fp.read(MAX_FILE+1)

def get_rows(raw,fields):
    if not raw or len(raw)>MAX_FILE:raise ValueError('Missing or oversized source')
    csv=DictReader(StringIO(raw.decode('utf-8-sig')))
    if not set(fields).issubset(csv.fieldnames or ()):raise ValueError('Source headers changed')
    return csv

def integer(x):
    return int(x) if re.fullmatch(r'[0-9]{1,3}',x or '') else None

def build(games_raw,snaps_raw,ids_raw,now):
    if now.tzinfo is None:raise ValueError('Publication clock must be timezone aware')
    games={}; times={}; required=defaultdict(set); key_weeks=set(); seen_team_weeks=set()
    fields=('game_id','season','game_type','week','gameday','gametime','away_team','away_score','home_team','home_score','pfr')
    for r in get_rows(games_raw,fields):
        if r['season']!=str(SEASON) or r['game_type']!='REG':continue
        id=r['game_id']; w=integer(r['week']); pfr=r['pfr']
        if not w or not 1<=w<=18 or not id or id in games or not all(TEAM.fullmatch(r[k]) for k in ('away_team','home_team')):
            raise ValueError('Malformed or duplicate official game key')
        if not r['gameday'] or not r['gametime']:raise ValueError('Official kickoff is unknown')
        t=datetime.fromisoformat(r['gameday']+'T'+r['gametime']).replace(tzinfo=ET).astimezone(UTC)
        away,home=r['away_team'],r['home_team']
        if away==home or (w,away) in seen_team_weeks or (w,home) in seen_team_weeks:raise ValueError('Conflicting NFL team and week')
        seen_team_weeks.update(((w,away),(w,home)));key_weeks.add(w)
        current=all(integer(r[k]) is not None for k in ('away_score','home_score'))
        games[id]=(w,away,home,pfr)
        required[w].add(id)
        if current and pfr and t+timedelta(hours=4)<=now:times[id]=t
    if key_weeks!=set(range(1,19)) or len(games)!=272 or len({team for w,team in seen_team_weeks})!=32:
        raise ValueError('Regular-season schedule is incomplete')

    pfr_to_sleeper=defaultdict(set); sleeper_to_pfr=defaultdict(set)
    for r in get_rows(ids_raw,('pfr_id','sleeper_id')):
        p,s=r['pfr_id'],r['sleeper_id']
        if PFR_ID.fullmatch(p or '') and PLAYER_ID.fullmatch(s or ''):
            pfr_to_sleeper[p].add(s); sleeper_to_pfr[s].add(p)
    cross={}
    for p,ss in pfr_to_sleeper.items():
        if len(ss)==1:
            s=next(iter(ss))
            if len(sleeper_to_pfr[s])==1:cross[p]=s
    if len(cross)<1000:raise ValueError('Exact ID source appears incomplete')

    rows=defaultdict(dict); bad=set()
    fields=('game_id','pfr_game_id','season','game_type','week','team','opponent','pfr_player_id',*FIELDS)
    for r in get_rows(snaps_raw,fields):
        if r['season']!=str(SEASON) or r['game_type']!='REG':continue
        id=r['game_id']
        if id not in times:continue
        w,away,home,pfr=games[id]; team=r['team'];opp=r['opponent']; person=r['pfr_player_id']
        counts=tuple(integer(r[k]) for k in FIELDS)
        if r['week']!=str(w) or r['pfr_game_id']!=pfr or {team,opp}!={away,home} or not PFR_ID.fullmatch(person or '') or any(n is None or n>130 for n in counts):
            bad.add(id);continue
        if person in rows[id]:
            bad.add(id);continue
        rows[id][person]=(team,counts)

    # Prove that both participants are represented; an unpopulated team does not
    # establish the latest verified activity for any of its players.
    complete=set()
    for id,line in rows.items():
        if id in bad:continue
        w,away,home,pfr=games[id]
        for team in (away,home):
            cohort=[n for club,n in line.values() if club==team]
            if (sum(any(n) for n in cohort)<30 or sum(n[0]>0 for n in cohort)<11 or sum(n[1]>0 for n in cohort)<11):break
        else:complete.add(id)
    through=0
    for week in range(1,19):
        if not required[week] or not required[week].issubset(complete):break
        through=week
    if through<1:raise ValueError('No complete regular-season week')
    # At most the immediately following partial week. Do not jump over missing data.
    verified=sorted((id for id in complete if games[id][0]<=through+1),key=lambda id:(times[id],id))
    if not verified:raise ValueError('No verified games')
    week_seen=max(games[id][0] for id in verified)
    extra=sum(games[id][0]==week_seen for id in verified)
    matches={}
    for id in verified:
        w=games[id][0]
        for p,(team,n) in rows[id].items():
            if p in cross and any(n):
                matches[cross[p]]=[w,team,*n]
    if len(matches)<800:raise ValueError('Published player coverage appears incomplete')
    return dict(schema=1,season=SEASON,full_week=through,latest_week=week_seen,latest_games=extra,
                expected_latest_games=len(required[week_seen]),verified_games=len(verified),
                through_game=times[verified[-1]].isoformat(timespec='seconds').replace('+00:00','Z'),
                snaps_sha256=hashlib.sha256(snaps_raw).hexdigest(),rows=matches)

BOX_FIELDS=('pass_att','pass_sack','rush_att','rec_tgt','rec')
def verified_offensive_actions(raw,games_raw,doc,now,target):
    if target!=doc['full_week']+1 or not 1<=target<=18 or not raw or len(raw)>MAX_FILE:
        raise ValueError('Box-score week or payload not supported')
    items=json.loads(raw)
    if not isinstance(items,list) or not 500<=len(items)<=5000:raise ValueError('Box-score coverage unavailable')
    scheduled={}
    for g in get_rows(games_raw,('season','game_type','week','gameday','gametime','away_team','home_team','away_score','home_score')):
        if g['season']!=str(SEASON) or g['game_type']!='REG' or g['week']!=str(target):
            continue
        if any(integer(g[k]) is None for k in ('home_score','away_score')):continue
        kick=datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ET).astimezone(UTC)
        if kick+timedelta(hours=4)>now:continue
        for club,opp in ((g['away_team'],g['home_team']),(g['home_team'],g['away_team'])):
            scheduled[(club,opp,g['gameday'])]=kick
    unique=set(); ambiguous=set(); result={}
    for row in items:
        if not isinstance(row,dict) or row.get('week')!=target or row.get('season')!=str(SEASON) or row.get('category')!='stat' or row.get('season_type')!='regular':continue
        id=row.get('player_id')
        if not isinstance(id,str) or not PLAYER_ID.fullmatch(id) or id not in doc['rows'] or doc['rows'][id][0]>=target:continue
        if id in unique:ambiguous.add(id);continue
        unique.add(id)
        club,opp=(row.get('team'),row.get('opponent'))
        normalize=lambda t:{'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t) if isinstance(t,str) else None
        matchup=scheduled.get((normalize(club),normalize(opp),row.get('date') if isinstance(row.get('date'),str) else None))
        updated=row.get('updated_at')
        if not (matchup and isinstance(row.get('game_id'),str) and isinstance(updated,(int,float)) and
                matchup.timestamp()*1000<=updated<=now.timestamp()*1000):continue
        stats=row.get('stats')
        if not isinstance(stats,dict):continue
        # Positive actual box-score action only. An active flag by itself is not participation.
        numbers=(stats.get(k) for k in BOX_FIELDS)
        if any(type(x) in (int,float) and 0<x<=100 and int(x)==x for x in numbers):
            result[id]=[target,normalize(club)]
    for id in ambiguous:result.pop(id,None)
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs',type=Path,help='Local public games.csv, snaps.csv, ids.csv')
    ap.add_argument('--output',type=Path,default=Path('data/trade_last_snaps_2026.json'))
    args=ap.parse_args()
    now=datetime.now(UTC)
    if now.date().isoformat()>'2027-01-18' and not args.inputs:
        print('2026 regular-season activity updater has concluded.');return
    try:
        raw=[(args.inputs/f'{k}.csv').read_bytes() if args.inputs else fetch(url) for k,url in URLS.items()]
        doc=build(*raw,now)
        prev=json.loads(args.output.read_text()) if args.output.exists() else {}
        target=doc['full_week']+1
        if target<=18:
            try:
                if args.inputs:
                    box=(args.inputs/f'box{target}.json').read_bytes()
                else:
                    box=fetch(f'https://api.sleeper.app/stats/nfl/{SEASON}/{target}?season_type=regular')
                doc['box_actions']=verified_offensive_actions(box,raw[0],doc,now,target)
            except (ValueError,OSError) as e:
                print(f'Newer box-score evidence not updated: {e}', file=sys.stderr)
                doc['box_actions']={i:v for i,v in prev.get('box_actions',{}).items()
                                    if i in doc['rows'] and isinstance(v,list) and len(v)==2 and
                                    v[0]==target and doc['rows'][i][0]<target}
        if (doc['full_week'],doc['verified_games'],doc['through_game']) < (prev.get('full_week',0),prev.get('verified_games',0),prev.get('through_game','')):
            raise ValueError('Coverage would regress; keeping previous artifact')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        # Avoid churning on a weekend if only unused/unsupported source rows changed.
        if prev and all(prev.get(k)==v for k,v in doc.items() if k!='snaps_sha256'):
            print('Exact snap evidence unchanged.');return
        with tempfile.NamedTemporaryFile(dir=args.output.parent,delete=False,mode='w') as f:
            f.write(json.dumps(doc,separators=(',',':'),sort_keys=True)+'\n'); tmp=Path(f.name)
        tmp.replace(args.output)
        print(f"Verified {doc['verified_games']} NFL games through W{doc['full_week']}, + partial to W{doc['latest_week']}; {len(doc['rows'])} exact IDs.")
    except (ValueError,OSError) as e:
        print(f'Last-snaps receipt not updated: {e}',file=sys.stderr)
        raise SystemExit(1)

if __name__=='__main__':main()
