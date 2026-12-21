"""Sensitivity: verify cadence settings and newly eligible players without invented pre-debut ranks."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS
from cadence import WEEKLY
from multi import ORIGINS,predict

ALPHAS=(.2,.4,.6,1.)
def new_players(a):
    fr=a.sort_values('week').groupby('id').first()
    return fr[fr.week.between(5,12)][['week','pos','future1','future2']]
def archive(p):
    out=[]
    for y,g in p.groupby('year'):
        f=g[g.week.eq(4)][['id','pos','future1','future2']].drop_duplicates('id').set_index('id')
        g=g.copy();g['score']=g.two_stage_1+.65*g.two_stage_2
        new=new_players(g)
        for pos in POS:
            for label,states in [('fixed_week4',f[f.pos.eq(pos)]),('debut_weeks5_12',new[new.pos.eq(pos)])]:
                if len(states)<8:continue
                a=g[g.id.isin(states.index)].pivot(index='id',columns='week',values='score').reindex(states.index)
                a=a.reindex(columns=WEEKLY).ffill(axis=1)
                started_idx=a.apply(lambda v:v.first_valid_index(),axis=1).to_numpy()
                vals=a.to_numpy()
                gold=(states.future1+.65*states.future2).to_numpy()
                first=np.array([r[np.where(np.isfinite(r))[0][0]] for r in vals])
                for mode in ('freeze',*ALPHAS):
                    old=np.full(len(a),np.nan)
                    for j,w in enumerate(WEEKLY):
                        v=vals[:,j]; usable=np.isfinite(v)
                        alpha=0. if mode=='freeze' else float(mode)
                        res=np.where(usable,np.where(np.isfinite(old),alpha*v+(1-alpha)*old,first),np.nan)
                        test=usable&(started_idx<w)
                        if test.sum()>=8 and np.unique(gold[test]).size>=2 and np.unique(res[test]).size>=2:
                            changes=np.nan
                            if np.count_nonzero(test&np.isfinite(old))>=8:
                                keep=test&np.isfinite(old)
                                r0=pd.Series(old[keep]).rank(pct=True).to_numpy()
                                r1=pd.Series(res[keep]).rank(pct=True).to_numpy()
                                changes=float((abs(r0-r1)>.05).mean())
                            out.append({'year':int(y),'week':int(w),'pos':pos,'sample':label,'policy':str(mode),'n':int(test.sum()),
                                        'rank':float(spearmanr(res[test],gold[test]).statistic),
                                        'churn_over_5pp':changes})
                        old=res
    return pd.DataFrame(out)
def main():
    p=ArgumentParser();p.add_argument('weekly_features',type=Path);p.add_argument('--pred',type=Path);p.add_argument('--out',type=Path,default=Path('debut-cadence-receipt.json'))
    a=p.parse_args()
    if a.pred and a.pred.exists():g=pd.read_pickle(a.pred)
    else:
        d=pd.read_pickle(a.weekly_features);g=predict(d,ORIGINS,WEEKLY)
        if a.pred:g.to_pickle(a.pred)
    x=archive(g)
    agg=x.groupby(['sample','policy'])[['rank','churn_over_5pp','n']].mean().reset_index()
    print(agg.round(5).to_string(index=False))
    a.out.write_text(json.dumps({'mean':json.loads(agg.to_json(orient='records')),
        'year':json.loads(x.groupby(['sample','policy','year','pos']).mean(numeric_only=True).reset_index().to_json(orient='records'))},indent=2)+'\n')
if __name__=='__main__':main()
