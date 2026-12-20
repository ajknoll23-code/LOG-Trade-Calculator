#!/usr/bin/env python3
"""Fixed archived control vs registered reference and rule-selected zero-FP arm."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

from long_horizon import spearman
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'research'/'production-v2'))
import production_v2_phase9_prospective_evaluator as existing

def read(p):
    return json.loads(p.read_text())

def metrics(names,players,pred,realized,exclude=frozenset()):
    idx=[i for i,k in enumerate(names) if k not in exclude]
    active=[i for i in idx if realized[names[i]]['active_ppg'] is not None]
    pm=pred['prod_mult_vector']
    fv=pred['value_vector']
    assert len(pm)==len(fv)==len(names)
    bypos={}
    for p in sorted({players[i]['pos'] for i in active}):
        group=[i for i in active if players[i]['pos']==p]
        bypos[p]={'n':len(group),'rho':spearman([pm[i] for i in group],[realized[names[i]]['active_ppg'] for i in group])}
    return {'players':len(idx),'active':len(active),
            'primary_pm_vs_active_ppg':spearman([pm[i] for i in active],[realized[names[i]]['active_ppg'] for i in active]),
            'secondary_fv_vs_total':spearman([fv[i] for i in idx],[realized[names[i]]['total_points'] for i in idx]),
            'by_position':bypos}

def alias_groups(outcomes,names):
    ok=set(names)
    ambiguous=set()
    examples=set()
    for w in range(1,15):
        for record in outcomes['weeks'][str(w)]['players']:
            keys=tuple(sorted(set(record['model_keys'])&ok))
            if len(keys)>1:
                ambiguous.update(keys)
                examples.add(keys)
    return ambiguous,sorted(examples)

def run(archive=existing.FROZEN_PATH,outcomes_path=existing.OUTCOMES_PATH):
    f=read(archive)
    report=read(existing.OUTPUT_JSON)
    sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    assert sha==report['frozen_candidate_sha256'],(sha,report['frozen_candidate_sha256'])
    assert report['deployment_authorized'] is False
    players=f['normal_players']
    names=[p['key'] for p in players]
    assert len(set(names))==len(names)
    variants=f['variants']
    ref=f['reference_variant']
    assert ref==existing.REFERENCE_VARIANT
    data=read(outcomes_path)
    import evaluate_model_history as evaluator
    evaluator.validate_outcomes(data)
    assert set(range(1,15))<=set(evaluator.completed_outcome_weeks(data))
    questionable,identity_groups=alias_groups(data,names)
    windows=[(1,4),(5,8),(9,14)]
    results={}
    early=existing.aggregate_outcomes(data,range(1,5),names)
    exact={k:metrics(names,players,v,early)['primary_pm_vs_active_ppg'] for k,v in variants.items() if v['fantasypros_weight']==0}
    shortlist=min(exact,key=lambda k:(-exact[k],k))
    for lo,hi in windows:
        scored=existing.aggregate_outcomes(data,range(lo,hi+1),names)
        fitted={'preseason_deployed_control':f['deployed_control'],'registered_reference':variants[ref],
                'zero_fp_early_rule':variants[shortlist]}
        results[f'{lo}-{hi}']={'published_population':{k:metrics(names,players,v,scored) for k,v in fitted.items()},
            'ambiguous_aliases_excluded':{k:metrics(names,players,v,scored,questionable) for k,v in fitted.items()}}
    def check(key,basis):
        blocks=[results[f'{lo}-{hi}'][basis] for lo,hi in windows[1:]]
        p='primary_pm_vs_active_ppg'
        v='secondary_fv_vs_total'
        store=[]
        under=[]
        for x in blocks:
            a=x[key]
            b=x['preseason_deployed_control']
            diffs={p:a[p]-b[p],v:a[v]-b[v]}
            store.append(diffs)
            regress={pos for pos,y in b['by_position'].items()
                     if y['n']>=20 and a['by_position'][pos]['rho']-y['rho']<=-.02}
            under.append(regress)
        both=under[0]&under[1]
        checks={'pm_rank_2pp_better_in_both':min(x[p] for x in store)>=.02,
                'fv_total_not_worse_in_either':min(x[v] for x in store)>=0,
                'no_persistent_position_regression':not both}
        return dict(checks=checks,passes=all(checks.values()),persistently_worse_positions=sorted(both),late_deltas=store)
    return {'status':'research_only','release':False,'reference':ref,'early_selection_on_zero_fp_only':shortlist,
            'eligible_zero_fp_variants':len(exact),'ambiguous_identity_groups':identity_groups,'windows':results,
            'gates':{k:{s:check(k,s) for s in ('published_population','ambiguous_aliases_excluded')}
                     for k in ('registered_reference','zero_fp_early_rule')}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(run(),sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    main()
