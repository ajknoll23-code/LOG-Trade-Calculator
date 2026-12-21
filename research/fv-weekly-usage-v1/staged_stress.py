"""Additional stage sizes for synthetic verdict replay. Hypothetical, not a release."""
import argparse
from pathlib import Path
import json
import math
import pandas as pd

def main():
    cli=argparse.ArgumentParser();cli.add_argument('base_scenarios',type=Path);cli.add_argument('triage',type=Path)
    cli.add_argument('out',type=Path);a=cli.parse_args()
    rows=json.loads(a.base_scenarios.read_text())
    t=pd.read_csv(a.triage,dtype={'sleeper':str})
    shortlist=set(t.loc[t.status.eq('Robust review'),'sleeper'])
    for r in rows:
        z=r['baseline'];d=r['guarded']-z
        small=math.floor(min(.02*z,150.,abs(d)))
        moderate=math.floor(min(.05*z,250.,abs(d)))
        sign=1 if d>=0 else -1
        r['all_2pct']=z+sign*small
        r['all_5pct']=z+sign*moderate
        r['shortlist_2pct']=z+sign*small if r['id'] in shortlist else z
        r['shortlist_5pct']=z+sign*moderate if r['id'] in shortlist else z
        r['one_candidate_2pct']=z+sign*small if r['id']=='8183' else z
        assert abs(r['all_2pct']-z)<=.02*z and abs(r['all_5pct']-z)<=.05*z
    a.out.write_text(json.dumps(rows,separators=(',',':'))+'\n')
if __name__=='__main__':main()
