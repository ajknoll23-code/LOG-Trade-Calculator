"""Small, separately labeled quote-movement stress test, never a production patch."""
from argparse import ArgumentParser
from pathlib import Path
import json,math
import pandas as pd

CAPS=(.15,.25,.35)
def valid_cut(case, checks):
    base=case['baseline']
    direction=case['clear_gap']
    if direction not in ('higher','lower') or not case['both_agree']:return None
    if len(checks)!=2 or any(r['quote']!=base or r['key']!=case['key'] for r in checks):
        return None
    values=[k for x in checks for k in [x['rank_equivalent_log'],x['monotone_fit_on_old_LOG']]]
    if direction=='higher':
        floor=min([case['peer_quote_at_trailing_rank'],*values])
        return math.floor(floor) if floor>base else None
    ceiling=max([case['peer_quote_at_leading_rank'],*values])
    return math.ceil(ceiling) if ceiling<base else None

def scenario(board, cases, outside):
    market_maps=[{r['id']:r for r in outside[k]['cases']} for k in ('FantasyCalc','StatChasers')]
    changes={}
    row={r['id']:r for r in board}
    assert len(row)==len(board)
    for c in cases.to_dict('records'):
        k=str(c['id'])
        if not c['both_agree']:continue
        q=row.get(k)
        if q is None or q['pos']!='WR' or q['key']!=c['key'] or q['baseline']!=int(c['baseline']):
            raise ValueError('canonical quote differs from review receipt')
        # Two different vendor votes can agree without being independent;
        # test translation methods on a shared quote scale, not raw vendor points.
        check=[m[k] for m in market_maps if k in m]
        edge=valid_cut(c,check)
        if edge is None:continue
        changes[k]={'id':k,'key':c['key'],'baseline':q['baseline'],'closest_case_boundary':edge}
    result=[r.copy() for r in board]
    names=[]
    for cap in CAPS:
        tag='pilot_'+str(int(round(cap*100)))
        names.append(tag)
        for r in result:
            base=r['baseline']; diff=changes.get(r['id'],{}).get('closest_case_boundary',base)-base
            cap_int=math.floor(base*cap)
            r[tag]=base+(1 if diff>=0 else -1)*min(abs(diff),cap_int)
            assert r[tag]>0 and (r['pos']=='WR' or r[tag]==base)
            if r['id'] in changes:changes[r['id']][tag]=r[tag]
    return result,changes,names

def main():
    p=ArgumentParser();p.add_argument('translation',type=Path);p.add_argument('market',type=Path);a=p.parse_args()
    cases=pd.read_csv(a.translation/'tier-triage.csv',dtype={'id':str})
    board=json.loads((a.translation/'price-scenarios.json').read_text())
    market=json.loads(a.market.read_text())
    result,changes,tags=scenario(board,cases,market)
    (a.translation/'focused-price-scenarios.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(json.dumps({'scope':'review only, non-market inputs and shared market rank translation; not independently validated new prices',
                      'changed':list(changes.values()),'board_count':len(result),
                      'net_within_WR_value_delta':{t:sum(r[t]-r['baseline'] for r in result) for t in tags}},indent=2))
if __name__=='__main__':main()
