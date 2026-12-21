"""Exploratory conservative nonlinear challenge to the linear shadow model."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from scipy.stats import spearmanr
from backtest import POS,WEEKS,REFRESH
from multi import ORIGINS,ADV,max_train_origin,reg
from structure import h2

MONO_POSITIVE={'prior_total','prior_ppg','prior_games','current_ppg','current_games',
              'recent_ppg','score_season_shrunk','snap_reliable','two_year_game_rate'}
def tree(x,y,z,special=None):
    constraint={c:1 if c in MONO_POSITIVE else -1 if c=='recency' and special=='games' else 0 for c in x}
    # Deliberately small capacity and no randomized within-season split.
    m=HistGradientBoostingRegressor(max_leaf_nodes=7,max_iter=75,min_samples_leaf=20,
        l2_regularization=5,learning_rate=.045,monotonic_cst=constraint,early_stopping=False,random_state=427)
    return m.fit(x,y).predict(z)

def evaluation(d):
    rows=[]
    for year in ORIGINS:
        for pos in POS:
            for wk in WEEKS:
                tr=d[d.year.le(max_train_origin(year))&d.pos.eq(pos)&d.week.eq(wk)]
                te=d[d.year.eq(year)&d.pos.eq(pos)&d.week.eq(wk)].copy()
                assert tr.year.max()+2<year
                for t in (1,2):
                    scored=f'future{t}'
                    gm=f'games{t}'
                    # Same mature cohorts and pregame features in each family.
                    te[f'direct_linear{t}']=reg(tr[ADV],tr[scored],te[ADV]).clip(0)
                    te[f'stage_linear{t}']=h2(tr,te,ADV,scored,gm)[0]
                    te[f'direct_tree{t}']=tree(tr[ADV],tr[scored],te[ADV]).clip(0)
                    p=tr[gm].gt(0)
                    ng=tree(tr[ADV],tr[gm],te[ADV],special='games').clip(0,18.125)
                    pp=tree(tr.loc[p,ADV],tr.loc[p,scored]/tr.loc[p,gm],te[ADV]).clip(0)
                    te[f'stage_tree{t}']=ng*pp
                for label,s in (('all',te),('prior_top24',te.nlargest(24,'prior_total'))):
                    y=s.future1+.65*s.future2
                    a={'year':year,'pos':pos,'week':wk,'slice':label,'n':len(s)}
                    for m in ('direct_linear','stage_linear','direct_tree','stage_tree'):
                        v=s[f'{m}1']+.65*s[f'{m}2']
                        a[m+'_rho']=float(spearmanr(y,v).statistic)
                        a[m+'_mae']=float(abs(y-v).mean())
                    rows.append(a)
    return pd.DataFrame(rows)

def main():
    p=ArgumentParser();p.add_argument('features',type=Path);p.add_argument('--out',type=Path,default=Path('nonlinear-receipt.json'))
    a=p.parse_args()
    x,*_=pd.read_pickle(a.features)
    r=evaluation(x)
    print(r[r.slice.eq('all')].groupby('pos')[[m for m in r.columns if m.endswith('_rho')]].mean().round(4).to_string())
    a.out.write_text(r.to_json(orient='records',indent=2)+'\n')
if __name__=='__main__':main()
