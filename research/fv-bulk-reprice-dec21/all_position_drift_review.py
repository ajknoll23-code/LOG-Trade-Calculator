"""Whole-board ranking disagreement monitor, no prices written."""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import json
import numpy as np
import pandas as pd
from evaluate import shared_clocks
from wr_price_translation import safe_current
from wr_market_scale_check import fc_source,sc_source

POSITIONS=('QB','RB','WR','TE','DL','LB','DB')
def E(d):return json.loads(d) if isinstance(d,str) else d
def pct(s):return s.rank(method='average',pct=True)

def main():
    p=ArgumentParser()
    for x in ('repo','bundle','quotes','forecast','fc','sc','output'):p.add_argument(x,type=Path)
    a=p.parse_args()
    board=pd.DataFrame(json.loads(a.quotes.read_text())['verified_player_quotes'])
    source=json.loads(a.bundle.read_text())
    g=pd.DataFrame(source['football_inputs'])[['sleeper_id','gsis_id','NFL_model_position','LOG_position','role_receipt']]
    g=g.rename(columns={'sleeper_id':'id','LOG_position':'pos'})
    assert not g.id.duplicated().any()
    s=board.merge(g,on=['id','pos'],validate='one_to_one')
    s=s[s.anchor.isna()].copy()
    cache=json.loads((a.repo/'data/players_cache.json').read_text())['players']
    latest=pd.read_csv(a.forecast,dtype={'id':str})
    for w in (10,14):
        a1=latest[latest.week.eq(w)].copy()
        assert len(a1)>400 and not a1.id.duplicated().any()
        a1['model_role']=a1.pos
        a1['weekly']=a1.weekly_1+.65*a1.weekly_2
        a1['stage']=a1.two_stage_1+.65*a1.two_stage_2
        a1['fixed']=a1.fixed_1+.65*a1.fixed_2
        a1=a1.rename(columns={'id':'gsis_id'})
        cols=['gsis_id','model_role','weekly','stage','fixed','current_games','current_ppg','current_snap','recent_snap','recency']
        z=a1[cols].rename(columns={k:k+str(w) for k in cols if k!='gsis_id'})
        s=s.merge(z,on='gsis_id',validate='one_to_one')
    s=s[s.NFL_model_position.eq(s.model_role10) & s.NFL_model_position.eq(s.model_role14)]
    # Same sample at both dates. Unknown active role, pins, and recent absences are held.
    s['safe']=[safe_current(type('R',(),{'recency':r.recency14})(),cache.get(r.id,{})) and r.current_games10>=5
               and r.current_games14>=8 for r in s.itertuples()]
    s=s[s.safe].copy()
    ec={}
    for key,board1 in [('FantasyCalc',fc_source(a.fc)),('StatChasers',sc_source(a.sc))]:
        # Do not compare offensive providers against IDP or a different position.
        m=board1[['id','pos','market']].merge(s[['id','pos','fv']],on=['id','pos'],validate='one_to_one')
        out={}
        for pos,h in m.groupby('pos'):
            if len(h)<15:continue
            delta=pct(h.market)-pct(h.fv)
            out.update(dict(zip(h.id,delta,strict=True)))
        ec[key]=out
    ans={}
    for pos,h0 in s.groupby('pos'):
        h=h0.copy();live=pct(h.fv)
        gaps=np.column_stack([(pct(h[k+str(w)])-live).to_numpy() for w in (10,14) for k in ('weekly','stage')])
        future_own=np.column_stack([(pct(h[k+str(w)])-pct(h['fixed'+str(w)])).to_numpy() for w in (10,14) for k in ('weekly','stage')])
        direction=np.sign(gaps).mean(axis=1)
        stable=(abs(direction)==1)&(abs(gaps).min(axis=1)>=.14)
        h['worst_gap']=abs(gaps).min(axis=1)
        h['direction']=np.where(direction>0,'higher','lower')
        h['forecast_shifts_same_direction_since_prior']=np.all(np.sign(future_own)==np.sign(gaps),axis=1)
        h['stable_evidence']=stable
        h['market_status']='no LOG-matched outside IDP benchmark' if pos in ('DL','LB','DB') else 'insufficient or mixed'
        if pos in ('QB','RB','WR','TE'):
            for j,r in h.iterrows():
                m=[ec[k].get(r.id) for k in ec]
                if all(x is not None and abs(x)>=.10 for x in m):
                    expected=1 if r.direction=='higher' else -1
                    if all(np.sign(x)==expected for x in m):h.loc[j,'market_status']='agrees direction'
                    elif all(np.sign(x)==-expected for x in m):h.loc[j,'market_status']='both opposite'
        h['fv_rank']=h.fv.rank(ascending=False,method='min').astype(int)
        h['stage_rank_W14']=h.stage14.rank(ascending=False,method='min').astype(int)
        rows=h[h.stable_evidence].sort_values(['worst_gap','id'],ascending=[False,True])
        ans[pos]={'eligible':len(h),'same_direction_two_weeks_two_models':len(rows),
                  'also_same_direction_vs_prior_only':int(rows.forecast_shifts_same_direction_since_prior.sum()),
                  'market_status_counts':dict(Counter(rows.market_status)),
                  'cases':json.loads(rows[['id','key','pos','NFL_model_position','fv','fv_rank','stage_rank_W14','direction',
                        'current_games14','current_ppg14','current_snap14','recent_snap14','market_status','worst_gap']].round(4).to_json(orient='records'))}
    a.output.write_text(json.dumps({'scope':'review only, 2026 W10 and W14 common exact cohort, 14pp in both scoring models',
        'warning':'Weeks/model variants are correlated, not independent evidence; no values altered.',
        'position':ans},indent=2,allow_nan=False)+'\n')
    for p,out in ans.items():
        print(p,out['eligible'],out['same_direction_two_weeks_two_models'],out['market_status_counts'],
              [(z['key'],z['direction'],z['fv'],z['worst_gap']) for z in out['cases'][:4]])
if __name__=='__main__':main()
