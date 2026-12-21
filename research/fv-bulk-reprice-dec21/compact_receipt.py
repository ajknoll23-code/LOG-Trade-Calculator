"""Publish aggregate evidence, not trade parties, raw votes, outside ranks or scenario prices."""
from pathlib import Path
from argparse import ArgumentParser
from collections import Counter
import json,hashlib
import numpy as np,pandas as pd

WINDOWS=[2,5,8,11]
POLICY='swap_guarded_strict_current'

def read(p):return json.loads(p.read_text())

def main():
    p=ArgumentParser()
    for a in ('results','output'):p.add_argument(a,type=Path)
    a=p.parse_args();d=a.results
    p0=pd.read_csv(d/'position-time-metrics.csv')
    q0=pd.read_csv(d/'changed-pair-comparison.csv')
    p1=read(d/'financial-evidence.json')
    pkg=read(d/'package-decomposition.json')
    st=pd.read_csv(d/'starter-marginal-tests.csv')
    kinds={'mature_two_year_proxy','2026_three_week_available','2026_three_week_outcome_observed'}
    b={}
    for k in sorted(kinds):
        x=p0[p0.kind.eq(k)].copy()
        y=q0[q0.kind.eq(k)].copy()
        if k.startswith('2026'):
            x=x[x.week.isin(WINDOWS)]
            y=y[y.week.isin(WINDOWS)]
        b[k]={}
        for group,g in x.groupby('pool'):
            yz=y[y.pool.eq(group)]
            fg=g[g.signal.eq('fv')]
            b[k][group]={'player_checkpoint_appearances':int(fg.n.sum()),'position_time_cells':len(fg),
               'mean_across_position_time_cells':g.groupby('signal')[['spearman','pair_accuracy','top12_overlap']].mean().round(7).to_dict('index'),
               'changed_pair_decisions':json.loads(yz.groupby('policy')[['pairs_with_different_order','new_order_better','new_order_worse']].sum().to_json(orient='index'))}
    goals={}
    full=[z for z in p1['trades'] if z['status']=='all_players_matched']
    for m in full[0]['unadjusted_relative_gaps']:
        gap=[z['unadjusted_relative_gaps'][m]-z['unadjusted_relative_gaps']['baseline'] for z in full]
        goals[m]={'closer':sum(float(x)<-1e-10 for x in gap),'farther':sum(float(x)>1e-10 for x in gap),
            'unchanged':sum(abs(float(x))<=1e-10 for x in gap),'mean_change_percentage_points':float(np.mean(gap)*100)}
    pri=q0[q0.kind.eq('2026_three_week_available')&q0.pool.eq('all')&q0.policy.eq('adjacent_swap')&q0.week.isin(WINDOWS)]
    te=q0[q0.kind.eq('mature_two_year_proxy')&q0.pool.eq('all')&q0.policy.eq('adjacent_swap')]
    raw=read(d/'production-verdict.json')
    broad={}
    for k,v in raw['results'].items():
        name=k.split('/')[1]
        g=broad.setdefault(name,Counter())
        g.update({i:n for i,n in v.items() if not i.startswith('largest_')})
        g['max_premium_amplification']=max(g['max_premium_amplification'],v['largest_package_amplification'])
    fx=read(d/'mixed-boundary.json')['results']
    # The sole player-level exception is a clearly synthetic explanatory witness.
    # Publish no manager identities, trades, raw ballot choices or vendor values.
    mixed={category:{m:{k:v for k,v in item.items() if k!='worst_premium_witness' or m==POLICY} for m,item in _r.items()} for category,_r in fx.items()}
    marginal={}
    for r,g in st[st.position.eq('all_cross_position')].groupby('lineup_rules'):
        cols=[c for c in g if c.endswith('_spearman') or c.endswith('_elite_overlap')]
        marginal[r]={'overall':g[cols].mean().round(7).to_dict(),'by_year':g.groupby('year')[cols].mean().round(7).to_dict('index')}
    receipt=read(d/'receipts.json')
    out={'status':'shadow_only_no_production_changes','official_exact_game_rows':sum(x['exact_game_rows'] for x in receipt['score_coverage'].values()),
      'holdouts':b,'swap_wins_by_disjoint_2026_window':pri.groupby('week')[['new_order_better','new_order_worse']].sum().to_dict('index'),
      'swap_wins_by_prior_origin_year':te.groupby('origin')[['new_order_better','new_order_worse']].sum().to_dict('index'),
      'archived_selection':read(d/'archive-board-selection.json'),
      'actual_trade_counts':p1['archived_count']|dict(Counter(z['status'] for z in p1['trades'])),
      'accepted_trade_relative_gap':goals,'live_price_curve':read(d/'board-summary.json'),
      'current_availability_sensitivity':read(d/'availability-summary.json'),
      'external_market_agreement':read(d/'market-pair-summary.json'),
      'real_league_benchmark':read(d/'league-preference-summary.json'),
      'synthetic_player_only':{k:dict(v) for k,v in broad.items()},
      'synthetic_eligibility_decomposition':pkg,'synthetic_mixed_and_boundary':mixed,
      'exact_engine_curve_invariance':read(d/'curve-invariant.json'),
      'bootstrap_training_sensitivity':read(d/'bootstrap-swap-summary.json'),
      'two_complete_weeks_confirmation':read(d/'persistent-summary.json'),
      'starter_slot_utility_cross_position':marginal,'separate_2024_startup_diagnostic':read(d/'startup-choice-summary.json'),
      'frozen_pair_manifest_sha256':hashlib.sha256((d/'frozen-preview-pairs.json').read_bytes()).hexdigest()}
    a.output.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
