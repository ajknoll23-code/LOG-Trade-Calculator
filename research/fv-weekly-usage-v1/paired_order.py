"""Head-to-head accuracy for two-year outcomes, including prior top 24."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

def compare(outcome,pred):
    x=np.asarray(outcome,float);p=np.asarray(pred,float)
    i,j=np.triu_indices(len(x),k=1)
    true=np.sign(x[i]-x[j]);guess=np.sign(p[i]-p[j])
    ok=true!=0
    return int(ok.sum()),float(((true==guess)+(guess==0)*.5)[ok].sum())

def check(d):
    buf=[]
    for (y,w,p),a in d.groupby(['year','week','pos']):
        for name,g in (('all',a),('prior_top24',a.nlargest(24,'fixed_1'))):
            actual=g.future1+.65*g.future2
            out={'year':int(y),'week':int(w),'pos':p,'sample':name,'players':len(g)}
            for variant in ('fixed','weekly','usage','two_stage'):
                val=g[variant+'_1']+.65*g[variant+'_2']
                n,k=compare(actual,val)
                out['n_pairs']=n
                out[variant+'_correct']=k/n
            buf.append(out)
    return pd.DataFrame(buf)

def main():
    p=argparse.ArgumentParser();p.add_argument('detail',type=Path)
    p.add_argument('--out',type=Path,default=Path('paired-order-receipt.json'))
    a=p.parse_args();r=check(pd.read_csv(a.detail))
    y=r.groupby(['sample','pos']).mean(numeric_only=True)[['fixed_correct','weekly_correct','usage_correct','two_stage_correct']]
    print(y.round(4).to_string())
    a.out.write_text(r.to_json(orient='records',indent=2)+'\n')
if __name__=='__main__':main()
