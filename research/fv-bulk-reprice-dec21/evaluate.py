"""Replay candidate rank order and accepted-trade gaps without a historical price backfill."""
from pathlib import Path
from argparse import ArgumentParser
from datetime import datetime,timedelta
from collections import defaultdict,Counter
import sys,hashlib,json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from repricing import MODES,POS,reprice

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from score_check import identity
from weekly_shadow_capture import kickoff

WINDOWS=(2,5,8,11)
M=('fv',*MODES[1:],'stage','simple','recent','season')

def dts(s):
    r=datetime.fromisoformat(s)
    if r.tzinfo is None:raise ValueError('no timestamp zone')
    return r

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text())

def shared_clocks(data):
    d=data.copy()
    d['stage']=d.two_stage_1+.65*d.two_stage_2
    d['simple']=d.weekly_1+.65*d.weekly_2
    d['year2']=d.two_stage_2
    d['recent']=d.recent_ppg
    d['season']=d.current_ppg
    return d

def accuracy(d,score,target,ix):
    if len(ix)<2:return None
    p=d[score].to_numpy()[ix]; t=np.round(d[target].to_numpy()[ix],6)
    i,j=np.triu_indices(len(ix),1)
    s=np.sign(t[i]-t[j]); compare=np.sign(p[i]-p[j])
    if not np.any(s):return None
    agree=np.where(compare==s,1.,np.where(compare==0,.5,0.))
    rho=spearmanr(p,t).statistic if np.unique(p).size>1 else 0.
    limit=min(12,len(ix))
    tops=lambda k: set(np.argsort(-k,kind='stable')[:limit])
    return dict(spearman=float(rho),pair_accuracy=float(agree[s!=0].mean()),distinct_target_pairs=int((s!=0).sum()),
                top12_overlap=len(tops(p)&tops(t)),n=len(ix))

def joint(d,kind,origin,pos,target):
    d=d.sort_values('id').reset_index(drop=True)
    metrics=[]; compare=[]
    if not len(d):return metrics,compare
    for pool,ix in [('all',np.arange(len(d))),('prior_top24',np.argsort(-d.fv.to_numpy(),kind='stable')[:24])]:
        for m in M:
            s=accuracy(d,m,target,ix)
            if s:metrics.append({'kind':kind,'origin':int(origin[0]),'week':int(origin[1]),'pos':pos,'pool':pool,'signal':m,**s})
        t=np.round(d[target].to_numpy()[ix],6); i,j=np.triu_indices(len(ix),1)
        a=d.fv.to_numpy()[ix];before=np.sign(a[i]-a[j]);truth=np.sign(t[i]-t[j])
        for m in MODES[1:]:
            q=d[m].to_numpy()[ix];after=np.sign(q[i]-q[j])
            change=(before!=after)&(truth!=0)
            ids=np.where(change)[0]
            fg=lambda xx:np.where(xx==truth,1.,np.where(xx==0,.5,0.))
            won=(fg(after)-fg(before))[ids]
            compare.append({'kind':kind,'origin':int(origin[0]),'week':int(origin[1]),'pos':pos,'pool':pool,'policy':m,
                            'priced_rows':len(ix),'changed_rows':int((a!=q).sum()),'pairs_with_different_order':int(change.sum()),
                            'new_order_better':int((won>0).sum()),'new_order_worse':int((won<0).sum()),
                            'correct_pair_net':float(won.sum())})
    return metrics,compare

def forecasts_on_historical(f,cur):
    metrics=[]; compare=[]
    shapes={p:np.sort(cur.loc[cur.pos.eq(p),'baseline'].to_numpy()) for p in POS}
    assert all(len(v)>10 for v in shapes.values())
    for (y,w,p),g in f.groupby(['year','week','pos']):
        d=g.copy().reset_index(drop=True)
        d['target']=d.future1+.65*d.future2
        v=d.fixed_1+.65*d.fixed_2
        # Historical complete LOG FV series does not exist. Use model's simple,
        # prior-known production as the baseline ordering, and today's position
        # curve solely to illustrate how capped *ranks* would move. Never use
        # future information as a player's historical quote or trading label.
        x=shapes[p]
        d['fv']=np.rint(np.interp(v.rank(pct=True),np.arange(1,len(x)+1)/len(x),x)).astype(int)
        d['protected']=False
        arr=reprice(d)
        for method in MODES[1:]:d[method]=arr[method]
        m,c=joint(d,'mature_two_year_proxy',(y,w),p,'target');metrics.extend(m);compare.extend(c)
    return metrics,compare

def identity_lookup(board):
    by=defaultdict(set)
    for kind in ('projections','category_projections'):
        for r in board['sources']['sleeper'][kind]:
            k=' '.join(''.join(c.lower() for c in r['player'] if c not in ".'’").split())
            i=str(r.get('sleeper_id') or '').strip()
            if i.isdigit():by[k].add(i)
    rev=defaultdict(set)
    for k,s in by.items():
        if len(s)==1:rev[next(iter(s))].add(k)
    return {k:next(iter(s)) for k,s in by.items() if len(s)==1 and len(rev[next(iter(s))])==1}

def historical_board(d,current_id):
    ids=identity_lookup(d); result=[]
    for k,v in d['model']['calculator_values'].items():
        if current_id.get(k)==ids.get(k) and ids.get(k) and v['pos'] in POS:
            result.append((k,ids[k],v['pos'],int(v['value'])))
    x=pd.DataFrame(result,columns=['key','id','pos','fv'])
    assert not x.id.duplicated().any()
    return x

def evidence_board(d,current_id):
    proof=defaultdict(set)
    for ro in d['rosters'].values():
        for r in ro['players']:
            k=r.get('key');i=str(r.get('player_id') or '')
            if k and i.isdigit():proof[k].add(i)
    result=[]
    for k,v in d['fundamental_values'].items():
        if v['pos'] not in POS:continue
        i=str(v.get('sleeper_id') or '')
        if i and proof.get(k) and proof[k]!={i}:continue
        if not i and len(proof[k])==1:i=next(iter(proof[k]))
        # Validate both archived and independent current exact calculator ID.
        if i and current_id.get(k)==i:result.append((k,i,v['pos'],int(v['fv'])))
    x=pd.DataFrame(result,columns=['key','id','pos','fv'])
    return x[~x.id.duplicated(keep=False)].copy()

def stage_board(base,f,ident,positions,archived_not_trade=True):
    a=base.merge(ident,left_on='id',right_on='sleeper_id',validate='one_to_one')
    a=a.merge(f.rename(columns={'id':'gsis_id','pos':'modeled'}),
        on='gsis_id',validate='one_to_one')
    # A current role bridge does not prove original fantasy eligibility.
    # For retrospective 2026 use only same-role; never use today's anchors as past pins.
    a=a[a.pos.eq(a.modeled)&a.pos.isin(positions)].reset_index(drop=True)
    a['protected']=False
    groups=[]
    for p,g in a.groupby('pos'):
        arr=reprice(g)
        groups.append(g.assign(**{m:arr[m] for m in MODES}))
    return pd.concat(groups,ignore_index=True) if groups else a

def calendar(path):
    d=pd.read_csv(path,low_memory=False)
    d=d[d.season.eq(2026)&d.game_type.eq('REG')].copy()
    assert len(d)==272 and not d.game_id.duplicated().any()
    first={};last={};final={}
    for w,g in d.groupby('week'):
        seq=[kickoff(r) for r in g.itertuples()]
        first[int(w)]=min(seq)
        last[int(w)]=max(seq)+timedelta(hours=4)
        final[int(w)]=bool(g[['home_score','away_score']].notna().all().all())
    return first,last,final

def archived(data,comes,schedule,repo,ident,current_id,bad):
    first,last,final=schedule
    ptr=[]
    # The same archived actual FV capture is required for every candidate and incumbent.
    for p in sorted((repo/'research/model-history/snapshots').glob('*.json')):
        d=read(p);ptr.append((dts(d['captured_at_utc']),p,'model'))
    for p in sorted((repo/'research/package-adjustment-v1/prospective/snapshots').glob('*.json')):
        d=read(p); ptr.append((dts(d['captured_at_utc']),p,'prospective'))
    metrics=[];compare=[];use=[];details=[]
    for w in range(2,12):
        assert all(final[t] for t in range(w+1,w+4))
        pool=[e for e in ptr if last[w]<=e[0]<first[w+1]]
        if not pool:
            use.append({'week':w,'status':'no capture between scheduled settlement and next kickoff'}); continue
        ordered=sorted(pool,key=lambda item:(item[0],item[2]))
        # Prefer the newest same-time-period exact-ID evidence board.
        capture,p,source=ordered[-1]
        doc=read(p)
        base=(historical_board if source=='model' else evidence_board)(doc,current_id)
        f=data[data.week.eq(w)&~data.id.isin(bad)]
        d=stage_board(base,f,ident,POS)
        eval_times=comes.loc[comes.week.between(w+1,w+3),'gsis'].value_counts()
        target=comes[comes.week.between(w+1,w+3)].groupby('gsis').points.sum()
        # A complete all-team fixture ledger + exact ID can establish zero raw
        # scoring when the player did not appear. Preserve separate sensitivity
        # limited to players with an explicit outcome row.
        d['actual_outcome_receipt']=d.gsis_id.map(eval_times).fillna(0).astype(int)
        d['target']=d.gsis_id.map(target).fillna(0.)
        d['window']=w
        details.append(d)
        use.append({'week':w,'status':'used','file':str(p.relative_to(repo)),'sha256':sha(p),
            'timestamp':capture.isoformat(),'quotes':len(base),'matched':len(d),'no_explicit_outcome_row':int(d.actual_outcome_receipt.eq(0).sum()),
            'disjoint_primary':w in WINDOWS})
        for poolname,x in [('available',d),('outcome_observed',d[d.actual_outcome_receipt.gt(0)])]:
            for pos,g in x.groupby('pos'):
                m,c=joint(g,'2026_three_week_'+poolname,(2026,w),pos,'target');metrics.extend(m);compare.extend(c)
    return metrics,compare,use,pd.concat(details,ignore_index=True)

def trade_checks(data,repo,schedule,ident,current_id,bad):
    first,last,final=schedule
    evidence=repo/'research/package-adjustment-v1/prospective'
    d=read(evidence/'trade_evidence.json')
    # Raw price gap is not adjusted verdict, but a directly reproducible
    # alternative-prices check. Packages with unresolved player evidence are
    # excluded from the paired raw comparison rather than returning fake zeros.
    rows=[]
    for key,tr in d['trades'].items():
        if not tr['eligible_for_numeric_package_research']:continue
        rec=tr['pretrade_snapshot'];p=repo/rec['file'];s=read(p)
        at=dts(s['captured_at_utc']);tx=dts(tr['created_at_utc'])
        receiver=list(tr['sides'])
        assert at==dts(rec['captured_at_utc']) and at<tx and len(receiver)==2 and tr['transaction_id']==key
        price=stage_board(evidence_board(s,current_id),data[data.week.eq(max([w for w in last if final[w] and last[w]<=at],default=0))&~data.id.isin(bad)],ident,POS)
        price=price.set_index('id')
        players=sum(a.get('type')=='player' for side in receiver for a in side['received_assets'])
        evidence_row={'transaction_id':key,'captured_at':at.isoformat(),'participants':len(receiver),
                      'players':players,'asset_count':sum(len(k['received_assets']) for k in receiver),
                      'timestamp':tx.isoformat(),'captured_file_sha256':sha(p)}
        if not players:
            rows.append(evidence_row|{'status':'no_player_assets'});continue
        t=defaultdict(lambda:[0.,0.]); missing=[]
        for j,side in enumerate(receiver):
            for a in side['received_assets']:
                fv=float(a['fv'])
                t['baseline'][j]+=fv
                if a['type']=='player':
                    pid=str(a['player_id'])
                    if pid not in price.index or float(price.loc[pid,'fv'])!=fv or price.loc[pid,'pos']!=a['pos']:
                        missing.append(pid);f={m:fv for m in MODES[1:]}
                    else:f={m:int(price.loc[pid,m]) for m in MODES[1:]}
                else:f={m:fv for m in MODES[1:]}
                for m,q in f.items(): t[m][j]+=q
        full=not missing
        gaps={m:abs(l-r)/max(l,r) for m,(l,r) in t.items()}
        rows.append(evidence_row|{'status':'all_players_matched' if full else 'one_or_more_unmatched',
                 'matched_players':players-len(missing),'numeric_terms':dict(t) if full else None,
                 'unadjusted_relative_gaps':gaps if full else None})
    return d['counts'],rows

def metric_summary(rows):
    df=pd.DataFrame(rows)
    r={}
    for label,g in df.groupby('kind'):
        g=g.copy()
        if label.startswith('2026'):g=g[g.week.isin(WINDOWS)]
        metric=['spearman','pair_accuracy','top12_overlap']
        r[label]={}
        for pool,p in g.groupby('pool'):
            m=p.groupby('signal')[metric].mean().round(7)
            by=p.groupby(['origin','week','signal'])[metric].mean().reset_index()
            n=p[p.signal.eq('fv')]
            r[label][pool]={'rows_scored':int(n.n.sum()),'position_time_cells':len(n),
                           'macro_means':m.to_dict('index'),'blocks':json.loads(by.to_json(orient='records'))}
    return r

def main():
    cli=ArgumentParser()
    for s in ('repo','public_inputs','results'):
        cli.add_argument(s,type=Path)
    a=cli.parse_args()
    ident=identity(a.public_inputs)
    q=pd.read_csv(a.results/'scenario-board.csv',dtype={'id':str})
    q0=q[q.id.notna()&~q.duplicate_id].set_index('key').id.to_dict()
    bad=set(read(a.results/'receipts.json')['dropped_2026'])
    f=shared_clocks(pd.read_csv(a.results/'historical-forecasts.csv'))
    cur=shared_clocks(pd.read_csv(a.results/'current-forecasts.csv'))
    actual=pd.read_csv(a.results/'current-actuals.csv')
    cal=calendar(a.public_inputs/'games.csv')
    ma,co=forecasts_on_historical(f,q)
    mb,cb,receipts,matches=archived(cur,actual,cal,a.repo,ident,q0,bad)
    counts,trs=trade_checks(cur,a.repo,cal,ident,q0,bad)
    (a.results/'financial-evidence.json').write_text(json.dumps({'archived_count':counts,'trades':trs},indent=2)+'\n')
    (a.results/'archive-board-selection.json').write_text(json.dumps(receipts,indent=2)+'\n')
    matches.to_csv(a.results/'archive-paired-rows.csv',index=False)
    (a.results/'evaluation-summary.json').write_text(json.dumps(metric_summary(ma+mb),indent=2)+'\n')
    pd.DataFrame(ma+mb).to_csv(a.results/'position-time-metrics.csv',index=False)
    pd.DataFrame(co+cb).to_csv(a.results/'changed-pair-comparison.csv',index=False)
    for scope,rows in metric_summary(ma+mb).items():
        print(scope)
        for p,vals in rows.items():print(p,vals['rows_scored'],pd.DataFrame(vals['macro_means']).T.round(3))
    print('Timestamps:',[(r['week'],r['status'],r.get('matched')) for r in receipts])
    print('Trade counts:',counts,Counter(t['status'] for t in trs))

if __name__=='__main__':main()
