"""Exploratory held-archive check of convex utility and minimum side credit floors."""
from pathlib import Path
import json, sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

ballots=json.loads(Path(sys.argv[1]).read_text())
learned=json.loads(Path(sys.argv[2]).read_text())
title='narrow development to official V6 confirmation'
tune=learned['checks'][title]
coeff=np.array(tune['utility_linear_and_hinge_coefficients'])
knots=np.array(learned['hinge_knots'])
scale=learned['scale']
grid=[0,.70,.80,.85,.90,1.0]
bridges=[(.85,.90),(.90,.93),(.90,.90),(.95,.93)]
def bridge(package_equivalent,package_raw,singleton,f,c):
    # Monotone three-way mediation, no thresholds that turn on a bonus.
    return max(package_equivalent,min(f*package_raw,c*singleton))
def utility(x):
    x=np.asarray(x)/scale
    return coeff[0]*x+(np.maximum(x[...,None]-knots,0)**2)@coeff[1:]
def package(x):
    if len(x)==1:return float(x[0])
    low,high=max(x),sum(x)
    t=utility(x).sum()
    for _ in range(44):
        mid=(low+high)/2
        if utility(mid)<t:low=mid
        else: high=mid
    return (high+low)/2
def enrich(rows):
    cache={}
    out=[]
    for r in rows:
        if r['has_pick']:continue
        matched=(tuple(r['a']),tuple(r['b']))
        if matched not in cache:
            cache[matched]=[package(v) for v in matched]
        pa,pb=cache[matched]
        a,b=sum(r['a']),sum(r['b']); denom=max(a,b)
        margin={f'floor_{q:.2f}':(max(pa,q*a)-max(pb,q*b))/denom for q in grid}
        for f,c in bridges:
            qa,qb=pa,pb
            if len(matched[0])==1 and len(matched[1])>1:
                qb=bridge(pb,b,a,f,c)
            elif len(matched[1])==1 and len(matched[0])>1:
                qa=bridge(pa,a,b,f,c)
            margin[f'bridge_{f:.2f}_{c:.2f}']=(qa-qb)/denom
        out.append(dict(r,computed={**margin,'raw':r['margin']['raw'],'legacy':r['margin']['live']}))
    return out
sets={k:enrich(v) for k,v in ballots.items()}
def form(rows,m):
    y=np.array([r['y'] for r in rows],float); weights=np.array([r['w'] for r in rows])
    cells=np.unique([r['cell'] for r in rows],return_inverse=True)[1]
    w=weights/np.bincount(cells,weights=weights)[cells]/len(np.unique(cells))
    x=np.column_stack((np.array([r['computed'][m] for r in rows]),np.array([1 if r['left'] else -1 for r in rows])))
    return x,y,w
def fit(rows,m):
    x,y,w=form(rows,m)
    def f(b):
        z=x@b
        return (float(w@(np.logaddexp(0,z)-y*z)), x.T@(w*(expit(z)-y)))
    o=minimize(f,[2.,0.],jac=True,bounds=[(0,100),(-5,5)],method='L-BFGS-B',
              options={'ftol':1e-13,'gtol':1e-8})
    assert o.success
    return o.x
modes=['legacy', 'raw']+[f'floor_{q:.2f}'for q in grid]+[f'bridge_{f:.2f}_{c:.2f}' for f,c in bridges]
fit_map={m:fit(sets['v6_dev'],m) for m in modes}
reports={}
for k in ['v6_prospective_spent','nextgen_prospective_spent','v3_prospective_spent','v4_prospective_spent']:
    rows=sets[k]
    reports[k]={'n':len(rows),'loss':{}}
    for m in modes:
        x,y,w=form(rows,m);z=x@fit_map[m]
        reports[k]['loss'][m]=float(w@(np.logaddexp(0,z)-y*z))
def examples():
    jeanty=[2294,3202,1510]
    gibbs=[4259,3663,2161]
    pe,pgr=package(jeanty),package(gibbs)
    floors={f'floor_{q:.2f}':{'Jeanty_target_7035_package':max(pe,q*sum(jeanty)),
                              'Gibbs_target_9497_package':max(pgr,q*sum(gibbs))} for q in grid}
    floors.update({f'bridge_{f:.2f}_{c:.2f}':{'Jeanty_target_7035_package':bridge(pe,sum(jeanty),7035,f,c),
                              'Gibbs_target_9497_package':bridge(pgr,sum(gibbs),9497,f,c)} for f,c in bridges})
    return floors
def check_bridge_invariants():
    rng=np.random.default_rng(4485);tests=0
    for _ in range(900):
        v=rng.integers(150,9000,int(rng.integers(2,5))).tolist()
        t=int(rng.integers(500,9900)); index=int(rng.integers(len(v)))
        more=v.copy();more[index]+=1
        v0,v1,v2=package(v),package(more),package(v+[455])
        s=sum(v)
        for f,c in bridges:
            a=bridge(v0,s,t,f,c);b=bridge(v1,s+1,t,f,c)
            next_t=bridge(v0,s,t+1,f,c)
            next_add=bridge(v2,s+455,t,f,c)
            assert -1e-7<=b-a<=1+1e-7
            assert -1e-7<=next_t-a<=c+1e-7
            assert -1e-7<=next_add-a<=455+1e-7
            tests+=1
    return tests
assert abs(package([7035])-7035)<1e-9
Path(sys.argv[3]).write_text(json.dumps({'intent':'Sensitivity only; floors are not fit or validated. Other archive results are cross-study diagnostics, not necessarily chronological forward holdouts. No pricing or release changes.', 'training':'V6 development only; inverse-score model slopes and side bias trained separately for each floor.',
 'holdouts':reports,'examples':examples(),'monotone_bridge_checks':check_bridge_invariants()},indent=2)+'\n')
