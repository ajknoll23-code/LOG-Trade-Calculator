"""Do position-specific draft anchors help re-evaluate rookie dynasty tiers in season?"""
from argparse import ArgumentParser
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from multi import ADV, POS, WEEKS, ORIGINS,reg,max_train_origin
from structure import h2

# Position only; no market forecast targets or ex-post price cohort selection.
EXTRA=['log_pick','round_num','age_times_pick','persisting_roles_x_pick']
GATES={'pool_width':'Complete drafted rookies with exact GSIS identity; no imputed draft slot.',
       'better_seasons_at_least':5,'mean_mae_gain_pct_at_least':3.0,
       'position_harm_percent_at_most':2.0,'minimum_players_for_position_cell':8}

def data(root,study):
    f,*_=pd.read_pickle(study/'starter-marginal-inputs.pkl')
    exact=pd.read_csv(root/'players.csv',dtype={'gsis_id':str},usecols=['gsis_id','draft_pick','draft_year','draft_round'])
    exact=exact.dropna().drop_duplicates()
    exact=exact[~exact.gsis_id.duplicated(keep=False)]
    exact=exact[exact.draft_pick.between(1,300)&exact.draft_round.between(1,7)]
    f=f.merge(exact,left_on='id',right_on='gsis_id',validate='many_to_one')
    z=f[f.year.eq(f.draft_year)].copy()
    z['log_pick']=np.log(z.draft_pick)
    z['round_num']=z.draft_round
    z['age_times_pick']=(z.age-23)*z.log_pick
    z['persisting_roles_x_pick']=z.current_snap*z.log_pick
    return z

def run(z,orig):
    output=[]
    for y in [*ORIGINS,2026]:
        for wk in ((14,) if y==2026 else WEEKS):
            for p in POS:
                f=z[z.pos.eq(p)&z.week.eq(wk)]
                train=f[f.year.le(max_train_origin(y))]
                test=f[f.year.eq(y)].copy()
                if len(train)<20 or len(test)<1:continue
                assert train.year.max()+2<y
                for k in (1,2):
                    col='future'+str(k)
                    train=train.copy()
                    test['rookie_anchor_'+str(k)]=h2(train,test,ADV+EXTRA,col,'games'+str(k))[0]
                    test['rookie_no_anchor_'+str(k)]=h2(train,test,ADV,col,'games'+str(k))[0]
                v=test.merge(orig[['year','week','id','pos','two_stage_1','two_stage_2']],on=['year','week','pos','id'],validate='one_to_one')
                assert len(v)==len(test)
                for model in ('rookie_anchor','rookie_no_anchor','two_stage'):
                    v[model]=v[model+'_1']+.65*v[model+'_2']
                v['truth']=v.future1+.65*v.future2
                output.append(v[['year','week','id','pos','draft_pick','draft_round','current_games','two_stage','rookie_anchor','rookie_no_anchor','truth']])
    return pd.concat(output,ignore_index=True)

def check(r):
    d=r[r.year.lt(2026)]
    vals=[]
    for (y,w,p),x in d.groupby(['year','week','pos']):
        if len(x)<GATES['minimum_players_for_position_cell'] or x.truth.nunique()<2:continue
        row={'year':int(y),'week':int(w),'pos':p,'n':len(x)}
        for m in ('two_stage','rookie_anchor','rookie_no_anchor'):
            s=x[m]
            row[m+'_mae']=float(abs(s-x.truth).mean())
            row[m+'_rank']=float(spearmanr(s,x.truth).statistic)
            top=min(8,len(x))
            row[m+'_top8_overlap']=len(set(x.nlargest(top,m).id)&set(x.nlargest(top,'truth').id))
        vals.append(row)
    return pd.DataFrame(vals)

def main():
    p=ArgumentParser();p.add_argument('data',type=Path);p.add_argument('results',type=Path)
    a=p.parse_args()
    orig=pd.concat([pd.read_csv(a.results/'historical-forecasts.csv'),pd.read_csv(a.results/'current-forecasts.csv')])
    d=run(data(a.data,a.results),orig)
    report=check(d)
    categories=report.groupby('pos').mean(numeric_only=True)
    annual=report.groupby('year').mean(numeric_only=True)
    changes=(categories.rookie_anchor_mae/categories.two_stage_mae-1)*100
    gate=(int(annual.rookie_anchor_mae.lt(annual.two_stage_mae).sum())>=5 and
        float(annual.rookie_anchor_mae.mean()/annual.two_stage_mae.mean())<=.97 and
        changes.le(2.).all())
    body={'status':'shadow_only_even_if_a_football_gate_passes','preregistered_descriptive_gates':GATES,
          'literal_football_gates_met':bool(gate),
          'rows_in_historical_matched_cells':int(report.n.sum()),
          'positive_cells':int(report.rookie_anchor_mae.lt(report.two_stage_mae).sum()),
          'cells':len(report),
          'metrics_by_year':json.loads(annual.to_json(orient='index')),
          'metrics_by_pos':json.loads(categories.to_json(orient='index')),
          'metric_sensitivity_unsupported_cells':d[d.year.lt(2026)].shape[0]-int(report.n.sum())}
    (a.results/'rookie-research-summary.json').write_text(json.dumps(body,indent=2)+'\n')
    d[d.year.eq(2026)].to_csv(a.results/'rookie-model-shadow.csv',index=False)
    print('Draft anchors relative MAE movement:',changes.round(2).to_dict())
    print('Positive seasons:',int(annual.rookie_anchor_mae.lt(annual.two_stage_mae).sum()),'of',len(annual),
          'sample rows:',int(report.n.sum()),'overall football gate:',bool(gate))
    print(categories.round(3).to_string())
if __name__=='__main__':main()
