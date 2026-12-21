"""Freeze and audit a two-year comparison; never writes calculator prices."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def combine(first,exact,quotes):
    base=first[['week','id','pos','sleeper','player','published_fv']].copy()
    pin=quotes.rename(columns={'id':'sleeper','fv':'confirm_fv'}).dropna(subset=['sleeper'])
    pin=pin[~pin.sleeper.duplicated(False)][['sleeper','pos','confirm_fv','anchor']]
    s=base.merge(pin,on=['sleeper','pos'],validate='one_to_one')
    assert len(s)==len(base) and s.published_fv.eq(s.confirm_fv).all()
    both=s.merge(exact,on=['week','id','pos'],validate='one_to_one')
    assert len(both)>=.9*len(base) and set(both.pos)==set(base.pos)
    assert np.isfinite(both.drop(columns='anchor').select_dtypes('number').to_numpy()).all()
    both['owner_pin']=both.anchor.notna()
    active=('fixed','weekly','usage','two_stage')
    for m in active:
        both[m+'_two_year']=both[m+'_1']+.65*both[m+'_2']
        both[m+'_second_year']=both[m+'_2']
    cols=['published_fv']+[m+'_two_year' for m in active]+[m+'_second_year' for m in active]
    for c in cols:
        pct=both.groupby('pos')[c].rank(method='average',pct=True)
        both[c+'_pct']=pct
        both[c+'_rank']=both.groupby('pos')[c].rank(method='min',ascending=False).astype(int)
    both['half_fv_half_weekly_pct']=(both.published_fv_pct+both.weekly_two_year_pct)/2.
    both['half_fv_half_two_stage_pct']=(both.published_fv_pct+both.two_stage_two_year_pct)/2.
    selected=['year','week','id','pos','sleeper','player','age','prior_games','current_games',
              'published_fv','published_fv_rank','owner_pin','half_fv_half_weekly_pct','half_fv_half_two_stage_pct']+[
              c for c in both.columns if any(c.startswith(m+'_') for m in active)]
    return both[selected].sort_values(['pos','sleeper'])

def stress(g):
    current=g.published_fv.to_numpy()
    fv_pct=g.published_fv.rank(method='average',pct=True).to_numpy()
    wk=g.weekly_two_year.rank(method='average',pct=True).to_numpy()
    stage=g.two_stage_two_year.rank(method='average',pct=True).to_numpy()
    stage_next=g.two_stage_second_year.rank(method='average',pct=True).to_numpy()
    pins=g.owner_pin.to_numpy()
    pairs=np.unique(np.column_stack([fv_pct,current]),axis=0)
    pct_shift=(stage-fv_pct)/2
    theoretical=np.interp(fv_pct+pct_shift,pairs[:,0],pairs[:,1])
    gap=stage-fv_pct
    anch=np.where(pins,current,theoretical)
    eligible=(~pins)&(abs(gap)>=.1)&(abs(wk-fv_pct)>=.1)&(np.sign(gap)==np.sign(wk-fv_pct))&(
        np.sign(gap)==np.sign(stage_next-fv_pct))
    bound=np.minimum(.08*current,400.)
    tested=np.where(eligible,current+np.clip((anch-current)*.5,-bound,bound),current)
    assert (tested[pins]==current[pins]).all() and (abs(tested-current)<=bound+1e-10).all()
    def impact(v):
        change=abs(current-v)
        return {'n':int((change>=1).sum()),'n_250':int((change>=250).sum()),'max':float(max(change,default=0)),
                'pins_moved':int((change[pins]>=1).sum())}
    return {'players':len(g),'pins':int(pins.sum()),'raw_agree_10pp':int(eligible.sum()),
            'unprotected_half_rank_interpolation':impact(theoretical),
            'protected_agreement_stress':impact(tested)}

def main():
    ap=argparse.ArgumentParser()
    for name in ('first','exact','quotes','out'):
        ap.add_argument(name,type=Path)
    a=ap.parse_args()
    x=combine(pd.read_csv(a.first,dtype={'sleeper':str}),
              pd.read_csv(a.exact),
              pd.read_json(a.quotes,dtype={'id':'string'}))
    # Only actual quote plus target ranks/production projections are published.
    # The hypothetical FV rule is aggregated solely as a numerical stress test.
    x.to_csv(a.out,index=False,float_format='%.6f')
    print(json.dumps({'rows':len(x),'by_pos':{pos:stress(g) for pos,g in x.groupby('pos')},
                      'hashes':{f.name:sha(f) for f in (a.first,a.exact,a.quotes,a.out)}},indent=2))
if __name__=='__main__':
    main()
