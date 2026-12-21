"""Diagnostic only: distinguish two-stage structure from extra inputs and draft priors."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS,WEEKS,REFRESH,USAGE
from multi import ORIGINS,ADV,max_train_origin,reg

EXTRA_FEATURES=[c for c in ADV if c not in REFRESH]
ALLADV=USAGE+EXTRA_FEATURES
CANDIDATES=('weekly','direct_adv','direct_all','two_scoring','two_adv','two_all','two_draft','two_shrink')

def capital(path,players_path):
    d=pd.read_csv(path,usecols=['season','pick','gsis_id','pfr_player_id','position'],dtype={'gsis_id':str}).dropna()
    pl=pd.read_csv(players_path,usecols=['gsis_id','pfr_id'],dtype=str).dropna().drop_duplicates()
    pl=pl[~pl.gsis_id.duplicated(False)&~pl.pfr_id.duplicated(False)].rename(columns={'pfr_id':'pfr_player_id'})
    d=d.merge(pl,on=['gsis_id','pfr_player_id'],validate='many_to_one')
    d=d[~d.gsis_id.duplicated(False)].rename(columns={'gsis_id':'id','season':'draft_year','pick':'draft_slot'})
    return d[['id','draft_year','draft_slot']]

def draft_features(f,d):
    x=f.merge(d,on='id',how='left',validate='many_to_one')
    valid=x.draft_year.le(x.year)&x.draft_slot.between(1,300)
    assert not (x.loc[valid,'draft_year']>x.loc[valid,'year']).any()
    # Only actual announced picks and an age-in-NFL interaction; don't assume
    # no capture means undrafted. Retire the draft term smoothly after Year 3.
    v=x.draft_slot.where(valid,300).fillna(300)
    confidence=(1-(x.year-x.draft_year).clip(0,3)/3).where(valid,0)
    x['known_recent_draft']=confidence
    x['draft_strength']=-np.log(v/300)*confidence
    return x

def h2(tr,te,cols,target,games,prior=False):
    t=tr[target];g=tr[games];p=g.gt(0)
    gn=reg(tr[cols],g,te[cols]).clip(0,18.125)
    if prior:
        r=t.loc[p]/g.loc[p]
        # Shrink the conditional efficiency estimate when its observed games
        # are thin; apply the same method to both training and inference.
        median=float(r.median())
        adjusted=(t.loc[p]+4*median)/(g.loc[p]+4)
        pn=reg(tr.loc[p,cols],adjusted,te[cols]).clip(0)
    else:pn=reg(tr.loc[p,cols],t.loc[p]/g.loc[p],te[cols]).clip(0)
    return gn*pn,gn,pn

def forecasts(df,years=ORIGINS):
    output=[]
    for y in years:
        for p in POS:
            for w in ((14,) if y==2026 else WEEKS):
                train=df[df.year.le(max_train_origin(y))&df.pos.eq(p)&df.week.eq(w)]
                te=df[df.year.eq(y)&df.pos.eq(p)&df.week.eq(w)].copy()
                for k in (1,2):
                    t=f'future{k}';g=f'games{k}'
                    for name,cols in (('weekly',REFRESH),('direct_adv',ADV),('direct_all',ALLADV)):
                        te[f'{name}_{k}']=reg(train[cols],train[t],te[cols]).clip(0)
                    for name,cols,prior in (('two_scoring',REFRESH,False),('two_adv',ADV,False),
                                            ('two_all',ALLADV,False),('two_draft',ADV+['known_recent_draft','draft_strength'],False),
                                            ('two_shrink',ADV,True)):
                        points,starts,ppg=h2(train,te,cols,t,g,prior)
                        te[f'{name}_{k}']=points
                        if name in ('two_scoring','two_adv'):
                            te[f'{name}_games_{k}']=starts
                            te[f'{name}_conditional_ppg_{k}']=ppg
                output.append(te)
    return pd.concat(output,ignore_index=True)

def bootstrap_blocks(values,reps=3000,seed=72371):
    """Small-N origin-pair uncertainty: resample adjacent blocks, not individuals."""
    v=np.asarray(values,float)
    if len(v)!=6:return None
    blocks=v.reshape(3,2).mean(axis=1)
    r=np.random.default_rng(seed).choice(blocks,size=(reps,3),replace=True).mean(axis=1)
    return [float(x) for x in np.quantile(r,[.025,.975])]

def evaluate(pred):
    results=[]
    for (y,p),g in pred.groupby(['year','pos']):
        for label,mask in (
            ('all',g.age.notna()),
            ('low_drafted',g.age.lt(26)&g.prior_games.lt(3)&g.known_recent_draft.gt(0)),
            ('young',g.age.lt(25)),
            ('older',g.age.ge(30)),
        ):
            buf=[]
            for w,d in g[mask].groupby('week'):
                if len(d)<8 or (d.future1+.65*d.future2).nunique()<3:continue
                a=d.future1+.65*d.future2
                vals={'rows':len(d)}
                for name in CANDIDATES:
                    v=d[name+'_1']+.65*d[name+'_2']
                    vals[name]=float(spearmanr(v,a).statistic)
                    vals[name+'_mae']=float(abs(v-a).mean())
                for stage in ('two_scoring','two_adv'):
                    for t in (1,2):
                        vals[f'{stage}_game_mae_{t}']=float(abs(d[f'{stage}_games_{t}']-d[f'games{t}']).mean())
                buf.append(vals)
            if not buf:continue
            r=pd.DataFrame(buf).mean().to_dict()
            r.update(year=int(y),pos=p,group=label,weeks=len(buf),rows=int(sum(b['rows'] for b in buf)))
            results.append(r)
    return pd.DataFrame(results)

def main():
    ap=ArgumentParser()
    for arg in ('features','draft','players'):
        ap.add_argument(arg,type=Path)
    ap.add_argument('--out',type=Path,default=Path('structure-receipt.json'))
    ap.add_argument('--shadow',type=Path)
    a=ap.parse_args()
    f,*_=pd.read_pickle(a.features)
    x=draft_features(f,capital(a.draft,a.players))
    z=forecasts(x)
    r=evaluate(z)
    k=r[r.group.eq('all')].groupby('year')[list(CANDIDATES)].mean()
    summary={m:bootstrap_blocks(k[m]-k['weekly']) for m in CANDIDATES if m!='weekly'}
    out={'interval_diagnostic_origin_pair_blocks':summary,'cells':json.loads(r.to_json(orient='records',double_precision=9))}
    a.out.write_text(json.dumps(out,indent=2)+'\n')
    print(r[r.group.eq('all')].groupby('pos')[list(CANDIDATES)].mean().round(4).to_string())
    if a.shadow:
        xx=forecasts(x,(2026,))
        cols=['id','pos','year','week','age','prior_games','current_games','draft_year','draft_slot']+[
            k for k in xx if any(k.startswith(m+'_') for m in CANDIDATES)]
        xx[cols].sort_values(['pos','id']).to_csv(a.shadow,index=False,float_format='%.6f')
if __name__=='__main__':
    main()
