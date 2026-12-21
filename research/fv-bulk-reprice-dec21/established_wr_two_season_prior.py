"""Test a second prior-year production/role input for veteran WRs."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from evaluate import shared_clocks
from multi import arrange,reg,vector,ADV,USAGE,REFRESH,max_train_origin
from exact import fetch_archived_raw,merge_official,filter_unsafe
from sources import read_inputs

OLD=['older_points','older_ppg','older_role','older_games']
TIMES=(6,10,14)
NEW=((2024,'full_following_season'),(2025,'following_W1_14_only'))

def attach(d,prior):
    feats=np.array([prior.get((y-2,i),[0.,0.,0.,0.]) for y,i in zip(d.year,d.id,strict=True)])
    return d.assign(**{k:feats[:,j] for j,k in enumerate(OLD)})

def fit(tr,out,k):
    cols=REFRESH+OLD
    outcome=tr['future'+str(k)]
    games=tr['games'+str(k)]
    available=games.gt(0)
    assert len(tr)>=70 and outcome.notna().all() and tr.year.max()+2<out.year.min()
    direct=reg(tr[cols],outcome,out[cols]).clip(0)
    pg=reg(tr[ADV+OLD],games,out[ADV+OLD]).clip(0,18.125)
    ppg=reg(tr.loc[available,ADV+OLD],outcome[available]/games[available],out[ADV+OLD]).clip(0)
    return direct,pg*ppg

def forecast(d,baseline):
    tmp=[]
    for (y,w),g in baseline.groupby(['year','week']):
        tr=d[d.year.le(max_train_origin(y)) & d.week.eq(w) & d.pos.eq('WR')]
        v=g.copy()
        for k in (1,2):
            v['career_direct_'+str(k)],v['career_staged_'+str(k)]=fit(tr,v,k)
        tmp.append(v)
    return pd.concat(tmp,ignore_index=True)

def mean(v):return float(v.mean()) if len(v) else 0.

def rank(v,t):return float(spearmanr(v,t).statistic)

def evaluate(d,scope,labels):
    d=d.copy()
    cols=['fixed','weekly','two_stage','career_direct','career_staged']
    for k in cols+['future']:
        d[k]=sum(w*d[k+str(y) if k=='future' else k+'_'+str(y)] for y,w in labels)
    out=[]
    for (y,w),g in d.groupby(['year','week']):
        elig=g[g.age.between(24,30)&g.prior_games.ge(12)&g.current_games.ge(4)].copy()
        for key,e in [('all',elig),('prior_top12',elig.sort_values(['fixed','id'],ascending=[False,True]).head(12))]:
            t=e.future
            assert len(t)>=12 and t.notna().all()
            q={k:{'rank':rank(e[k],t),'mae':float((e[k]-t).abs().mean())} for k in cols}
            out.append({'year':int(y),'week':int(w),'scope':scope,'group':key,'n':len(e),'evaluation':q})
    return out

def stress_variants(c,test,amended):
    # Changes only the two raw scoring features derived from games being
    # downweighted; snaps, role, exact game count and dates are held constant.
    # This is a sensitivity, not an assertion about points earned.
    frames=[]
    y,w=2026,14
    lookup=c.set_index('id')
    for mode in ('remove_best_after_w10_points','cap_after_w10_at_25','remove_week13_for_everyone','replace_week13_with_prebreak_mean'):
        cs=[]
        for i,r in lookup.iterrows():
            c0=amended[y].get(i)
            if c0 is None:continue
            c0=c0[c0.week.le(w)].copy()
            offsets=c0.week.gt(10)
            if offsets.any():
                if mode=='remove_best_after_w10_points':
                    top=c0.loc[offsets,'points'].idxmax()
                    high=float(c0.loc[top,'points'])
                    if high>0:c0.loc[top,'points']=0.
                elif mode=='cap_after_w10_at_25':
                    c0.loc[offsets,'points']=c0.loc[offsets,'points'].clip(upper=25.)
                elif mode=='remove_week13_for_everyone':
                    c0.loc[c0.week.eq(13),'points']=0.
                else:
                    earlier=c0.loc[c0.week.le(10),'points']
                    if len(earlier)>=4:
                        c0.loc[c0.week.eq(13),'points']=earlier.mean()

            sl=('week','points','share','role','second','team','pos')
            def arr(f):return {k:f[k].to_numpy() for k in sl}
            older=amended[y-2].get(i,c0.iloc[:0])
            prior=amended[y-1].get(i,c0.iloc[:0])
            def arrs():return (arr(prior),arr(c0),arr(older))
            a,b,o=arrs()
            feat=vector(a,b,o,float(r.age),w)
            for j,k in enumerate([*USAGE,*[x for x in ADV if x not in USAGE]]):
                r[k]=feat[j]
            cs.append(dict(r.to_dict(),id=i,stress=mode))
        frames.append(pd.DataFrame(cs))
    variants=pd.concat(frames,ignore_index=True)
    tr=test[test.year.le(max_train_origin(y)) & test.week.eq(w)&test.pos.eq('WR')]
    for k in (1,2):
        outcome=tr['future'+str(k)]
        gg=tr['games'+str(k)]
        mask=gg.gt(0)
        variants['weekly_'+str(k)]=reg(tr[REFRESH],outcome,variants[REFRESH]).clip(0)
        variants['two_stage_'+str(k)]=reg(tr[ADV],gg,variants[ADV]).clip(0,18.125)*reg(tr.loc[mask,ADV],outcome[mask]/gg[mask],variants[ADV]).clip(0)
        variants['career_direct_'+str(k)],variants['career_staged_'+str(k)]=fit(tr,variants,k)
    return variants

def main():
    p=ArgumentParser()
    for k in ('sources','history','latest','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    scoring=json.loads((a.sources/'scoring.json').read_text())['scoring_settings']
    raw,bad,exact,coverage,hashes,gsis=fetch_archived_raw(a.sources/'raw',a.sources,scoring)
    date,born,proxy,use,grid=read_inputs(a.sources,scoring,True)
    amended,dropped,align=merge_official(use,proxy,exact,raw,bad,gsis)
    prior={(y,i):[float(e.points.sum()),mean(e.points),mean(e.role),float(len(e))]
            for y,g in amended.items() for i,e in g.items() if y<=2024}
    hist=filter_unsafe(arrange(date,born,exact,amended,False,TIMES),dropped)[0]
    hist=attach(hist[hist.pos.eq('WR')],prior)
    alignment=dict(align)
    base_hist=pd.read_csv(a.history/'historical-forecasts.csv')
    base_hist=base_hist[base_hist.pos.eq('WR')]
    # Prove exact support parity before nesting a challenger.
    keys=['year','week','id','current_games','prior_games','future1','future2']
    def compare_frame(x):return x[keys].sort_values(['year','week','id']).reset_index(drop=True)
    pd.testing.assert_frame_equal(compare_frame(hist[hist.year.between(2018,2023)]),compare_frame(base_hist),check_exact=False,check_dtype=False)
    outputs=[]
    for y,label in NEW:
        base=attach(pd.read_csv(a.latest/f'newest-wr-clock-{y}.csv'),prior)
        pred=forecast(hist,base)
        outputs+=evaluate(pred,label,[(1,1)])
    base=attach(base_hist,prior)
    outputs+=evaluate(forecast(hist,base),'two_year_18_23',[(1,1),(2,.65)])
    c=pd.read_csv(a.history/'current-forecasts.csv')
    ch=attach(c[c.pos.eq('WR')&c.week.isin((10,11,12,13,14))],prior)
    # Train same checkpoint for 11–13 too, as already used in the fixed
    # weekly run. The additional training rows are computed from prior years.
    hx=filter_unsafe(arrange(date,born,exact,amended,False,(11,12,13)),dropped)[0]
    updated=forecast(pd.concat([hist,attach(hx[hx.pos.eq('WR')],prior)],ignore_index=True),ch)
    latest=updated[updated.week.eq(14)].copy()
    low=stress_variants(latest,hist,amended)
    cols=['id','year','week','age','prior_games','current_games','current_ppg','older_points',*[q+'_'+str(k) for q in ('fixed','weekly','two_stage','career_direct','career_staged') for k in (1,2)]]
    a.out.mkdir(exist_ok=True,parents=True)
    updated[cols].to_csv(a.out/'current-wr-career.csv',index=False)
    low[cols+['stress']].to_csv(a.out/'case-stress-all.csv',index=False)
    result={'inputs':{'exact_rows':sum(x['exact_game_rows'] for x in coverage.values()),'source_alignment':alignment,
       'historical_forecast_sha256':hashlib.sha256((a.history/'historical-forecasts.csv').read_bytes()).hexdigest()},
       'windows':outputs}
    (a.out/'career-replay.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
