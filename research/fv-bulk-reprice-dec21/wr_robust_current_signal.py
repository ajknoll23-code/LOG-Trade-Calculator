"""Career model with capped weekly scoring as a feature, not as an outcome."""
from argparse import ArgumentParser
from pathlib import Path
import json
import pandas as pd
from evaluate import shared_clocks
from exact import fetch_archived_raw,merge_official,filter_unsafe
from sources import read_inputs
from established_wr_two_season_prior import (attach,forecast,evaluate,arrange,TIMES,NEW,ADV,REFRESH,reg,max_train_origin,mean)

FIELDS=('week','points','share','role','second','team','pos')
CAP=25.
FIT_NAMES=['fixed','weekly','two_stage','career_direct','career_staged']

def capped_source(f,cut):
    z={k:f.loc[f.week.le(cut),k].to_numpy(copy=True) for k in FIELDS}
    z['points']=z['points'].clip(None,CAP)
    return z

def recolor(f,data):
    result=[]
    for (y,w),g in f.groupby(['year','week']):
        h=g.copy().sort_values('id').reset_index(drop=True)
        cols=['current_ppg','recent_ppg','score_season_shrunk']
        for j,i in enumerate(h.id):
            now=data[y].get(i)
            if now is None:continue
            now=capped_source(now,w)
            if not len(now['points']):continue
            old=h.loc[j,'prior_ppg']
            n=min(int(h.loc[j,'prior_games']),6)
            recent=now['points'][now['week']>=w-4][-4:]
            h.loc[j,cols]=[mean(now['points']),mean(recent) if len(recent) else mean(now['points']),
                           (now['points'].sum()+old*n)/(len(now['points'])+n)]
        result.append(h)
    return pd.concat(result,ignore_index=True)

def forecast_with_refit(train,given):
    full=forecast(train,given)
    for (y,w),g in full.groupby(['year','week']):
        tr=train[train.year.le(max_train_origin(y))&train.week.eq(w)&train.pos.eq('WR')]
        assert len(tr)>=70 and tr.year.max()+2<y
        for k in (1,2):
            full.loc[g.index,'weekly_'+str(k)]=reg(tr[REFRESH],tr['future'+str(k)],g[REFRESH]).clip(0)
    return full

def paired_eval(raw,robust,scope,weights):
    take=['year','week','id',*[k+'_'+str(y) for k in ('weekly','career_direct','career_staged') for y,w in weights]]
    a=raw.merge(robust[take],on=['year','week','id'],suffixes=('','_capped'),validate='one_to_one')
    assert len(a)==len(raw)==len(robust)
    orig=evaluate(a,scope,weights)
    caps=a.copy()
    for k in ('weekly','career_direct','career_staged'):
        for y,w in weights:
            c=k+'_'+str(y)
            caps[c]=caps[c+'_capped']
    hist=evaluate(caps,scope,weights)
    new=[]
    for o,h in zip(orig,hist,strict=True):
        assert {k:v for k,v in o.items() if k!='evaluation'}=={k:v for k,v in h.items() if k!='evaluation'}
        o['evaluation'].update({k+'_capped':v for k,v in h['evaluation'].items()
                                if k in ('weekly','career_direct','career_staged')})
        new.append(o)
    return new

def main():
    p=ArgumentParser()
    for k in ('sources','history','latest','career'):p.add_argument(k,type=Path)
    a=p.parse_args()
    score=json.loads((a.sources/'scoring.json').read_text())['scoring_settings']
    raw,bad,exact,coverage,hashes,gsis=fetch_archived_raw(a.sources/'raw',a.sources,score)
    date,born,proxy,use,grid=read_inputs(a.sources,score,True)
    amended,dropped,align=merge_official(use,proxy,exact,raw,bad,gsis)
    prior={(y,i):[float(e.points.sum()),mean(e.points),mean(e.role),float(len(e))]
            for y,g in amended.items() for i,e in g.items() if y<=2024}
    hist=filter_unsafe(arrange(date,born,exact,amended,False,TIMES),dropped)[0]
    training=attach(hist[hist.pos.eq('WR')],prior)
    robust=recolor(training,amended)
    result=[]
    for y,label in NEW:
        b=attach(pd.read_csv(a.latest/f'newest-wr-clock-{y}.csv'),prior)
        result+=paired_eval(forecast(training,b),forecast_with_refit(robust,recolor(b,amended)),label,[(1,1)])
    base=pd.read_csv(a.history/'historical-forecasts.csv')
    b=attach(base[base.pos.eq('WR')].copy(),prior)
    result+=paired_eval(forecast(training,b),forecast_with_refit(robust,recolor(b,amended)),'two_year_18_23',[(1,1),(2,.65)])
    c=pd.read_csv(a.history/'current-forecasts.csv').query('year==2026 and week==14 and pos=="WR"')
    live=forecast_with_refit(robust,recolor(attach(c,prior),amended))
    live['capped_weekly']=live.weekly_1+.65*live.weekly_2
    live['capped_career']=live.career_staged_1+.65*live.career_staged_2
    live[['id','age','prior_games','current_games','current_ppg','capped_weekly','capped_career']].to_csv(a.career/'capped-current.csv',index=False)
    print(json.dumps({'point_cap':CAP,'training_feature_current_week_only':True,
      'outcomes_original_official_LOG_points':True,'windows':result},indent=2,allow_nan=False))
if __name__=='__main__':main()
