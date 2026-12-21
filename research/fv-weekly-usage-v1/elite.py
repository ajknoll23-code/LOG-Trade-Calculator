"""Exploratory top-tier persistence head. Not a live quote model."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score,brier_score_loss,roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from backtest import POS,WEEKS,FIXED,REFRESH
from multi import ORIGINS,ADV,max_train_origin,start_prediction

PCT_KEYS=['prior_ppg','current_ppg','recent_ppg','prior_total','current_games']
MODELS={'prior_logit':FIXED,'weekly_logit':REFRESH+['p_'+x for x in PCT_KEYS],
        'role_logit':ADV+['p_'+x for x in PCT_KEYS]}
TARGETS=('any','both')

def labels(a,k=12):
    # Future ranks only appear in training labels and sealed holdout outcomes.
    d=a.copy()
    for c in PCT_KEYS:
        d['p_'+c]=d.groupby(['year','week','pos'])[c].rank(method='average',pct=True)
    one=d.groupby(['year','week','pos']).future1.rank(ascending=False,method='min').le(k)
    two=d.groupby(['year','week','pos']).future2.rank(ascending=False,method='min').le(k)
    d['any']=(one|two).astype(int)
    d['both']=(one&two).astype(int)
    return d

def fixed_logit(a,b,cols,target):
    if a[target].nunique()<2:raise ValueError('Zero variation in elite labels')
    fit=make_pipeline(StandardScaler(),LogisticRegression(C=.35,solver='lbfgs',max_iter=1000))
    return fit.fit(a[cols],a[target]).predict_proba(b[cols])[:,1]

def score(y,v):
    limit=min(12,len(y))
    return {
        'ap':float(average_precision_score(y,v)),
        'auc':float(roc_auc_score(y,v)),
        'top12_hits':int(np.asarray(y)[np.argsort(-np.asarray(v),kind='stable')[:limit]].sum()),
    }

def evaluate(d,years=ORIGINS):
    result=[]
    for y in years:
        for p in POS:
            for w in WEEKS:
                train=d[d.year.le(max_train_origin(y))&d.pos.eq(p)&d.week.eq(w)]
                te=d[d.year.eq(y)&d.pos.eq(p)&d.week.eq(w)].copy()
                assert train.year.max()+2<y
                pred=start_prediction(d,y,w,p)[['id','weekly_1','weekly_2','two_stage_1','two_stage_2']]
                te=te.merge(pred,on='id',validate='one_to_one')
                for t in TARGETS:
                    row={'year':int(y),'week':int(w),'pos':p,'target':t,'rows':len(te),'top':int(te[t].sum())}
                    for m,cols in MODELS.items():
                        v=fixed_logit(train,te,cols,t)
                        row[m]=score(te[t],v)|{'brier':float(brier_score_loss(te[t],v))}
                    for m in ('weekly','two_stage'):
                        v=te[m+'_1']+.65*te[m+'_2']
                        row[m+'_points']=score(te[t],v)
                    result.append(row)
    return result

def main():
    cli=ArgumentParser();cli.add_argument('features',type=Path);cli.add_argument('--out',type=Path,default=Path('elite-receipt.json'))
    a=cli.parse_args();frame,*_=pd.read_pickle(a.features)
    results=evaluate(labels(frame))
    a.out.write_text(json.dumps(results,indent=2)+'\n')
    d=pd.json_normalize(results)
    print(d.groupby(['target','pos'])[[m+'.ap' for m in (*MODELS,'weekly_points','two_stage_points')]].mean().round(4).to_string())
if __name__=='__main__':main()
