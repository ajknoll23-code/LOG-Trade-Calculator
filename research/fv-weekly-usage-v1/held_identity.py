"""Stress case: same chronological embargo, also exclude test player IDs from fitting."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS,WEEKS,REFRESH
from multi import ADV,ORIGINS,max_train_origin,reg
from structure import h2

PARTS=5
def bucket(s):
    return int.from_bytes(hashlib.sha256(('LOG-2026-HOLD-'+s).encode('ascii')).digest()[:4],'big')%PARTS

def strict_predict(d):
    f=d.copy();f['group']=f.id.map(bucket)
    result=[]
    for y in ORIGINS:
        for w in WEEKS:
            for p in POS:
                train=f[f.year.le(max_train_origin(y))&f.week.eq(w)&f.pos.eq(p)]
                test=f[f.year.eq(y)&f.week.eq(w)&f.pos.eq(p)]
                for k in range(PARTS):
                    tr=train[train.group.ne(k)]
                    te=test[test.group.eq(k)].copy()
                    assert not (set(tr.id)&set(te.id))
                    assert tr.year.max()+2<y
                    if te.empty:continue
                    for t in (1,2):
                        te[f'weekly_{t}']=reg(tr[REFRESH],tr[f'future{t}'],te[REFRESH]).clip(0)
                        te[f'two_stage_{t}']=h2(tr,te,ADV,f'future{t}',f'games{t}')[0]
                    result.append(te)
    out=pd.concat(result,ignore_index=True)
    assert not out.duplicated(['year','week','pos','id']).any()
    expected=len(f[f.year.isin(ORIGINS)])
    assert len(out)==expected
    return out

def grade(x):
    cells=[]
    for (y,p,w),s in x.groupby(['year','pos','week']):
        for name,g in (('all',s),('upper_prior',s.nlargest(24,'prior_total')),('low_prior',s[s.prior_games.lt(4)])):
            if len(g)<8:continue
            a=g.future1+.65*g.future2
            row={'year':int(y),'pos':p,'week':int(w),'sample':name,'n':len(g)}
            for m in ('weekly','two_stage'):
                v=g[m+'_1']+.65*g[m+'_2']
                row[m+'_rho']=float(spearmanr(a,v).statistic)
                row[m+'_mae']=float(abs(a-v).mean())
            cells.append(row)
    return pd.DataFrame(cells)

def main():
    p=ArgumentParser();p.add_argument('features',type=Path);p.add_argument('--out',type=Path,default=Path('identity-holdout-receipt.json'))
    a=p.parse_args();d,*_=pd.read_pickle(a.features)
    x=strict_predict(d)
    r=grade(x)
    print(r[r['sample'].eq('all')].groupby('pos')[['weekly_rho','two_stage_rho']].mean().round(4))
    r.to_json(a.out,orient='records',indent=2)
if __name__=='__main__':main()
