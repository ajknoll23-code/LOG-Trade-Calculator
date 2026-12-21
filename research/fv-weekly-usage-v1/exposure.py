"""Does modeling snap exposure beat the simpler games x points model?"""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from backtest import WEEKS,POS,REFRESH
from sources import read_inputs
from exact import fetch_archived_raw,merge_official,filter_unsafe
from multi import ORIGINS,ADV,max_train_origin,norm,reg,arrange
from structure import h2

FULL={'QB':.55,'RB':.35,'WR':.55,'TE':.45,'DL':.50,'LB':.65,'DB':.65}
CAND=('weekly','two_stage','full_snap','split_exposure')
def make_labels(data,plays,scores):
    out=data.copy()
    label={}
    # Position thresholds depend on the historical offer timestamp position,
    # not on a future labeled role; evaluate each feasible threshold once.
    for y,s in plays.items():
        for i,d in s.items():
            if d.empty:continue
            pct=d.share.to_numpy()
            pts=d.points.to_numpy()
            base=(float(pct.sum())*norm(y),float(scores[y].get(i,0)-pts.sum())*norm(y))
            parts={}
            for size in sorted(set(FULL.values())):
                flag=pct>=size
                parts[size]=(float(np.count_nonzero(flag))*norm(y),float(np.count_nonzero(~flag))*norm(y),
                             float(pts[flag].sum())*norm(y),float(pts[~flag].sum())*norm(y))
            label[(y,i)]=(base,parts)
    for n in (1,2):
        results=[]
        for y,i,p in zip(out.year,out.id,out.pos,strict=True):
            if y>=2026:
                results.append([np.nan]*6)
                continue
            lookup=label.get((y+n,i))
            if not lookup:
                # Complete team-season receipt and resolved ID; assign zero
                # observed NFL snap exposure. Rare ST/fantasy points can survive.
                results.append([0.,float(scores[y+n].get(i,0))*norm(y+n),0.,0.,0.,0.])
            else:results.append([*lookup[0],*lookup[1][FULL[p]]])
        cols=[f'{c}{n}' for c in ('snap_equiv','residual','high_g','low_g','high_p','low_p')]
        out[cols]=np.asarray(results)
    return out

def ridge_weighted(x,y,z,weights):
    fitter=make_pipeline(StandardScaler(),Ridge(alpha=20))
    return fitter.fit(x,y,ridge__sample_weight=weights).predict(z)

def exposure(train,test,k):
    snap=train[f'snap_equiv{k}']
    future=train[f'future{k}']
    remainder=train[f'residual{k}']
    groups=(('high',.35),('low',.25))
    snap_pred=reg(train[ADV],snap,test[ADV]).clip(0,18.125)
    sufficient=snap.ge(.25)
    sample=(snap.loc[sufficient]/6).clip(.05,1)
    conditional=(future.loc[sufficient]-remainder.loc[sufficient])/snap.loc[sufficient]
    center=float((conditional*sample).sum()/sample.sum())
    adjusted=((future.loc[sufficient]-remainder.loc[sufficient])+2*center)/(snap.loc[sufficient]+2.)
    efficiency=ridge_weighted(train.loc[sufficient,ADV],adjusted,test[ADV],sample).clip(0)
    other=reg(train[REFRESH],remainder,test[REFRESH])
    full=(snap_pred*efficiency+other).clip(0)
    appeared=[]
    rate=[]
    for group,floor in groups:
        games=train[f'{group}_g{k}']
        points=train[f'{group}_p{k}']
        ok=games.gt(0)
        count=reg(train[ADV],games,test[ADV]).clip(0,18.125)
        pri=float((points.loc[ok]/games.loc[ok]).median())
        target=(points.loc[ok]+2*pri)/(games.loc[ok]+2.)
        weight=(games.loc[ok]/6).clip(floor,1.)
        per=ridge_weighted(train.loc[ok,ADV],target,test[ADV],weight).clip(0)
        appeared.append(count);rate.append(per)
    total=np.sum(appeared,axis=0).clip(.01)
    scale=np.minimum(1,18.125/total)
    split=(scale*(appeared[0]*rate[0]+appeared[1]*rate[1])+other).clip(0)
    return full,split

def runs(z,years=ORIGINS):
    chunks=[]
    for y in years:
        for w in ((14,) if y==2026 else WEEKS):
            for p in POS:
                tr=z[z.year.le(max_train_origin(y))&z.pos.eq(p)&z.week.eq(w)]
                ans=z[z.year.eq(y)&z.pos.eq(p)&z.week.eq(w)].copy()
                for i in (1,2):
                    ans[f'weekly_{i}']=reg(tr[REFRESH],tr[f'future{i}'],ans[REFRESH]).clip(0)
                    ans[f'two_stage_{i}']=h2(tr,ans,ADV,f'future{i}',f'games{i}')[0]
                    ans[f'full_snap_{i}'],ans[f'split_exposure_{i}']=exposure(tr,ans,i)
                chunks.append(ans)
    return pd.concat(chunks,ignore_index=True)

def outcome(f):
    out=[]
    for (y,p,w),a in f.groupby(['year','pos','week']):
        for target,d in [('all',a),('prior_top24',a.nlargest(24,'prior_total'))]:
            actual=d.future1+.65*d.future2
            row={'year':int(y),'pos':p,'week':int(w),'n':len(d),'cohort':target}
            for name in CAND:
                q=d[name+'_1']+.65*d[name+'_2']
                row[name+'_rho']=float(q.corr(actual,method='spearman'))
                row[name+'_mae']=float(abs(q-actual).mean())
                row[name+'_top12']=len(set(q.nlargest(12).index)&set(actual.nlargest(12).index))/12
            out.append(row)
    return pd.DataFrame(out)

def main():
    p=ArgumentParser();p.add_argument('data',type=Path);p.add_argument('raw',type=Path)
    p.add_argument('--cache',type=Path,required=True);p.add_argument('--out',type=Path,default=Path('exposure-receipt.json'))
    a=p.parse_args()
    if a.cache.exists():z=pd.read_pickle(a.cache)
    else:
        weights=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        raw,bad,exact,counts,hashes,gsis=fetch_archived_raw(a.raw,a.data,weights)
        date,born,proxy,use,_=read_inputs(a.data,weights,True)
        amended,dropped,_=merge_official(use,proxy,exact,raw,bad,gsis)
        d=arrange(date,born,exact,amended,False)
        d,n=filter_unsafe(d,dropped)
        z=make_labels(d,amended,exact)
        assert not z.isna().any().any()
        z.to_pickle(a.cache)
    r=outcome(runs(z));print(r[r.cohort.eq('all')].groupby('pos')[[m+'_rho' for m in CAND]].mean().round(4).to_string())
    a.out.write_text(r.to_json(orient='records',indent=2)+'\n')
if __name__=='__main__':main()
