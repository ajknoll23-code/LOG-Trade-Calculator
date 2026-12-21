"""Freeze one exact-ID, no-price-change comparison to the executable LOG board."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

def exact_pairs(shadow, identity, players, quotes):
    pairs=identity[['gsis_id','pfr_id','sleeper_id','position']].rename(
        columns={'gsis_id':'id','sleeper_id':'sleeper','position':'pos'}).dropna().drop_duplicates()
    pairs['pos']=pairs.pos.replace({'DE':'DL','DT':'DL','NT':'DL','CB':'DB','S':'DB','SAF':'DB','FS':'DB','SS':'DB'})
    pairs=pairs.drop_duplicates()
    pairs=pairs[~pairs.id.duplicated(False)&~pairs.sleeper.duplicated(False)]
    pairs=pairs.merge(players[['gsis_id','pfr_id']].rename(columns={'gsis_id':'id'}).dropna().drop_duplicates(),
        on=['id','pfr_id'],validate='one_to_one')
    q=quotes.rename(columns={'id':'sleeper','key':'player','fv':'published_fv'}).dropna(subset=['sleeper'])
    q=q[~q.sleeper.duplicated(False)]
    linked=shadow.merge(pairs,on=['id','pos'],validate='one_to_one').merge(
        q,on=['sleeper','pos'],validate='one_to_one')
    for m in ('published_fv','scoring','usage'):
        linked[m+'_pct']=linked.groupby('pos')[m].rank(pct=True)
    linked['fixed_half_fv_half_scoring_pct']=(linked.published_fv_pct+linked.scoring_pct)*.5
    return linked.sort_values(['pos','sleeper']).drop(columns=['pfr_id','anchor'])

def main():
    ap=argparse.ArgumentParser()
    for name in ('shadow','identity','players','quotes','out'):
        ap.add_argument(name,type=Path)
    a=ap.parse_args()
    q=pd.read_json(a.quotes, dtype={'id':'string'})
    x=exact_pairs(pd.read_csv(a.shadow),pd.read_csv(a.identity,dtype=str,low_memory=False),
                 pd.read_csv(a.players,dtype=str,low_memory=False),q)
    assert 200<=len(x)<=len(q)
    x.to_csv(a.out,index=False,float_format='%.6f')
    summary={'matched':len(x),'quotes':len(q),'positions':x.pos.value_counts().sort_index().to_dict(),
             'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                       (a.shadow,a.identity,a.players,a.quotes,a.out)}}
    print(json.dumps(summary,indent=2))
if __name__=='__main__':
    main()
