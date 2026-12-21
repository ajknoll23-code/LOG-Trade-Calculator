"""Can we rank the proposed swaps by reliability without using future seasons?"""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import json,math
import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import log_loss,roc_auc_score,brier_score_loss
from evaluate import POS,shared_clocks,WINDOWS

COLUMNS=('two_year_margin','scoring_margin','second_year_margin','relative_fv_gap','competition_tier','games_margin','age_margin')

def adjacent(d):
    d=d.sort_values(['fv','id'],kind='stable').reset_index(drop=True).copy()
    g=d[['stage','simple','year2']].rank(pct=True,method='average')
    sizes=d.fv.map(d.fv.value_counts())
    for k in range(len(d)-1):
        x,y=d.iloc[k],d.iloc[k+1]
        if sizes.iloc[k]!=1 or sizes.iloc[k+1]!=1 or not .0<y.fv-x.fv<=min(.05*x.fv,250):continue
        if not np.isfinite([x.stage,x.simple,x.year2,y.stage,y.simple,y.year2]).all():continue
        m=(g.iloc[k]-g.iloc[k+1]).to_numpy()
        yield {'pos':x.pos,'cheaper':x.id,'dearer':y.id,'two_year_margin':float(m[0]),
               'scoring_margin':float(m[1]),'second_year_margin':float(m[2]),
               'relative_fv_gap':math.log(y.fv/x.fv),'competition_tier':(k+.5)/len(d),
               'games_margin':float(x.current_games-y.current_games),'age_margin':float(x.age-y.age),
               'proposal':float(m.min())>=.10-1e-12,'wins':int(x.target>y.target), 'tie':abs(x.target-y.target)<=.011}

def historical(a,b):
    out=[]
    shapes={p:np.sort(b.loc[b.pos.eq(p),'fv'].to_numpy()) for p in POS}
    for (y,w,p),g in a.groupby(['year','week','pos']):
        d=g.copy().reset_index(drop=True); d['target']=d.future1+.65*d.future2
        v=d.fixed_1+.65*d.fixed_2
        x=shapes[p]
        d['fv']=np.rint(np.interp(v.rank(pct=True),np.arange(1,len(x)+1)/len(x),x)).astype(int)
        out.extend([r|{'origin':int(y),'week':int(w)} for r in adjacent(d)])
    return pd.DataFrame(out)

def fit(train,test,full):
    x=train[list(COLUMNS) if full else ['two_year_margin']]
    z=test[x.columns]
    m=make_pipeline(StandardScaler(),LogisticRegression(C=.2,max_iter=300))
    return m.fit(x,train.wins).predict_proba(z)[:,1]

def summary(d,label):
    o={}
    if len(d)<5 or d.wins.nunique()<2:return o
    for k in ('prior_win_rate','stage_logistic','all_features'):
        y=d.wins.to_numpy(); p=d[k].to_numpy()
        o[k]={'log_loss':float(log_loss(y,p)),'brier':float(brier_score_loss(y,p)),
              'auc':None if np.unique(p).size<2 else float(roc_auc_score(y,p)),
              'mean_labeled_probability':float(p.mean()),'win_share':float(y.mean()),
              'support':len(d)}
    return o

def main():
    p=ArgumentParser();p.add_argument('results',type=Path);a=p.parse_args(); o=a.results
    # The old incumbent signal is only a proxy; changed-pair probability learned
    # here must never be used as an exact market probability or selection gate.
    base=pd.read_csv(o/'scenario-board.csv',dtype={'id':str})
    h=historical(shared_clocks(pd.read_csv(o/'historical-forecasts.csv',dtype={'id':str})),base)
    h=h[~h.tie].copy()
    rows=[]
    for year in (2021,2022,2023):
        f=h[h.origin.le(year-3)]
        g=h[h.origin.eq(year)].copy()
        assert f.origin.max()+2<year
        cols=f[f.proposal].wins
        g['prior_win_rate']=float(f.wins.mean())
        g.loc[g.proposal,'prior_win_rate']=float(cols.mean())
        g['stage_logistic']=fit(f,g,False)
        g['all_features']=fit(f,g,True)
        rows.append(g)
    h2=pd.concat(rows,ignore_index=True)
    r={}
    for key,g in [('all',h2),('proposal_subset',h2[h2.proposal])]:
        r[key]={'pooled':summary(g,key),'by_season':{str(y):summary(q,key) for y,q in g.groupby('origin')}}
    full=read_current(o,h)
    picked=full[full.proposal&~full.tie].copy()
    r['archived_2026_3week_proposals_advisory']={
       'pooled':summary(picked,'proposal_subset'),
       'note':'Different target: this is a short-window diagnostic, not valid calibration of a two-year probability.'}
    read={'status':'exploratory_only','method':'Non-overlapping chronological target windows; train origin <= test origin - 3; test no direct historical market prices.',
          'summary':r}
    (o/'pair-quality-summary.json').write_text(json.dumps(read,indent=2)+'\n')
    print(json.dumps({k:v['pooled'] for k,v in r.items()},indent=2))
def read_current(o,h):
    src=pd.read_csv(o/'archive-paired-rows.csv',dtype={'id':str})
    src=src[src.window.isin(WINDOWS)]
    out=[]
    for (y,p),a in src.groupby(['window','pos']):
        out.extend([r|{'week':int(y)} for r in adjacent(a)])
    f=pd.DataFrame(out)
    f['prior_win_rate']=float(h[h.proposal].wins.mean())
    f['stage_logistic']=fit(h,f,False)
    f['all_features']=fit(h,f,True)
    return f
if __name__=='__main__':main()
