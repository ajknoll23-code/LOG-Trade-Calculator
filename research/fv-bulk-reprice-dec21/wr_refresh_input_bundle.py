"""Build a dated, exact-ID production-input bundle. It contains no replacement prices."""
from argparse import ArgumentParser
from datetime import datetime,timedelta
from pathlib import Path
import hashlib,json,math
import pandas as pd
from evaluate import calendar
from score_check import identity

def main():
    p=ArgumentParser()
    for k in ('repo','public','forecast','quotes','out'):p.add_argument(k,type=Path)
    p.add_argument('--week',type=int,required=True)
    p.add_argument('--observed-at',type=str,required=True)
    a=p.parse_args()
    stamp=datetime.fromisoformat(a.observed_at)
    assert stamp.utcoffset()==timedelta(0)
    first,last,finished=calendar(a.public/'games.csv')
    assert a.week+1 in first and finished[a.week] and last[a.week]<=stamp, 'Use only a fully finished league-wide checkpoint'
    q=json.loads(a.quotes.read_text())
    assert q['pinned_git_source'] and len(q['verified_player_quotes'])==q['exact_unique_sleeper_id_count']
    f=pd.read_csv(a.forecast)
    f=f[f.year.eq(2026)&f.week.eq(a.week)&f.pos.eq('WR')].copy().rename(columns={'id':'gsis_id'})
    assert len(f)>60 and not f.gsis_id.duplicated().any()
    b=pd.DataFrame(q['verified_player_quotes'])
    b=b[b.pos.eq('WR')][['id','key','pos']]
    ids=identity(a.public)
    joined=b.merge(ids,left_on='id',right_on='sleeper_id',how='left',validate='one_to_one')
    credited=joined[joined.gsis_id.notna()].merge(f,on=['gsis_id','pos'],how='inner',validate='one_to_one')
    assert credited.id.nunique()==len(credited)
    metrics=('age','prior_games','prior_ppg','prior_snap','prior_role','current_games','current_ppg',
             'recent_ppg','current_snap','recent_snap','current_role','recent_role','recency','fixed_1','fixed_2',
             'weekly_1','weekly_2','two_stage_1','two_stage_2')
    rows=[]
    for r in credited.sort_values('id').itertuples():
        assert all(math.isfinite(float(getattr(r,x))) for x in metrics)
        assert 0<=r.current_games<=a.week and 0<=r.current_snap<=1 and 0<=r.current_role<=1
        rows.append({'sleeper_id':r.id,'gsis_id':r.gsis_id,'name_key':r.key,'position':'WR',
                    'input_points_per_game_active':{'prior_season':round(r.prior_ppg,4),'current_season':round(r.current_ppg,4),
                       'recent':round(r.recent_ppg,4)},
                    'input_games':{'prior_season':int(r.prior_games),'current_season':int(r.current_games)},
                    'input_offensive_snap_share':{'prior_season':round(r.prior_snap,5),'current_season':round(r.current_snap,5),'recent':round(r.recent_snap,5)},
                    'input_target_share':{'prior_season':round(r.prior_role,5),'current_season':round(r.current_role,5),'recent':round(r.recent_role,5)},
                    'weeks_since_observed_game':int(r.recency),'age_years_at_checkpoint':round(r.age,4),
                    'outlook_points_not_prices':{'prior_only':[round(r.fixed_1,3),round(r.fixed_2,3)],
                         'in_season':[round(r.weekly_1,3),round(r.weekly_2,3)],
                         'availability_and_scoring':[round(r.two_stage_1,3),round(r.two_stage_2,3)]}})
    missing=b[~b.id.isin({r['sleeper_id'] for r in rows})].id.tolist()
    out={'schema_version':1,'status':'research_only_no_live_prices','scope':'WR exact canonical source receipts',
         'season':2026,'through_completed_week':a.week,'reconstructed_at_utc':stamp.isoformat(),
         'latest_nominal_completed_by':last[a.week].isoformat(),'published_quote_identity_base':q['pinned_git_source'],
         'input_forecast_sha256':hashlib.sha256(a.forecast.read_bytes()).hexdigest(),
         'n_canonical_exact_WR':len(b),'n_refreshed_inputs':len(rows),'n_not_refreshed':len(missing),
         'not_refreshed_ids':sorted(missing),
         'readout':'Uses official scored games and nflverse/PFR participation; absence is not imputed as individual activity. This snapshot contains football inputs and forecasts, not tradable quotes.',
         'players':rows}
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print({k:v for k,v in out.items() if k not in ('players','not_refreshed_ids')})
if __name__=='__main__':main()
