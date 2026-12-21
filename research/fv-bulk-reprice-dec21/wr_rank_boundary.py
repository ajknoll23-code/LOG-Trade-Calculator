"""How much rank replacement would the Jefferson/Collins disagreement require?"""
import argparse,json
from fractions import Fraction
from pathlib import Path
import numpy as np,pandas as pd

def run(d,up,down):
    d=d.copy().reset_index(drop=True)
    assert len(d[d.id.eq(up)])==len(d[d.id.eq(down)])==1
    a,b=(int(d.index[d.id.eq(k)][0]) for k in (up,down))
    v=d.baseline.to_numpy(dtype=int)
    baseline=d.baseline.rank(method='average',pct=True).to_numpy()
    refreshed=((d.weekly.rank(pct=True)+d.stage.rank(pct=True))/2).to_numpy()
    begin=baseline[b]-baseline[a];end=refreshed[a]-refreshed[b]
    assert begin>0 and end>0
    index_fraction=begin/(begin+end)
    first=None; checks=[]
    for n in range(1001):
        x=n/1000.
        r=(1-x)*baseline+x*refreshed
        order=np.lexsort((d.id.to_numpy(),v,r))
        q=v.copy()
        q[order]=np.sort(v)
        assert np.array_equal(np.sort(q),np.sort(v))
        case={'blend':x,'up_quote':int(q[a]),'down_quote':int(q[b]),'max_move':int(np.abs(q-v).max()),
              'moved_players':int(np.count_nonzero(q!=v)),'moves_over_500':int(np.count_nonzero(np.abs(q-v)>500))}
        if n in (0,250,500,600,700,750,800,900,1000):checks.append(case)
        if q[a]>q[b] and first is None:first=case
    peq=Fraction(int(v[b]-v[a]),int(v[a]+v[b]))
    return {'canonical':{str(up):int(v[a]),str(down):int(v[b])},
            'min_equal_bilateral_percentage_for_a_tie':float(peq)*100.,
            'rank_weight_first_crossing_symbolic':index_fraction,
            'scenario_moves_at_first_strict_inversion':first,'path':checks}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);cli=ap.parse_args()
    print(json.dumps(run(pd.read_csv(cli.data,dtype={'id':str}),'6794','7569'),indent=2))
if __name__=='__main__':main()
