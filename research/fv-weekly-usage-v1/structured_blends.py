"""Exploratory cross-check of restrained structural blends."""
from argparse import ArgumentParser
from pathlib import Path
import pandas as pd
import numpy as np
from scipy.stats import spearmanr
from paired_order import compare

MODELS=('weekly','stage','rank_midpoint','score_year1_stage_year2','rank_adaptive_top','rank_rb_top_guard')
W=.65
def pct(v):
    return v.rank(method='average',pct=True)
def forecasts(g):
    weekly=g.weekly_1+W*g.weekly_2; stage=g.two_stage_1+W*g.two_stage_2
    rank_w=pct(weekly);rank_s=pct(stage)
    prior=pct(g.fixed_1)
    # Smoothly attenuate the role component at the expensive end.
    q=.70-.50/(1+np.exp(-(prior-.75)/.10))
    rb=np.where(g.pos.eq('RB'),q,.67)
    return {'weekly':weekly,'stage':stage,'rank_midpoint':.5*rank_s+.5*rank_w,
            'score_year1_stage_year2':g.weekly_1+W*g.two_stage_2,
            'rank_adaptive_top':q*rank_s+(1-q)*rank_w,'rank_rb_top_guard':rb*rank_s+(1-rb)*rank_w}
def assess(table):
    out=[]
    for (y,p,w),g in table.groupby(['year','pos','week']):
        signals=forecasts(g)
        cases={'all':g.index,'prior_top24':g.nlargest(24,'fixed_1').index,
               'low_prior':g[g.prior_games.lt(4)].index,'veteran':g[g.prior_games.ge(8)].index}
        for tag,idx in cases.items():
            if len(idx)<8:continue
            ref=g.loc[idx]
            outcome=ref.future1+W*ref.future2
            r={'year':int(y),'pos':p,'week':int(w),'pool':tag,'n':len(idx)}
            for k,v in signals.items():
                q=v.loc[idx]
                r[k+'_rho']=float(spearmanr(q,outcome).statistic)
                n,win=compare(outcome,q)
                r[k+'_pairs']=win/n
                r[k+'_top12']=len(set(q.nlargest(12).index)&set(outcome.nlargest(12).index))/min(len(idx),12)
            out.append(r)
    return pd.DataFrame(out)

def main():
    p=ArgumentParser();p.add_argument('detail',type=Path);p.add_argument('--out',type=Path,default=Path('structured-blends-receipt.json'));a=p.parse_args()
    x=assess(pd.read_csv(a.detail))
    for pool in ('all','prior_top24'):
        print(pool,x[x.pool.eq(pool)].groupby('pos')[[m+'_rho' for m in MODELS]].mean().round(4).to_string())
    x.to_json(a.out,orient='records',indent=2)
if __name__=='__main__':main()
