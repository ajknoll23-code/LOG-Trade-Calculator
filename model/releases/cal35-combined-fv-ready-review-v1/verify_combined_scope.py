#!/usr/bin/env python3
"""Confirm exact combined scope of CAL32, CAL33, CAL34 against the pinned base."""
from datetime import date
from pathlib import Path
import sys,json
here=Path(__file__).resolve()
repo=here.parents[3]
sys.path.insert(0,str(repo/'scripts/validation/trade_release_gate'))
from check_targeted_trade_fv_delta import validate,load_pair,read_allowlist
rel=repo/'model/releases'
def doc(name):return read_allowlist(rel/name/'release.json')
prod=doc('cal32-log-2026-week14-incumbent-retention-v1')['players']
runtime=doc('cal33-log-2026-verified-runtime-idp-v1')['players']
ages=doc('cal34-verified-non-rb-age-custody-v1')['modelled_players']

def main():
    old_path,new_path=map(Path,sys.argv[1:3])
    (old,c0),(new,c1)=load_pair(old_path,new_path,date(2026,12,17))
    assert len(prod)==6 and len(runtime)==2 and len(ages)==5
    assert len(prod.keys()|runtime.keys()|ages.keys())==13
    adjust={'max_fv_relative_change':.15,'players':{}}
    dob=c1['verified_non_rb_dob'].copy()
    normalized=new.copy()
    for k,p in ages.items():
        assert k not in c0['verified_non_rb_dob']
        assert dob.pop(k)==[p['id'],p['dob'],p['pos']]
        assert old[k]['age']==p['model_age'] and new[k]['age']==p['calendar_age']
        assert old[k]['value']==p['exact_static_before'] and new[k]['value']==p['exact_static_after']
        normalized[k]=new[k]|{'age':old[k]['age']}
        adjust['players'][k]=dict(id=p['id'],position=p['pos'],deltas={'value':[old[k]['value'],new[k]['value']]})
    for k,p in prod.items():
        fixture=p['exact_test_fixture']
        assert old[k]['value']==fixture['static_before'] and new[k]['value']==fixture['static_after']
        assert old[k]['raw']==p['old_raw'] and new[k]['raw']==p['deployed_raw']
        adjust['players'][k]=dict(id=p['id'],position=p['pos'],
            deltas={'value':[old[k]['value'],new[k]['value']], 'raw':[old[k]['raw'],new[k]['raw']]})
    unpriced=(c0['unpriced_raw_lineage'].copy(),c1['unpriced_raw_lineage'].copy())
    for k,p in runtime.items():
        assert k not in old and k not in new
        assert unpriced[0].pop(k)==p['incumbent_raw']
        assert unpriced[1].pop(k)==p['proposed_raw']
    r=validate(old,normalized,c0|{'unpriced_raw_lineage':unpriced[0]},c1|{'unpriced_raw_lineage':unpriced[1],'verified_non_rb_dob':dob},adjust)
    print(json.dumps({'status':r['status'],'canonical_rows':r['canonical_rows'],
        'exact_canonical_quote_changes':r['changes'],'runtime_raw_changes':len(runtime),
        'verified_expected_static':r['players']},indent=2))
if __name__=='__main__':main()
