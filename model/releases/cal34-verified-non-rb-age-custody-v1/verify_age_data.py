#!/usr/bin/env python3
"""Validate the five explicit age data records without weakening the normal price guard."""
from datetime import date
import json
from pathlib import Path
import sys
P=Path(__file__).resolve()
sys.path.insert(0,str(P.parents[3]/'scripts/validation/trade_release_gate'))
from check_targeted_trade_fv_delta import load_pair,validate,read_allowlist
def main():
    a,b=map(Path,sys.argv[1:3])
    manifest=read_allowlist(P.parent/'release.json')
    d=date.fromisoformat(manifest['as_of'])
    (old,p0),(new,p1)=load_pair(a,b,d)
    x=p0['verified_non_rb_dob'];y=p1['verified_non_rb_dob'].copy()
    assert set(x)|set(manifest['modelled_players'])==set(y)
    rewritten={}
    allow={'max_fv_relative_change':manifest['absolute_fv_relative_cap'],'players':{}}
    for k,r in manifest['modelled_players'].items():
        assert k not in x
        assert y.pop(k)==[r['id'],r['dob'],r['pos']]
        bday=date.fromisoformat(r['dob'])
        completed=d.year-bday.year-((d.month,d.day)<(bday.month,bday.day))
        assert old[k]['age']==r['model_age'] and new[k]['age']==r['calendar_age']==completed
        assert old[k]['id']==r['id']==new[k]['id']
        assert old[k]['value']==r['exact_static_before'] and new[k]['value']==r['exact_static_after']
        rewritten[k]=new[k]|{'age':old[k]['age']}
        allow['players'][k]={'id':r['id'],'position':r['pos'],'deltas':{'value':[old[k]['value'],new[k]['value']]}}
    assert x==y
    test=validate(old,new|rewritten,p0,p1|{'verified_non_rb_dob':y},allow)
    print(json.dumps(test,indent=2))
if __name__=='__main__':main()
