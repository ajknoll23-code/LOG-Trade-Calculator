"""Does usage independent of scoring identify young pass-catchers better?"""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from multi import ADV,ORIGINS,max_train_origin
from backtest import WEEKS
from structure import h2

POSITION=('WR','TE')
HEADS=('current_r','prior_r','late_r','current_role','recent_role',
       'current_snap','recent_snap','role_delta','snap_delta')
MODELS=('existing_two_stage','target_earning_only','snap_volume_only')
METHOD={'sample':'NFL WR/TE in year 0, 1, or 2 from known rookie year; exact scoring and PFR presence',
        'features':'Target share per unit snap share is a proxy for target earning, not routes run. Winsorize role/snap ratio at 1.8. Weight short roles from finite game count.',
        'requirements':'A practical result would improve held-out cohort MAE at least 3%, at 5 of 6 origin years, for each role being promoted, and not worsen existing top-12 head-to-head accuracy.'}

def feature(data,players):
    d=data[data.pos.isin(POSITION)].copy()
    born=pd.read_csv(players,usecols=['gsis_id','draft_year','rookie_season']).drop_duplicates('gsis_id')
    known=born.draft_year.fillna(born.rookie_season)
    known=dict(zip(born.gsis_id,known))
    d['experience']=d.year-d.id.map(known)
    d=d[d.experience.between(0,2)].copy()
    for label in ('current','prior','recent'):
        tail='late' if label=='recent' else label
        z=(d[f'{label}_role']/d[f'{label}_snap'].clip(.15)).clip(0,1.8)
        d[tail+'_r']=z*d.current_games.clip(0,6)/6
    return d

def eval_one(train,hold,anchor,latest=False):
    test=hold.copy()
    if not len(test):return test
    for t in (1,2):
        for k,extra in [('target_earning_only',HEADS),('snap_volume_only',('current_snap','recent_snap','snap_delta'))]:
            c=list(dict.fromkeys(ADV+list(extra)))
            test[k+str(t)]=h2(train,test,c,f'future{t}',f'games{t}')[0]
    x=test.merge(anchor[['year','week','id','pos','two_stage_1','two_stage_2']],on=['year','week','id','pos'],validate='one_to_one')
    assert len(x)==len(test)
    x['actual']=x.future1+.65*x.future2
    x['existing_two_stage']=x.two_stage_1+.65*x.two_stage_2
    for m in MODELS[1:]:x[m]=x[m+'1']+.65*x[m+'2']
    return x

def substats(g):
    z={}
    a=g.actual.to_numpy(); n=len(g)
    chosen=g.nlargest(12,'existing_two_stage').index
    for m in MODELS:
        p=g[m].to_numpy()
        cut=g.loc[chosen]
        z[m+'_MAE']=float(abs(a-p).mean())
        z[m+'_full_rho']=float(spearmanr(g[m],g.actual).statistic)
        z[m+'_top12_rho']=float(spearmanr(cut[m],cut.actual).statistic) if len(cut)>4 else None
        pair=np.triu_indices(len(cut),1)
        truth=np.sign(cut.actual.to_numpy()[pair[0]]-cut.actual.to_numpy()[pair[1]])
        sign=np.sign(cut[m].to_numpy()[pair[0]]-cut[m].to_numpy()[pair[1]])
        if (truth!=0).any():
            z[m+'_top12_pair_accuracy']=float(np.where(sign==truth,1.,np.where(sign==0,.5,0.))[truth!=0].mean())
    return z

def main():
    p=argparse.ArgumentParser();p.add_argument('sources',type=Path);p.add_argument('results',type=Path);a=p.parse_args()
    d,*_=pd.read_pickle(a.results/'starter-marginal-inputs.pkl')
    dx=feature(d,a.sources/'players.csv')
    older=pd.read_csv(a.results/'historical-forecasts.csv'); current=pd.read_csv(a.results/'current-forecasts.csv')
    origin=pd.concat([older,current],ignore_index=True)
    work=[]; future=[]
    for y in [*ORIGINS,2026]:
        for w in ((14,) if y==2026 else WEEKS):
            for pos in POSITION:
                past=dx[dx.year.le(max_train_origin(y))&dx.pos.eq(pos)&dx.week.eq(w)]
                now=dx[dx.year.eq(y)&dx.pos.eq(pos)&dx.week.eq(w)]
                assert past.year.max()+2<y
                x=eval_one(past,now,origin)
                if y==2026:
                    future.append(x)
                elif len(x)>=12:
                    groups=[('full',x),('first_year',x[x.experience.eq(0)]),('late_role',x[x.current_games.ge(5)&x.current_role.ge(.12)])]
                    for group,z in groups:
                        if len(z)>=8 and z.actual.nunique()>2:
                            work.append({'year':y,'week':w,'pos':pos,'group':group,'n':len(z),**substats(z)})
    result=pd.DataFrame(work)
    primary=result[result.group.eq('full')].copy()
    cols=[x for x in primary.columns if x.endswith(('_MAE','_top12_pair_accuracy','_full_rho'))]
    summary={'status':'research_only_no_quote_changes','protocol':METHOD,
             'mean_cells':json.loads(primary.groupby('pos')[cols].mean().to_json(orient='index')),
             'group_means':json.loads(result.groupby(['pos','group'])[cols].mean().reset_index().to_json(orient='records')),
             'by_season':json.loads(primary.groupby(['year','pos'])[cols].mean().reset_index().to_json(orient='records')),
             'cells':len(result),'observations_in_primary_cells':int(primary.n.sum())}
    (a.results/'target-earning-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    pd.concat(future).to_csv(a.results/'target-earning-current-shadow.csv',index=False)
    print(primary.groupby('pos')[cols].mean().round(3).to_string())
if __name__=='__main__':main()
