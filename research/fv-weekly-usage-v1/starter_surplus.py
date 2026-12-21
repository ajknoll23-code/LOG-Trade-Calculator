"""Outcome lens: realized weekly surplus above a LOG-sized starter pool, not waiver value."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from multi import ADV,ORIGINS,max_train_origin,norm,reg
from structure import h2
from exact import fetch_archived_raw,merge_official
from sources import read_inputs
from backtest import WEEKS, POS, REFRESH

POOLS={'dedicated':{'QB':12,'RB':24,'WR':24,'TE':12,'DL':24,'LB':24,'DB':24},
       'base':{'QB':24,'RB':30,'WR':30,'TE':12,'DL':24,'LB':24,'DB':24},
       'deeper':{'QB':24,'RB':36,'WR':36,'TE':18,'DL':32,'LB':32,'DB':32}}

def threshold(rows,slots):
    ordered=np.sort(np.asarray(rows,float))[::-1]
    if len(ordered)<slots:
        # No fabricated zero or zero-slot basis in an incomplete group.
        return np.nan
    return float(ordered[slots-1])

def seasons(plays):
    returns={k:defaultdict(dict) for k in POOLS}
    band=[]
    for year,panel in sorted(plays.items()):
        if year==2026:continue
        fr=[]
        for i,v in panel.items():
            h=v[['week','pos','points']].copy(); h['id']=i;fr.append(h)
        by=pd.concat(fr,ignore_index=True)
        assert not by.duplicated(['week','id']).any()
        for w,pos in by.groupby(['week','pos']):
            week,p=w
            v=pos.points.to_numpy()
            for label,slots in POOLS.items():
                floor=threshold(v,slots[p])
                assert np.isfinite(floor), f'{year}-{week} {p}: not enough positive-unit-snap receipts'
                band.append({'year':int(year),'week':int(week),'position':p,'pool':label,'floor':floor,'eligible':len(pos)})
                for i,z in zip(pos.id,v,strict=True):
                    last=returns[label][year].get(i,0.)
                    returns[label][year][i]=last+max(0,z-floor)*norm(year)
    return returns,pd.DataFrame(band)

def join_labels(data,pot):
    x=data.copy()
    for view,scores in pot.items():
        for t in (1,2):
            x[f'{view}_{t}']=[scores[y+t].get(i,0.) for y,i in zip(x.year,x.id,strict=True)]
    return x

def evaluate(d,forecasts):
    y=forecasts[['year','week','pos','id','weekly_1','weekly_2','two_stage_1','two_stage_2']]
    rows=[]
    for year in ORIGINS:
        for wk in WEEKS:
            for p in POS:
                tr=d[d.year.le(max_train_origin(year))&d.week.eq(wk)&d.pos.eq(p)]
                te=d[d.year.eq(year)&d.week.eq(wk)&d.pos.eq(p)].merge(y,on=['year','week','pos','id'],validate='one_to_one')
                assert tr.year.max()+2<year
                for policy in POOLS:
                    for t in (1,2):
                        ycol=f'{policy}_{t}'
                        te[f'surplus_direct_{t}']=reg(tr[REFRESH],tr[ycol],te[REFRESH]).clip(0)
                        te[f'surplus_stage_{t}']=h2(tr,te,ADV,ycol,f'games{t}')[0]
                    truth=te[f'{policy}_1']+.65*te[f'{policy}_2']
                    z={'origin':int(year),'week':int(wk),'pos':p,'starter_pool':policy,'rows':len(te)}
                    for name in ('weekly','two_stage','surplus_direct','surplus_stage'):
                        v=te[name+'_1']+.65*te[name+'_2']
                        z[name+'_rho']=float(spearmanr(v,truth).statistic)
                        z[name+'_top12']=len(set(v.nlargest(12).index)&set(truth.nlargest(12).index))/12
                    rows.append(z)
    return pd.DataFrame(rows)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('raw',type=Path)
    ap.add_argument('features',type=Path);ap.add_argument('forecast',type=Path)
    ap.add_argument('--cache',type=Path,required=True);ap.add_argument('--out',type=Path,default=Path('starter-surplus-receipt.json'))
    a=ap.parse_args();d,*_=pd.read_pickle(a.features);d=d[d.year.le(2023)].copy();prev=pd.read_csv(a.forecast)
    if a.cache.exists():
        labels,floors=pd.read_pickle(a.cache)
    else:
        scoring=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        raw,bad,s,c,h,ids=fetch_archived_raw(a.raw,a.data,scoring)
        _,_,proxy,v,_=read_inputs(a.data,scoring,True)
        use,*_=merge_official(v,proxy,s,raw,bad,ids)
        labels,floors=seasons(use)
        pd.to_pickle((labels,floors),a.cache)
    x=evaluate(join_labels(d,labels),prev)
    sums=x.groupby(['pos','starter_pool']).mean(numeric_only=True).reset_index()
    print(sums.loc[sums.starter_pool.eq('base'),['pos','weekly_rho','two_stage_rho','surplus_direct_rho','surplus_stage_rho']].round(4))
    print(floors.groupby(['position','pool']).floor.median().unstack().round(2))
    r={'data':json.loads(x.to_json(orient='records')),'floor_distributions':json.loads(floors.groupby(['position','pool']).floor.agg(['median','min','max','size']).reset_index().to_json(orient='records'))}
    a.out.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
