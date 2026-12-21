"""Read-only comparison to the Sept. 18 production inputs, not a freshness inference."""
from argparse import ArgumentParser
from pathlib import Path
import json,re
from collections import Counter

def prod(path):
    page=path.read_text()
    body=page.split('const PROD_MULT_DATA = {',1)[1].split('\n};',1)[0]
    out={}
    for m in re.finditer(r"^\s*'([^']+)'\s*:\s*([\d\.]+)\s*,?",body,re.M):
        assert m[1] not in out
        out[m[1]]=float(m[2])
    assert len(out)>600
    return out

def pos(path):
    page=path.read_text();body=page.split('const PLAYER_DB = {',1)[1].split('\n};',1)[0]
    return dict(re.findall(r"^\s*'([^']+)'\s*:\s*\{pos:'([A-Z]+)'",body,re.M))

def main():
    p=ArgumentParser()
    for s in ('september','current','canonical_quotes','current_wr_shadow'):p.add_argument(s,type=Path)
    a=p.parse_args();s,c=map(prod,(a.september,a.current))
    s_pos=pos(a.september);c_pos=pos(a.current)
    import pandas as pd
    healthy=set(pd.read_csv(a.current_wr_shadow,dtype={'id':str}).id)
    raw=json.loads(a.canonical_quotes.read_text())['verified_player_quotes']
    rolls=Counter();dupes=[]
    for r in raw:
        k=r['key'];position=r['pos']
        scopes=[position]+(['healthy_tested_WR'] if r['id'] in healthy else [])
        for n in scopes:
            rolls[(n,'current_exact')]+=1
            # This proves exact current identity, same normalized key and
            # position on both code dates. Never claims Sept. Sleeper custody.
            if k not in s or k not in c or s_pos.get(k)!=position or c_pos.get(k)!=position:continue
            rolls[(n,'canonical_pos_and_input_both_dates')]+=1
            if s[k]==c[k]:rolls[(n,'same_input_both_dates')]+=1
        if r['id'] in ('6794','7569','6819','8676','12492'):
            dupes.append({'id':r['id'],'name':k,'sep18_input':s.get(k),'current_input':c.get(k)})
    print(json.dumps({'scope_difference':'Equal numbers on two code dates do not prove no intermediate change or imply mispricing',
        'by_position':{p:{k:rolls[p,k] for k in ('current_exact','canonical_pos_and_input_both_dates','same_input_both_dates')} for p in sorted({p for p,k in rolls})},
        'specific_cases':dupes},indent=2))
if __name__=='__main__':main()
