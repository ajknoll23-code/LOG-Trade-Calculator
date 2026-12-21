"""Exploratory leave-study-out test of monotone convex package-score mixtures."""
from pathlib import Path
import json,sys
import numpy as np
from scipy.optimize import minimize

DATA=json.loads(Path(sys.argv[1]).read_text())
BASIS=("raw","rank90","norm3","pairedResidual3","valueScaleSecond")
MAT={}
for study,rows in DATA.items():
    x=np.array([[r['margin'][m] for m in BASIS] for r in rows])
    y=np.array([r['y'] for r in rows],float)
    l=np.array([1. if r['left'] else -1. for r in rows])
    w=np.array([r['w'] for r in rows])
    c=np.unique([r['cell'] for r in rows],return_inverse=True)[1]
    # Fixed inverse cell sizes, each study has the same aggregate training weight.
    wmacro=w/np.bincount(c,w)[c]/(1+c.max())
    v=np.unique([r['cluster'] for r in rows],return_inverse=True)[1]
    q=np.unique([r['challenge'] for r in rows],return_inverse=True)[1]
    MAT[study]=dict(x=x,y=y,l=l,w=w,c=c,macro=wmacro,live=np.array([r['margin']['live'] for r in rows]),v=v,q=q)

def loss(z,y):return np.logaddexp(0,z)-y*z
def fit(keys,model):
    rows=[MAT[k] for k in keys]
    mats=[r['x'] if model=='mixture' else r['live'][:,None] if model=='live' else r['x'][:,:1] for r in rows]
    x=np.concatenate(mats)
    left=np.concatenate([r['l'] for r in rows])
    X=np.c_[x,left]
    y=np.concatenate([r['y'] for r in rows])
    w=np.concatenate([r['macro'] for r in rows])/len(rows)
    n=X.shape[1]
    def fx(beta):
        z=X@beta
        p=1/(1+np.exp(-np.clip(z,-50,50)))
        return (w@loss(z,y),X.T@((p-y)*w))
    init=np.zeros(n); init[:-1]=2.5/max(1,n-1)
    result=minimize(fx,init,jac=True,bounds=[(0.,30.)]*(n-1)+[(-3.,3.)],method='L-BFGS-B',options={'ftol':1e-12,'gtol':1e-8})
    assert result.success,(model,result.message)
    return result.x
def eval_study(k,keys,seed):
    row=MAT[k]
    modes=['mixture','raw','live']
    fit0={m:fit(keys,m) for m in modes}
    basisfit=fit0['mixture']
    weights=basisfit[:-1]/max(1e-12,basisfit[:-1].sum())
    xx={'mixture':row['x'],'raw':row['x'][:,:1],'live':row['live'][:,None]}
    ls={m:loss(xx[m]@b[:-1]+row['l']*b[-1],row['y']) for m,b in fit0.items()}
    scores={k0:float(row['macro']@l) for k0,l in ls.items()}
    raw_choice=xx['mixture']@weights
    direction=np.where(abs(raw_choice)<1e-12,.5,(row['y']==(raw_choice>0)).astype(float))
    ch=int(row['q'].max()+1);vo=int(row['v'].max()+1);nc=int(row['c'].max()+1)
    rng=np.random.default_rng(seed)
    sims=[]
    for _ in range(1500):
      v=np.bincount(rng.integers(vo,size=vo),minlength=vo)[row['v']]
      q=np.bincount(rng.integers(ch,size=ch),minlength=ch)[row['q']]
      W=row['w']*v*q
      den=np.bincount(row['c'],W,minlength=nc)
      if (den==0).any():continue
      d=ls['mixture']-ls['live']
      sims.append((np.bincount(row['c'],W*d,minlength=nc)/den).mean())
    return {'train':keys,'n':int(len(row['y'])),'loss':scores,'direction_accuracy':float(row['macro']@direction),'mix_weights':dict(zip(BASIS,weights.tolist())),
      'slope':float(sum(basisfit[:-1])),'display_side_bias':float(basisfit[-1]),
      'mixture_minus_live_ci95':np.quantile(sims,[.025,.975]).tolist() if len(sims)>=500 else None,'valid_draws':len(sims)}
policy={}
keys=list(DATA)
for i,k in enumerate(keys):
 if k=='v6_dev':continue
 # A stricter alternative excludes training on the same experimental family.
 train=[q for q in keys if q!=k and (not k.startswith('v6') or not q.startswith('v6'))]
 policy[k]=eval_study(k,train,7175+i)
# Conventional past-only transport from V6 development into its archived 1v3 domain.
policy['v6_development_only_into_prospective']=eval_study('v6_prospective_spent',['v6_dev'],7791)
Path(sys.argv[2]).write_text(json.dumps({'purpose':'Spent archives, full study holdouts and narrow development-to-prospective replay. This does not authorize release.',
'basis':BASIS,'proof':'Each constituent gap is monotone 1-Lipschitz per input at fixed others. Nonnegative weights normalized to sum one preserve those properties. The display bias is used only to diagnose ballots, not in package scoring.',
'weighting':'equal archives, equal within-archive cells, recorded ballot weights within cells, conditional bootstrap uses frozen fit', 'reports':policy},indent=2)+'\n')
