"""Freeze and later grade which nearby dynasty players actually outscore each other."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json
import numpy as np,pandas as pd,sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from forward_grade_two import season_scores

SCOPES=('adjacent_swap','swap_guarded_current','swap_guarded_strict_current')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def frozen_pairs(b,policy):
    rows=[]
    for p,g in b.groupby('pos'):
        x=g[g[policy].ne(g.baseline)]
        for up in x[x[policy].gt(x.baseline)].itertuples():
            q=x[x.baseline.eq(getattr(up,policy))&x[policy].eq(up.baseline)]
            if len(q)!=1:raise ValueError('not an exact disjoint price exchange')
            down=next(q.itertuples())
            if pd.isna(up.gsis) or pd.isna(down.gsis) or pd.isna(up.id) or pd.isna(down.id) or up.id==down.id or up.gsis==down.gsis:
                raise ValueError('ambiguous forward player')
            rows.append({'pos':p,'promoted_sleeper_id':up.id,'demoted_sleeper_id':down.id,
                         'promoted_gsis':up.gsis,'demoted_gsis':down.gsis})
    assert len({z for r in rows for z in (r['promoted_sleeper_id'],r['demoted_sleeper_id'])})==2*len(rows)
    return sorted(rows,key=lambda r:(r['pos'],r['promoted_sleeper_id'],r['demoted_sleeper_id']))

def freeze(a):
    input_frame=pd.read_csv(a.board,dtype={'id':str})
    edition=datetime.fromisoformat(a.frozen_at)
    if edition.tzinfo is None or edition.year!=2026:raise ValueError('expected the pinned 2026 pre-outcome edition')
    d={'schema_version':1,'status':'frozen_research_only_no_quote_writes','season_origin':2026,'week_input':14,
       'frozen_at':edition.astimezone(timezone.utc).isoformat(),'target_years':[2027,2028],'year2_weight':.65,
       'prices_included':False,'review_board_sha256':digest(a.board),'scoring_kept_sha256':digest(a.scoring),
       'method':'Exact same-position adjacent price exchanges, ranked by 2027 plus 0.65 times 2028 LOG-scored points.',
       'policies':{m:frozen_pairs(input_frame,m) for m in SCOPES}}
    with a.output.open('x') as h: h.write(json.dumps(d,indent=2)+'\n')
    print({m:len(v) for m,v in d['policies'].items()})

def identity(policies):
    obs={}
    inv={}
    for m,l in policies.items():
        used=set()
        for r in l:
            for a in ('promoted','demoted'):
                sid=r[a+'_sleeper_id']; gsis=r[a+'_gsis']
                if not sid.isdigit() or gsis in used or r['pos'] not in ('QB','RB','WR','TE','DL','LB','DB'):
                    raise ValueError('invalid or repeated pair key')
                used.add(gsis)
                if sid in obs and obs[sid]!=gsis:raise ValueError('duplicate exact player identity')
                if gsis in inv and inv[gsis]!=sid:raise ValueError('mismatched mapped identity')
                obs[sid]=gsis
                inv[gsis]=sid
    return pd.DataFrame(sorted(obs.items()),columns=['sleeper','id'])

def outcomes(f,receipts,discount):
    gaps={}
    conflict=set.union(*(s[1] for s in receipts))
    full={}
    for name,items in f['policies'].items():
        r={}
        for key in ('all','offense','idp','QB','RB','WR','TE','DL','LB','DB'):
            repriced_up_for_real=Counter()
            for z in items:
                p=z['pos']
                if key!='all' and key!=p and not (key=='offense' and p in ('QB','WR','RB','TE')) and not (key=='idp' and p in ('DL','LB','DB')):
                    continue
                u,v=z['promoted_gsis'],z['demoted_gsis']
                if u in conflict or v in conflict:
                    repriced_up_for_real['excluded_source_conflict']+=1;continue
                pts=lambda i:sum(j[0].get(i,0.)*w for j,w in zip(receipts,discount,strict=True))
                gap=pts(u)-pts(v)
                result='new_order_better' if gap>.011 else 'prior_order_better' if gap<-.011 else 'outcome_tied'
                repriced_up_for_real[result]+=1
                if key=='all':gaps.setdefault(name,[]).append(gap)
            r[key]={k:repriced_up_for_real[k] for k in ('new_order_better','prior_order_better','outcome_tied','excluded_source_conflict')}
        full[name]=r
    return full

def grade(a):
    if digest(a.manifest)!=a.frozen_sha256:raise ValueError('input must match archived pre-outcome manifest SHA-256')
    f=json.loads(a.manifest.read_text())
    stamp=datetime.fromisoformat(f['frozen_at'])
    if stamp.tzinfo is None or stamp.year!=2026 or f['target_years']!=[2027,2028] or f['year2_weight']!=.65 or f['status']!='frozen_research_only_no_quote_writes':
        raise ValueError('frozen edition, direction, or target changed')
    if digest(a.scoring)!=f['scoring_kept_sha256']:raise ValueError('wrong scoring context')
    if sorted(f['policies'])!=sorted(SCOPES):raise ValueError('wrong prespecified policies')
    p=identity(f['policies'])
    cfg=json.loads(a.scoring.read_text())['scoring_settings']
    day=pd.read_csv(a.schedule,low_memory=False)
    years=[2027] if a.year_one_only else [2027,2028]
    receipts=[season_scores(p,day,cfg,a.raw,pd.read_csv(a.nflverse/f'stats-{y}.csv',low_memory=False),y) for y in years]
    result={'status':'football_outcome_only_not_trade_prices','years':years,'input_sha256':a.frozen_sha256,
            'target': 'First-season component only' if a.year_one_only else '2027 points plus 0.65 times 2028 points',
            'tiers':outcomes(f,receipts,[1.] if a.year_one_only else [1.,.65]),
            'source_hashes':{str(y):r[2] for y,r in zip(years,receipts,strict=True)}}
    with a.output.open('x') as h:h.write(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    root=ArgumentParser()
    sub=root.add_subparsers(dest='action',required=True)
    pa=sub.add_parser('freeze')
    for k in ('board','scoring','output'):pa.add_argument(k,type=Path)
    pa.add_argument('--frozen-at',required=True)
    pa=sub.add_parser('grade')
    for k in ('manifest','scoring','schedule','raw','nflverse','output'):pa.add_argument(k,type=Path)
    pa.add_argument('--frozen-sha256',required=True)
    pa.add_argument('--year-one-only',action='store_true')
    a=root.parse_args()
    (freeze if a.action=='freeze' else grade)(a)
