#!/usr/bin/env python3
"""Fail closed if a targeted Trade Desk release has unapproved static FV drift."""
from __future__ import annotations
import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import snapshot_values as sv

ID_RE=re.compile(r'[1-9][0-9]{0,11}')
KEY_RE=re.compile(r"[a-z0-9é' ]{1,80}")
def fail(reason):raise ValueError(reason)

def owner_controls(html):
    out={}
    for contract in ('CAL26_FV_OWNER_ANCHORS','QA21_OWNER_APPROVED_QB_ROSTER_FV'):
        if f'const {contract} = {{' in html:
            out[contract]=sv.parse_simple_numeric_object(sv.extract_object_body(html,contract))
    return out

def as_number(v):
    if isinstance(v,bool) or not isinstance(v,(str,int,float)):
        fail(f'Not a valid decimal: {v!r}')
    try:x=Decimal(str(v))
    except InvalidOperation:fail(f'Not a valid decimal: {v!r}')
    if not x.is_finite():fail('Non-finite decimal')
    return x

def load_pair(before_file,after_file,asof):
    results=[]
    fn=sv.fractional_age_from_birth_date
    def pinned(birth,fallback,as_of=None):
        return fn(birth,fallback,as_of if as_of is not None else asof)
    with patch.object(sv,'fractional_age_from_birth_date',pinned):
        for f in (before_file,after_file):
            html=f.read_text(encoding='utf-8')
            cfg=sv.load_from_html(f)
            ids=re.search(r'const PACKAGE_UI_SLEEPER_IDS = Object\.freeze\((\{[^\n]+\})\);',html)
            if not ids:fail('Missing stable ID map')
            id_map=json.loads(ids[1])
            body=sv.extract_object_body(html,'PLAYER_DB')
            definitions=dict(re.findall(r"'([^']+)'\s*:\s*\{(\s*pos:'[A-Z]+'\s*,[^{}]*)\}",body))
            team_lookup=sv.parse_simple_string_object(sv.extract_object_body(html,'PLAYER_TEAM'))
            values=sv.compute_all_values(cfg)
            if len(definitions)!=len(values) or any(k not in definitions for k in values):
                fail('Could not parse every canonical player definition')
            def team_for(key):
                text=definitions[key]
                if not re.search(r"\bteam\s*:",text):return None
                token=re.search(r"\bteam\s*:\s*('([^']*)'|null)",text)
                if token:return token[2] if token[1]!='null' else None
                fail(f'Unrecognized team field for {key}')
            rows={k:v|{'id':id_map.get(k),'raw':cfg['prod_mult'].get(k),'team':team_for(k),
                       'fallback_team':team_lookup.get(k)} for k,v in values.items()}
            # Keep a whitelist of the model-wide controls pertinent here, not just its outputs.
            protected={k:cfg[k] for k in ('position_weight','role_mult','age_curve','cal22_keys','no_real_history',
                                        'rb_birth_date_data','verified_non_rb_dob','non_rb_fv_as_of',
                                        'qb_post_peak_floor','lb_post_peak_decay_power')}
            protected['owner_controls']=owner_controls(html)
            protected['stable_id_registry']=id_map
            protected['unpriced_raw_lineage']={k:v for k,v in cfg['prod_mult'].items() if k not in values}
            protected['other_team_keys']={k:v for k,v in team_lookup.items() if k not in values}
            for obj in ('PICK_BASE','YEAR_DISCOUNT'):
                protected[obj]=sv.extract_object_body(html,obj)
            results.append((rows,protected))
    return results

FIELDS=('value','raw','role','team','fallback_team')
def validate(before,after,protected_before,protected_after,allow):
    if protected_before!=protected_after:fail('A protected valuation control or owner anchor changed')
    if before.keys()!=after.keys():fail('A canonical player row appeared or disappeared')
    if set(allow)!={'max_fv_relative_change','players'}:fail('Allowlist must contain only its declared policy fields')
    cap=as_number(allow['max_fv_relative_change'])
    if not 0<cap<=Decimal('0.35'):fail('The relative price cap must be in (0,0.35]')
    approved=allow['players']
    if not isinstance(approved,dict):fail('Players allowlist must be a map')
    if any(not KEY_RE.fullmatch(k) for k in approved):fail('Unexpected canonical player key')
    owner={k for d in protected_before.get('owner_controls',{}).values() for k in d}
    if owner & approved.keys():fail('A previously approved owner anchor was named in this scoped file')
    if not approved.keys()<=before.keys():fail('Unknown player named in the allowlist')
    changed={}
    for key in before:
        a=before[key];b=after[key]
        if any(a[k]!=b[k] for k in ('pos','age','id')):
            fail(f'An age, eligible position or stable ID changed on {key}')
        actual={k:[a[k],b[k]] for k in FIELDS if a[k]!=b[k]}
        if not actual:
            if key in approved:fail(f'Approved change did not occur: {key}')
            continue
        wanted=approved.get(key)
        if not isinstance(wanted,dict) or set(wanted)!={'id','position','deltas'}:
            fail(f'Unexpected change on {key}')
        if wanted['id']!=a['id'] or not isinstance(a['id'],str) or not ID_RE.fullmatch(a['id']) or a['pos']!=wanted['position']:
            fail(f'Stable identity proof mismatch: {key}')
        if sum(x['id']==a['id'] for x in before.values())!=1:
            fail(f'Stable ID is not unique in the canonical scope: {key}')
        expect=wanted['deltas']
        if not isinstance(expect,dict) or actual.keys()!=expect.keys():
            fail(f'Unexpected kind of change on {key}')
        for field,pair in actual.items():
            allowed=expect[field]
            if not isinstance(allowed,list) or len(allowed)!=2:fail(f'Bad allowlist pair on {key}')
            if field in {'value','raw'}:
                if any((x is None)!=(y is None) or (x is not None and as_number(x)!=as_number(y)) for x,y in zip(pair,allowed)):
                    fail(f'Numerical change disagrees with release allowlist for {key}.{field}')
            elif pair!=allowed:fail(f'Text change disagrees with release allowlist for {key}.{field}')
        if 'value' in actual:
            x,y=map(as_number,actual['value'])
            if x<=0 or y<=0 or abs(y-x)/x>cap:
                fail(f'Price change exceeds the release cap for {key}')
        changed[key]={'id':a['id'],'position':a['pos'],'deltas':actual}
    return {'status':'PASS','canonical_rows':len(after),'changes':len(changed),'players':changed}

def read_allowlist(path):
    def no_duplicates(pairs):
        out={}
        for k,v in pairs:
            if k in out:fail(f'Duplicate key in release allowlist: {k}')
            out[k]=v
        return out
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=no_duplicates)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('base-html','candidate-html','allowlist'):p.add_argument('--'+k,required=True,type=Path)
    p.add_argument('--as-of',required=True,type=date.fromisoformat)
    args=p.parse_args()
    try:
        (before,p0),(after,p1)=load_pair(args.base_html,args.candidate_html,args.as_of)
        a=read_allowlist(args.allowlist)
        print(json.dumps(validate(before,after,p0,p1,a),indent=2))
    except (ValueError,KeyError,AssertionError,TypeError,OSError) as e:
        print(json.dumps({'status':'FAIL','reason':str(e)}))
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
