"""League-wide lineup scarcity target: exact marginal football points, not FV."""
from collections import Counter,defaultdict
from pathlib import Path
from argparse import ArgumentParser
import json,sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from backtest import POS,REFRESH,WEEKS
from multi import arrange,ADV,norm,ORIGINS,max_train_origin,reg
from exact import fetch_archived_raw,merge_official,filter_unsafe
from sources import read_inputs
from structure import h2

GROUPS={'FLEX':('RB','WR','TE'),'SUPER_FLEX':('QB','RB','WR','TE'),'IDP_FLEX':('DL','LB','DB')}

def top(seq,n):
    return sorted([(v,i,p) for v,i,p in seq if v>0],key=lambda r:(-r[0],r[1]))[:n] if n else []

def optimized(rows,roster):
    """One row per player, seven mutually-exclusive NFL role labels.
    
    FLEX is a subset of SUPER_FLEX, IDP_FLEX is disjoint. Assigning dedicated
    players first and the narrower flex next yields the global optimum.
    Empty slots have zero score. Ties have deterministic identity order.
    """
    b={p:[] for p in POS}
    for v,i,p in rows:b[p].append((v,i,p))
    selected=[]
    for p in POS:
        accepted=top(b[p],roster.get(p,0)); selected.extend(accepted)
        ids={i for v,i,q in accepted}
        b[p]=[r for r in b[p] if r[1] not in ids]
    for slot,eligible in GROUPS.items():
        accepted=top([r for p in eligible for r in b[p]],roster.get(slot,0)); selected.extend(accepted)
        ids={i for v,i,q in accepted}
        for p in eligible:b[p]=[r for r in b[p] if r[1] not in ids]
    return sum(z[0] for z in selected),{z[1] for z in selected}

def exact_marginals(rows,roster):
    all_score,sel=optimized(rows,roster)
    # Use an exact knockout, not an inferred cost for the last fixed slot.
    for v,i,p in rows:
        if i in sel:
            other,_=optimized([r for r in rows if r[1]!=i],roster)
            assert other<=all_score+1e-6
            yield i,max(0.,all_score-other)

def label_seasons(use,slots):
    out={}; tallies=Counter()
    for y,d in sorted(use.items()):
        if y==2026:continue
        rows=defaultdict(list)
        for i,player in d.items():
            for w,p,v in zip(player.week,player.pos,player.points,strict=True):
                rows[int(w)].append((float(v),i,p))
        for w,z in sorted(rows.items()):
            assert len(z)==len({i for v,i,p in z}) and len(z)>280
            for name,settings in slots.items():
                for i,p in exact_marginals(z,settings):
                    key=(name,y,i)
                    out[key]=out.get(key,0.)+p*norm(y)
                tallies[name]+=1
    return out,dict(tallies)

def fit(data,holdouts,pred,labels,slots):
    for name in slots:
        for t in (1,2):
            data[f'{name}{t}']=[labels.get((name,y+t,i),0.) if y<2026 else np.nan for y,i in zip(data.year,data.id,strict=True)]
    for name in slots:
        for y in holdouts:
            for w in ((14,) if y==2026 else WEEKS):
                frames=[]
                for p in POS:
                    tr=data[data.year.le(max_train_origin(y))&data.week.eq(w)&data.pos.eq(p)]
                    te=data[data.year.eq(y)&data.week.eq(w)&data.pos.eq(p)].copy()
                    assert tr.year.max()+2<y and len(te)>0
                    for t in (1,2):
                        col=f'{name}{t}'
                        te[f'direct_{t}']=reg(tr[REFRESH],tr[col],te[REFRESH]).clip(0)
                        te[f'marginal_{t}']=h2(tr,te,ADV,col,f'games{t}')[0]
                    frames.append(te)
                a=pd.concat(frames,ignore_index=True).merge(pred[['year','week','pos','id','weekly_1','weekly_2','two_stage_1','two_stage_2']],on=['year','week','id','pos'],validate='one_to_one')
                a['actual']=a[f'{name}1']+.65*a[f'{name}2']
                for m in ('direct','marginal','weekly','two_stage'):a[m]=a[m+'_1']+.65*a[m+'_2']
                a['lineup_rules']=name
                yield a[['year','week','pos','id','actual','direct','marginal','weekly','two_stage','lineup_rules']]

def evaluate(f):
    rows=[]
    for (y,w,rules),a in f.groupby(['year','week','lineup_rules']):
        for p,g in [('all_cross_position',a),*a.groupby('pos')]:
            k=24 if p=='all_cross_position' else 12
            elite=g.nlargest(k,'actual')
            row={'year':int(y),'week':int(w),'lineup_rules':rules,'position':p,'n':len(g)}
            for m in ('direct','marginal','weekly','two_stage'):
                x=g[m];v=g.actual
                row[m+'_spearman']=float(spearmanr(x,v).statistic)
                row[m+'_mae_marginal_points']=float(abs(x-v).mean()) if m in ('direct','marginal') else None
                row[m+'_elite_overlap']=len(set(g.nlargest(k,m).id)&set(elite.id))
                row[m+'_true_top_cross_pos_marginal']=float(g.nlargest(k,m).actual.mean())
            rows.append(row)
    return pd.DataFrame(rows)

def main():
    p=ArgumentParser()
    for x in ('sources','results','repo'):p.add_argument(x,type=Path)
    a=p.parse_args()
    d=json.loads((a.repo/'data/trade_history.json').read_text())
    slots={}
    for s in d['seasons']:
        y=int(s['season'])
        if y not in (2024,2026):continue
        co=Counter(k for k in s['roster_positions'] if k not in ('BN','K'))
        slots['rules'+str(y)]={k:12*v for k,v in co.items()}
    cfg=json.loads((a.sources/'scoring.json').read_text())['scoring_settings']
    if (a.results/'starter-marginal-inputs.pkl').exists():
        f,labels,tally=pd.read_pickle(a.results/'starter-marginal-inputs.pkl')
    else:
        raw,bad,points,counts,_,ids=fetch_archived_raw(a.sources/'raw',a.sources,cfg,current_cut=14)
        dt,dob,proxy,plays,gr=read_inputs(a.sources,cfg,True,current_cut=14)
        use,invalid,align=merge_official(plays,proxy,points,raw,bad,ids)
        f=arrange(dt,dob,points,use,True,WEEKS)
        f,n=filter_unsafe(f,invalid)
        labels,tally=label_seasons(use,slots)
        pd.to_pickle((f,labels,tally),a.results/'starter-marginal-inputs.pkl')
    pred=pd.concat([pd.read_csv(a.results/'historical-forecasts.csv'),pd.read_csv(a.results/'current-forecasts.csv')])
    scored=pd.concat(fit(f,[*ORIGINS,2026],pred,labels,slots),ignore_index=True)
    historical=scored[scored.year.lt(2026)]
    historical.to_csv(a.results/'starter-marginal-historical.csv',index=False)
    test=evaluate(historical)
    live=scored[scored.year.eq(2026)]
    assert live.actual.isna().all()
    live.to_csv(a.results/'starter-marginal-shadow.csv',index=False)
    test.to_csv(a.results/'starter-marginal-tests.csv',index=False)
    meta={'status':'research_only','number_of_nfl_weeks':tally,'slots':slots,
          'observed_player_checkpoint_count':int(scored[scored.year.lt(2026)].shape[0]/len(slots)),
          'cross_position':json.loads(test[test.position.eq('all_cross_position')].to_json(orient='records'))}
    (a.results/'starter-marginal-summary.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(test.groupby(['lineup_rules','position'])[[c for c in test if c.endswith('_spearman') or c.endswith('elite_overlap')]].mean().round(4).to_string())
if __name__=='__main__':main()
