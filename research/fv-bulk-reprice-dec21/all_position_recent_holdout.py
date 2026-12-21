"""Out-of-time checks for football forecasts in every supported NFL model role."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from evaluate import shared_clocks  # loads the existing frozen evaluator module path
from exact import fetch_archived_raw,merge_official,filter_unsafe
from sources import read_inputs
from multi import arrange,vector,start_prediction,POS,USAGE,ADV

CHECKPOINTS=(6,10,14)
MODELS=('fixed','weekly','two_stage')
FIELDS=('week','points','share','role','second','team','pos')

def partial_parameters(date,born,actual,use,dropped,y):
    rows=[]
    for w in CHECKPOINTS:
        cutoff=pd.Timestamp(date.loc[(y,w)])
        for pid,p in use[y-1].items():
            cur=use[y].get(pid)
            if cur is None or pid not in born or pid in dropped[y+1]:continue
            cur=cur[cur.week.le(w)]
            # Require evidence from both own seasons, not a replacement
            # for rookies, absent players, or unseen depth-chart turnover.
            if len(p)<6 or len(cur)<3:continue
            age=(cutoff-pd.Timestamp(born[pid])).days/365.2425
            if not 19<=age<=49:continue
            pos=cur.pos.iloc[-1]
            if pos not in POS:continue
            old=use[y-2].get(pid,p.iloc[:0])
            def asv(d):return {k:d[k].to_numpy() for k in FIELDS}
            target=actual[y+1].get(pid,0.)
            n=len(use[y+1].get(pid,p.iloc[:0]))
            rows.append([y,w,pid,pos,target,np.nan,n,np.nan,*vector(asv(p),asv(cur),asv(old),age,w)])
    return pd.DataFrame(rows,columns=['year','week','id','pos','future1','future2','games1','games2',
          *USAGE,*[k for k in ADV if k not in USAGE]])

def accuracy(g):
    t=g.target.to_numpy(dtype=float)
    a,b=np.triu_indices(len(g),1)
    truth=np.sign(np.round(t[a]-t[b],7))
    valid=truth!=0
    assert len(g)>5 and valid.any()
    out={}
    for k in MODELS:
        x=g[k].to_numpy()
        pred=np.sign(np.round(x[a]-x[b],7))
        out[k]={'rank':float(spearmanr(x,t).statistic),'pair':float(np.where(pred[valid]==truth[valid],1.,np.where(pred[valid]==0,.5,0.)).mean()),
                'mae':float(abs(x-t).mean())}
    return out

def evaluate(p,scope,two):
    p=p[p.prior_games.ge(6)&p.current_games.ge(3)].copy()
    p['target']=p.future1+(.65*p.future2 if two else 0.)
    assert not p.target.isna().any()
    for k in MODELS:p[k]=p[k+'_1']+(.65*p[k+'_2'] if two else 0.)
    report=[]
    for (y,w,pos),q in p.groupby(['year','week','pos']):
        if len(q)<12:continue
        q=q.sort_values(['fixed','id'],ascending=[False,True])
        for tag,rows in [('all_eligible',q),('prior_top12',q.head(12))]:
            report.append({'evaluation':scope,'year':int(y),'week':int(w),'pos':pos,'sample':tag,'n':len(rows),'methods':accuracy(rows)})
    return report

def main():
    args=ArgumentParser()
    for k in ('inputs','prior_forecasts','out'):args.add_argument(k,type=Path)
    x=args.parse_args()
    scoring=json.loads((x.inputs/'scoring.json').read_text())['scoring_settings']
    raw,bad,actual,cov,hashes,gsis=fetch_archived_raw(x.inputs/'raw',x.inputs,scoring,current_cut=14)
    date,born,proxy,use,coverage=read_inputs(x.inputs,scoring,True,current_cut=14)
    fixed,dropped,align=merge_official(use,proxy,actual,raw,bad,gsis)
    training=filter_unsafe(arrange(date,born,actual,fixed,False,CHECKPOINTS),dropped)[0]
    live=pd.read_csv(x.prior_forecasts)
    receipts=evaluate(live,'two_full_following_seasons_2018_23',True)
    x.out.mkdir(parents=True,exist_ok=True)
    for y,scope in [(2024,'complete_2025_first_following_season'),(2025,'partial_2026_W1_14_first_following_season')]:
        given=partial_parameters(date,born,actual,fixed,dropped,y)
        d=pd.concat([training,given],ignore_index=True)
        p=pd.concat([start_prediction(d,y,w,pos) for w in CHECKPOINTS for pos in POS])
        p.to_csv(x.out/f'all-role-origin-{y}.csv',index=False)
        receipts+=evaluate(p,scope,False)
    (x.out/'all-role-holdout.json').write_text(json.dumps({'scope':'model ranks within NFL source roles, not price calibration',
       'complete_two_year_training_targets_matured_before_origin':True,'n_exact_source_scoring_rows':sum(y['exact_game_rows'] for y in cov.values()),
       'windows':receipts},indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
