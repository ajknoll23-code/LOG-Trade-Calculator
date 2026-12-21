"""Repeatable dated shadow capture; never imports or writes quoted values."""
from argparse import ArgumentParser
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

from backtest import POS
from exact import fetch_archived_raw,merge_official,filter_unsafe
from multi import arrange,predict,max_train_origin
from sources import read_inputs

ALGORITHM="2026-12-two-stage-weekly-v1"
ET=ZoneInfo("America/New_York")

class BelowGate(ValueError):pass

def kickoff(row):
    return datetime.fromisoformat(row.gameday+'T'+row.gametime).replace(tzinfo=ET).astimezone(timezone.utc)

def calendar_preflight(schedule,week,now,live):
    if not 4<=week<=17:
        raise BelowGate('Supported 2026 capture weeks: 4–17')
    d=schedule[schedule.game_type.eq('REG')&schedule.season.eq(2026)].copy()
    if len(d)!=272 or d.game_id.duplicated().any():raise BelowGate('Missing official season schedule')
    complete=d[d.week.le(week)]
    if not complete[['home_score','away_score']].notna().all().all():
        pending=complete[complete.home_score.isna()|complete.away_score.isna()].game_id.tolist()
        raise BelowGate(f'Week {week} not complete: {len(pending)} game(s) missing final scores')
    last=max(kickoff(g) for g in complete.itertuples())
    next_=min(kickoff(g) for g in d[d.week.eq(week+1)].itertuples())
    if live and not last+timedelta(hours=4)<=now<next_:
        raise BelowGate('Not between the completed slate and the next kickoff; use labelled replay mode')
    return {'last_included_kickoff':last.isoformat(),'first_excluded_kickoff':next_.isoformat(),
            'included_games':len(complete),'week_games':int(complete.week.eq(week).sum())}

def previous_bands(previous,mode,w,observed_at=None):
    if previous is None:return {}
    if previous.get('season')!=2026 or previous.get('week')!=w-1 or previous.get('algorithm')!=ALGORITHM:
        raise BelowGate('Previous board must use version and immediately preceding week; no silent gap-fill')
    if mode=='live':
        if previous.get('mode')!='live':
            raise BelowGate('A replay must not seed a live shadow capture')
        def utc(raw):
            t=datetime.fromisoformat(raw)
            if t.tzinfo is None:raise BelowGate('Missing prior capture timezone')
            return t.astimezone(timezone.utc)
        at=utc(previous['captured_at_utc'])
        if not utc(previous['first_excluded_kickoff'])>at>=utc(previous['last_included_kickoff'])+timedelta(hours=4):
            raise BelowGate('Prior file is not an honest pre-kickoff capture')
        if observed_at is not None and at>=observed_at:
            raise BelowGate('Prior capture is not earlier than this capture')
    rows=previous['forecasts']
    board={}
    for r in rows:
        k=(r['id'],r['pos'])
        v=float(r['smoothed_two_year_points'])
        if k in board or r['pos'] not in POS or not 0<=v<10000:
            raise BelowGate('Ambiguous or malformed input rows in previous board')
        board[k]=v
    return board

def stats_receipt(raw,source,w,live,now):
    cal=pd.read_csv(source/'games.csv',low_memory=False)
    method="live" if live else "replay"
    meta=calendar_preflight(cal,w,now,live)
    scoring=source/'scoring.json'
    cfg=json.loads(scoring.read_text())['scoring_settings']
    receipts,unknown,exact,c,digests,mapped=fetch_archived_raw(raw,source,cfg,current_cut=w)
    date,dates,proxy,use,coverage=read_inputs(source,cfg,True,current_cut=w)
    joined,dropped,comparisons=merge_official(use,proxy,exact,receipts,unknown,mapped)
    df=arrange(date,dates,exact,joined,True,weeks=(w,),current_cut=w)
    df,_=filter_unsafe(df,dropped)
    view=predict(df,(2026,),current_cut=w)
    assert view.year.eq(2026).all() and view.week.eq(w).all()
    expected_game_count=coverage[2026]
    if meta['included_games']!=expected_game_count['score_games'] or meta['included_games']!=expected_game_count['snap_games']:
        raise BelowGate('Game, scoring or snap receipts are not reconciled')
    hash_=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    meta.update({'season':2026,'week':w,'mode':method,'algorithm':ALGORITHM,
                 'training_latest_origin':max_train_origin(2026),
                 'training_used_origins':sorted(int(y) for y in df[df.year.le(max_train_origin(2026))].year.unique()),
                 'scoring_sha256':hash_(scoring),'schedule_sha256':hash_(source/'games.csv'),
                 'player_ids_sha256':hash_(source/'identity.csv'),
                 'raw_current_sha256':{k:v for k,v in digests.items() if k.startswith('2026-')},
                 'snap_sha256':hash_(source/'snap-2026.csv'),'nflverse_proxy_sha256':hash_(source/'unified'/'stats-2026.csv')})
    return meta,view

def main():
    ap=ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('raw',type=Path)
    ap.add_argument('--mode',choices=['live','replay'],required=True);ap.add_argument('--week',type=int,required=True)
    ap.add_argument('--previous',type=Path);ap.add_argument('--previous-sha256');ap.add_argument('--preflight-only',action='store_true')
    ap.add_argument('--out',type=Path); a=ap.parse_args()
    now=datetime.now(timezone.utc)
    try:
        calendar=calendar_preflight(pd.read_csv(a.source/'games.csv',low_memory=False),a.week,now,a.mode=='live')
        if a.preflight_only:
            print(json.dumps(calendar,indent=2));return
        if a.out is None:ap.error('--out required for a verified capture')
        previous_bytes=a.previous.read_bytes() if a.previous else None
        actual_previous=hashlib.sha256(previous_bytes).hexdigest() if previous_bytes else None
        if a.mode=='live' and a.previous is not None and actual_previous!=a.previous_sha256:
            raise BelowGate('Live smoothing requires the digest of the frozen preceding board')
        old=previous_bands(json.loads(previous_bytes) if previous_bytes else None,a.mode,a.week,now)
        meta,view=stats_receipt(a.raw,a.source,a.week,a.mode=='live',now)
        finished=datetime.now(timezone.utc)
        if a.mode=='live':
            calendar_preflight(pd.read_csv(a.source/'games.csv',low_memory=False),a.week,finished,True)
        meta['started_at_utc']=now.isoformat(timespec='seconds')
        meta['captured_at_utc']=finished.isoformat(timespec='seconds')
        meta['previous_board_sha256']=actual_previous
        meta['model_output']='Forecast ranks only, never FV or a cash price'
        rows=[]
        for r in view.sort_values(['pos','id']).itertuples():
            k=(r.id,r.pos)
            u=r.two_stage_1+.65*r.two_stage_2
            n=.4*u+.6*old[k] if k in old else u
            rows.append({'id':r.id,'pos':r.pos,'unsmoothed_two_year_points':round(u,6),'smoothed_two_year_points':round(n,6),
                         'active_snap_games_this_season':int(r.current_games),
                         'weekly_scoring_only_two_year_points':round(r.weekly_1+.65*r.weekly_2,6),
                         'smoothing':'prior_week' if k in old else 'new_or_unseeded'})
        assert len(rows)==len({(r['id'],r['pos']) for r in rows}) and len(rows)>1000
        with a.out.open('x') as h:
            json.dump(meta|{'forecasts':rows},h,indent=2); h.write('\n')
        print(json.dumps(meta|{'rows':len(rows),'out_sha256':hashlib.sha256(a.out.read_bytes()).hexdigest()},indent=2))
    except BelowGate as e:ap.exit(2,'No capture written: '+str(e)+'\n')

if __name__=='__main__':main()
