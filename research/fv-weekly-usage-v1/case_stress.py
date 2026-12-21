"""Adverse input cases for the 2026 two-year board; no FV calculation."""
from argparse import ArgumentParser
import json
from pathlib import Path
import numpy as np
import pandas as pd
from exact import fetch_archived_raw,merge_official
from sources import read_inputs
from multi import ADV,POS,REFRESH,USAGE,max_train_origin,vector
from structure import h2

HYP=('unmodified','trim_two_spikes','heavier_prior','normalized_games_if_time_missed')
def scenarios(now,boards):
    cols=('week','points','share','role','second','team','pos')
    empty={k:np.array([],dtype=object if k in ('team','pos') else float) for k in cols}
    row=lambda v:{k:v[k].to_numpy().copy() for k in cols} if v is not None else empty
    work=[]
    for r in now.itertuples():
        i=r.id
        # All observed inputs are through W14; earlier year results already
        # exist at as-of date and provide an alternative, not an imputed fact.
        old=row(boards[2025].get(i))
        current=row(boards[2026].get(i))
        prev2=row(boards[2024].get(i))
        if len(current['week']) and max(current['week'])>14:raise ValueError('future window')
        for case in HYP:
            x=now[now.id.eq(i)].iloc[:1].copy()
            if case=='trim_two_spikes' and len(current['points'])>=5:
                cp=current.copy()
                pts=current['points']
                cp['points']=np.minimum(pts,np.partition(pts,-3)[-3])
                columns=USAGE+[k for k in ADV if k not in USAGE]
                calc=vector(old,cp,prev2,r.age,14)
                for name,val in zip(columns,calc,strict=True):x[name]=val
            elif case=='heavier_prior' and r.prior_games>=6 and r.current_games>=3:
                x['current_ppg']=(r.prior_ppg+r.current_ppg)/2
                x['recent_ppg']=(r.prior_ppg+r.recent_ppg)/2
                x['score_season_shrunk']=(r.prior_ppg+r.score_season_shrunk)/2
            elif case=='normalized_games_if_time_missed' and r.prior_games>=9 and 3<=r.current_games<=8:
                x['current_games']=max(r.current_games,min(12,round(r.prior_games*.8)))
                x['recency']=min(r.recency,2)
                x['recent_ppg']=r.current_ppg
            x['case']=case
            work.append(x)
    return pd.concat(work,ignore_index=True)

def main():
    p=ArgumentParser()
    for k in ('data','raw','features','frozen'):
        p.add_argument(k,type=Path)
    p.add_argument('--current-cache',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('case-stress.csv'))
    a=p.parse_args()
    d,*_=pd.read_pickle(a.features); q=pd.read_csv(a.frozen)
    if a.current_cache.exists():boards=pd.read_pickle(a.current_cache)
    else:
        config=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        raw,bad,totals,c,h,gsis=fetch_archived_raw(a.raw,a.data,config)
        _,_,proxy,use,_=read_inputs(a.data,config,True)
        boards,_,_=merge_official({k:v for k,v in use.items() if k>=2024},proxy,totals,raw,bad,gsis)
        pd.to_pickle(boards,a.current_cache)
    now=d[d.year.eq(2026)&d.week.eq(14)&d.id.isin(q.id)]
    stress=scenarios(now,boards)
    candidates=[]
    for p,fr in stress.groupby('pos'):
        fit=d[d.year.le(max_train_origin(2026))&d.pos.eq(p)&d.week.eq(14)]
        for t in (1,2):
            pts,n,eff=h2(fit,fr,ADV,f'future{t}',f'games{t}')
            fr[f'points{t}']=pts;fr[f'games{t}']=n;fr[f'efficiency{t}']=eff
        fr['value']=fr.points1+.65*fr.points2
        for c in ['value','points1','points2']:
            fr[c+'_rank']=fr.groupby('case')[c].rank(method='min',ascending=False).astype(int)
        candidates.append(fr)
    f=pd.concat(candidates,ignore_index=True).merge(q[['id','player','published_fv','published_fv_rank']],on='id',validate='many_to_one')
    base=f[f.case.eq('unmodified')]
    ranks=q.set_index('id').two_stage_two_year_rank
    # Same frozen panel and no model/score differences in the baseline.
    assert base.id.map(ranks).eq(base.value_rank).all()
    out=f[['id','player','pos','case','published_fv','published_fv_rank','games1','efficiency1','points1','points2',
           'value_rank','points1_rank','points2_rank']].sort_values(['pos','id','case'])
    out.to_csv(a.out,index=False,float_format='%.6f')
    players={'brock purdy','dak prescott','joe burrow','jalen hurts','matthew golden','justin jefferson','malik nabers','george pickens','maxx crosby'}
    keep=out[out.player.isin(players)]
    print(keep.pivot(index=['pos','player','published_fv_rank'],columns='case',values='value_rank').to_string())
    print(out[out.case.eq('unmodified')&out.player.isin(players)][['player','games1','efficiency1','points1','value_rank','points1_rank','points2_rank']].to_string(index=False))

if __name__=='__main__':main()
