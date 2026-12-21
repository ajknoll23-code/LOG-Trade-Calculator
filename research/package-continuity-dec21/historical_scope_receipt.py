"""Trace authoritative archived Python/JSON sources into the exact trade shapes."""
import importlib, json, sys
from pathlib import Path
root=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]); d=root/'research'
sys.path.insert(0,str(root/'scripts/validation'))
impl=importlib.import_module('package_adjustment_exact_live_oos_v1_7')
f=impl.extract_formula((root/'index.html').read_text())
v4=json.loads((d/'package-adjustment-v4/package_vote_challenges_v4.json').read_text())
v6=json.loads((d/'package-adjustment-v6/package_vote_challenges_v6_prospective_v1.json').read_text())
eval6=json.loads((d/'package-adjustment-v6/prospective_evaluation_v1.json').read_text())
v5=json.loads((d/'package-adjustment-v5/controlled_live_v1_6_promotion.json').read_text())
manifest=json.loads((d/'package-adjustment-production-candidate-v1/prospective/release_manifest_v1_7.json').read_text())
assert f==manifest['exact_live_formula']
vals=[]
for x in [1004,1478,1479,1510,1593,1594]:
 p=[3202,2294,x]; t=7035; legacy,shares=impl.size3_v4_assessment(p,f)
 c2=impl.size3_v6_assessment(p,t,f)
 vals.append(dict(fields=x,raw_package=sum(p),raw_ratio=sum(p)/t,largest_target_share=max(p)/t,
 shares=shares,v4_shape_pass=legacy,v6_scope_pass=c2['supported'],
 v4_bonus=t*(f['size3']['legacy_v4']['multiplier']-1) if legacy else 0))
assert all(not r['v6_scope_pass'] for r in vals)
assert vals[1]['v4_shape_pass']==False and vals[2]['v4_shape_pass']==True
assert sum(impl.size3_v6_assessment([a['fv'] for a in x['package']],x['target_fv'],f)['supported'] for x in v6['challenges'])==504
ratio=[x['raw_package_to_target_ratio'] for x in v4['challenges']]
plan=eval6['primary_confirmation']
p={'deployed_scope':f['scope_contract'],'v4_archived':{'size':len(ratio),'actual_ratio_range':[min(ratio),max(ratio)],'nominal':v4['design']['ratio_targets']},
 'v6_archived':{'heldout_ballots':eval6['evidence']['raw_ballots'],'C1_equal_cell_macro_mean_log_loss':plan['C1_equal_cell_macro_mean_log_loss'],
 'C2_equal_cell_macro_mean_log_loss':plan['C2_equal_cell_macro_mean_log_loss'],'paired_gate_passed':plan['primary_pass']},
 'v5_production_metadata':{k:v for k,v in v5.items() if k in ['production_revision','status','controlled_live','release_id']},
 'focal':vals}
out.write_text(json.dumps(p,indent=2)+'\n')
