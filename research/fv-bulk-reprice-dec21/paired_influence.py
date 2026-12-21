"""Dependence and influential-player check for the original 2026 swap replay."""
from collections import Counter,defaultdict
from argparse import ArgumentParser
from pathlib import Path
import json,itertools
import numpy as np,pandas as pd
from evaluate import WINDOWS

def pair_rows(board):
    out=[]
    mode='adjacent_swap'
    for (week,pos),g in board[board.window.isin(WINDOWS)].groupby(['window','pos']):
        changes=g[g[mode].ne(g.fv)]
        for a in changes[changes[mode].gt(changes.fv)].itertuples():
            cand=changes[changes.fv.eq(getattr(a,mode))&changes[mode].eq(a.fv)]
            assert len(cand)==1
            b=next(cand.itertuples())
            zz=a.target-b.target
            out.append({'week':int(week),'pos':pos,'winner_code': 1 if zz>.011 else -1 if zz<-.011 else 0,
                        'a':a.id,'b':b.id,'observed':a.actual_outcome_receipt>0 and b.actual_outcome_receipt>0,
                        'cluster_key':'/'.join(sorted((a.id,b.id)))})
    return pd.DataFrame(out)

def measure(g):
    v=g.winner_code
    c={'win':int(v.gt(0).sum()),'loss':int(v.lt(0).sum()),'ties':int(v.eq(0).sum())}
    c['win_share_non_tied']=c['win']/(c['win']+c['loss']) if c['win']+c['loss'] else None
    return c

def runs(path):
    b=pd.read_csv(path,dtype={'id':str})
    x=pair_rows(b)
    a=measure(x)
    ids=set(x.a)|set(x.b)
    omit={k:measure(x[~x.a.eq(k)&~x.b.eq(k)])['win_share_non_tied'] for k in ids}
    weeks={k:measure(x[~x.week.eq(k)]) for k in WINDOWS}
    before=x.sort_values('week').drop_duplicates('cluster_key',keep='first')
    last=x.sort_values('week').drop_duplicates('cluster_key',keep='last')
    windows={k:measure(g) for k,g in x.groupby('week')}
    measures=[]
    for draws in itertools.product(WINDOWS,repeat=len(WINDOWS)):
        wins=sum(windows[k]['win'] for k in draws)
        loss=sum(windows[k]['loss'] for k in draws)
        measures.append(wins/(wins+loss))
    docs={'status':'descriptive_dependence_sensitivity_not_independent_trial',
          'all':a,'exact_raw_outcome_rows_for_both':measure(x[x.observed]),
          'first_appearance_of_pair':measure(before),'last_appearance_of_pair':measure(last),
          'distinct_players':len(ids),'distinct_pairs':int(x.cluster_key.nunique()),
          'leave_one_player_out_range':[min(omit.values()),max(omit.values())],
          'leave_one_block_out':weeks,
          'four_whole_block_resampling_descriptive_range':np.quantile(measures,[.025,.975]).tolist(),
          'note':'Blocks are nonoverlapping for short scoring outcomes but players recur. No statistical significance claim is made. Remove-one-player and pair deduplication are diagnostics only.'}
    assert a['win']==184 and a['loss']==78, a
    return docs
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('results',type=Path);s=p.parse_args()
    d=runs(s.results/'archive-paired-rows.csv')
    (s.results/'paired-influence-results.json').write_text(json.dumps(d,indent=2)+'\n')
    print(json.dumps(d,indent=2))
