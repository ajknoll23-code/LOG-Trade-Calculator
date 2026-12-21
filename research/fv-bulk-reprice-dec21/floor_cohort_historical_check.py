"""Historical predictive check for observed-role cases resembling runtime-only IDP floors."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from evaluate import shared_clocks
from non_wr_production_sensitivity import raw_ledger,trim_and_shrink,bootstrap,REFERENCE
from score_check import identity
from exact import team

D=('DL','LB','DB')

def heldout(g):
    n=len(g)
    if n<5:return None
    a,b=np.triu_indices(n,1)
    t=g.target.to_numpy()
    truth=np.sign(np.round(t[a]-t[b],7));valid=truth!=0
    if not valid.any():return None
    result={}
    for k in ('floor_proxy','role_snaps','stage','weekly','screen_raw','cap35_proxy'):
        v=g[k].to_numpy()
        c=np.sign(np.round(v[a]-v[b],8))
        result[k]={'rank':float(spearmanr(v,t).statistic) if len(set(v))>1 else 0.,
                   'pair':float(np.where(c[valid]==truth[valid],1.,np.where(c[valid]==0,.5,0.)).mean())}
    return result

def main():
    p=ArgumentParser()
    for k in ('data','forecast','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    hist=shared_clocks(pd.read_csv(a.forecast,dtype={'id':str}))
    # The old quote cohort is not observed in pre-2026 seasons. All inclusion
    # uses played roles knowable before the next two scoring seasons.
    hist=hist[hist.week.eq(14)&hist.pos.isin(D)&hist.current_games.ge(8)&hist.recent_snap.ge(.45)&hist.recency.le(2)&
              (hist.prior_games.le(4)|hist.prior_snap.le(.30))].copy()
    hist['target']=hist.future1+.65*hist.future2
    links=identity(a.data).set_index('gsis_id')
    scoring=json.loads((a.data/'scoring.json').read_text())['scoring_settings']
    ledgers,snaps={},{}
    names={links.loc[k,'sleeper_id']:links.loc[k,'pfr_id'] for k in hist.id.unique() if k in links.index}
    for y in range(2017,2024):
        n=17 if y<=2020 else 18
        ledgers[y]=raw_ledger(a.data,y,n,names,scoring)
        s=pd.read_csv(a.data/f'snap-{y}.csv',dtype={'pfr_player_id':str},low_memory=False)
        s=s[s.game_type.eq('REG')&s.defense_snaps.gt(0)].copy()
        s['team']=s.team.map(team)
        snaps[y]=s
    results=[]
    for r in hist.itertuples():
        if r.id not in links.index:continue
        li=links.loc[r.id]
        if pd.isna(li.pfr_id):continue
        def games(y,limit):
            s=snaps[y][snaps[y].pfr_player_id.eq(li.pfr_id)&snaps[y].week.le(limit)]
            z=s[['week','team','game_id']].merge(ledgers[y][ledgers[y].id.eq(li.sleeper_id)],on=['week','team','game_id'],validate='one_to_one')
            return z if len(z)==len(s) else z.iloc[:0]
        g,prior=games(r.year,14),games(r.year-1,18)
        if len(g)<8 or g.week.gt(10).sum()<3:continue
        rep=REFERENCE[r.pos]
        ppg,e1=trim_and_shrink(g,prior,True,rep,stress=.1)
        _,e2=trim_and_shrink(g,prior,True,rep,stress=.2)
        ok=bootstrap(g,prior,True,rep,.15,n=1200,seed=21417)
        # Use an explicit coarse age-quality weight as a simple fallback
        # comparator, not a fictional archive of actual LOG quotes.
        floor=.15*(1 if 24<=r.age<=28 else .84 if 22<=r.age<31 else .70)
        selected=bool(ok is not None and ok>=.95 and e2>.15)
        raw=(.15+(e2-.15)/3) if selected else .15
        r1={'id':r.id,'year':r.year,'pos':r.pos,'target':r.target,'selected':selected,
            'role_snaps':r.recent_snap,'floor_proxy':floor,'stage':r.stage,'weekly':r.simple,
            'screen_raw':raw,'cap35_proxy':floor*min(raw/.15,1.35),'actual_next_1':r.future1,'current_active_count':len(g)}
        results.append(r1)
    s=pd.DataFrame(results)
    a.out.mkdir(exist_ok=True,parents=True)
    s.to_csv(a.out/'floor-role-history.csv',index=False)
    by=[]
    for (year,pos),d in s.groupby(['year','pos']):
        stats=heldout(d)
        if stats:by.append({'year':int(year),'pos':pos,'n':len(d),'selected':int(d.selected.sum()),'metrics':stats})
    report={'status':'research_only_historical_role_proxy_not_archive_prices','unique_players':int(s.id.nunique()),'n':len(s),
            'candidates':int(s.selected.sum()),'windows':by,
            'same_35_percent_cap_can_keep_many_quotes_tied':True,
            'found':'Compare prospective football order only; actual trades and old floor-priced assets in these years were not observed.'}
    (a.out/'floor-role-history.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(s.groupby(['pos','selected']).target.agg(['size','median','mean']).round(2).to_string())
if __name__=='__main__':main()
