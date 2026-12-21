"""Cluster by player across repeated cutoffs instead of counting pairs independently."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd

N=4000
SEED=314882
MODELS=('weekly_1','two_stage_1')

def outcome(g):
    ids={p:n for n,p in enumerate(sorted(set(g.id)))}
    setups=[]
    for w,d in g.groupby('week'):
        d=d.sort_values('id')
        true=d.future1.to_numpy(float)
        a,b=np.triu_indices(len(d),1)
        truth=np.sign(np.round(true[a]-true[b],8))
        show=truth!=0
        a,b,truth=a[show],b[show],truth[show]
        i=d.id.map(ids).to_numpy(dtype=np.intp)
        def success(k):
            q=d[k].to_numpy(float)
            s=np.sign(np.round(q[a]-q[b],8))
            return np.where(s==truth,1.,np.where(s==0,.5,0.))
        z=np.column_stack([success(k)-success('fixed_1') for k in MODELS]).astype(np.float32)
        setups.append((i[a],i[b],z))
    rng=np.random.default_rng(SEED)
    means=[]
    n=len(ids)
    for _ in range(N//100):
        weights=rng.multinomial(n,[1/n]*n,size=100).astype(np.float32)
        values=[]
        for i,j,z in setups:
            w=weights[:,i]*weights[:,j]
            denom=w.sum(axis=1)
            values.append((w@z)/np.where(denom>0,denom,np.nan)[:,None])
        means.append(np.nanmean(values,axis=0))
    dist=np.concatenate(means,axis=0)
    d=np.mean(np.column_stack([z.mean(axis=0) for i,j,z in setups]),axis=1)
    return {'unique_players':n,'week_checkpoints':len(setups),'tests':{k:{'pair_rate_delta':float(d[m]),
      'player_cluster_interval':np.nanquantile(dist[:,m],[.025,.975]).tolist()} for m,k in enumerate(MODELS)}}

def main():
    p=ArgumentParser();p.add_argument('dir',type=Path);a=p.parse_args()
    out={}
    for y in (2024,2025):
        k='2025_complete' if y==2024 else '2026_W1_14_partial'
        q=pd.read_csv(a.dir/f'all-role-origin-{y}.csv',dtype={'id':str})
        grouped={}
        for pos,g in q.groupby('pos'):
            peak=pd.concat([x.sort_values(['fixed_1','id'],ascending=[False,True]).head(12) for w,x in g.groupby('week')])
            grouped[pos]={'all':outcome(g),'top12':outcome(peak)}
        out[k]=grouped
    print(json.dumps({'players_resampled_across_repeated_cutoffs':True,'seed':SEED,'replicates':N,
       'caution':'Descriptive intervals, not seven independent hypothesis tests; two periods have different outcome horizons.',
       'results':out},indent=2,allow_nan=False))
if __name__=='__main__':main()
