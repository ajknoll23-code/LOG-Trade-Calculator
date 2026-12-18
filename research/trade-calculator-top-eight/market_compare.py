#!/usr/bin/env python3
"""Read-only LOG trade-value audit. Do not serialize providers' full raw boards as output."""
from collections import defaultdict, Counter
from pathlib import Path
from statistics import median, mean
import csv, json, sys, math, re
from datetime import datetime, timezone

BASE=Path('.')
SCOPE={'QB','RB','WR','TE','DL','LB','DB'}
OFF={'QB','RB','WR','TE'}

def read(path):
    return json.loads(Path(path).read_text())
def num_id(v):
    v=str(v or '')
    return v if re.fullmatch(r'[0-9]{1,12}',v) and v!='0' else None
def row(r,name,pos,val,rank,url=None):
    if not num_id(r) or pos not in SCOPE or not isinstance(val,(float,int)) or not math.isfinite(val) or val<=0:
        return None
    if not isinstance(rank,int):
        m=re.fullmatch(r'#?(\d+)(?:\s+[A-Z]+)?',str(rank))
        rank=int(m.group(1)) if m else None
    return dict(id=num_id(r),name=name,position=pos,market=val,market_rank=rank,url=url)
def unique(rows):
    d={};bad=set()
    for r in rows:
        if r is None:continue
        k=r['id']
        if k in d:bad.add(k)
        d[k]=r
    return {k:v for k,v in d.items() if k not in bad},bad
def from_stats(path):
    x=read(path)
    if any(x.get(k)!=v for k,v in [('format','sf_dynasty'),('tep','std'),('passTd','4pt'),('idp','std'),('idpScoring','balanced')]):
        raise ValueError('unexpected Stats Guy bucket '+str(path))
    return unique(row(x['id'],x['name'],x['position'],x['value'],x['positionRank'],x.get('url')) for x in x['rankings'])
def from_fc(path):
    return unique(row(x['player'].get('sleeperId'),x['player']['name'],x['player']['position'],x['value'],x.get('positionRank')) for x in read(path) if x['player']['position'] in OFF)
def from_dealer(paths):
    docs=[read(p) for p in paths]
    if any(len(d['rows'])!=50 or str(d.get('format')).lower()!='superflex' for d in docs):raise ValueError('incomplete Dealer preview')
    return unique(row(x['id'],x['name'],x['position'],x['value'],x['position_rank']) for d in docs for x in d['rows'])
def ranks(rows, field):
    pairs=sorted(((x[field],x['id']) for x in rows),reverse=True)
    ranks={};i=0
    while i<len(pairs):
        j=i+1
        while j<len(pairs) and pairs[j][0]==pairs[i][0]:j+=1
        for _,r in pairs[i:j]:ranks[r]=(i+1+j)/2
        i=j
    return ranks
def by_pos(rows):
    d=defaultdict(list)
    for x in rows:d[x['position']].append(x)
    return d
def qrank(r,n):return (r-1)/max(1,n-1)
def scope_map(source):
    provisional,bad=unique([x for x in source if num_id(x['id']) and x['position'] in SCOPE and x['rostered']])
    return provisional,bad
def compare(src, bench, candidate='fv', cutoff=8):
    matched=[];wrong=[]
    for pid,o in src.items():
        m=bench.get(pid)
        if m and o['position']==m['position'] and isinstance(o[candidate],int):
            matched.append(o|{k:m[k] for k in ['market','market_rank','url']})
        elif m and o['position']!=m['position']:wrong.append((pid,o['name'],o['position'],m['position']))
    out=[]
    for p,t in by_pos(matched).items():
        if len(t)<cutoff:continue
        rm=ranks(t,'market');rf=ranks(t,candidate);rb=ranks(t,'fv')
        for x in t:
            k=x['id'];n=len(t)
            out.append(x|dict(log_pair_rank=rb[k],candidate_pair_rank=rf[k],market_pair_rank=rm[k],pair_n=n,
                residual=100*(qrank(rm[k],n)-qrank(rb[k],n)),
                candidate_residual=100*(qrank(rm[k],n)-qrank(rf[k],n))))
    return out,wrong
def score(rows,name):
    for k in (name,):
        sel=[x for x in rows if k=='all' or x['position']==k]
        if sel:
            print(k,len(sel),round(mean(abs(x['residual']) for x in sel),1),round(mean(abs(x['candidate_residual']) for x in sel),1))
def main():
    before=read(sys.argv[2] if len(sys.argv)>2 else 'analysis/log-live.json')
    after=read(sys.argv[1]) if len(sys.argv)>1 else before
    aftermap,_=scope_map(after)
    for x in before: x['candidate']=aftermap.get(x['id'],x)['fv']
    lp,ld=scope_map(before)
    print(len(lp),'stable rostered LOG IDs; duplicate IDs withheld:',ld)
    g=by_pos(lp.values());allrank={k:r for p,ds in g.items() for k,r in ranks(ds,'fv').items()}
    providers={'FantasyCalc':from_fc('inputs/fantasycalc.json'),
               'Stats Guy':from_stats('inputs/statsguy.json'),
               'Dynasty Dealer':from_dealer([f'inputs/dealer-{p}.json' for p in sorted(OFF)])}
    case=defaultdict(dict)
    for provider,(pull,pd) in providers.items():
        rows,wrong=compare(lp,pull,'candidate')
        print(provider,'matched',len(rows),'pos disagreements',wrong[:35],'provider duplicates',pd,'total',len(pull))
        print('POSITION matched baseline-MAE-pp proposed-MAE-pp')
        for pos in ['all']+sorted(SCOPE):score(rows,pos)
        for x in rows:
            case[x['id']][provider]={k:x[k] for k in ('residual','candidate_residual','market','market_rank','pair_n')}
    summarized=[]
    for p,c in case.items():
        x=lp[p];signed=[q['residual'] for q in c.values()];x=x|dict(log_rank=allrank[p],sources=c,residual_median=median(signed))
        summarized.append(x)
    print('TOP MARKET DISAGREEMENTS')
    for x in sorted(summarized,key=lambda r:-abs(r['residual_median']))[:42]:
        print(x['id'],x['name'],x['position'],x['log_rank'],x['fv'],x['candidate'],x.get('slot'),x['role'],x['raw'],
              [(a, b['market_rank'],b['market'],round(b['residual'],0)) for a,b in x['sources'].items()])
    # Read-only intermediate, contains small matching comparisons (do not publish wholesale).
    Path('analysis/comparison_private.json').write_text(json.dumps(summarized,indent=2)+'\n')
if __name__=='__main__':main()
