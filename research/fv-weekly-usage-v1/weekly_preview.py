"""Build a read-only quote/forecast comparison for a verified weekly shadow capture."""
from argparse import ArgumentParser
from datetime import datetime,timedelta,timezone
from pathlib import Path
import hashlib
import json
from collections import Counter
import numpy as np
import pandas as pd
from idp_eligibility_bridge import explicit_idp,IDP
from weekly_shadow_capture import ALGORITHM
from score_check import identity

def validate_stamp(capture,now):
    if capture.get('algorithm')!=ALGORITHM or capture.get('season')!=2026:
        raise ValueError('Research capture uses an unsupported model edition or season')
    mode=capture.get('mode')
    if mode not in ('live','replay'):
        raise ValueError('Unknown capture mode')
    if mode=='live':
        def parse(k):
            t=datetime.fromisoformat(capture[k])
            if t.tzinfo is None:
                raise ValueError('Live capture timestamp requires an explicit timezone')
            return t.astimezone(timezone.utc)
        at=parse('captured_at_utc')
        if not parse('last_included_kickoff')+timedelta(hours=4)<=at<parse('first_excluded_kickoff'):
            raise ValueError('Invalid archive timing')
        if at>now or now-at>timedelta(days=8):
            raise ValueError('Live shadow snapshot is future-dated or expired')
    return mode

def combine(capture,replayed_quotes,id_table,cache):
    f=pd.DataFrame(capture['forecasts'])
    assert not f.duplicated(['id']).any()
    f=f.rename(columns={'id':'gsis','pos':'projection_pos'})
    permit_cols=['gsis','projection_pos','unsmoothed_two_year_points','smoothed_two_year_points','weekly_scoring_only_two_year_points','smoothing']
    assert np.isfinite(f[['unsmoothed_two_year_points','smoothed_two_year_points','weekly_scoring_only_two_year_points']].to_numpy()).all()
    idx=id_table.rename(columns={'sleeper_id':'id','gsis_id':'gsis'})[['id','gsis']]
    u=pd.DataFrame(replayed_quotes).copy()
    u['ordinal']=np.arange(len(u))
    u['duplicate_id']=u.id.notna()&u.id.duplicated(False)
    joined=u.merge(idx,on='id',how='left',validate='many_to_one').merge(f[permit_cols],on='gsis',how='left',validate='many_to_one')
    assert len(joined)==len(u) and not joined.ordinal.duplicated().any()
    statuses=[]
    for r in joined.itertuples():
        if r.pos=='K':status='position_out_of_scope'
        elif r.duplicate_id:status='legacy_identity_shadow'
        elif pd.isna(r.gsis):status='no_exact_bridge'
        elif pd.isna(r.projection_pos):status='no_supported_weekly_forecast'
        elif r.projection_pos==r.pos:status='exact_same_position'
        elif r.pos in IDP and r.projection_pos in IDP and r.pos in explicit_idp(cache.get(r.id,{})):
            status='verified_fantasy_eligibility'
        else:status='position_not_confirmed'
        statuses.append(status)
    joined['forecast_status']=statuses
    good=joined.forecast_status.isin(('exact_same_position','verified_fantasy_eligibility'))
    del joined['duplicate_id']
    del joined['anchor']
    # Keep all known quotes in the report, but never call a missing forecast zero.
    for col in ('unsmoothed_two_year_points','smoothed_two_year_points','weekly_scoring_only_two_year_points'):
        joined.loc[~good,col]=np.nan
    eligible=joined.loc[good,:].copy()
    eligible['live_fv_rank_matched_pool']=eligible.groupby('pos').fv.rank(ascending=False,method='min')
    eligible['shadow_rank_matched_pool']=eligible.groupby('pos').smoothed_two_year_points.rank(ascending=False,method='min')
    eligible['pool_size']=eligible.groupby('pos').id.transform('size')
    merged=joined.merge(eligible[['ordinal','live_fv_rank_matched_pool','shadow_rank_matched_pool','pool_size']],
                        on='ordinal',how='left',validate='one_to_one').sort_values(['pos','ordinal'])
    assert sorted((r.ordinal,r.fv) for r in merged.itertuples())==sorted(zip(u.ordinal,u.fv))
    return merged.drop(columns='ordinal')

def main():
    a=ArgumentParser()
    for k in ('inputs','capture','quotes','players','out'):
        a.add_argument(k,type=Path)
    a.add_argument('--capture-sha256');p=a.parse_args()
    raw=p.capture.read_bytes();c=json.loads(raw)
    mode=validate_stamp(c,datetime.now(timezone.utc))
    digest=hashlib.sha256(raw).hexdigest()
    if mode=='live' and digest!=p.capture_sha256:a.error('Needs the checksum of the live research capture receipt')
    d=combine(c,json.loads(p.quotes.read_text()),identity(p.inputs),json.loads(p.players.read_text())['players'])
    d.insert(0,'forecast_mode',mode+'-research-only')
    d.insert(1,'season',c['season']);d.insert(2,'week',c['week'])
    with p.out.open('x') as h:d.to_csv(h,index=False,float_format='%.6f')
    print(json.dumps({'week':c['week'],'mode':mode,'quoted_rows_retained':len(d),
        'coverage':dict(Counter(d.forecast_status)),'out_sha256':hashlib.sha256(p.out.read_bytes()).hexdigest()},indent=2))
if __name__=='__main__':main()
