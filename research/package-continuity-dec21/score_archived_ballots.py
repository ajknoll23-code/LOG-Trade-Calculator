"""Reanalysis of spent public ballot sets. Fits slopes on V6 development only."""
import json,sys
import numpy as np
from scipy.optimize import minimize
from pathlib import Path

suites=json.loads(Path(sys.argv[1]).read_text())
def data(rows):
    def idx(col): return np.unique([x[col] for x in rows],return_inverse=True)[1]
    return np.array([r['w'] for r in rows]),np.array([r['y'] for r in rows],float),np.array([1 if r['left'] else -1 for r in rows]),idx('cell'),idx('cluster'),idx('challenge')
def margins(rows,model):return np.array([r['margin'][model] for r in rows])
def loss(y,z):return np.logaddexp(0.,z)-y*z
def cells(v,w,cell,n):
    d=np.bincount(cell,w,minlength=n)
    if (d==0).any():return None
    return np.mean(np.bincount(cell,v*w,minlength=n)/d)
dev=suites['v6_dev']
w,y,left,cell,_,_=data(dev)
fits={}
for m in dev[0]['margin']:
    x=margins(dev,m)
    # Allow one displayed-side bias; no role or outcomes from evaluation enter.
    opt=minimize(lambda b: np.sum(w*loss(y,b[0]*x+b[1]*left))/w.sum(),[2.0,0.0],bounds=[(0.,100.),(-5.,5.)],method='L-BFGS-B',options={'ftol':1e-13,'gtol':1e-9})
    assert opt.success,(m,opt.message)
    fits[m]={'slope':float(opt.x[0]),'display_bias':float(opt.x[1]),'dev_loss':float(opt.fun)}
reports={}
for name,rows in suites.items():
    if name=='v6_dev':continue
    w,y,l,c,v,q=data(rows); n=int(c.max()+1)
    clusters=int(v.max()+1);challenges=int(q.max()+1)
    errors={m:loss(y,b['slope']*margins(rows,m)+b['display_bias']*l) for m,b in fits.items()}
    est={m:float(cells(k,w,c,n)) for m,k in errors.items()}
    shared_errors={m:loss(y,fits['live']['slope']*margins(rows,m)+fits['live']['display_bias']*l) for m in fits}
    scores={}
    for m in fits:
        d=margins(rows,m)
        correctness=np.where(np.abs(d)<1e-12,.5,(y==(d>0)).astype(float))
        scores[m]=float(cells(correctness,w,c,n))
    rng=np.random.default_rng(710236)
    sims={m:[] for m in fits if m!='live'}
    for _ in range(2000):
        vi=np.bincount(rng.integers(clusters,size=clusters),minlength=clusters)
        qi=np.bincount(rng.integers(challenges,size=challenges),minlength=challenges)
        w2=w*vi[v]*qi[q]
        if (np.bincount(c,w2,minlength=n)==0).any():continue
        for m,ls in sims.items():ls.append(cells(errors[m]-errors['live'],w2,c,n))
    ci={m:[float(x) for x in np.quantile(ls,[.025,.975])] if len(ls)>=500 else None for m,ls in sims.items()}
    by_family={}
    for f in sorted({r['family'] for r in rows}):
        z=np.array([r['family']==f for r in rows])
        _,fc=np.unique(c[z],return_inverse=True)
        by_family[f]={m:float(cells(k[z],w[z],fc,int(fc.max()+1))) for m,k in errors.items()}
    reports[name]=dict(raw=len(rows),effective=float(w.sum()),cells=n,challenges=challenges,voter_clusters=clusters,log_loss=est,shared_link_sensitivity={m:float(cells(k,w,c,n)) for m,k in shared_errors.items()},uncalibrated_directional_accuracy=scores,delta_vs_live_ci95=ci,bootstrap_draws=len(next(iter(sims.values()))),family_macro_log_loss=by_family)
dst={'purpose':'post-hoc reanalysis of spent archived ballots, not a new prospective release test','calibration':'slope and displayed-side only from V6 development; normalized by larger raw side. Macro cell reports; archived weights retained. Resampling keeps fitted slopes fixed and is conditional, not cross-study uncertainty.','fits':fits,'reports':reports}
Path(sys.argv[2]).write_text(json.dumps(dst,indent=2)+'\n')
