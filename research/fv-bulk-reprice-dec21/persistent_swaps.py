"""Was the directional case also present at the previous completed NFL week?"""
from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import json
import numpy as np,pandas as pd
from evaluate import WINDOWS,shared_clocks

POLICY='previous_week_confirmation'

def downgrades(g,price):
    x=g[g[price].ne(g.fv)].copy()
    result=[]
    for u in x[x[price].gt(x.fv)].itertuples():
        d=x[x.fv.eq(getattr(u,price))&x[price].eq(u.fv)]
        assert len(d)==1
        result.append((u,next(d.itertuples())))
    return result

def screen(g,previous,col='adjacent_swap',gsis='gsis_id'):
    prev=g[['id',gsis]].rename(columns={gsis:'gsis'}).merge(previous.rename(columns={'id':'gsis'}),on='gsis',validate='one_to_one')
    # Percentile agreement compared to exactly the decision-time matched pool.
    for label in ('stage','simple','year2'):prev[label]=prev[label].rank(pct=True,method='average')
    ranks=prev.set_index('id')
    rows=[]
    for u,d in downgrades(g,col):
        if u.id not in ranks.index or d.id not in ranks.index:
            mark='unknown_previous_player'
        elif not (getattr(u,'pos')==getattr(d,'pos')):
            raise ValueError('position mismatch')
        else:
            a,b=ranks.loc[u.id],ranks.loc[d.id]
            if (a[['stage','simple','year2']]-b[['stage','simple','year2']]).min()>=.10-1e-12:
                mark='confirmed_previous'
            else:mark='not_confirmed_previous'
        row={'position':u.pos,'promoted_sleeper_id':u.id,'demoted_sleeper_id':d.id,'up':u.key,'down':d.key,
             'live_up':int(u.fv),'live_down':int(d.fv),'confirmation':mark}
        if hasattr(u,'target'):
            true=float(u.target-d.target)
            row['future_window_result']=('swap_outscored' if true>.011 else 'current_outscored' if true<-.011 else 'tie')
        rows.append(row)
    return rows

def main():
    parser=ArgumentParser()
    parser.add_argument('outputs',type=Path)
    a=parser.parse_args();d=a.outputs
    f=shared_clocks(pd.read_csv(d/'current-forecasts.csv',dtype={'id':str}))
    matches=pd.read_csv(d/'archive-paired-rows.csv',dtype={'id':str})
    q=pd.read_csv(d/'availability-sensitivity.csv',dtype={'id':str})
    rows=[]
    for (w,p),g in matches.groupby(['window','pos']):
        prev=f[f.week.eq(w-1)]
        rows.extend([r|{'previous_complete_week':int(w-1),'current_week':int(w),'disjoint':bool(w in WINDOWS)}
                     for r in screen(g,prev)])
    hist=pd.DataFrame(rows)
    g=hist[hist.disjoint].copy()
    x=g.groupby(['confirmation','future_window_result']).size().unstack(fill_value=0)
    out={'historical_archived_2026_disjoint':{str(k):{str(i):int(z) for i,z in v.items()} for k,v in x.to_dict('index').items()},
         'outside_disjoint_windows_note':'other 3-week windows overlap; no claim of additional independent evidence',
         'protocol':'Require all three prior-week forecasts to favor promoted player by 10 position percentile points.'}
    all_live_rows=[]
    for m in ('adjacent_swap','swap_guarded_current','swap_guarded_strict_current'):
        live=[]
        for p,z in q.groupby('pos'):
            if p not in ('QB','RB','WR','TE','DL','LB','DB'):continue
            # Missing Sleeper or GSIS rows were never swap decisions.
            z=z[z.gsis.notna()&z.id.notna()]
            live+=screen(z,f[f.week.eq(13)],m,gsis='gsis')
        out[m+'_live_sensitivity']=dict(Counter(r['confirmation'] for r in live))
        all_live_rows.extend([x|{'policy':m} for x in live])
    pd.DataFrame(all_live_rows).to_csv(d/'persistent-live-pairs.csv',index=False)
    (d/'persistent-summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
