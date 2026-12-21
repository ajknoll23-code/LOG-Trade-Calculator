"""Archived time-forward transport by trade topology. Selection of strata is exploratory."""
from pathlib import Path
import json, sys, collections
import numpy as np
from scipy.optimize import minimize

src=json.loads(Path(sys.argv[1]).read_text())
mods=['raw','live','rank90','norm3','pairedRank25','valueScaleFirst','valueScaleSecond','blendResidual25']
def prep(rows):
    w=np.array([a['w'] for a in rows]);y=np.array([a['y'] for a in rows]);left=np.array([1 if a['left'] else -1 for a in rows])
    c=np.unique([a['cell'] for a in rows],return_inverse=True)[1]
    v=np.unique([a['cluster'] for a in rows],return_inverse=True)[1]
    q=np.unique([a['challenge'] for a in rows],return_inverse=True)[1]
    return w,y,left,c,v,q
def col(rows,m):return np.array([r['margin'][m] for r in rows])
def loss(y,z):return np.logaddexp(0,z)-y*z
def macro(y,w,c):
    return (np.bincount(c,y*w)/np.bincount(c,w)).mean()
picks={}
cases={}
for shape in ('1v2','2v2','2v3','3v3','3v4'):
 for mix in ('all','players_only','mixed'):
  def take(s):
   return [r for r in src[s] if r['size']==shape and (mix=='all' or (mix=='mixed')==r['has_pick'])]
  for trainkey,holdkey in [('nextgen_prospective_spent','v3_prospective_spent'),('nextgen_prospective_spent','v4_prospective_spent'),
                           ('v3_prospective_spent','v4_prospective_spent')]:
   train,hold=take(trainkey),take(holdkey)
   k=shape+' '+mix+' '+trainkey+' > '+holdkey
   if min(len(train),len(hold))<45:continue
   latest=max(r['stamp'] for r in train);earliest=min(r['stamp'] for r in hold)
   # All participants are privacy-safe archive clusters. Dates must truly be forward in UTC.
   if latest>=earliest:continue
   w,y,l,c,_,_=prep(train); W,Y,L,C,V,Q=prep(hold)
   ans={}
   for m in mods:
    a=col(train,m)
    objective=lambda b:macro(loss(y,b[0]*a+b[1]*l),w,c)
    opt=minimize(objective,[2.,0.],bounds=[(0.,100.),(-5.,5.)],method='L-BFGS-B',options=dict(ftol=1e-13,gtol=1e-8))
    assert opt.success
    pred=col(hold,m);err=loss(Y,opt.x[0]*pred+opt.x[1]*L)
    acc=macro(np.where(abs(pred)<1e-12,.5,(Y==(pred>0)).astype(float)),W,C)
    ans[m]={'loss':float(macro(err,W,C)),'uncalibrated_direction_accuracy':float(acc),'fit_slope':float(opt.x[0])}
   cases[k]={'train_latest':latest,'hold_earliest':earliest,'train':len(train),'hold':len(hold),
             'held_challenges':len(set(r['challenge'] for r in hold)),'held_clusters':len(set(r['cluster'] for r in hold)),'result':ans}
Path(sys.argv[2]).write_text(json.dumps({'intent':'diagnostic of already collected cohorts, chronologically nonoverlapping; not new confirmation or a release claim',
 'sampling_warning':'Studies have different selected shape populations and possibly shared voters; mixed pick scores remain untouched for only one player on a side, not for extra player assets.',
 'results':cases},indent=2)+'\n')
