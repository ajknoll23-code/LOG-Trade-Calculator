"""Test whether persistent forecast disagreements justify selective rank review."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

def rank(x):
    return x.rank(method='average',pct=True)

def one_checkpoint(g,prev,threshold=.10,cap=.05):
    d=g.copy()
    base=rank(d.weekly_1+.65*d.weekly_2)
    stage=rank(d.two_stage_1+.65*d.two_stage_2)
    gain=stage-base
    # Fit-free frozen test. Evidence means same sign, not independent validation.
    gain1=rank(d.two_stage_1)-rank(d.weekly_1)
    gain2=rank(d.two_stage_2)-rank(d.weekly_2)
    gain2w=rank(d.two_stage_1+d.two_stage_2)-rank(d.weekly_1+d.weekly_2)
    direction=np.sign(gain)
    confirm=d.id.map(prev).fillna(0)
    local=(gain.abs()>=threshold)&(np.sign(gain1)==direction)&(np.sign(gain2)==direction)&(np.sign(gain2w)==direction)
    found=local & confirm.eq(direction)
    adjusted=base+np.where(found,np.clip(gain/2,-cap,cap),0)
    preds={'weekly':base,'two_stage':stage,'persistent_gate':adjusted}
    label=rank(d.future1+.65*d.future2)
    counts={}
    for m,x in preds.items():
        ranks=rank(pd.Series(np.asarray(x),index=d.index))
        counts[m]={'rho':float(spearmanr(x,label).statistic),
                   'rank_mae':float(abs(ranks-label).mean()),
                   'top12':len(set(x.nlargest(12).index)&set(label.nlargest(12).index))/12,
                   'changed_rank_mae':float(abs(ranks-label)[found].mean()) if found.any() else None}
    correct=int((np.sign(label-base).eq(direction)&found).sum())
    report={'n':len(d),'local':int(local.sum()),'flagged':int(found.sum()),'correct_flag_sign':correct,
            'avg_review_shift':float(abs(adjusted-base)[found].mean()) if found.any() else None,**counts}
    return report,dict(zip(d.id,np.where(local,direction,0),strict=True))

def test(data):
    result=[]
    for (y,p),a in data.groupby(['year','pos']):
        prev={}
        for w,g in a.groupby('week'):
            r,prev=one_checkpoint(g,prev)
            result.append({'year':int(y),'pos':p,'week':int(w),**r})
    return result

def main():
    a=argparse.ArgumentParser();a.add_argument('table',type=Path);a.add_argument('--out',type=Path,default=Path('gate-receipt.json'))
    args=a.parse_args();d=pd.read_csv(args.table,dtype={'id':str});rows=test(d)
    x=pd.json_normalize(rows);a=x[x.week.gt(6)];print(a.groupby('pos')[['flagged','correct_flag_sign','weekly.rho','two_stage.rho','persistent_gate.rho']].agg({'flagged':'sum','correct_flag_sign':'sum','weekly.rho':'mean','two_stage.rho':'mean','persistent_gate.rho':'mean'}).round(4))
    args.out.write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
