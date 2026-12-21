"""Exploratory ranking resolution: how informative are small model rank gaps?"""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd

CUTS=np.array([.05,.10,.20,.35,.50])
LABELS=('0–5pp','5–10pp','10–20pp','20–35pp','35–50pp','50pp+')
TARGETS=('all','prior_top24')
def make_pairs(frame,scope):
    a=frame if scope=='all' else frame.nlargest(24,'fixed_1')
    y=(a.future1+.65*a.future2).to_numpy(float)
    z=(a.two_stage_1+.65*a.two_stage_2)
    rank=z.rank(method='average',pct=True).to_numpy()
    guess=z.to_numpy()
    i,j=np.triu_indices(len(a),1)
    gold=np.sign(y[i]-y[j]);predict=np.sign(guess[i]-guess[j])
    flag=gold!=0
    size=np.digitize(abs(rank[i]-rank[j]),CUTS)
    win=np.where(predict==0,.5,np.equal(gold,predict).astype(float))
    return np.bincount(size[flag],minlength=len(LABELS)),np.bincount(size[flag],weights=win[flag],minlength=len(LABELS))

def count(z):
    acc=[]
    for (y,p,w),a in z.groupby(['year','pos','week']):
        for scope in TARGETS:
            n,success=make_pairs(a,scope)
            acc += [{'origin':int(y),'pos':p,'week':int(w),'scope':scope,'bin':band,
                     'pairs':int(n[i]),'success':float(success[i])} for i,band in enumerate(LABELS)]
    return pd.DataFrame(acc)

def evaluate(grouped):
    result=[]
    for y in (2021,2022,2023):
        for (p,s,name),part in grouped[grouped.origin.eq(y)].groupby(['pos','scope','bin']):
            prior=grouped[grouped.origin.le(y-3)&grouped.pos.eq(p)&grouped.scope.eq(s)&grouped.bin.eq(name)]
            pn=prior.pairs.sum()
            if pn<=0 or part.pairs.sum()<=0:continue
            q=(prior.success.sum()+3)/(pn+6)
            result.append({'origin':y,'pos':p,'scope':s,'bin':name,
                           'pairs':int(part.pairs.sum()),'predicted_accuracy':float(q),
                           'observed_accuracy':float(part.success.sum()/part.pairs.sum())})
    return pd.DataFrame(result)

def main():
    p=ArgumentParser();p.add_argument('detail',type=Path);p.add_argument('--out',type=Path,default=Path('rank-reliability-receipt.json'))
    a=p.parse_args(); g=count(pd.read_csv(a.detail))
    r=evaluate(g)
    summ=r.groupby(['scope','bin']).mean(numeric_only=True).drop(columns='origin').reindex(pd.MultiIndex.from_product([TARGETS,LABELS],names=['scope','bin']))
    print(summ.round(4).to_string())
    a.out.write_text(json.dumps({'summary':json.loads(summ.reset_index().to_json(orient='records')),
        'detail':json.loads(r.to_json(orient='records'))},indent=2)+'\n')
if __name__=='__main__':main()
