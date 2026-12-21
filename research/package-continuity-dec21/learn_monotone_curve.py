"""Research-only learning of an increasing, convex, size-agnostic player utility.

Never fits or predicts mixed-pick samples. No quote/release changes.
"""
from pathlib import Path
from collections import Counter
import json, sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

KNOTS = np.array([0., .20, .50, .80, 1.20, 1.60])
SCALE = 5000.
RIDGE = 0.001
SOURCE = json.loads(Path(sys.argv[1]).read_text())
MODES = ['raw', 'live', 'norm3', 'learned_utility']

def prep(rows):
    w = np.array([r['w'] for r in rows])
    y = np.array([r['y'] for r in rows], float)
    left = np.array([1. if r['left'] else -1. for r in rows])
    domains = np.array([str(r.get('domain', 'one')) + ':' + r['cell'] for r in rows])
    cells = np.unique(domains, return_inverse=True)[1]
    clusters = np.unique([r['cluster'] for r in rows], return_inverse=True)[1]
    requests = np.unique([r['challenge'] for r in rows], return_inverse=True)[1]
    starts=np.bincount(cells, weights=w)[cells]
    cell_weight=w/starts/len(np.unique(cells))
    return y, left, cell_weight, clusters, requests

def features(vals):
    x=np.asarray(vals, float) / SCALE
    return np.concatenate((np.array([x.sum()]),(np.maximum(x[:,None] - KNOTS,0.)**2).sum(axis=0)))

def observed(row):
    a,b=np.array(row['a']),np.array(row['b'])
    denominator=max(a.sum(),b.sum())/SCALE
    return (features(a)-features(b))/denominator

def train(rows,mode):
    y,left,w,_,_=prep(rows)
    if mode=='learned_utility':
        base=np.array([observed(r) for r in rows])
        bounds=[(.05,50.)]+[(0.,50.)]*len(KNOTS)+[(-5.,5.)]
        penalty=np.array([0.]+[RIDGE]*len(KNOTS)+[0.])
    else:
        base=np.array([r['margin'][mode] for r in rows])[:,None]
        bounds=[(0.,100.),(-5.,5.)]
        penalty=np.zeros(2)
    x=np.column_stack((base,left))
    def f(b):
        z=x@b
        return np.sum(w*(np.logaddexp(0,z)-y*z))+np.sum(penalty*b**2), x.T@(w*(expit(z)-y))+2*penalty*b
    fit=minimize(f,np.array([2.]+[0.]*(len(bounds)-1)),jac=True,bounds=bounds,method='L-BFGS-B',
                 options={'ftol':1e-13,'gtol':1e-8,'maxiter':1000})
    assert fit.success,fit.message
    return fit.x

def assess(rows,mode,betas):
    y,left,w,_,_=prep(rows)
    signal=np.array([observed(r) for r in rows])@betas[:-1] if mode=='learned_utility' else np.array([r['margin'][mode] for r in rows])*betas[0]
    z=signal+left*betas[-1]
    loss=np.logaddexp(0,z)-y*z
    return loss, float(w@loss),float(w@np.where(abs(signal)<1e-10,.5,y==(signal>0)))

def cl_interval(rows,change):
    _,_,w,u,q=prep(rows)
    rng=np.random.default_rng(211221)
    reps=[]
    for _ in range(1000):
        b=w*rng.poisson(size=max(u)+1)[u]*rng.poisson(size=max(q)+1)[q]
        if b.sum()>0: reps.append(float(b@change/b.sum()))
    return [float(x) for x in np.quantile(reps,[.025,.975])]

def cohort(names):
    return [dict(r,domain=name) for name in names for r in SOURCE[name] if not r['has_pick']]

def scale_fixture(beta):
    # Recover an FV-equivalent quote via the unique inverse of U(x).
    upl=beta[:-1]
    def score(vals):
        if len(vals)==1:return vals[0]
        t=features(vals)@upl
        lo,hi=max(vals),sum(vals)
        for _ in range(48):
            p=(lo+hi)/2
            if features([p])@upl < t: lo=p
            else: hi=p
        return (lo+hi)/2
    rng=np.random.default_rng(1729)
    worst=0.; checked=0
    for _ in range(700):
        v=rng.integers(150,9900,size=int(rng.integers(2,5))).tolist()
        i=int(rng.integers(len(v))); b=v.copy();b[i]+=1
        f=score(v);g=score(b)
        assert max(v)-1e-7<=f<=sum(v)+1e-7
        assert -1e-7<=g-f<=1+1e-7
        assert f<=score(v+[455])+1e-7
        assert abs(f-score(list(reversed(v))))<1e-7
        worst=max(worst,g-f);checked+=1
    return {'marginal_tests':checked,'largest_plus_1_fv_step':worst,'singleton_stays_7035':score([7035]),
            'jeanty_original_three_package_credited':score([2294,3202,1510]),
            'jeanty_three_piece_quotes_at_small_change':[score([2294,3202,fv]) for fv in [1478,1479]],
            'jeanty_add_455_credited':score([2294,3202,1510,455])}

groups=[
 ('narrow development to official V6 confirmation',['v6_dev'],['v6_prospective_spent']),
 ('earlier alternative shapes to V3',['nextgen_prospective_spent'],['v3_prospective_spent']),
 ('earlier alternative shapes to V4',['nextgen_prospective_spent'],['v4_prospective_spent']),
 ('NextGen plus V3 to later V4',['nextgen_prospective_spent','v3_prospective_spent'],['v4_prospective_spent']),
 ('earlier feasible shape mixture to official V6 confirmation',['nextgen_prospective_spent','v3_prospective_spent','v4_prospective_spent','v6_dev'],['v6_prospective_spent'])
]
result={}
for title,aa,bb in groups:
    tr,te=cohort(aa),cohort(bb)
    fits={mode:train(tr,mode) for mode in MODES}
    per={}
    for shape in ['all']+sorted(set(r['size'] for r in te)):
        rows=[r for r in te if shape=='all' or r['size']==shape]
        pr={m:assess(rows,m,fits[m]) for m in MODES}
        per[shape]={'n':len(rows), 'challenges':len(set(r['challenge'] for r in rows)),
                    'loss':{m:pr[m][1] for m in MODES},'accuracy':{m:pr[m][2] for m in MODES},
                    'learned_minus_raw_voter_and_challenge_cluster_ci':cl_interval(rows,pr['learned_utility'][0]-pr['raw'][0]),
                    'learned_minus_live_voter_and_challenge_cluster_ci':cl_interval(rows,pr['learned_utility'][0]-pr['live'][0])}
    result[title]={ 'train':dict(Counter(r['size'] for r in tr)), 'train_rows':len(tr), 'test_rows':len(te),
                    'utility_linear_and_hinge_coefficients':fits['learned_utility'][:-1].tolist(),'result':per,
                    'fixtures':scale_fixture(fits['learned_utility'])}
Path(sys.argv[2]).write_text(json.dumps({
 'status':'exploratory spent archived comparisons, no new validation or production change',
 'scale':SCALE, 'hinge_knots':KNOTS.tolist(),'weighted_ridge':RIDGE,
 'note':'Effective FV solves U(s)=sum U(v) for nonnegative linear and quadratic hinge weights. Fit and comparison use the train cohort only and proportional raw-value features; picks are excluded. V6 official archive strips individual timestamps; its file and holdout provenance establish the comparison.',
 'checks':result},indent=2)+'\n')
