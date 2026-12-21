"""Sensitivity of the price-swap direction to resampling entire training seasons."""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import json,sys
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from multi import ADV,POS,max_train_origin

def group_moments(x,y,years,origins):
    n=x.shape[1]
    out=[]
    for yr in origins:
        take=np.flatnonzero(years==yr)
        a=x[take]
        b=y[take]
        out.append([float(len(b)),*a.sum(axis=0),float(b.sum()),*(a.T@a).reshape(-1),*(a.T@b)])
    return np.asarray(out)

def forecast(x,y,years,origins,recipe,z):
    """Weighted standardized ridge alpha 20, with identical original estimator."""
    a=np.asarray(x); z=np.asarray(z)
    k=a.shape[1]
    summary=recipe@group_moments(a,np.asarray(y),years,origins)
    n=summary[:,0]
    assert (n>0).all()
    mx=summary[:,1:k+1]/n[:,None]
    my=summary[:,k+1]/n
    cxx=summary[:,k+2:k+2+k*k].reshape(-1,k,k)-n[:,None,None]*mx[:,:,None]*mx[:,None,:]
    cxy=summary[:,-k:]-n[:,None]*my[:,None]*mx
    std=np.sqrt(np.maximum(0.,np.diagonal(cxx,axis1=1,axis2=2)/n[:,None]))
    std=np.where(std<1e-7,1.,std)
    Gram=cxx/std[:,:,None]/std[:,None,:]+20*np.eye(k)[None,:,:]
    rhs=cxy/std
    coef=np.linalg.solve(Gram,rhs[:,:,None])[:,:,0]
    return (z[None,:,:]-mx[:,None,:])@((coef/std)[:,:,None]) + my[:,None,None]

def predict(tr,te,origins,boot):
    available=[]
    train_year=tr.year.to_numpy()
    for t in (1,2):
        y=tr[f'future{t}'].to_numpy()
        n=tr[f'games{t}'].to_numpy()
        x=tr[ADV].to_numpy()
        z=te[ADV].to_numpy()
        choose=n>0
        a=forecast(x,n,train_year,origins,boot,z)[:,:,0].clip(0,18.125)
        b=forecast(x[choose],(y[choose]/n[choose]),train_year[choose],origins,boot,z)[:,:,0].clip(0)
        available.append(a*b)
    return available[0]+.65*available[1]

def main():
    p=ArgumentParser()
    p.add_argument('results',type=Path)
    a=p.parse_args()
    d,*_=pd.read_pickle(a.results/'starter-marginal-inputs.pkl')
    d=d[d.week.eq(14)].copy()
    expected=pd.read_csv(a.results/'current-forecasts.csv')
    expected=expected[expected.week.eq(14)].set_index('id')
    q=pd.read_csv(a.results/'availability-sensitivity.csv',dtype={'id':str})
    tr=d[d.year.le(max_train_origin(2026))]
    years=np.array(sorted(set(tr.year)),int)
    assert years[-1]+2<2026
    rng=np.random.default_rng(749214)
    ee=rng.multinomial(len(years),np.repeat(1/len(years),len(years)),size=400)
    ee=np.concatenate([np.ones((1,len(years))),ee],axis=0)
    full={}
    for pos in POS:
        g=d[d.year.eq(2026)&d.pos.eq(pos)].copy()
        f=predict(tr[tr.pos.eq(pos)],g,years,ee)
        current=g.id.map(expected.two_stage_1+.65*expected.two_stage_2)
        assert np.max(abs(f[0]-current))<1e-7, float(np.max(abs(f[0]-current)))
        for i,r in enumerate(g.itertuples()):full[r.id]=f[1:,i]
    rows=[]
    for mode in ('adjacent_swap','swap_guarded_current','swap_guarded_strict_current'):
        for p,g in q.groupby('pos'):
            moves=g[g[mode].ne(g.fv)]
            for a1 in moves[moves[mode].gt(moves.fv)].itertuples():
                shift=moves[moves.fv.eq(getattr(a1,mode))&moves[mode].eq(a1.fv)]
                assert len(shift)==1
                b=next(shift.itertuples())
                pairs=full[a1.gsis]-full[b.gsis]
                margin=np.quantile(pairs,[.1,.5,.9])
                rows.append({'policy':mode,'position':p,'up':a1.key,'down':b.key,'up_id':a1.id,'down_id':b.id,
                    'fraction_direction_agrees':float((pairs>0).mean()),
                    'lower10':float(margin[0]),'median':float(margin[1]),'upper90':float(margin[2])})
    s=pd.DataFrame(rows)
    s.to_csv(a.results/'bootstrap-swap-stability.csv',index=False)
    out={}
    for m,g in s.groupby('policy'):
        n=len(g)
        out[m]={'pairs':n,'at_least_90_percent_same_direction':int(g.fraction_direction_agrees.ge(.9).sum()),
                'at_least_95_percent_same_direction':int(g.fraction_direction_agrees.ge(.95).sum()),
                'all_replicates_same_direction':int(g.fraction_direction_agrees.eq(1).sum()),
                'training_sensitivity_only':True}
    text={'seed':749214,'resamples':400,'training_years':years.tolist(),'scikit_baseline_matches':True,'summary':out}
    (a.results/'bootstrap-swap-summary.json').write_text(json.dumps(text,indent=2)+'\n')
    print(json.dumps(text,indent=2))
if __name__=='__main__':main()
