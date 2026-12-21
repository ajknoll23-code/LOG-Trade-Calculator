"""Sensitivity: keep only strict swaps supported by both archived markets and both weeks."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

STRICT='swap_guarded_strict_current'
CANARY='offense_consensus_canary'

def main():
    a=argparse.ArgumentParser();a.add_argument('results',type=Path);p=a.parse_args()
    d=p.results
    exact=pd.read_csv(d/'availability-sensitivity.csv',dtype={'id':str})
    both=pd.read_csv(d/'market-pair-categories.csv')
    recent=pd.read_csv(d/'persistent-live-pairs.csv')
    recent=recent[recent.policy.eq(STRICT)&recent.confirmation.eq('confirmed_previous')]
    both=both[both.policy.eq(STRICT)&both.market_agreement.eq('both favor swap')]
    chosen=both.merge(recent,left_on=['position','candidate_up','candidate_down'],right_on=['position','up','down'],validate='one_to_one')
    keep=set(chosen.candidate_up)|set(chosen.candidate_down)
    assert len(keep)==2*len(chosen)
    exact[CANARY]=np.where(exact.key.isin(keep),exact[STRICT],exact.baseline).astype(int)
    for pos,rows in exact.groupby('pos'):
        assert sorted(rows[CANARY])==sorted(rows.baseline)
    assert exact.loc[exact[CANARY].ne(exact.baseline),'pos'].isin(['QB','RB','WR','TE']).all()
    vals=exact[exact.id.notna()&~exact.duplicate_id&~exact.pos.eq('K')]
    (d/'offense-canary.json').write_text(vals[['id','pos','key','baseline',CANARY]].to_json(orient='records')+'\n')
    chosen[['position','candidate_up','candidate_down','live_up','live_down']].to_csv(d/'offense-canary-pairs.csv',index=False)
    print(len(chosen),'pairs',len(keep),'prices')
if __name__=='__main__':main()
