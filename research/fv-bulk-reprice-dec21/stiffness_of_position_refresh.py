"""Matched out-of-time stress of broad numeric updates against real archived LOG quote boards."""
from argparse import ArgumentParser
from pathlib import Path
import json
import numpy as np
import pandas as pd
from evaluate import shared_clocks,archived,calendar,accuracy
from score_check import identity
from repricing import neutral

KINDS=('baseline','forecast_ratio_12pct','forecast_rank_12pct','weekly','stage')
DEFAULT_CAP=.12

def policies(f, cap=DEFAULT_CAP):
    f=f.sort_values('id').reset_index(drop=True).copy()
    assert len(f)>=12 and not f.id.duplicated().any()
    base=f.fv.to_numpy(dtype=int)
    assert (base>0).all()
    f['baseline']=base
    expected=(f.weekly+f.stage)/2
    k=np.trunc(base*(np.sqrt((expected/f.fixed.clip(lower=1)).clip(.55,1.80))-1)).astype(int)
    capv=np.floor(base*cap).astype(int)
    d1=neutral(np.clip(k,-capv,capv),f.id.to_numpy())
    base_rank=f.fv.rank(pct=True)
    new_rank=.5*(f.weekly.rank(pct=True)+f.stage.rank(pct=True))
    target=base_rank*.75+new_rank*.25
    order=np.argsort(base_rank.to_numpy(),kind='stable')
    values=np.rint(np.interp(target.to_numpy(),base_rank.to_numpy()[order],base[order])).astype(int)
    d2=neutral(np.clip(values-base,-capv,capv),f.id.to_numpy())
    f['forecast_ratio_12pct']=base+d1
    f['forecast_rank_12pct']=base+d2
    for k in KINDS[1:3]:
        assert ((f[k]-base).abs()<=capv).all() and (f[k]>0).all() and f[k].sum()==base.sum()
    return f

def evaluate(groups):
    rows=[]
    for (season,week,pos),f in groups:
        f=f.sort_values('id').reset_index(drop=True)
        if len(f)<12:continue
        f=policies(f)
        for label,ix in [('all',np.arange(len(f))),('incumbent_top12',np.argsort(-f.fv.to_numpy(),kind='stable')[:12])]:
            for kind in KINDS:
                a=accuracy(f,kind,'target',ix)
                if a:rows.append({'year':int(season),'week':int(week),'pos':pos,'scope':label,'kind':kind,**a})
    return rows

def recent(raw,dates,quotes):
    # Select aged/played rows using only inputs known at that point. Data
    # date controls and exact identities are already enforced by archived().
    raw=raw[raw.week.isin(dates)&raw.prior_games.ge(6)&raw.current_games.ge(2)].copy()
    raw['weekly']=raw.simple
    raw['stage']=raw.stage
    raw['fixed']=raw.fixed_1+.65*raw.fixed_2
    return evaluate(raw.groupby(['year','week','pos']))

def main():
    p=ArgumentParser()
    for k in ('repo','sources','replay','quotes','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    q=json.loads(a.quotes.read_text())['verified_player_quotes']
    f=shared_clocks(pd.read_csv(a.replay/'current-forecasts.csv'))
    actual=pd.read_csv(a.replay/'current-actuals.csv')
    bad=set(json.loads((a.replay/'receipts.json').read_text())['dropped_2026'])
    ma,co,receipts,joined=archived(f,actual,calendar(a.sources/'games.csv'),a.repo,identity(a.sources),{v['key']:v['id'] for v in q},bad)
    stages={}
    for case,subset in [('complete_score_ledger',joined),('all_3_explicit_player_game_rows',joined[joined.actual_outcome_receipt.eq(3)])]:
        stages[case]=recent(subset,(2,5,8,11),q)
    a.out.write_text(json.dumps({'original_price_scope':'actual time-aligned LOG archive quotes','pricing_note':'These are offline, matched three-week scoring outcomes, not trade prices. A missing explicit player-game row remains a separate sensitivity.',
       'windows':receipts,'results':stages},indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
