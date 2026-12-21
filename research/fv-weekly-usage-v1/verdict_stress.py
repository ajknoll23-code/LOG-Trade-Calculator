"""Generate in-memory scenario inputs; never outputs hypothetical player prices to a repo."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
import pandas as pd

def bounds(g):
    current=g.published_fv.to_numpy()
    base=g.published_fv.rank(method='average',pct=True).to_numpy()
    stage=g.two_stage_two_year.rank(method='average',pct=True).to_numpy()
    scoring=g.weekly_two_year.rank(method='average',pct=True).to_numpy()
    stage2=g.two_stage_second_year.rank(method='average',pct=True).to_numpy()
    pins=g.owner_pin.to_numpy()
    mapping=np.unique(np.column_stack([base,current]),axis=0)
    signal=stage-base
    high=base+signal/2
    loose=np.rint(np.interp(high,mapping[:,0],mapping[:,1]))
    agree=(~pins)&(abs(signal)>=.10)&(abs(scoring-base)>=.10)&(np.sign(signal)==np.sign(scoring-base))&(np.sign(signal)==np.sign(stage2-base))
    cut=np.minimum(.08*current,400.)
    diff=np.clip((loose-current)/2,-cut,cut)
    bounded=np.where(agree,current+np.sign(diff)*np.floor(abs(diff)),current)
    assert np.all(bounded[pins]==current[pins])
    return {i:{'uncapped':float(v),'guarded':float(w)} for i,v,w in zip(g.sleeper,loose,bounded,strict=True)}

def main():
    cli=argparse.ArgumentParser();cli.add_argument('board',type=Path);cli.add_argument('quote',type=Path);cli.add_argument('output',type=Path)
    a=cli.parse_args()
    b=pd.read_csv(a.board,dtype={'sleeper':str})
    q=json.loads(a.quote.read_text())
    assert len(q)==661
    strong={}
    for p,g in b.groupby('pos'):
        strong.update(bounds(g))
    rows=[];seen=set()
    duplicate={k for k,n in Counter(z['id'] for z in q if z['id']).items() if n>1}
    for z in q:
        k=z['id']
        if not k or k in duplicate:continue
        assert k not in seen
        seen.add(k)
        if z['pos'] not in ('QB','RB','WR','TE','LB','DL','DB'):continue
        values=strong.get(k,dict(uncapped=z['fv'],guarded=z['fv']))
        rows.append({'id':k,'pos':z['pos'],'key':z['key'],'baseline':z['fv'],**values})
    a.output.write_text(json.dumps(rows,separators=(',',':'))+'\n')
if __name__=='__main__':main()
