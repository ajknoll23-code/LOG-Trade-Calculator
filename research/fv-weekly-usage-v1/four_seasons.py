"""Exploratory long-horizon sensitivity with strictly matured four-year labels."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS,WEEKS,REFRESH
from exact import fetch_archived_raw,merge_official
from multi import ADV,norm,reg
from sources import read_inputs
from structure import h2

YEARS=(2019,2020,2021)
WEIGHTS=(1.,.65,.45,.30)

def labels(d,exact,units,dropped):
    x=d[d.year.le(2021)].copy()
    for t in (3,4):
        points=[];games=[];bad=[]
        for y,i in zip(x.year,x.id,strict=True):
            f=y+t
            points.append(exact[f].get(i,0.)*norm(f))
            # Units absent only when complete exact match receipts exist.
            games.append((len(units[f][i]) if i in units[f] else 0)*norm(f))
            bad.append(i in dropped.get(f,set()))
        x[f'future{t}']=points;x[f'games{t}']=games;x[f'bad{t}']=bad
    return x

def evaluate(d,short):
    result=[]
    cols=['id','year','week','pos','two_stage_1','two_stage_2','weekly_1','weekly_2']
    for y in YEARS:
        for w in WEEKS:
            for p in POS:
                tr=d[d.year.le(y-5)&d.week.eq(w)&d.pos.eq(p)&~d.bad3&~d.bad4].copy()
                z=d[d.year.eq(y)&d.week.eq(w)&d.pos.eq(p)&~d.bad3&~d.bad4].copy()
                recent=short[(short.year.eq(y))&(short.week.eq(w))&(short.pos.eq(p))][cols]
                z=z.merge(recent,on=['id','year','week','pos'],validate='one_to_one')
                assert tr.year.max()+4<y,len(tr)
                total=sum(tr[f'future{t}']*WEIGHTS[t-1] for t in range(1,5))
                z['four_direct']=reg(tr[REFRESH],total,z[REFRESH]).clip(0)
                z['four_stage']=sum(h2(tr,z,ADV,f'future{t}',f'games{t}')[0]*WEIGHTS[t-1] for t in range(1,5))
                z['two_stage']=z.two_stage_1+.65*z.two_stage_2
                z['two_scoring']=z.weekly_1+.65*z.weekly_2
                for cohort,s in [('all',z),('young',z[z.age.lt(25)]),('upper_prior',z.nlargest(24,'prior_total'))]:
                    if len(s)<8:continue
                    actual=sum(s[f'future{t}']*WEIGHTS[t-1] for t in range(1,5))
                    row={'year':int(y),'week':int(w),'pos':p,'scope':cohort,'rows':len(s),'train_years':list(sorted(int(i) for i in tr.year.unique()))}
                    for name in ('two_scoring','two_stage','four_direct','four_stage'):
                        row[name]=float(spearmanr(actual,s[name]).statistic)
                    result.append(row)
    return pd.DataFrame(result)

def main():
    p=ArgumentParser()
    for n in ('data','raw','features','short'):
        p.add_argument(n,type=Path)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('four-season-receipt.json'))
    a=p.parse_args()
    two,*_=pd.read_pickle(a.features)
    if a.cache.exists():
        d=pd.read_pickle(a.cache)
    else:
        scoring=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        r,bad,official,*more=fetch_archived_raw(a.raw,a.data,scoring)
        ids=more[-1]
        _,_,proxy,use,_=read_inputs(a.data,scoring,True)
        verified,dropped,_=merge_official(use,proxy,official,r,bad,ids)
        d=labels(two,official,verified,dropped)
        d.to_pickle(a.cache)
    short=pd.read_csv(a.short)
    eval_=evaluate(d,short)
    print(eval_[eval_.scope.eq('all')].groupby('pos')[['two_scoring','two_stage','four_direct','four_stage']].mean().round(4))
    eval_.to_json(a.out,orient='records',indent=2)
if __name__=='__main__':main()
