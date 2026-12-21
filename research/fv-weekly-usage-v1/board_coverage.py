"""Account for every executable quote row without fuzzy player identity joins."""
import argparse
from pathlib import Path
from collections import Counter
import json
import numpy as np
import pandas as pd
from score_check import identity

def receipt(q,raw,known,shadow,frozen,weekly):
    assert len(q)==661
    covered=set(frozen.sleeper.astype(str))
    seen_keys={k for k,v in Counter(str(r['id']) for r in q if r['id']).items() if v>1}
    pairs=known.set_index('sleeper_id').gsis_id.to_dict()
    shadow=shadow.set_index('id').pos.to_dict()
    # Diagnostic only: independent public roster bridge for potential future
    # coverage. Unanimous stable IDs required on exact as-of weekly receipts.
    official=weekly.dropna(subset=['sleeper_id','gsis_id','pfr_id']).copy()
    official=official[['sleeper_id','gsis_id','pfr_id']].drop_duplicates()
    official=official.loc[~official.sleeper_id.duplicated(False)&~official.gsis_id.duplicated(False)&~official.pfr_id.duplicated(False)]
    extra=official.set_index('sleeper_id').gsis_id.to_dict()
    out=[]
    for r in q:
        i=r['id'];pos=r['pos']
        if pos=='K':why='Kicker out of model'
        elif not i:why='No exact quote ID'
        elif i in seen_keys:why='Legacy and canonical quote rows share ID'
        elif i in covered:why='Frozen exact match'
        elif i not in pairs:
            why='No independent exact ID bridge'
            if i in extra and extra[i] in shadow and shadow[extra[i]]==pos:
                why='New bridge candidate; requires separate verification'
        elif pairs[i] not in shadow:
            why='Insufficient usable historical or current participation'
        elif shadow[pairs[i]]!=pos:why='NFL and LOG model positions differ'
        else:why='Excluded by another exact comparison guard'
        out.append({'name':r['key'],'position':pos,'quote_id':i or '', 'disposition':why})
    d=pd.DataFrame(out)
    assert int(d.disposition.eq('Frozen exact match').sum())==527
    return d

def main():
    p=argparse.ArgumentParser()
    for k in ('inputs','quotes','cache','forecast','frozen'):
        p.add_argument(k,type=Path)
    p.add_argument('--out',type=Path,default=Path('coverage-receipt.json'));a=p.parse_args()
    q=json.loads(a.quotes.read_text());cache=json.loads(a.cache.read_text())['players']
    assert '13338' in cache and cache['13338']['full_name']=='Kevin Coleman Jr.'
    wk=pd.read_csv(a.inputs/'rosters'/'2026.csv.gz',dtype={'sleeper_id':str,'gsis_id':str,'pfr_id':str},low_memory=False)
    wk=wk[wk.season.eq(2026)&wk.game_type.eq('REG')&wk.week.le(14)]
    wk['sleeper_id']=wk.sleeper_id.str.replace(r'\.0$','',regex=True)
    result=receipt(q,cache,identity(a.inputs),pd.read_csv(a.forecast),pd.read_csv(a.frozen,dtype={'sleeper':str}),wk)
    counts=result.disposition.value_counts()
    print(counts.to_string())
    print(result.groupby(['position','disposition']).size().unstack(fill_value=0).to_string())
    result['quoted_id_conflict_group']=result.quote_id.eq('13338')
    a.out.write_text(json.dumps({'counts':counts.to_dict(),'by_position':json.loads(result.groupby(['position','disposition']).size().rename('n').reset_index().to_json(orient='records')),
       'potential_new_bridge':result[result.disposition.eq('New bridge candidate; requires separate verification')].name.tolist()},indent=2)+'\n')
if __name__=='__main__':main()
