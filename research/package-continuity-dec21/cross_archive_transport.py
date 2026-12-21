"""Leave an entire previously spent study out; exploratory transport, not confirmation."""
from pathlib import Path
import json,sys
import numpy as np
from scipy.optimize import minimize

s=json.loads(Path(sys.argv[1]).read_text())
tools=list(next(iter(s.values()))[0]['margin'])
labels={k:(np.array([x['y'] for x in rows],float),np.array([1 if x['left'] else -1 for x in rows]),np.array([x['w'] for x in rows]),np.unique([x['cell'] for x in rows],return_inverse=True)[1]) for k,rows in s.items()}
xs={k:{m:np.array([x['margin'][m] for x in rows]) for m in tools} for k,rows in s.items()}
def nll(y,z):return np.logaddexp(0.,z)-y*z
def macro(x,w,c):
    return (np.bincount(c,w*x)/np.bincount(c,w)).mean()
def fit(train,m):
    def objective(b):
        mean=[]
        for k in train:
            y,l,w,c=labels[k]
            mean.append(macro(nll(y,b[0]*xs[k][m]+b[1]*l),w,c))
        return np.mean(mean)
    opt=minimize(objective,[3.,0.],method='L-BFGS-B',bounds=[(0.,100.),(-3.,3.)],options={'gtol':1e-8,'ftol':1e-13})
    assert opt.success,(m,opt.message)
    return [float(x) for x in opt.x]
res={}
for hold in s:
    if hold=='v6_dev':continue
    # Avoid training on development and evaluating within the same V6 family in this alternate analysis.
    train=[k for k in s if k!=hold and not (hold.startswith('v6') and k.startswith('v6'))]
    y,l,w,c=labels[hold]
    r={}
    for m in tools:
        b=fit(train,m)
        diff=xs[hold][m]
        loss=macro(nll(y,b[0]*diff+b[1]*l),w,c)
        sign=np.where(np.abs(diff)<1e-12,.5,(y==(diff>0)).astype(float))
        r[m]={'slope':b[0],'side_bias':b[1],'log_loss':float(loss),'direction_accuracy':float(macro(sign,w,c))}
    res[hold]={'training_studies':train,'models':r}

losses={m:[v['models'][m]['log_loss'] for v in res.values()] for m in tools}
summary={m:{'macro_of_4_held_archives':float(np.mean(v)),
            'studies_better_than_live':sum(x<y for x,y in zip(v,losses['live'])),
            'worst_loss_regression_vs_live':max(x-y for x,y in zip(v,losses['live']))} for m,v in losses.items()}
Path(sys.argv[2]).write_text(json.dumps({'purpose':'exploratory leave-study-out on spent cohorts; chronology is not guaranteed and current model used old evidence',
'loss_weight':'cell equal inside archive; archive equal train and summary',
'held_archives':res,'summary':summary},indent=2)+'\n')
