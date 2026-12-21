"""Apply already-reviewed identity receipts to research inputs, fail closed on conflicts."""
from argparse import ArgumentParser
from pathlib import Path
import json
import pandas as pd
import re

FIELDS=['sleeper_id','gsis_id','pfr_id']
def transform(original,receipts):
    assert original.columns.is_unique
    for k in FIELDS:assert k in original
    admitted=receipts['admitted']
    assert len(admitted)==receipts['recovered']
    for k in FIELDS:assert len({r[k] for r in admitted})==len(admitted)
    accept=[]
    blocked=[]
    for r in admitted:
        i,g,p=[r[k] for k in FIELDS]
        assert re.fullmatch(r'\d+',i) and g and p and len(r['weeks'])>=4 and r['positive_action_match_games']>=3
        old=original[original.sleeper_id.eq(i)]
        collision=(old.gsis_id.dropna().ne(g).any() or old.pfr_id.dropna().ne(p).any()
                   or original.loc[original.gsis_id.eq(g),'sleeper_id'].dropna().ne(i).any()
                   or original.loc[original.pfr_id.eq(p),'sleeper_id'].dropna().ne(i).any())
        if collision:
            blocked.append(i);continue
        accept.append({x:r[x] for x in FIELDS})
    take={r['sleeper_id'] for r in accept}
    # Leave unrelated rows and fields exactly alone. When the official
    # crosswalk now has this same link, it can keep furnishing its own record.
    already=set()
    for q in accept:
        match=original[original.sleeper_id.eq(q['sleeper_id']) & original.gsis_id.eq(q['gsis_id']) & original.pfr_id.eq(q['pfr_id'])]
        if len(match)==1:already.add(q['sleeper_id'])
    new=[r for r in accept if r['sleeper_id'] not in already]
    rem=original[~original.sleeper_id.isin(take-already)]
    return (pd.concat([rem,pd.DataFrame(new)[FIELDS]],ignore_index=True) if new else rem.copy()),blocked

def main():
    p=ArgumentParser()
    for k in ('input','proof','output'):p.add_argument(k,type=Path)
    a=p.parse_args()
    if a.input.resolve()==a.output.resolve():p.error('Output cannot replace the original crosswalk')
    b=pd.read_csv(a.input,dtype=str)
    d=json.loads(a.proof.read_text())
    o,blocked=transform(b,d)
    o.to_csv(a.output,index=False)
    print(json.dumps({'blocked_by_new_identity_conflict':blocked,'rows_before':len(b),'rows_after':len(o)}))
if __name__=='__main__':main()
