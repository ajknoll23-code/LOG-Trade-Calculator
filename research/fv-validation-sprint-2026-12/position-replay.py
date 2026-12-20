#!/usr/bin/env python3
"""Re-score the frozen positional bridge on two unchanged week blocks."""
import argparse
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research'/'position-weight-v2'))
import position_weight_v2_phase5_prospective_evaluator as original

def run(impact):
    data=original.read_json(original.FROZEN_PATH)
    expected=data['frozen_prediction_sha256']
    mutable={k:data[k] for k in ('players','variant_manifest','variants','ruleset','protocol')}
    assert original.canonical_sha256(mutable)==expected
    assert data['deployment_authorized'] is False
    distance=impact.get('bridge_distance',1.)
    assert distance in (.25,1.)
    # The registered control is always immutable. For K only, use the exact
    # premultipliers frozen before kickoff and the mechanically bounded weights.
    if distance==.25:
        data['variants']['bridge_50']={
            'position_weights':impact['candidate_weights'],
            'predictions':{k:{'prediction_score':r['effective_prod_mult']*impact['candidate_weights'][r['pos']]}
                           for k,r in data['players'].items()}}
    evaluator=original.load_model_evaluator()
    outcomes=original.read_json(original.OUTCOMES_PATH)
    evaluator.validate_outcomes(outcomes)
    assert set(range(1,15))<=set(evaluator.completed_outcome_weeks(outcomes))
    maps=evaluator.build_week_maps(outcomes)
    blocks={}
    for start,end in ((1,14),(1,7),(8,14)):
        weeks=list(range(start,end+1))
        admitted,realized,weekly=original.aggregate_realized_utility(data,weeks,maps)
        assert admitted==weeks
        base,cand=(original.score_variant(data,v,realized) for v in original.VARIANTS)
        assert base['player_count']==cand['player_count']
        k='cross_position_pairwise'
        baseline,candidate=base[k],cand[k]
        assert baseline['comparable_pairs']==candidate['comparable_pairs']
        pairs={}
        for p,b in baseline['by_position_pair'].items():
            c=candidate['by_position_pair'][p]
            assert b['comparable']==c['comparable']
            pairs[p]={'n':b['comparable'],'control_accuracy':b['accuracy'],'bridge_accuracy':c['accuracy'],
                      'delta':c['accuracy']-b['accuracy']}
        blocks[str(start)+'-'+str(end)]={'players':base['player_count'],'pairs':baseline['comparable_pairs'],
            'baseline_accuracy':baseline['accuracy'],'bridge_accuracy':candidate['accuracy'],
            'delta':candidate['accuracy']-baseline['accuracy'],'individual_pairs':pairs}
    old_eval=original.read_json(original.OUTPUT_JSON)
    if distance==1.:
        assert abs(blocks['1-14']['delta']-old_eval['bridge_50_vs_control']['pairwise_accuracy_delta'])<1e-12
    p1,p2=blocks['1-7'],blocks['8-14']
    persistent=[k for k,r in p1['individual_pairs'].items() if r['n']>=100 and r['delta']<=-.02
                and (q:=p2['individual_pairs'].get(k)) and q['n']>=100 and q['delta']<=-.02]
    gates={'both_blocks_at_least_1pp':min(p1['delta'],p2['delta'])>=.01,
           'no_persistent_2pp_pair_regression':not persistent,
           'no_quote_move_above_10pct':impact['boards']['league-first']['over_10pct']==0}
    return {'frozen_prediction_sha256':expected,'bridge_distance':distance,'status':'research_only','windows':blocks,
            'persistent_pair_regressions':persistent,'gate':gates,'eligible_for_price_review':all(gates.values()),
            'quote_replay':impact}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--impact',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    out=run(json.loads(a.impact.read_text()))
    a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    main()
