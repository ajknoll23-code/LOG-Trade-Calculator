"""Exploratory empirical-prior-style weekly scoring signal with snap reliability."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS,WEEKS
from exact import fetch_archived_raw,merge_official
from multi import ADV,ORIGINS,max_train_origin
from sources import read_inputs
from structure import h2

FEATURES=['seq_raw','seq_role','seq_weight','limited_game_share']
def signal(prior_pts,prior_share,wks,pts,share,week,position):
    idx=np.argsort(wks,kind='stable')
    wks=np.asarray(wks)[idx];pts=np.asarray(pts)[idx];share=np.asarray(share)[idx]
    keep=wks<=week
    wks=wks[keep];pts=pts[keep];share=share[keep]
    dec=np.exp2(-(week-wks)/4.)
    g=len(prior_pts); n=len(pts)
    prior_mu=float(np.mean(prior_pts)) if g else 0.
    k=min(g,6)*np.exp(-n/8)
    age_floor={'QB':.45,'RB':.30,'WR':.42,'TE':.42,'DL':.40,'LB':.47,'DB':.47}[position]
    h=list(prior_share)
    reli=[]
    for s in share:
        target=max(age_floor,float(np.median(h[-8:])) if h else age_floor)
        reliability=np.clip(s/target,.1,1.)
        reli.append(float(reliability**.5))
        h.append(s)
    weights=dec*np.asarray(reli)
    den=max(weights.sum()+k,1e-8)
    n0=max(dec.sum()+k,1e-8)
    return ((float(dec@pts)+k*prior_mu)/n0,
            (float(weights@pts)+k*prior_mu)/den,float(weights.sum()),
            float(np.mean(np.asarray(reli)<.7)) if reli else 0.)

def build(d,boards):
    cache={}
    for y,obs in boards.items():
        cache[y]={i:tuple(df[c].to_numpy() for c in ('week','points','share')) for i,df in obs.items()}
    blank=tuple(np.array([],dtype=float) for i in range(3))
    rows=[]
    for y,w,i,pos in zip(d.year,d.week,d.id,d.pos,strict=True):
        _,m,q=cache.get(y-1,{}).get(i,blank)
        r,p,s=cache.get(y,{}).get(i,blank)
        rows.append(signal(m,q,r,p,s,w,pos))
    out=d.copy();out[FEATURES]=np.asarray(rows);return out

def evaluate(z):
    out=[]
    no_recent=[x for x in ADV if x not in ('recent_ppg','score_season_shrunk')]
    for y in ORIGINS:
        for w in WEEKS:
            for p in POS:
                tr=z[z.year.le(max_train_origin(y))&z.week.eq(w)&z.pos.eq(p)]
                s=z[z.year.eq(y)&z.week.eq(w)&z.pos.eq(p)].copy()
                for t in (1,2):
                    for label,features in (
                        ('primary',ADV),('raw_decay',no_recent+['seq_raw','seq_weight']),
                        ('role_decay',no_recent+['seq_role','seq_weight','limited_game_share'])):
                        s[f'{label}_{t}']=h2(tr,s,features,f'future{t}',f'games{t}')[0]
                for label,g in [('all',s),('prior_top24',s.nlargest(24,'prior_total'))]:
                    pts=g.future1+.65*g.future2
                    r={'year':y,'pos':p,'week':w,'type':label,'rows':len(g)}
                    for name in ('primary','raw_decay','role_decay'):
                        f=g[f'{name}_1']+.65*g[f'{name}_2']
                        r[name+'_rho']=float(spearmanr(pts,f).statistic)
                        r[name+'_mae']=float(abs(pts-f).mean())
                        r[name+'_top12']=len(set(pts.nlargest(12).index)&set(f.nlargest(12).index))/12
                    out.append(r)
    return pd.DataFrame(out)

def main():
    p=ArgumentParser();p.add_argument('data',type=Path);p.add_argument('raw',type=Path);p.add_argument('features',type=Path)
    p.add_argument('--cache',required=True,type=Path);p.add_argument('--out',type=Path,default=Path('sequential-receipt.json'));a=p.parse_args()
    if a.cache.exists():x=pd.read_pickle(a.cache)
    else:
        d,*_=pd.read_pickle(a.features)
        s=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        raw,bad,exact,counts,hashes,ids=fetch_archived_raw(a.raw,a.data,s)
        date,born,proxy,use,_=read_inputs(a.data,s,True)
        revised,*_=merge_official(use,proxy,exact,raw,bad,ids)
        x=build(d[d.year.le(2023)],revised);x.to_pickle(a.cache)
    r=evaluate(x)
    print(r[r.type.eq('all')].groupby('pos')[['primary_rho','raw_decay_rho','role_decay_rho']].mean().round(4))
    r.to_json(a.out,orient='records',indent=2)
if __name__=='__main__':main()
