"""Single outside IDP market, exact IDs and dates; no provider values are republished."""
from argparse import ArgumentParser
from collections import Counter
from datetime import date,datetime,timedelta
from pathlib import Path
import json
import pandas as pd
from evaluate import sha

ROLES=('DL','LB','DB')
MODE='swap_guarded_strict_current'
PARAMS={'format':'sf_dynasty','idp':'std','idpScoring':'balanced','passTd':'4pt','tep':'std'}

def vendor(path,want):
    r=json.loads(path.read_text())
    for k,v in PARAMS.items():
        if r.get(k)!=v:raise ValueError(f'inconsistent API format {k}={r.get(k)}')
    stamp=r['asOf'] if want else r.get('idpAsOf',r['asOf'])
    when=date.fromisoformat(stamp[:10])
    if want and not 0<=(want-when).days<=7:raise ValueError('late or stale market rank snapshot')
    d=pd.DataFrame(r['rankings'])
    d['id']=d.id.astype(str)
    e=d[d.position.isin(ROLES)&~d.id.duplicated(False)&d.positionRank.notna()]
    return e.set_index('id'),stamp

def pairs(data,mode,sg):
    n=Counter()
    for pos,g in data[data.pos.isin(ROLES)].groupby('pos'):
        r=Counter()
        candidate=g[g[mode].ne(g.fv)]
        for x in candidate[candidate[mode].gt(candidate.fv)].itertuples():
            c=candidate[candidate.fv.eq(getattr(x,mode))&candidate[mode].eq(x.fv)]
            assert len(c)==1
            y=next(c.itertuples())
            if x.id not in sg.index or y.id not in sg.index or sg.loc[x.id,'position']!=pos or sg.loc[y.id,'position']!=pos:
                r['missing_match_or_position']+=1;continue
            a,b=sg.loc[x.id,'positionRank'],sg.loc[y.id,'positionRank']
            r['favored_preview']+=int(a<b)
            r['favored_current_price_order']+=int(a>b)
            r['outside_rank_tied']+=int(a==b)
            if hasattr(x,'target'):
                r['forecast_side_outscored']+=int(x.target>y.target+.011)
                r['old_quote_side_outscored']+=int(y.target>x.target+.011)
                r['points_tied']+=int(abs(x.target-y.target)<=.011)
        n.update(r)
        yield pos,dict(r)
    yield 'all_idp',dict(n)

def main():
    a=ArgumentParser()
    a.add_argument('results',type=Path);a.add_argument('external',type=Path)
    p=a.parse_args()
    dirs=p.results
    d=pd.read_csv(dirs/'availability-sensitivity.csv',dtype={'id':str})
    archive=pd.read_csv(dirs/'archive-paired-rows.csv',dtype={'id':str})
    origins=json.loads((dirs/'archive-board-selection.json').read_text())
    stages={}
    for origin in origins:
        if not origin.get('disjoint_primary'):continue
        w=origin['week']
        cutoff=datetime.fromisoformat(origin['timestamp']).date()-timedelta(days=1)
        f=p.external/f'{w}.json'; s,stamp=vendor(f,cutoff)
        stages[w]={'data_as_of':stamp,'input_sha256':sha(f),'pairs':dict(pairs(archive[archive.window.eq(w)],'adjacent_swap',s))}
    old=p.external/'current.json'
    s,stamp=vendor(old,None)
    out={'status':'one_external_market_cross_check_only','source_url':'https://statsguyfantasy.com/developers/docs','parameters':PARAMS,
         'current_conservative_pairs':{'data_as_of':stamp,'input_sha256':sha(old),'by_position':dict(pairs(d,MODE,s))},
         'dated_2026_nonoverlapping_windows':stages,
         'source_scope':'8 LOG IDP starters map to documented standard depth. Combined scoring ratio is 11.67, within balanced tier. Broad depth and scoring style are not exact LOG rules. The provider has historic values but current player metadata.',
         'release_claim':'No copied prices, no evidence of an exact price scale, not independent replicated LOG outcomes.'}
    (dirs/'matched-idp-market-summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
