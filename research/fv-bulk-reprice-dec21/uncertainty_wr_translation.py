"""Paired player-cluster sensitivity for refreshed WR order on documented clocks."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from evaluate import archived,calendar,shared_clocks
from wr_price_translation import fore,models,POLICIES
from score_check import identity

def paired(fr,target,policies,draws=3000,seed=451):
    players={v:k for k,v in enumerate(sorted(set(fr.id)))}
    gates=[]
    for (y,w),g in fr.groupby(['year','week']):
        g=g.sort_values('id')
        a,b=np.triu_indices(len(g),1)
        t=g[target].to_numpy()
        truth=np.sign(np.round(t[a]-t[b],7))
        a,b,truth=a[truth!=0],b[truth!=0],truth[truth!=0]
        if not len(truth):continue
        ids=g.id.map(players).to_numpy()
        p=g.baseline.to_numpy()
        base=np.sign(p[a]-p[b])
        hit=lambda x: np.where(x==truth,1.,np.where(x==0,.5,0.))
        stats=[]
        for k in policies:
            v=g[k].to_numpy()
            s=np.sign(np.round(v[a]-v[b],7))
            stats.append(hit(s)-hit(base))
        gates.append((ids[a],ids[b],np.array(stats).T))
    assert gates
    rng=np.random.default_rng(seed)
    vals=rng.multinomial(len(players),np.ones(len(players))/len(players),size=draws)
    chunks=[]
    for a,b,s in gates:
        w=vals[:,a]*vals[:,b]
        denom=w.sum(axis=1)
        chunk=w@s
        chunk[denom==0]=np.nan
        chunks.append(chunk/np.where(denom>0,denom,1)[:,None])
    d=np.nanmean(chunks,axis=0)
    point=np.column_stack([s.mean(axis=0) for a,b,s in gates]).mean(axis=1)
    return {'players':len(players),'windows':len(gates),'draws':draws,'seed':seed,'comparison':{k:{'paired_change':float(point[j]),
        'bootstrap95':np.quantile(d[:,j],[.025,.975]).tolist()}
        for j,k in enumerate(policies)}}

def temp(x,shape=None):
    if shape is not None:
        x=x.copy()
        x['fv']=np.rint(np.interp(x.fixed.rank(pct=True),np.arange(1,len(shape)+1)/len(shape),shape)).astype(int)
    return models(x)

def main():
    p=ArgumentParser()
    for k in ('repo','public','replay','recents','quotes','scenario'):p.add_argument(k,type=Path)
    a=p.parse_args()
    board=json.loads(a.quotes.read_text())['verified_player_quotes']
    shape=np.sort(pd.read_csv(a.scenario/'current-wr-shadows.csv').baseline.to_numpy())
    latest=fore(pd.read_csv(a.recents/'newest-wr-clock-2024.csv'))
    recent=pd.concat([temp(g,shape) for (y,w),g in latest.groupby(['year','week'])])
    c=shared_clocks(pd.read_csv(a.replay/'current-forecasts.csv'))
    comes=pd.read_csv(a.replay/'current-actuals.csv')
    bad=set(json.loads((a.replay/'receipts.json').read_text())['dropped_2026'])
    *_,z=archived(c,comes,calendar(a.public/'games.csv'),a.repo,identity(a.public),{r['key']:r['id'] for r in board},bad)
    o={'bootstraps':{}}
    for name,d,target in (
        ('2024_full_2025',recent,'future1'),
        ('2026_actual_board',fore(z[z.week.isin((5,8,11))]),'target'),
        ('2026_actual_board_complete_receipts',fore(z[z.week.isin((5,8,11))&z.actual_outcome_receipt.eq(3)]),'target')):
        if name.startswith('2026'):d=pd.concat([temp(g) for (y,w),g in d.groupby(['year','week'])],ignore_index=True)
        top=pd.concat([g.sort_values(['baseline','id'],ascending=[False,True]).head(12) for (y,w),g in d.groupby(['year','week'])])
        o['bootstraps'][name]={k:paired(sub,target,POLICIES[1:]) for k,sub in [('all',d),('top12',top)]}
    print(json.dumps(o,indent=2,allow_nan=False))
if __name__=='__main__':main()
