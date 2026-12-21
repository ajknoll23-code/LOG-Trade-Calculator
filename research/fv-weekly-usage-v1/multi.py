"""Read-only point-in-time two-year LOG dynasty forecast research."""
from argparse import ArgumentParser
import hashlib
import json
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from backtest import POS, WEEKS, FIXED, REFRESH, USAGE
from sources import read_inputs

ORIGINS=range(2018,2024)
DENOMS=(0.4,0.65,1.0)
ADV=REFRESH+['score_season_shrunk','role_year_delta','team_switch','snap_reliable','two_year_game_rate']
MODELS=['fixed','weekly','usage','two_stage','update_25','update_50','update_75']

def max_train_origin(year):
    return year-3

def sample_mean(a):
    return float(a.mean()) if len(a) else 0.

def vector(prior,cur,prev2,age,w):
    # This shape mirrors PR #99; explicit NumPy arrays avoid pandas allocations per player.
    p=prior['points']; c=cur['points']; weeks=cur['week']
    n=len(c); g=len(p)
    recent_mask=(weeks>=w-4)
    ids=np.flatnonzero(recent_mask)[-4:]
    k=len(ids)
    older=np.ones(n,dtype=bool)
    older[ids]=False
    old_weight=min(int(older.sum()),4); prior_weight=min(g,4)
    confidence=k/(k+3) if old_weight+prior_weight else 0.
    snap0, role0, second0=(sample_mean(prior[x]) for x in ('share','role','second'))
    snap1, role1, second1=(sample_mean(cur[x]) for x in ('share','role','second'))
    snap2, role2, second2=(sample_mean(cur[x][ids]) if k else fallback for x,fallback in
                          zip(('share','role','second'),(snap1,role1,second1),strict=True))
    base=lambda name,prev: (old_weight*sample_mean(cur[name][older])+prior_weight*prev)/max(old_weight+prior_weight,1)
    p0=sample_mean(p); p1=sample_mean(c)
    p2=sample_mean(c[ids]); lag=w-int(weeks[-1]) if n else w
    features=[age,(age-27)**2,float(p.sum()),p0,g,p1,n,p2,lag,snap0,snap1,snap2,
              confidence*(snap2-base('share',snap0)),role0,role1,role2,confidence*(role2-base('role',role0)),
              second0,second1,second2]
    # Weighted prior is reliability, not an injury diagnosis.
    shrink=(n*p1+min(g,6)*p0)/max(n+min(g,6),1)
    same_team=bool(n and g and cur['team'][-1]==prior['team'][-1])
    av=[shrink, (role1-role0)*(min(n,g)/(min(n,g)+4)),int(bool(n and g and not same_team)),
        min(n/6,1)*snap1,(len(prev2['points'])+g)/34.]
    return features+av

def norm(y):
    return 17/16 if y<=2020 else 1.

def cap_games(y):
    return 16 if y<=2020 else 17

def arrange(date,born,scores,use,shadow=False,weeks=WEEKS,current_cut=14):
    cols=('week','points','share','role','second','team','pos')
    to_vector=lambda frame:{k:frame[k].to_numpy() for k in cols}
    cache={y:{i:to_vector(fr) for i,fr in board.items()} for y,board in use.items()}
    empty={k:np.array([],dtype=object if k in ('team','pos') else float) for k in cols}
    out=[]
    for y in [*range(2014,2024), *([2026] if shadow else [])]:
        curr=cache[y];old=cache[y-1];older=cache.get(y-2,{})
        for w in ((current_cut,) if y==2026 else weeks):
            when=pd.Timestamp(date.loc[(y,w)])
            for i in sorted(old.keys()|curr.keys()):
                c=curr.get(i,empty)
                n=int(np.searchsorted(c['week'],w,side='right'))
                c={k:v[:n] for k,v in c.items()}
                p=old.get(i,empty);g=len(p['week'])
                if max(n,g)<3 or i not in born:continue
                age=(when-pd.Timestamp(born[i])).days/365.2425
                if not 19<=age<=49:continue
                pos=c['pos'][-1] if n else p['pos'][-1]
                if y<=2023:
                    outs=[norm(t)*scores[t].get(i,0.) for t in (y+1,y+2)]
                    gp=[len(cache[t].get(i,empty)['week'])*norm(t) for t in (y+1,y+2)]
                    # An official scoring action can be special teams without a positive
                    # unit snap. Keep all scoring credits in direct targets. Conditional
                    # PPG should not divide by 0 or reassign such points to a dummy game.
                    assert all(0<=gval<=18.125 for gval in gp)
                else:
                    outs=gp=[np.nan,np.nan]
                out.append([y,w,str(i),pos,*outs,*gp,*vector(p,c,older.get(i,empty),age,w)])
    extras=[k for k in ADV if k not in USAGE]
    return pd.DataFrame(out,columns=['year','week','id','pos','future1','future2','games1','games2',*USAGE,*extras])

def reg(x,y,z):
    return make_pipeline(StandardScaler(),Ridge(alpha=20)).fit(x,y).predict(z)

def start_prediction(data, origin, checkpoint, position):
    train=data[(data.year<=max_train_origin(origin))&data.pos.eq(position)&data.week.eq(checkpoint)]
    given=data[data.year.eq(origin)&data.pos.eq(position)&data.week.eq(checkpoint)].copy()
    assert len(train)>50 and len(given)>25 and train.year.max()+2<origin
    assert not train[['future1','future2','games1','games2']].isna().any().any()
    for t in (1,2):
        target=train['future'+str(t)]
        g=train['games'+str(t)]
        keeps=g.gt(0)
        for name,cols in (('fixed',FIXED),('weekly',REFRESH),('usage',USAGE)):
            given[f'{name}_{t}']=reg(train[cols],target,given[cols]).clip(0)
        pg=reg(train[ADV],g,given[ADV]).clip(0,18.125)
        ppg=reg(train.loc[keeps,ADV],target.loc[keeps]/g.loc[keeps],given[ADV]).clip(0)
        given[f'two_stage_{t}']=pg*ppg
        fixed=given[f'fixed_{t}']; weekly=given[f'weekly_{t}']
        for v in (25,50,75):
            given[f'update_{v}_{t}']=(1-v/100)*fixed+(v/100)*weekly
    return given

def predict(data, years=ORIGINS,weeks=WEEKS,current_cut=14):
    return pd.concat([start_prediction(data,y,w,p) for y in years for w in ((current_cut,) if y==2026 else weeks) for p in POS],
                     ignore_index=True)

def accuracy_for_position(g,weights):
    a=g.future1*weights[0]+g.future2*weights[1]
    assert a.notna().all()
    tops=set(a.nlargest(min(12,len(g))).index)
    r={}
    for name in MODELS:
        z=g[name+'_1']*weights[0]+g[name+'_2']*weights[1]
        rho=float(spearmanr(a,z).statistic)
        top=len(tops.intersection(z.nlargest(len(tops)).index))/len(tops)
        r[name]={'rho':rho,'mae':float(abs(a-z).mean()),'top12':top}
    return r

def score_report(all_p):
    # Each year's players recur at W6/10/14. Aggregate by these larger calendar blocks.
    rows=[]
    for (y,p),g in all_p.groupby(['year','pos']):
        samples={'all':g, 'veteran':g[g.prior_games.ge(8)],'young':g[g.age.lt(25)],
                 'older':g[g.age.ge(30)],'low_prior':g[g.prior_games.lt(3)]}
        for scope,s in samples.items():
            for name,weights in (('main',(1,.65)),('second',(0,1)),('equal',(1,1)),('lower_discount',(1,.4))):
                if scope!='all' and name!='main':continue
                blocks=[]
                n=0
                for _,a in s.groupby('week'):
                    if len(a)<8 or (a.future1*weights[0]+a.future2*weights[1]).nunique()<2:continue
                    blocks.append(accuracy_for_position(a,weights)); n+=len(a)
                if not blocks:continue
                row={'year':int(y),'pos':p,'scope':scope,'test':name,'wk':len(blocks),'rows':n}
                for m in MODELS:
                    for k in ('rho','mae','top12'):
                        row[m+'_'+k]=float(np.mean([b[m][k] for b in blocks]))
                rows.append(row)
        blocks=[]
        for _,a in g.groupby('week'):
            elite=a.nlargest(24,'fixed_1')
            blocks.append(accuracy_for_position(elite,(1,.65)))
        row={'year':int(y),'pos':p,'scope':'prior_top24','test':'main','wk':len(blocks),'rows':24*len(blocks)}
        for m in MODELS:
            for k in ('rho','mae','top12'):
                row[m+'_'+k]=float(np.mean([b[m][k] for b in blocks]))
        rows.append(row)
    return pd.DataFrame(rows)

def main():
    cli=ArgumentParser(); cli.add_argument('root',type=Path)
    cli.add_argument('--out',type=Path,default=Path('multi-receipt.json')); cli.add_argument('--shadow',type=Path)
    cli.add_argument('--features',type=Path); cli.add_argument('--detail',type=Path)
    a=cli.parse_args(); root=a.root; scoring=root/'scoring.json'
    if a.features and a.features.exists():
        data,cover=pd.read_pickle(a.features)
    else:
        date,born,scores,use,cover=read_inputs(root,json.loads(scoring.read_text())['scoring_settings'],bool(a.shadow))
        data=arrange(date,born,scores,use,bool(a.shadow))
        if a.features:pd.to_pickle((data,cover),a.features)
    all_=predict(data)
    if a.detail:all_.to_csv(a.detail,index=False)
    out=score_report(all_)
    subset=out[out['test'].eq('main')&out.scope.eq('all')]
    print('Rows',subset.rows.sum())
    print(subset.groupby('pos')[[f'{m}_rho' for m in MODELS]].mean().round(4).to_string())
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[root/'games.csv',root/'players.csv',scoring,*[root/'unified'/f'stats-{i}.csv' for i in cover],*[root/f'snap-{i}.csv' for i in cover]]
    receipt={'coverage':cover,'features':list(data.columns),'scope_counts':subset.groupby('pos').rows.sum().to_dict(),
             'validation':json.loads(out.to_json(orient='records',double_precision=10)),
             'source_sha256':{str(p.relative_to(root)):h(p) for p in files}}
    if a.shadow:
        fut=predict(data,(2026,))
        names=['year','week','id','pos','age','prior_games','current_games',*[f'{m}_{t}' for m,t in product(MODELS,(1,2))]]
        assert fut[['future1','future2']].isna().all().all()
        fut[names].sort_values(['pos','id']).to_csv(a.shadow,index=False,float_format='%.6f')
        receipt['shadow']={'rows':len(fut),'sha256':h(a.shadow)}
    a.out.write_text(json.dumps(receipt,indent=2)+'\n')
if __name__=='__main__':
    main()
