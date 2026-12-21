"""Established-WR shadow: 50% weekly forecast against the fixed prior. Never writes prices."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from evaluate import shared_clocks

def cohort(d):
    return d.loc[d.pos.eq('WR') & d.age.between(24,30) &
                 d.prior_games.ge(12) & d.current_games.ge(4)].copy()

def score(d):
    d=d.copy()
    d['fixed']=d.fixed_1+.65*d.fixed_2
    d['updated']=d.update_50_1+.65*d.update_50_2
    d['weekly']=d.weekly_1+.65*d.weekly_2
    return d

def cell(z):
    a,b=np.triu_indices(len(z),1)
    truth=np.sign(np.round(z.actual.to_numpy()[a]-z.actual.to_numpy()[b],8))
    v={}
    for k in ('fixed','updated','weekly'):
        p=z[k].to_numpy()
        direction=np.sign(np.round(p[a]-p[b],8))
        valid=truth!=0
        v[k+'_rank']=float(spearmanr(p,z.actual).statistic)
        v[k+'_pair']=float(np.where(direction[valid]==truth[valid],1.,np.where(direction[valid]==0.,.5,0.)).mean())
        v[k+'_mae']=float((z[k]-z.actual).abs().mean())
    return v

def main():
    ap=ArgumentParser();ap.add_argument('data',type=Path);out=ap.parse_args().data
    d=score(cohort(shared_clocks(pd.read_csv(out/'historical-forecasts.csv'))))
    d['actual']=d.future1+.65*d.future2
    d=d.dropna(subset=['actual','fixed','updated','weekly'])
    rows=[]
    modes=['established','prior_top12']
    for (year,week),g in d.groupby(['year','week']):
        for mode in modes:
            tmp=g if mode=='established' else g.sort_values(['fixed','id'], ascending=[False,True]).head(12)
            if len(tmp)<8 or tmp.actual.nunique()<2:continue
            rows.append({'year':int(year),'week':int(week),'cohort':mode,'n':len(tmp),**cell(tmp)})
    r=pd.DataFrame(rows)
    keys=[k for k in r if k.endswith(('_rank','_pair','_mae'))]
    result={}
    for mode,g in r.groupby('cohort'):
        by=g.groupby('year')[keys].mean()
        result[mode]={'annual':json.loads(by.round(4).to_json(orient='index')),
                      'all_years_equal':by.mean().round(4).to_dict(),
                      'n_receiver_snapshots':int(g.n.sum()),
                      'heldout_years':sorted(int(x) for x in g.year.unique())}
    b=score(cohort(pd.read_csv(out/'archive-paired-rows.csv')))
    blocks=[]
    for label,base in [('all_available',b),('three_exact_receipts',b[b.actual_outcome_receipt.eq(3)])]:
        for w,g in base[base.week.isin([5,8,11])].groupby('week'):
            assert len(g)>=8
            keys=['fv','fixed','updated','weekly','stage']
            blocks.append(dict(sample=label,week=int(w),n=len(g),**{k:round(float(spearmanr(g[k],g.target).statistic),4) for k in keys}))
    c=score(cohort(shared_clocks(pd.read_csv(out/'current-forecasts.csv').query('year==2026 and week==14')))).sort_values('id')
    for k in ['fixed','updated','weekly','stage']:
        c[k+'_rank']=c[k].rank(ascending=False,method='min').astype(int)
    cols=['id','age','prior_games','current_games','fixed','updated','weekly','stage','fixed_rank','updated_rank','weekly_rank','stage_rank']
    print(json.dumps({'scope':result,'three_week_real_boards':blocks,'week14_field_of_wr':len(c),
      'current_cases':json.loads(c[c.id.isin(['00-0036322','00-0036554'])][cols].round(3).to_json(orient='records'))},indent=2))
if __name__=='__main__':main()
