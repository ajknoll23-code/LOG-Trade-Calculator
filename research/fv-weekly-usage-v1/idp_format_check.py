"""Sensitivity to LOG's actual scoring change, not a comparison to a third-party format."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import WEEKS
from exact import fetch_archived_raw,merge_official,filter_unsafe
from multi import ORIGINS,arrange,start_prediction
from sources import read_inputs

IDP=('DL','LB','DB')
def version(root,raw,settings):
    exact,bad,points,coverage,_,ids=fetch_archived_raw(raw,root,settings)
    date,born,proxy,snap,_=read_inputs(root,settings,True)
    plays,dropped,_=merge_official(snap,proxy,points,exact,bad,ids)
    a=arrange(date,born,points,plays,True)
    z,n=filter_unsafe(a,dropped)
    return z[z.pos.isin(IDP)].copy()
def compare(x,y):
    # Freeze eligibility to the shared identity/week/position panel for both
    # formats. Do not use a format-specific roster denominator to bias ranking.
    keys=['year','week','pos','id']
    panel=x[keys].merge(y[keys],on=keys,validate='one_to_one')
    q=x.merge(panel,on=keys,validate='one_to_one')
    b=y.merge(panel,on=keys,validate='one_to_one')
    scores=[]
    boards=[]
    for name,d in [('current',q),('prior_log',b)]:
        for yr in (*ORIGINS,2026):
            for w in ((14,) if yr==2026 else WEEKS):
                for p in IDP:
                    f=start_prediction(d,yr,w,p)
                    if yr==2026:
                        f['format']=name
                        f['weekly_score']=f.weekly_1+.65*f.weekly_2
                        f['stage_score']=f.two_stage_1+.65*f.two_stage_2
                        boards.append(f[['format','id','pos','weekly_score','stage_score']])
                    else:
                        actual=f.future1+.65*f.future2
                        row={'format':name,'year':yr,'week':w,'pos':p,'n':len(f)}
                        for m in ('weekly','two_stage'):
                            z=f[m+'_1']+.65*f[m+'_2']
                            row[m+'_rho']=float(spearmanr(z,actual).statistic)
                        scores.append(row)
    by=pd.concat(boards)
    ranks=by.groupby(['format','pos']).stage_score.rank(pct=True)
    by['rank_pct']=ranks
    gap=by.pivot(index=['id','pos'],columns='format',values='rank_pct').reset_index()
    gap['abs_change']=abs(gap.current-gap.prior_log)
    return pd.DataFrame(scores),gap

def main():
    p=ArgumentParser()
    for n in ('root','raw','prior_log','features'):
        p.add_argument(n,type=Path)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('idp-format-receipt.json'))
    a=p.parse_args()
    now=json.loads((a.root/'scoring.json').read_text())['scoring_settings']
    old=json.loads(a.prior_log.read_text())['scoring_settings']
    if a.cache.exists():d=pd.read_pickle(a.cache)
    else:d=version(a.root,a.raw,old);d.to_pickle(a.cache)
    exact,*_=pd.read_pickle(a.features)
    stats,shifts=compare(exact[exact.pos.isin(IDP)],d)
    agg=stats.groupby(['format','pos'])[['weekly_rho','two_stage_rho']].mean().reset_index()
    print(agg.round(4).to_string(index=False))
    print(shifts.groupby('pos').abs_change.agg(['mean','max','count']).round(4))
    a.out.write_text(json.dumps({'scoring_changes':{k:[old.get(k,0),now.get(k,0)] for k in sorted(old.keys()|now.keys()) if old.get(k,0)!=now.get(k,0)},
         'accuracy':json.loads(agg.to_json(orient='records')),
         'full':json.loads(stats.to_json(orient='records')),
         'rank_sensitivity':json.loads(shifts.groupby('pos').abs_change.agg(['mean','max','count']).reset_index().to_json(orient='records'))},indent=2)+'\n')
if __name__=='__main__':main()
