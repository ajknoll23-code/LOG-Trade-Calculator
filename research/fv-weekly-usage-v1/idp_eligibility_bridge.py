"""Secondary IDP ranking lens: fit on-field role, compare explicit LOG/Sleeper eligibility."""
import argparse
from pathlib import Path
from collections import Counter
import hashlib
import json
import pandas as pd
import numpy as np
from score_check import identity
from backtest import ALIASES

IDP=frozenset(('DL','LB','DB'))
CNS=('fixed','weekly','two_stage')
def explicit_idp(p):
    # Sleeper's explicit fantasy eligibility only; never infer from NFL team,
    # a fuzzy spelling, an EDGE assumption or the model's source group.
    if not isinstance(p.get('fantasy_positions'),list):return set()
    return {x for x in p['fantasy_positions'] if x in IDP}

def select(quotes,shadow,bridge,cache,incumbent_ids):
    d=pd.DataFrame(quotes).dropna(subset=['id']).copy()
    d=d[d.pos.isin(IDP)&~d.id.duplicated(False)]
    links=bridge[['sleeper_id','gsis_id']].rename(columns={'sleeper_id':'id','gsis_id':'gsis'})
    sh=shadow.rename(columns={'id':'gsis','pos':'nfl_model_position'})
    merged=d.merge(links,on='id',validate='one_to_one').merge(sh,on='gsis',validate='one_to_one')
    merged=merged[merged.nfl_model_position.isin(IDP)].copy()
    # A baseline same-position row remains valid if stage matches it from
    # the exact freeze. Additional cross-role rows need an explicit fantasy set.
    flags=[];stats=Counter()
    for r in merged.itertuples():
        p=cache.get(r.id)
        if p and str(p.get('player_id'))==r.id:
            elig=explicit_idp(p)
        else:elig=set()
        if r.nfl_model_position==r.pos and (r.id in incumbent_ids or r.pos in elig):
            stats['exact_same_role']+=1
            flags.append('same_role')
        elif r.pos in elig:
            stats['verified_cross_role']+=1
            flags.append('explicit_fantasy_eligibility')
        else:
            stats['no_explicit_fantasy_eligibility']+=1
            flags.append('excluded')
    merged['role_bridge']=flags
    merged=merged[merged.role_bridge.ne('excluded')].copy()
    for name in CNS:
        # NFL group determines fitted projection; projected LOG scoring
        # remains an invariant when the display ranks are recomputed.
        total=name+'_2y'
        merged[total]=merged[f'{name}_1']+.65*merged[f'{name}_2']
        merged[name+'_rank_within_LOG_role']=merged.groupby('pos')[total].rank(ascending=False,method='min').astype(int)
    merged['live_rank_within_LOG_role']=merged.groupby('pos').fv.rank(ascending=False,method='min').astype(int)
    assert np.isfinite(merged[['fv','two_stage_2y']].to_numpy()).all()
    return merged.sort_values(['pos','id']),stats

def main():
    ap=argparse.ArgumentParser()
    for k in ('inputs','quotes','cache','forecast','frozen','out'):
        ap.add_argument(k,type=Path)
    a=ap.parse_args()
    q=json.loads(a.quotes.read_text())
    snap=json.loads(a.cache.read_text())
    known=identity(a.inputs)
    raw=pd.read_csv(a.forecast)
    one=pd.read_csv(a.frozen,dtype={'sleeper':str})
    old=one[one.pos.isin(IDP)][['sleeper','published_fv','pos','two_stage_two_year']]
    expanded,counts=select(q,raw,known,snap['players'],set(old.sleeper))
    check=old.merge(expanded,left_on=['sleeper','pos'],right_on=['id','pos'],validate='one_to_one')
    assert len(check)==len(old) and check.published_fv.eq(check.fv).all()
    assert abs(check.two_stage_two_year-check.two_stage_2y).max()<.000002
    # Base 527 panel is never modified or replaced by this alternate bucket.
    select_cols=['id','key','gsis','pos','nfl_model_position','role_bridge','fv','live_rank_within_LOG_role',
                 *[v for m in CNS for v in (m+'_2y',m+'_rank_within_LOG_role')]]
    expanded[select_cols].to_csv(a.out,index=False,float_format='%.6f')
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (a.frozen,a.cache,a.forecast,a.out)}
    print(json.dumps({'old_exact_idp':len(old),'expanded_idp':len(expanded),'stats':dict(counts),
        'by_position':json.loads(expanded.groupby(['pos','role_bridge']).size().rename('n').reset_index().to_json(orient='records')),
        'hashes':hashes},indent=2))
if __name__=='__main__':main()
