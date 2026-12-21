"""Build a hypothetical within-position redistribution; no live write entry point."""
from pathlib import Path
from argparse import ArgumentParser
from collections import Counter
import json
import numpy as np
import pandas as pd

POS=('QB','RB','WR','TE','DL','LB','DB')
CAPS={'cap08':(.08,400),'cap05':(.05,250),'cap02':(.02,150)}
MODES=('baseline','half',*CAPS,'qb_dl_cap05','adjacent_swap')
IDP=('DL','LB','DB')

def apportion(weights, total, keys):
    """Integer, deterministic largest remainder with no sign or cap reversal."""
    w=np.asarray(weights,dtype=np.int64)
    denom=int(w.sum())
    if total==0:return np.zeros(len(w),dtype=np.int64)
    if not 0<total<=denom:raise ValueError('invalid allocation budget')
    numerator=w*total
    base=numerator//denom
    n=int(total-base.sum())
    ix=sorted(np.flatnonzero(w),key=lambda k:(-(numerator[k]%denom),str(keys[k])))
    base[ix[:n]]+=1
    assert int(base.sum())==total and (base<=w).all()
    return base

def neutral(desired,keys):
    d=np.asarray(desired,dtype=np.int64)
    up=np.maximum(d,0);down=np.maximum(-d,0)
    share=min(int(up.sum()),int(down.sum()))
    return apportion(up,share,keys)-apportion(down,share,keys)

def rank(s):
    return s.rank(pct=True,method='average').to_numpy()

def swap_neighbors(g):
    """Maximum-weight set of disjoint adjacent quote exchanges.
    
    Every selected pair is uniquely priced; exact live price multiset and
    every order versus a third player are unchanged. All three point forecasts
    must favor the initially cheaper player by at least ten percentile points.
    This is not evidence those two prices are economically correct.
    """
    out=g.fv.astype(int).copy()
    if len(g)<12:return out
    pool=g.sort_values(['fv','id'],kind='stable')
    v=pool.fv.to_numpy(dtype=np.int64)
    size=pool.fv.map(pool.fv.value_counts()).to_numpy()
    uncertain=pool.protected.to_numpy(dtype=bool)|pool[['stage','simple','year2']].isna().any(axis=1).to_numpy()
    ranks=np.stack([rank(pool[k]) for k in ('stage','simple','year2')],axis=1)
    gap=np.diff(v)
    rel=(ranks[:-1]-ranks[1:]).min(axis=1)
    legal=(size[:-1]==1)&(size[1:]==1)&~(uncertain[:-1]|uncertain[1:])&(gap>0)&(gap<=np.minimum(v[:-1]*.05,250))&(rel>=.10-1e-12)
    weights=np.where(legal,np.round(rel*1e6),0).astype(int)
    dp=[(0,()),(0,())]
    for j,w in enumerate(weights,2):
        skip=dp[j-1]
        x=dp[j-2]
        take=(x[0]+w,x[1]+(j-2,))
        dp.append(take if w and take[0]>skip[0] else skip)
    for j in dp[-1][1]:
        first,second=pool.index[j:j+2]
        out.loc[first],out.loc[second]=v[j+1],v[j]
    assert np.array_equal(np.sort(out),v)
    assert out.loc[g.protected].equals(g.loc[g.protected,'fv'].astype(int))
    return out

def reprice(g):
    v=g.fv.to_numpy(dtype=float)
    if not np.isfinite(v).all() or not (v>0).all() or not np.equal(v,np.floor(v)).all():
        raise ValueError('nonpositive, nonintegral or nonfinite baseline')
    result=pd.DataFrame({k:v.astype(int) for k in MODES},index=g.index)
    result['signal_pp']=np.nan
    result['guard_agrees']=False
    h=g[g[['stage','simple','year2']].notna().all(axis=1)]
    if len(h)<12:return result
    v=h.fv.to_numpy(dtype=int); base=rank(h.fv); stage=rank(h.stage); simple=rank(h.simple); year2=rank(h.year2)
    if not np.isfinite(h[['stage','simple','year2']].to_numpy()).all():
        raise ValueError('nonfinite forecasts')
    s=stage-base
    allowed=~h.protected.to_numpy(dtype=bool)
    ok=allowed&(abs(s)>=.10)&(abs(simple-base)>=.10)&(np.sign(s)==np.sign(simple-base))&(np.sign(s)==np.sign(year2-base))
    order=np.argsort(base,kind='stable')
    half_target=np.rint(np.interp(base+.5*s,base[order],v[order])).astype(int)
    half=np.where(allowed,half_target-v,0)
    result.loc[h.index,'signal_pp']=s*100
    result.loc[h.index,'guard_agrees']=ok
    result.loc[h.index,'half']=v+half
    keys=h.id.to_numpy()
    for mode,(percent,hard) in CAPS.items():
        # Move a quarter of the rank-implied gap before maximum movement caps.
        max_move=np.minimum(v*percent,hard)
        want=np.sign(half)*np.floor(np.minimum(abs(half)*.5,max_move)).astype(int)
        d=neutral(np.where(ok,want,0),keys)
        assert (v+d>0).all() and (abs(d)<=max_move+1e-9).all()
        assert d.sum()==0 and (d[~ok]==0).all()
        result.loc[h.index,mode]=v+d
    if g.pos.iloc[0] in ('QB','DL'):result['qb_dl_cap05']=result.cap05
    result['adjacent_swap']=swap_neighbors(g)
    pin=g.protected.to_numpy(dtype=bool)
    assert all(np.array_equal(result.loc[pin,k],g.loc[pin,'fv']) for k in MODES)
    return result

def board(quotes,orig,elig,current=None):
    q=pd.DataFrame(quotes)
    q['row']=np.arange(len(q))
    q['id']=q['id'].astype('string')
    q['duplicate_id']=q.id.notna()&q.id.duplicated(False)
    q['protected']=q.anchor.fillna(False).astype(bool)|q.duplicate_id|q.id.isna()|~q.pos.isin(POS)
    orig=orig.rename(columns={'sleeper':'id','id':'gsis','published_fv':'frozen_fv','two_stage_two_year':'stage',
                              'weekly_two_year':'simple','two_stage_second_year':'year2'})
    base=orig[['id','gsis','pos','frozen_fv','stage','simple','year2']].copy()
    extra=elig[elig.role_bridge.eq('explicit_fantasy_eligibility')].copy()
    # Model-role substitution never guesses LOG eligibility from a name or stats label.
    # Check regenerated forecast points against both frozen assets before using
    # their second year; mismatched or absent raw forecasts fail closed.
    extra=extra.rename(columns={'fv':'frozen_fv','two_stage_2y':'stage','weekly_2y':'simple'})
    if current is None:
        extra['year2']=np.nan
    else:
        f=current[current.year.eq(2026)&current.week.eq(14)].copy()
        assert not f.id.duplicated().any()
        fc=f.set_index('id')
        predicted=fc.two_stage_1+.65*fc.two_stage_2
        regenerated=base.gsis.map(predicted)
        assert regenerated.notna().all() and np.max(abs(regenerated-base.stage))<2e-6
        extra['year2']=extra.gsis.map(fc.two_stage_2)
        mismatch=(abs(extra.gsis.map(predicted)-extra.stage)>=2e-6)|extra.gsis.map(fc.pos).ne(extra.nfl_model_position)
        extra.loc[mismatch,'year2']=np.nan
    extra=extra[~extra.id.isin(base.id)]
    base=pd.concat([base,extra[base.columns]],ignore_index=True)
    assert not base.duplicated(['id','pos']).any()
    q=q.merge(base,on=['id','pos'],how='left',validate='many_to_one')
    stale=q.frozen_fv.notna()&q.frozen_fv.ne(q.fv)
    q.loc[stale,['stage','simple','year2']]=np.nan
    q['protected']=q.protected|stale|q[['stage','simple','year2']].isna().any(axis=1)
    joined=pd.concat([reprice(g) for _,g in q.groupby('pos')]).sort_index()
    assert len(joined)==len(q)
    return pd.concat([q,joined],axis=1)

def summary(b):
    x={}
    for method in MODES[1:]:
        cols={}
        for pos,d in [('all',b),*b.groupby('pos')]:
            delta=d[method]-d.baseline
            cols[pos]={'universe':len(d),'priced_with_exact_3way_model':int(d[['stage','simple','year2']].notna().all(axis=1).sum()),
                       'changed':int(delta.ne(0).sum()),'changed_up':int(delta.gt(0).sum()),'net_fv':int(delta.sum()),
                       'max_abs':int(delta.abs().max()),'gross_moved':int(delta.abs().sum()),'top12_moved':int(delta.loc[d.nlargest(12,'baseline').index].ne(0).sum())}
        x[method]=cols
    return x

def main():
    a=ArgumentParser()
    for s in ('quotes','exact_board','eligibility','outputs'):
        a.add_argument(s,type=Path)
    a.add_argument('--current-forecasts',type=Path)
    p=a.parse_args()
    p.outputs.mkdir(parents=True,exist_ok=True)
    q=json.loads(p.quotes.read_text())
    d=board(q,pd.read_csv(p.exact_board,dtype={'sleeper':str}),pd.read_csv(p.eligibility,dtype={'id':str}),
            None if p.current_forecasts is None else pd.read_csv(p.current_forecasts))
    d.to_csv(p.outputs/'scenario-board.csv',index=False)
    cols=['id','pos','key',*MODES]
    live=d[d.id.notna()&~d.duplicate_id&d.pos.isin(POS)]
    (p.outputs/'scenarios.json').write_text(live[cols].to_json(orient='records')+'\n')
    r={'status':'research_only','quote_rows':len(d),'protected_rows':int(d.protected.sum()),
       'scope':'active exact-ID forecasts with three directional safeguards, integer price neutrality by position',
       'candidates':summary(d)}
    (p.outputs/'board-summary.json').write_text(json.dumps(r,indent=2)+'\n')
    print(pd.DataFrame([{'policy':k,**v['all']} for k,v in r['candidates'].items()]).to_string(index=False))

if __name__=='__main__':main()
