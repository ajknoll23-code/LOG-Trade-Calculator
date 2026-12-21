"""Sensitivity: protect dated unavailable players and contradictory market leads."""
from argparse import ArgumentParser
import json
from pathlib import Path
import numpy as np
import pandas as pd
from repricing import reprice,MODES

INELIGIBLE={'IR','OUT','PUP','NFI','NFI-R','NFI-A','RES','DOUBTFUL','SUS','SUSP','SUSPENDED','COV','NA'}

def guard(board,cache,triage,strict=False):
    d=board.copy()
    d['cache_status']=d.id.map(lambda k:(cache.get(k) or {}).get('injury_status'))
    d['cache_roster']=d.id.map(lambda k:(cache.get(k) or {}).get('status'))
    guarded_statuses=INELIGIBLE|({'QUESTIONABLE','Q'} if strict else set())
    short_term=(d.cache_status.astype('string').str.strip().str.upper().isin(guarded_statuses)|
                ~d.cache_roster.astype('string').str.strip().str.upper().eq('ACTIVE').fillna(False))
    ti=triage.set_index('sleeper')
    # Only use a recorded market contradiction as a veto for simulation. Market
    # source values are not inputs, replacements, or independent validation.
    from_market=d.id.map(ti.direction)
    exact=d.id.map(ti.current_fv).eq(d.fv)
    keep_status=ti.status.isin(('Robust review','Opposite production evidence','Same direction; smaller or thinner'))
    eligible=d.id.isin(ti.index[keep_status])
    # A newly paired neighbor can change after an unavailable player is removed.
    # Protect the flagged cases *before* selecting swaps, including future partners.
    d['market_disagrees_with_reprice']=(exact&eligible)&d.id.map(ti.status).eq('Opposite production evidence')
    d['availability_veto']=short_term
    d['protected']=d.protected|d.market_disagrees_with_reprice|short_term
    candidates=[]
    for pos,g in d.groupby('pos'):
        cal=reprice(g)
        g=g.copy()
        g['cap05_guarded_current']=cal.cap05
        g['swap_guarded_current']=cal.adjacent_swap
        candidates.append(g)
    c=pd.concat(candidates).sort_index()
    for m in ('cap05_guarded_current','swap_guarded_current'):
        assert c.loc[c.protected,m].equals(c.loc[c.protected,'fv'])
        assert (c.groupby('pos')[m].sum()==c.groupby('pos').fv.sum()).all()
    return c

def main():
    p=ArgumentParser()
    for k in ('prices','players','triage','output'):p.add_argument(k,type=Path)
    a=p.parse_args()
    b=pd.read_csv(a.prices,dtype={'id':str}); cache=json.loads(a.players.read_text())['players']
    dec=pd.read_csv(a.triage,dtype={'sleeper':str})
    d=guard(b,cache,dec)
    r={}
    for m in ('cap05','cap05_guarded_current','adjacent_swap','swap_guarded_current'):
        ch=d[m].ne(d.fv)
        r[m]={'moved':int(ch.sum()),'gross':int(abs(d[m]-d.fv).sum()),
              'moved_unavailable_in_cache':int((ch&d.availability_veto).sum()),'moved_opposite_dated_market_flag':int((ch&d.market_disagrees_with_reprice).sum())}
    strict=guard(b,cache,dec,strict=True)
    d['swap_guarded_strict_current']=strict.swap_guarded_current
    cols=['id','pos','key',*MODES,'cap05_guarded_current','swap_guarded_current','swap_guarded_strict_current']
    un=d[d.id.notna()&~d.duplicate_id&~d.pos.eq('K')]
    (a.output/'guarded-scenarios.json').write_text(un[cols].to_json(orient='records')+'\n')
    d.to_csv(a.output/'availability-sensitivity.csv',index=False)
    r['strict_questionable_veto']={'moved':int(strict.swap_guarded_current.ne(strict.fv).sum()),
        'gross':int(abs(strict.swap_guarded_current-strict.fv).sum())}
    (a.output/'availability-summary.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))
if __name__=='__main__': main()
