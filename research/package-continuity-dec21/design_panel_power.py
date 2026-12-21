"""Feasibility only: table of design widths implied by spent V6 loss variation."""
from pathlib import Path
from collections import Counter
import json, sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm, t

source=json.loads(Path(sys.argv[1]).read_text())
learned=json.loads(Path(sys.argv[2]).read_text())
coeff=np.array(learned['checks']['narrow development to official V6 confirmation']['utility_linear_and_hinge_coefficients'])
knots=np.array(learned['hinge_knots']);scale=learned['scale']
def fit(rows):
    y=np.array([r['y'] for r in rows],float); w=np.array([r['w'] for r in rows],float)
    cells=np.unique([r['cell'] for r in rows],return_inverse=True)[1]
    w=w/np.bincount(cells,weights=w)[cells]/len(np.unique(cells))
    out={}
    for label in ('live','new'):
        x=form(rows,label)
        def f(b):
            z=x@b
            return float(w@(np.logaddexp(0,z)-y*z)),x.T@(w*(expit(z)-y))
        opt=minimize(f,[1.,0.],jac=True,bounds=[(0.,100.),(-5.,5.)],method='L-BFGS-B')
        assert opt.success
        out[label]=opt.x
    return out
def utility(a):
    x=np.array(a)/scale
    return (coeff[0]*x+(np.maximum(x[...,None]-knots,0)**2)@coeff[1:]).sum()
def form(rows,label):
    x=np.array([r['margin']['live'] if label=='live' else
                (utility(r['a'])-utility(r['b']))/(max(sum(r['a']),sum(r['b']))/scale)
                for r in rows])
    l=np.array([1. if r['left'] else -1. for r in rows])
    return np.column_stack((x,l))
def loss(rows,label,b):
    z=form(rows,label)@b; y=np.array([r['y'] for r in rows],float)
    return np.logaddexp(0,z)-y*z
def cond_moment(e,cat):
    c=np.unique(cat,return_inverse=True)[1]
    sizes=np.bincount(c); n=np.sum(sizes*(sizes-1))
    if not n: return 0.
    sums=np.bincount(c,weights=e)
    return float(np.maximum(0,(sums@sums - e@e)/n))
train=source['v6_dev']; held=source['v6_prospective_spent']
fit0=fit(train)
delta=loss(held,'new',fit0['new'])-loss(held,'live',fit0['live'])
ballot_count=len(held)
groups={}
for r,d in zip(held,delta):
    k=(r['cluster'],r['challenge'])
    if k not in groups: groups[k]=[r,[]]
    assert groups[k][0]['cell']==r['cell']
    groups[k][1].append(d)
held=[r for r,ds in groups.values()]
delta=np.array([np.mean(ds) for r,ds in groups.values()])
c=np.unique([r['cell'] for r in held],return_inverse=True)[1]
effects={}
for variant in ('unconditional','conditional_on_fixed_design_cell'):
    e=delta-delta.mean()
    if variant.startswith('conditional'):
        e-=np.bincount(c,weights=e)[c]/np.bincount(c)[c]
    v=cond_moment(e,[r['cluster'] for r in held])
    q=cond_moment(e,[r['challenge'] for r in held])
    residual=max(0,float(e@e/len(e))-v-q)
    effects[variant]=dict(voter=v,offer=q,residual=residual,sd=float(np.sqrt(e@e/len(e))))
sizes=[(12,24,12),(12,36,18),(12,48,24),(12,72,36),(24,72,24),(45,120,40)]
outputs={}
for voters,offers,questions in sizes:
    n=voters*questions
    record={}
    for variant,df in effects.items():
        s=np.sqrt(df['voter']/voters+df['offer']/offers+df['residual']/n)
        critical=float(t.ppf(.95,min(voters-1,offers-1)))
        record[variant]={'ballots':n,'mean_reviews_per_offer':n/offers,'illustrative_se':s,
           'true_improvement_for_80pct_power':(critical+norm.ppf(.80))*s,
           'power_for_0.02_improvement':float(norm.cdf(.02/s-critical)),
           'power_for_0.04_improvement':float(norm.cdf(.04/s-critical)),
           'power_for_equal_true_loss_under_0.02_noninferiority_margin':float(norm.cdf(.02/s-critical))}
    outputs[f'{voters} voters, {offers} offers, {questions} per voter']=record
Path(sys.argv[3]).write_text(json.dumps({
 'kind':'Illustrative planning and burden only; no new ballots. One primary domain, no multiplicity correction; exact assignment/analysis still preregister beforehand.',
 'input':'Spent one-for-three V6 archive, conditional and unconditional paired-loss variation; not pooled LOG field calibration.',
 'observed':{'voters':len(set(r['cluster'] for r in held)),'offers':len(set(r['challenge'] for r in held)),
             'cells':len(set(r['cell'] for r in held)), 'ballots':ballot_count,'unique_voter_offer_pairs':len(held), 'mean_loss_delta_over_unique_pairs':float(delta.mean())},
 'approximate_variance_components':effects,'single_domain_design_examples':outputs},indent=2)+'\n')
