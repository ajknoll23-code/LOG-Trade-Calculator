"""Supplemental: do winning LOG waiver bids order players like proposed prices?"""
import argparse,json
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from functools import lru_cache
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr
from evaluate import POS,calendar,stage_board,evidence_board,historical_board,identity,shared_clocks,dts,read,sha
from repricing import MODES

def utc_epoch(v):return datetime.fromtimestamp(v/1000,tz=timezone.utc)

def claims(directory):
    rows={}; status=Counter(); fingerprints={}
    for p in sorted(directory.glob('tx-*.json')):
        fingerprints[p.name]=sha(p)
        for s in read(p):
            if s.get('type')!='waiver':continue
            tid=str(s.get('transaction_id') or '')
            if not tid or tid in rows:continue
            rows[tid]=s
            status[s.get('status')]+=1
    for key,s in rows.items():
        if s.get('status')!='complete':continue
        a,sides=s.get('adds') or {},s.get('roster_ids') or []
        paid=(s.get('settings') or {}).get('waiver_bid')
        start=s.get('created'); win=s.get('status_updated')
        # Remove user identifiers at intake; only the price, pro player ID and
        # decision/custody timestamps are needed for this diagnostic.
        if len(a)!=1 or len(sides)!=1 or list(a.values())!=sides or not isinstance(paid,int) or paid<0 or not isinstance(start,int) or not isinstance(win,int) or start>win:
            status['unsupported_completed_shape']+=1;continue
        yield {'added':next(iter(a)),'bid':paid,'at':utc_epoch(start),'cleared':utc_epoch(win)}
    yield {'counts':dict(status),'source_hashes':fingerprints}

def summary(df):
    fields=('fv','adjacent_swap','cap05','recent','season','simple','stage')
    out={}
    for scope,data in [('all',df),('idp',df[df.pos.isin(('DL','LB','DB'))]),('offense',df[df.pos.isin(('QB','RB','WR','TE'))])]:
        seen=[]
        for (w,p),g in data.groupby(['week','pos']):
            if len(g)<3 or g.bid.nunique()<2:continue
            g=g.reset_index(drop=True)
            i,j=np.triu_indices(len(g),1)
            bid=g.bid.to_numpy()
            truth=np.sign(bid[i]-bid[j]); good=truth!=0
            row={'n':len(g),'non_tied_bid_pairs':int(good.sum()),'pos':p,'week':int(w)}
            for k in fields:
                a=g[k].to_numpy()
                order=np.sign(a[i]-a[j])
                match=(np.where(order==truth,1.,np.where(order==0,.5,0.)))[good]
                row[k+'_ordered_bid_pct']=float(match.mean())
                row[k+'_rho']=float(spearmanr(a,bid).statistic) if np.unique(a).size>1 else 0.
            seen.append(row)
        m=pd.DataFrame(seen)
        if not len(m):continue
        out[scope]={'matched_claims':len(data),'positive_payment':int(data.bid.gt(0).sum()),
                    'matches_in_nonconstant_pos_weeks':int(m.n.sum()),
                    'informative_week_position_cells':len(m),'non_tied_bid_pairs':int(m.non_tied_bid_pairs.sum()),
                    'macro_metrics':{k:round(float(m[k].mean()),6) for k in m if k.endswith('_pct') or k.endswith('_rho')}}
    return out

def football_only(claim_rows, forecast, ident, times, results):
    first,last,complete=times
    mapper=ident.set_index('sleeper_id').gsis_id.to_dict()
    truth=pd.read_csv(results/'current-actuals.csv')
    risky=set(read(results/'receipts.json')['dropped_2026'])
    f=forecast.set_index(['week','id'])
    truth=truth.groupby(['week','gsis']).points.sum()
    excluded=Counter();by=[]
    for t in claim_rows:
        # Must have known the completed features before submitting the bid,
        # and must have acquired before the next weekend starts.
        asof=max([w for w in last if complete[w] and last[w]<t['at']],default=0)
        if not 1<=asof<=11 or not all(complete[w] for w in range(asof+1,asof+4)):
            excluded['forecast_or_fully_graded_three_week_window_unavailable']+=1;continue
        if t['cleared']>=first[asof+1]:
            excluded['cleared_after_first_target_kickoff']+=1;continue
        i=mapper.get(t['added'])
        if not i or i in risky or (asof,i) not in f.index:
            excluded['unmapped_or_no_prior_forecast']+=1;continue
        q=f.loc[asof,i]
        out=sum(float(truth.get((w,i),0.)) for w in range(asof+1,asof+4))
        by.append({'week':asof,'pos':q.pos,'bid':t['bid'],'actual':out,**{k:q[k] for k in ('stage','simple','recent','season')}})
    df=pd.DataFrame(by)
    if df.empty:return {'rows':0,'exclusions':dict(excluded)}
    rows=[]
    for (w,p),g in df.groupby(['week','pos']):
        if len(g)<3 or g.actual.nunique()<2:continue
        aa=g.actual.to_numpy();i,j=np.triu_indices(len(g),1);aa=np.sign(aa[i]-aa[j]);test=aa!=0
        vals={}
        for k in ('stage','simple','recent','season','bid'):
            v=g[k].to_numpy()
            z=np.sign(v[i]-v[j])
            vals[k]=float(np.where(z[test]==aa[test],1.,np.where(z[test]==0,.5,0.)).mean())
        rows.append({'position':p,'week':int(w),'rows':len(g),'pairs':int(test.sum()),**vals})
    res=pd.DataFrame(rows)
    return {'rows':len(df),'positive_bids':int(df.bid.gt(0).sum()),'non_constant_week_position_cells':len(rows),
            'excluded':dict(excluded),'scored_pairwise_order_macro':{k:float(res[k].mean()) for k in ('stage','simple','recent','season','bid')} if len(res) else {},
            'scored_pairs':int(res.pairs.sum()) if len(res) else 0,
            'warning':'Conditional on winning a waiver claim and having preseason/archive coverage; labels are future game-derived points, not bid or dynasty price predictions.'}

def main():
    q=argparse.ArgumentParser()
    for k in ('repo','public_inputs','outputs','transactions'):
        q.add_argument(k,type=Path)
    a=q.parse_args()
    all_=list(claims(a.transactions))
    counts=all_.pop()
    start,last,closed=calendar(a.public_inputs/'games.csv')
    ident=identity(a.public_inputs)
    r=pd.read_csv(a.outputs/'scenario-board.csv',dtype={'id':str})
    exact=r[r.id.notna()&~r.duplicate_id].set_index('key').id.to_dict()
    forecasts=shared_clocks(pd.read_csv(a.outputs/'current-forecasts.csv'))
    pathset=[]
    for pattern,type_ in [('research/model-history/snapshots/*.json','model'),
                           ('research/package-adjustment-v1/prospective/snapshots/*.json','prospective')]:
        for p in a.repo.glob(pattern):
            ds=read(p)
            pathset.append((dts(ds['captured_at_utc']),p,type_))
    @lru_cache(None)
    def board(path,w,kind):
        snap=read(path)
        base=(historical_board if kind=='model' else evidence_board)(snap,exact)
        return stage_board(base,forecasts[forecasts.week.eq(w)],ident,POS).set_index('id')
    keys=Counter()
    b=[]
    for t in all_:
        clock=max([w for w in last if closed[w] and last[w]<t['at']],default=0)
        if not 1<=clock<=14:
            keys['outside_fully_completed_weeks']+=1;continue
        source=[x for x in pathset if max(last[clock],t['at']-timedelta(days=7))<=x[0]<t['at']]
        if not source:
            keys['missing_strict_before_claim_quote_archive']+=1;continue
        ts,loc,kind=max(source)
        assert ts<t['at']<=t['cleared']
        x=board(loc,clock,kind)
        if t['added'] not in x.index:
            keys['no_same_position_current_quote_and_pre_bid_exact_id_forecast']+=1;continue
        v=x.loc[t['added']]
        keys['eligible']+=1
        b.append(dict(week=clock,pos=v.pos,bid=t['bid'],**{k:v[k] for k in ('fv','adjacent_swap','cap05','recent','season','simple','stage')}))
    results={'status':'exploratory_waiver_bids_are_not_dynasty_fv','coverage':counts['counts']|dict(keys),
             'source_hashes_only_no_account_records':counts['source_hashes'],
             'cohorts':summary(pd.DataFrame(b)) if b else {},
             'separate_football_only_sensitivity':football_only(all_,forecasts,ident,(start,last,closed),a.outputs),
             'strict_receipt_wording':'FVs observed in snapshots made before bid submission, not before processing only. Fail closed on missing exact-ID forecasts or snapshots. Winning bids only, not conditional choices across all waiver alternatives.',
             'warning':'Winning FAAB dollars capture a finite, time-varying budget and roster needs. They are not dollar or FV trade exchange rates. Cell votes share players and weeks.'}
    (a.outputs/'faab-revealed-preference.json').write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results,indent=2))
if __name__=='__main__':main()
