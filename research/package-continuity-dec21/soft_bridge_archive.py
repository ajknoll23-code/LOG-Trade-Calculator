"""Spent archival comparison of smooth negotiating-range candidates."""
import json, sys
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

src=json.loads(Path(sys.argv[1]).read_text())
q=2.9897594788655337
policy=[(.90,.95,16),(.90,.95,32),(.90,.97,16),(.90,1.,16)]
def n(xs):return sum(x**q for x in xs)**(1/q)
def soft_min(u,v,k):
    a,b=sorted([u,v])
    return a/(1+(a/b)**k)**(1/k)
def enrich(r):
    a,b=r['a'],r['b']
    s,t=sum(a),sum(b)
    g=n(a)-n(b); den=max(s,t)
    out={'raw':(s-t)/den,'legacy':r['margin']['live'],'V6_extended':g/den}
    for f,c,k in policy:
        if len(a)==1:
            v=a[0]-max(n(b),soft_min(f*t,c*a[0],k))
        else:
            assert len(b)==1
            v=max(n(a),soft_min(f*s,c*b[0],k))-b[0]
        assert np.sign(v)==np.sign(g)
        out[f'{f:.2f}_{c:.2f}_{k}']=v/den
    return dict(r,new_margins=out)

pure=lambda cohort:[enrich(r) for r in cohort if not r['has_pick'] and r['size'] in ('1v2','1v3')]
sets={k:pure(v) for k,v in src.items()}
def form(rows,mode):
   x=np.column_stack((np.array([r['new_margins'][mode] for r in rows]),
                      np.array([1 if r['left'] else -1 for r in rows])))
   y=np.array([r['y'] for r in rows],float); w=np.array([r['w'] for r in rows])
   cells=np.unique([r['cell'] for r in rows],return_inverse=True)[1]
   return x,y,w/np.bincount(cells,weights=w)[cells]/len(np.unique(cells))
def fit(rows,mode):
    x,y,w=form(rows,mode)
    def f(b):
        z=x@b
        return w@(np.logaddexp(0,z)-y*z),x.T@(w*(expit(z)-y))
    r=minimize(f,[2.,0.],jac=True,bounds=[(0.,100.),(-5.,5.)],method='L-BFGS-B',
               options={'gtol':1e-8,'ftol':1e-13})
    assert r.success
    return r.x
train=sets['v6_dev'];modes=list(train[0]['new_margins'])
trained={m:fit(train,m) for m in modes}
result={}
for k in ['v6_prospective_spent','v3_prospective_spent','v4_prospective_spent']:
    h=sets[k]
    for shape in sorted({r['size'] for r in h}):
        hold=[r for r in h if r['size']==shape]
        scores={}
        for m in modes:
            x,y,w=form(hold,m);z=x@trained[m]
            scores[m]=float(w@(np.logaddexp(0,z)-y*z))
        result[k+'_'+shape]={'rows':len(hold),'loss':scores}
Path(sys.argv[2]).write_text(json.dumps({'status':'Research only; selected old pure-player one-vs-package sets, no pick generalization or production approval',
 'train':'Older V6 dev only, fixed parameters except monotone response slope and side bias',
 'outcomes':result},indent=2)+'\n')
