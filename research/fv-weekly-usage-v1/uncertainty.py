"""Chronological forecast-range calibration; not a price range, no user-facing guarantees."""
from argparse import ArgumentParser
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd

BAND=.8
def normalized_resid(row):
    scale=np.sqrt(np.maximum(row.pred,20.))
    return (row.actual-row.pred).abs()/scale

def quantile(values,coverage=BAND):
    xs=np.sort(np.asarray(values,float))
    k=min(len(xs),math.ceil((len(xs)+1)*coverage)-1)
    return float(xs[max(0,min(k,len(xs)-1))])

def context(d):
    out=d.copy()
    out['bucket']=out.groupby(['pos','year','week']).pred.rank(pct=True).gt(.75).astype(int)
    out['trusted_work']=out.prior_games.ge(8)&out.current_games.ge(5)
    out['resid']=normalized_resid(out)
    return out

def interval(cal,v,scheme):
    a=cal[cal.pos.eq(v.pos)&cal.week.eq(v.week)]
    if len(a)<35:a=cal[cal.pos.eq(v.pos)]
    if len(a)<35:a=cal
    if scheme=='bucket':
        a2=a[a.bucket.eq(v.bucket)]
        if len(a2)>=40:a=a2
    if scheme=='bucket_work':
        a2=a[a.bucket.eq(v.bucket)]
        a3=a2[a2.trusted_work.eq(v.trusted_work)]
        if len(a3)>=40:a=a3
        elif len(a2)>=40:a=a2
    scaled=quantile(a.resid,.8)
    width=scaled*np.sqrt(max(v.pred,20.))
    return (v.pred-width,v.pred+width,len(a))

def predictions(d,cal,methods=('pos','bucket','bucket_work')):
    result=[]
    for a in d.itertuples():
        for m in methods:
            lo,hi,n=interval(cal,a,m)
            result.append((a.id,a.pos,a.year,a.week,a.bucket,a.trusted_work,m,n,a.pred,a.actual,lo,hi))
    x=pd.DataFrame(result,columns=['id','pos','year','week','bucket','stable','method','n_calibration','pred','actual','lo','hi'])
    x['covered']=x.actual.between(x.lo,x.hi,inclusive='both').where(x.actual.notna())
    x['width']=x.hi-x.lo
    return x

def main():
    a=ArgumentParser();a.add_argument('detail',type=Path);a.add_argument('board',type=Path)
    a.add_argument('--out',type=Path,default=Path('interval-receipt.json'));a.add_argument('--current',type=Path)
    s=a.parse_args()
    d=pd.read_csv(s.detail)
    d['pred']=d.two_stage_1+.65*d.two_stage_2;d['actual']=d.future1+.65*d.future2;d=context(d)
    tr=[]
    for y in (2021,2022,2023):
        c=d[d.year.le(y-3)];assert c.year.max()+2<y
        tr.append(predictions(d[d.year.eq(y)],c))
    x=pd.concat(tr,ignore_index=True)
    x['covered']=x.covered.astype(float)
    stats=x.groupby(['method','pos','year'])[['covered','width']].mean().reset_index()
    by=x.groupby(['method','pos','bucket'])[['covered','width']].mean().reset_index()
    print(x.groupby(['method'])[['covered','width']].mean().round(4))
    props={'season_coverage':json.loads(stats.to_json(orient='records')),'by_rank_band':json.loads(by.to_json(orient='records'))}
    if s.current:
        b=pd.read_csv(s.board)
        b['pred']=b.two_stage_two_year;b['actual']=np.nan;b=context(b)
        y=predictions(b,d[d.year.le(2023)],('bucket',)).merge(b[['id','player']],on='id',validate='one_to_one')
        # Assert missing future labels are not accidentally interpreted as non-coverage.
        assert y.actual.isna().all() and y.covered.isna().all()
        y[['id','player','pos','year','week','n_calibration','pred','lo','hi']].to_csv(s.current,index=False,float_format='%.6f')
    s.out.write_text(json.dumps(props,indent=2)+'\n')
if __name__=='__main__':main()
