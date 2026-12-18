#!/usr/bin/env python3
"""Build a display-only release-lineage table for the public Trade Calculator."""
import argparse
import json
from pathlib import Path
import re
import snapshot_values

ROOT=Path(__file__).resolve().parents[2]
HTML=ROOT/'index.html'
RELEASE=ROOT/'model'/'releases'
START='/* TRADE_FV_EVIDENCE_V1_GENERATED_BEGIN */'
END='/* TRADE_FV_EVIDENCE_V1_GENERATED_END */'
LEGACY='cal15-idp-2026-horizon-bounded-v1'
LATE='cal27-log-2026-week14-targeted-production-v1'
ROLE='cal28-log-qb-role-followthrough-2026-w15-v1'
VETERANS='cal31-log-2026-week14-veteran-production-v1'
FOLLOW_UP='cal30-log-2026-week14-supporting-production-v1'
ESTABLISHED='cal32-log-2026-week14-incumbent-retention-v1'
def rel(key):return json.loads((RELEASE/key/'release.json').read_text(encoding='utf-8'))

def catalog(text):
    config=snapshot_values.load_from_html(HTML)
    match=re.search(r'const PACKAGE_UI_SLEEPER_IDS = Object\.freeze\((\{[^\n]+\})\);',text)
    if not match:raise ValueError('Stable player ID table not found')
    id_map=json.loads(match[1])
    result={}
    def add(name,id_,pos,raw,kind):
        if id_map.get(name)!=id_ or not re.fullmatch(r'[1-9][0-9]{0,11}',id_):return False
        if name not in config['player_db'] or config['player_db'][name]['pos']!=pos:return False
        if config['prod_mult'].get(name)!=raw:return False
        result[name]=[id_,pos,raw,kind]
        return True
    for row in rel(LEGACY)['changed_rows']:
        name=row['player'];entry=config['player_db'].get(name)
        if entry and entry['pos'] in {'DL','LB','DB'} and name in id_map:
            add(name,id_map[name],entry['pos'],row['new_raw'],'w6')
    for name,row in rel(LATE)['players'].items():
        add(name,row['id'],row['pos'],row['deployed_raw'],'w14')
    for name,row in rel(FOLLOW_UP)['players'].items():
        add(name,row['id'],row['pos'],row['deployed_raw'],'w14_followup')
    for name,row in rel(VETERANS)['players'].items():
        add(name,row['id'],row['pos'],row['deployed_raw'],'w14_veterans')
    for name,row in rel(ESTABLISHED)['players'].items():
        kind={'production':'w14_incumbent','availability':'w15_unavailable'}[row['mode']]
        add(name,row['id'],row['pos'],row['deployed_raw'],kind)
    row=rel(ROLE)['cases']['daniel jones']
    add('daniel jones',row['id'],row['position'],row['recommended_raw'],'w15_role')
    return result

def render(text,rows):
    if text.count(START)!=1 or text.count(END)!=1:raise ValueError('Ambiguous evidence markers')
    a=text.index(START)+len(START)
    b=text.index(END,a)
    return text[:a]+'\nconst TRADE_FV_EVIDENCE_V1 = Object.freeze('+json.dumps(rows,sort_keys=True,separators=(',',':'))+');\n'+text[b:]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true');mode.add_argument('--write',action='store_true')
    args=p.parse_args()
    old=HTML.read_text(encoding='utf-8');rows=catalog(old);new=render(old,rows)
    if args.check and old!=new:raise SystemExit('Trade FV evidence catalog needs refresh')
    if args.write and old!=new:HTML.write_text(new,encoding='utf-8')
    print(f'Trade FV evidence catalog: {len(rows)} identity-and-raw-matched entries.')
if __name__=='__main__':main()
