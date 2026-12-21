"""Exploratory cadence test after the confirmed three-checkpoint study."""
from argparse import ArgumentParser
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from backtest import POS
from sources import read_inputs
from exact import fetch_archived_raw,merge_official,filter_unsafe
from multi import ORIGINS, arrange, predict

WEEKLY=tuple(range(4,17))
CADENCES=('never','monthly','weekly_raw','weekly_ewma','weekly_2confirm')
SIGNAL='two_stage'

def rolling_policy(signal,week,colpos):
    """Same frozen Week 4 universe for every policy; position set at that time."""
    current=np.asarray(signal,float)
    n,k=current.shape
    out={a:np.tile(current[:,[0]],(1,k)) for a in CADENCES}
    last_direction=np.zeros(n)
    for j,w in enumerate(week):
        if not j:continue
        prev=j-1
        out['monthly'][:,j]=current[:,j] if w in (8,12,16) else out['monthly'][:,prev]
        out['weekly_raw'][:,j]=current[:,j]
        out['weekly_ewma'][:,j]=.4*current[:,j]+.6*out['weekly_ewma'][:,prev]
        old=out['weekly_2confirm'][:,prev]
        # Minimum movement as a rate of role-adjusted season points, with a
        # floor for spot starters and low-value/nonstarter small denominators.
        move=current[:,j]-old
        material=abs(move)>=np.maximum(10.,.08*abs(old))
        direction=np.where(material,np.sign(move),0.)
        confirmed=(last_direction==direction)&material
        out['weekly_2confirm'][:,j]=old+np.where(confirmed,.5*move,0.)
        last_direction=np.where(confirmed,0.,direction)
    return out

def policy_test(p):
    results=[]
    for y,g in p.groupby('year'):
        first=g[g.week.eq(4)][['id','pos','future1','future2']].drop_duplicates('id').set_index('id')
        # Keep original positional bucket even if NFL stat position changes.
        for pos in POS:
            a=first[first.pos.eq(pos)]
            v=g[g.id.isin(a.index)].copy()
            v['forecast']=v[SIGNAL+'_1']+.65*v[SIGNAL+'_2']
            pivot=v.pivot(index='id',columns='week',values='forecast').reindex(a.index)
            # Explicitly preserve prior projection if a later input cannot be
            # matched. No retrospective requirement of full player availability.
            missing=int(pivot.isna().sum().sum())
            pivot=pivot.ffill(axis=1)
            assert not pivot.isna().any().any()
            pt=rolling_policy(pivot.to_numpy(),pivot.columns,pos)
            actual=(a.future1+.65*a.future2).to_numpy()
            for name,n in pt.items():
                rank=pd.DataFrame(n).rank(axis=0,pct=True).to_numpy()
                movements=abs(np.diff(rank,axis=1))
                vals=[]
                for j,w in enumerate(pivot.columns):
                    d=n[:,j]
                    high=np.argsort(-d,kind='stable')[:12]
                    realized=np.argsort(-actual,kind='stable')[:12]
                    row={'year':int(y),'week':int(w),'pos':pos,'policy':name,'players':len(actual),
                         'rho':float(spearmanr(actual,d).statistic),'mae':float(np.mean(abs(actual-d))),
                         'top12':len(set(high)&set(realized))/12,
                         'avg_abs_pct_change':float(movements[:,j-1].mean()) if j else None,
                         'share_moved_over_5pp':float((movements[:,j-1]>.05).mean()) if j else None,
                         'missing_carried':missing}
                    results.append(row)
    return pd.DataFrame(results)

def main():
    cli=ArgumentParser()
    cli.add_argument('data',type=Path);cli.add_argument('raw',type=Path)
    cli.add_argument('--cache',type=Path,required=True)
    cli.add_argument('--out',type=Path,default=Path('cadence-receipt.json'))
    cli.add_argument('--detail',type=Path)
    a=cli.parse_args()
    if a.cache.exists():data=pd.read_pickle(a.cache)
    else:
        weights=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
        raw,bad,exact,counts,hashes,gsis=fetch_archived_raw(a.raw,a.data,weights)
        date,born,proxy,use,_=read_inputs(a.data,weights,True)
        amended,dropped,_=merge_official(use,proxy,exact,raw,bad,gsis)
        data=arrange(date,born,exact,amended,False,WEEKLY)
        data,unused=filter_unsafe(data,dropped)
        data.to_pickle(a.cache)
    p=predict(data,ORIGINS,WEEKLY)
    cells=policy_test(p)
    k=cells[cells.week.ge(5)]
    m=['rho','mae','top12','avg_abs_pct_change','share_moved_over_5pp']
    print(k.groupby('policy')[m].mean().round(5).to_string())
    if a.detail:cells.to_csv(a.detail,index=False)
    summary={
        'season_means':json.loads(k.groupby(['year','pos','policy'])[m].mean().reset_index().to_json(orient='records')),
        'weekly_means':json.loads(k.groupby(['week','pos','policy'])[m].mean().reset_index().to_json(orient='records')),
        'full_comparisons':len(k),'unique_week4_origin_players':int(cells.query('week==4 and policy=="never"').players.sum()),
        'carry_count':int(cells.query('week==4 and policy=="never"').missing_carried.sum()),
    }
    a.out.write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':
    main()
