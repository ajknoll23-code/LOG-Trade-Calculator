"""Exploratory: separately target near-term and dynasty production."""
import argparse
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS,WEEKS,REFRESH,USAGE
from multi import ADV,ORIGINS,reg
from exact import fetch_archived_raw
from structure import h2

def attach_nearby(v,receipts):
    d=v.copy();a=[];g=[]
    # Aggregate the next *calendar* weeks (known byes included in realized amount).
    for y,w,i in zip(d.year,d.week,d.id,strict=True):
        table=receipts[y]
        target=0.;played=0
        for k in range(w+1,w+4):
            if (k,i) in table:
                n=table[k,i][0]
                target+=n
                # count positive/negative scoring appearances, not snap starts.
                played+=int(abs(n)>.011)
        a.append(target);g.append(played)
    d['near3']=np.asarray(a);d['point_appearances3']=np.asarray(g)
    return d

def compare(d,forecasts):
    cats=('now_ppg_scaled','weekly_near','role_near','avail_near','dynasty_two_stage')
    out=[]
    for y in ORIGINS:
        for w in WEEKS:
            for p in POS:
                tr=d[d.year.lt(y)&d.week.eq(w)&d.pos.eq(p)]
                te=d[d.year.eq(y)&d.week.eq(w)&d.pos.eq(p)].copy()
                assert tr.year.max()<y
                f=forecasts[forecasts.year.eq(y)&forecasts.week.eq(w)&forecasts.pos.eq(p)][['id','two_stage_1','two_stage_2']]
                x=te.merge(f,on='id',validate='one_to_one')
                assert len(x)==len(te)
                x['now_ppg_scaled']=x.current_ppg*3
                x['weekly_near']=reg(tr[REFRESH],tr.near3,x[REFRESH]).clip(0)
                x['role_near']=reg(tr[USAGE],tr.near3,x[USAGE]).clip(0)
                # Use the same two-stage structure, but playable weeks max at three.
                available=reg(tr[ADV],tr.point_appearances3,x[ADV]).clip(0,3)
                ok=tr.point_appearances3.gt(0)
                score_when=reg(tr.loc[ok,ADV],tr.loc[ok,'near3']/tr.loc[ok,'point_appearances3'],x[ADV]).clip(0)
                x['avail_near']=available*score_when
                x['dynasty_two_stage']=x.two_stage_1+.65*x.two_stage_2
                actual=x.near3
                dyn=x.future1+.65*x.future2
                label={'year':y,'week':w,'pos':p,'n':len(x)}
                for m in cats:
                    label[m+'_near_rho']=float(spearmanr(x[m],actual).statistic)
                    label[m+'_dyn_rho']=float(spearmanr(x[m],dyn).statistic)
                    label[m+'_near_top12']=len(set(actual.nlargest(12).index)&set(x[m].nlargest(12).index))/12
                current=set(x.dynasty_two_stage.nlargest(12).index)
                near=set(x.avail_near.nlargest(12).index)
                label['top12_disagreement']=len(current-near)
                out.append(label)
    return pd.DataFrame(out)

def main():
    p=argparse.ArgumentParser()
    for name in ('data','raw','features','forecasts'):
        p.add_argument(name,type=Path)
    p.add_argument('--out',type=Path,default=Path('two-clocks-receipt.json'));a=p.parse_args()
    w=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
    r,*_=fetch_archived_raw(a.raw,a.data,w)
    d,*_=pd.read_pickle(a.features)
    d=d[d.year.le(2023)]
    d=attach_nearby(d,r)
    prev=pd.read_csv(a.forecasts)
    x=compare(d,prev)
    print(x.groupby('pos')[[c for c in x if c.endswith('_near_rho') or c=='top12_disagreement']].mean().round(4))
    print(x[[c for c in x if c.endswith('_dyn_rho')]].mean().round(4))
    a.out.write_text(x.to_json(orient='records',indent=2)+'\n')
if __name__=='__main__':main()
