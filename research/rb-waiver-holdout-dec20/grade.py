#!/usr/bin/env python3
"""Grade a registered young-RB waiver forecast, never refit or change prices."""
import argparse, datetime as dt, json, math, statistics as ss
from pathlib import Path
from freeze import API,PUBLISHED_GAMES,PROTOCOL,SEASON,UTC,fetch,scheduled,utc

def when(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def grade(receipt,run,status,raw,now):
    if receipt.get('protocol')!=PROTOCOL or receipt.get('season')!=SEASON or receipt.get('week') not in (16,17):
        raise ValueError('Unexpected research protocol')
    w=receipt['week']
    kickoff=when(receipt['kickoff_utc']); cap=when(receipt['capture_asof_utc']); ready=when(receipt['completed_utc'])
    # Match GitHub's independently timestamped completed run with the receipt. Obtain both through
    # the authenticated GitHub Connect/Actions readback, never from user-entered times.
    if not receipt.get('workflow_run_id') or str(run.get('id'))!=str(receipt['workflow_run_id']) or run.get('conclusion')!='success':
        raise ValueError('Missing independent immutable run receipt')
    published=when(run['updated_at']); started=when(run['run_started_at'])
    if not started<=cap<=ready<=published<kickoff:
        raise ValueError('Registration/readback run was not fully complete before kickoff')
    if run.get('head_sha')!=receipt['captured_revision']:
        raise ValueError('Forecast revision differs from independent run')
    schedule=scheduled(status)
    if len(schedule[w])!=32 or not all(g[2] for g in schedule[w].values()):
        raise ValueError('Target NFL week not fully final')
    if now<max(g[0] for g in schedule[w].values())+dt.timedelta(hours=6):
        raise ValueError('Target stats not mature; retry later')
    if min(g[0] for g in schedule[w].values())!=kickoff:
        raise ValueError('Kickoff changed; review time provenance before grading')
    stats=json.loads(raw)
    if not isinstance(stats,dict) or len(stats)<1400:raise ValueError('Incomplete real stats')
    weights=receipt['scoring']
    def pts(i):
        row=stats.get(i,{})
        return sum(v*weights.get(k,0) for k,v in row.items() if type(v) in (int,float)) if row.get('gp',0)>0 else None
    top=receipt['top5_replacements']
    if len(top)!=5 or len(set(x['id'] for x in top))!=5:raise ValueError('Missing or duplicate replacement IDs')
    actual=[pts(x['id']) for x in top[:3]]
    if sum(p is not None for p in actual)<2:
        return dict(week=w,protocol=PROTOCOL,state='not_graded',reason='Too few verified top-three waiver games; no missing-as-zero')
    repl=ss.median(x for x in actual if x is not None)
    L={x:[] for x in ('fv','blend','recent_ppg')}; missing=0
    ids=[r['id'] for r in receipt['predictions']]
    if len(ids)<10 or len(set(ids))!=len(ids) or set(ids)&{x['id'] for x in top}:
        raise ValueError('Invalid registered player cohort')
    for r in receipt['predictions']:
        q=pts(r['id'])
        if q is None:missing+=1;continue
        y=q-repl
        for k in L:
            z=r['predicted_surplus_top3'][k]
            if type(z) not in (int,float) or not math.isfinite(z):raise ValueError('Invalid frozen forecast')
            L[k].append(abs(y-z))
    n=len(L['fv'])
    if n<5:return dict(week=w,protocol=PROTOCOL,state='not_graded',reason='Too few verified candidate games')
    return dict(week=w,protocol=PROTOCOL,state='graded',player_weeks=n,missing_outcomes=missing,actual_replacement=round(repl,4),
                absolute_error={k:round(ss.mean(v),4) for k,v in L.items()},registered_run_id=receipt['workflow_run_id'])
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--receipt',type=Path,required=True);p.add_argument('--github-run',type=Path,required=True)
    a=p.parse_args(); receipt=json.loads(a.receipt.read_text());run=json.loads(a.github_run.read_text())
    w=receipt.get('week')
    if type(w)!=int or w not in (16,17):p.error('Unexpected week')
    print(json.dumps(grade(receipt,run,fetch(PUBLISHED_GAMES),fetch(f'{API}/stats/nfl/regular/{SEASON}/{w}'),utc()),indent=2))
if __name__=='__main__':main()
