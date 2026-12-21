"""Test forecast→quote translations using established WRs. Standalone shadow output only."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from established_wr_refresh import cohort,score
from evaluate import archived,calendar,shared_clocks
from repricing import neutral
from score_check import identity

POLICIES=('baseline','ratio50','rank50','rank100')
MARCH=('fixed','updated','weekly','stage',*POLICIES)
VALID_STATUS={'ACTIVE'}
HEALTHY_STATUS={'','ACTIVE','HEALTHY'}

def safe_current(row,p):
    team=str(p.get('team') or '').strip()
    return (p.get('active') is True and str(p.get('status') or '').strip().upper() in VALID_STATUS
            and str(p.get('injury_status') or '').strip().upper() in HEALTHY_STATUS
            and team not in ('','FA','None') and row.recency<=2)

def models(g):
    out=g.reset_index(drop=True).copy()
    assert not out.id.duplicated().any()
    base=out.fv.to_numpy(dtype=int)
    assert (base>0).all()
    fresh=(out.weekly+out.stage)/2
    shock=(fresh/(out.fixed.clip(lower=1))).clip(lower=.5,upper=2.)
    wanted=np.trunc(base*(np.sqrt(shock)-1)).astype(int)
    maximum=np.floor(base*.25).astype(int)
    wanted=np.clip(wanted,-maximum,maximum)
    ratio=neutral(wanted,out.id.to_numpy())
    assert abs(ratio).tolist()==np.minimum(abs(ratio),maximum).tolist()
    out['baseline']=base
    out['ratio50']=base+ratio
    total=int(base.sum())
    assert int(out.ratio50.sum())==total
    current=out.fv.rank(method='average',pct=True)
    score=(out.weekly.rank(pct=True)+out.stage.rank(pct=True))/2
    # Preserve the tier boundaries and global quantile scale; IDs only break
    # a remaining tied rank after preserving the existing price order.
    for label,a in [('rank50',.5),('rank100',1.)]:
        out['_new_order']=(1-a)*current+a*score
        ranks=out.sort_values(['_new_order','fv','id'],kind='stable').index
        out[label]=out.fv.astype(int)
        out.loc[ranks,label]=np.sort(base)
        assert np.array_equal(np.sort(out[label].to_numpy()),np.sort(base))
    return out.drop(columns='_new_order')

def accuracy(z, target, spec):
    a,b=np.triu_indices(len(z),1)
    truth=np.sign(np.round(z[target].to_numpy()[a]-z[target].to_numpy()[b],7))
    valid=truth!=0
    out={}
    for k in spec:
        v=z[k].to_numpy()
        pred=np.sign(np.round(v[a]-v[b],7))
        r=spearmanr(v,z[target]).statistic if len(set(v))>1 else 0.
        out[k]={'rank':round(float(r),6),'pairs':round(float(np.where(pred[valid]==truth[valid],1.,np.where(pred[valid]==0,.5,0.)).mean()),6)}
    return out

def historical(g,kind,target,shape):
    result=[]
    for (y,w),x in g.groupby(['year','week']):
        x=x.sort_values('id').copy().reset_index(drop=True)
        if len(x)<12:continue
        if 'fv' not in x:
            # Today's curve is used only as a translation scale for a
            # past ordering. No values assigned here are historical quotes.
            x['fv']=np.rint(np.interp(x.fixed.rank(pct=True),np.arange(1,len(shape)+1)/len(shape),shape)).astype(int)
        x=models(x)
        for subset,z in [('all',x),('top12_baseline',x.sort_values(['fv','id'],ascending=[False,True]).head(12))]:
            result.append(dict(sample=kind,ys=int(y),checkpoint=int(w),n=len(z),subset=subset,results=accuracy(z,target,MARCH)))
    return result

def summarize(rows):
    series=pd.DataFrame([dict(sample=x['sample'],ys=x['ys'],checkpoint=x['checkpoint'],subset=x['subset'],policy=k,**v)
                         for x in rows for k,v in x['results'].items()])
    return json.loads(series.groupby(['sample','ys','subset','policy'])[['rank','pairs']].mean().round(5).reset_index().to_json(orient='records'))

def fore(df):
    return score(cohort(shared_clocks(df)))

def main():
    cli=ArgumentParser()
    for n in ('repo','public','replay','recents','current_board','out'):
        cli.add_argument(n,type=Path)
    a=cli.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    raw=json.loads(a.current_board.read_text())
    board=pd.DataFrame(raw['verified_player_quotes'])
    assert not board.id.duplicated().any()
    names=board.set_index('key').id.to_dict()
    link=identity(a.public)
    cache=json.loads((a.repo/'data/players_cache.json').read_text())['players']
    h=fore(pd.read_csv(a.replay/'historical-forecasts.csv'))
    h['target']=h.future1+.65*h.future2
    c=shared_clocks(pd.read_csv(a.replay/'current-forecasts.csv'))
    ctl=fore(c[c.week.eq(14)]).rename(columns={'id':'gsis_id'})
    pool=board[board.pos.eq('WR')&board.anchor.isna()].merge(link,left_on='id',right_on='sleeper_id',validate='one_to_one')
    pool=pool.merge(ctl,on=['gsis_id','pos'],validate='one_to_one')
    pool['safe']=[safe_current(r,cache.get(r.id,{})) for r in pool.itertuples()]
    eligible=pool[pool.safe].copy()
    assert len(eligible)>20
    e=models(eligible)
    shadow=board.rename(columns={'fv':'baseline'}).merge(e[['id',*POLICIES[1:]]],on='id',how='left',validate='one_to_one')
    for k in POLICIES[1:]:
        shadow[k]=shadow[k].fillna(shadow.baseline).astype(int)
        assert int(shadow[k].sum())==int(shadow.baseline.sum())
        assert shadow.loc[shadow.pos.ne('WR')|shadow.anchor.notna(),k].equals(shadow.loc[shadow.pos.ne('WR')|shadow.anchor.notna(),'baseline'])
    (a.out/'price-scenarios.json').write_text(shadow.drop(columns='anchor').to_json(orient='records')+'\n')
    e[['id','key','gsis_id','age','prior_games','current_games',*MARCH]].sort_values('baseline',ascending=False).to_csv(a.out/'current-wr-shadows.csv',index=False)
    changes={}
    for k in POLICIES[1:]:
        d=(e[k]-e.baseline)
        changes[k]={'n_moved':int(d.ne(0).sum()),'biggest':int(abs(d).max()),
                    'median_move':float(abs(d[d.ne(0)]).median()),'over_500':int(abs(d).gt(500).sum())}
    shape=np.sort(e.baseline.to_numpy())
    data=historical(h,'two_year_18_23','target',shape)
    for y in (2024,2025):
        f=fore(pd.read_csv(a.recents/f'newest-wr-clock-{y}.csv'))
        data+=historical(f,'full_2025_outcome' if y==2024 else 'partial_2026_14_weeks','future1',shape)
    rawactual=pd.read_csv(a.replay/'current-actuals.csv')
    bad=set(json.loads((a.replay/'receipts.json').read_text())['dropped_2026'])
    *_,receipts,z=archived(c,rawactual,calendar(a.public/'games.csv'),a.repo,link,names,bad)
    for lbl,d in [('all_available',z),('three_explicit',z[z.actual_outcome_receipt.eq(3)])]:
        b=fore(d[d.week.isin((5,8,11))])
        data+=historical(b,'live_prices_2026_'+lbl,'target',shape)
    report={'eligible':len(e),'covered_before_guard':len(pool),'w14_cases':json.loads(e[e.id.isin(['6794','7569'])][['key','id',*MARCH]].to_json(orient='records')),
      'n_exact_quote_receipts':len(shadow),'movements':changes,'annual_summaries':summarize(data),'rows':data,'real_archive_clock':receipts}
    (a.out/'model-replay.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('annual_summaries','rows','real_archive_clock')},indent=2))
if __name__=='__main__':main()
