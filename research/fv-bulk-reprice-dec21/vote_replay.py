"""Optional anonymized check on timestamped LOG league preferences, never transaction labels."""
from argparse import ArgumentParser
from collections import Counter
import csv,json
from datetime import timedelta
from pathlib import Path
import pandas as pd
from evaluate import POS,read,sha,dts,identity,calendar,evidence_board,historical_board,stage_board,shared_clocks
from repricing import MODES

def namekey(s):
    return ' '.join(''.join(c.lower() for c in s if c not in ".'’").split())

def rows(path):
    daily=Counter()
    with path.open(newline='',encoding='utf-8-sig') as h:
        for raw in csv.DictReader(h):
            voter=str(raw.get('voter_roster_id','')).strip()
            picks=[raw.get(k,'').strip() for k in ('keep','trade','cut')]
            if not voter.isdigit() or not 1<=int(voter)<=12 or len(set(picks))!=3 or not all(picks) or any(p.startswith('__') for p in picks):
                continue
            try:t=dts(raw['timestamp'])
            except (ValueError,KeyError):continue
            idx=(voter,t.date()); daily[idx]+=1
            if daily[idx]>20:continue
            yield t,voter,[namekey(i) for i in picks]

def main():
    arg=ArgumentParser()
    for k in ('repo','inputs','results','votes'):arg.add_argument(k,type=Path)
    a=arg.parse_args()
    q=pd.read_csv(a.results/'scenario-board.csv',dtype={'id':str})
    q=q[q.id.notna()&~q.duplicate_id].set_index('key').id.to_dict()
    ids=identity(a.inputs)
    first,last,done=calendar(a.inputs/'games.csv')
    all_=Counter(); pieces=[];seen_voter=set()
    forecasts=shared_clocks(pd.read_csv(a.results/'current-forecasts.csv'))
    sources=[]
    for pattern,kind in [('research/package-adjustment-v1/prospective/snapshots/*.json','trade'),('research/model-history/snapshots/*.json','model')]:
        for p in sorted(a.repo.glob(pattern)):
            d=read(p)
            sources.append((dts(d['captured_at_utc']),p,kind))
    groups={}
    for t,voter,assets in rows(a.votes):
        all_['eligible_league_ballot_rows_total']+=1
        w=max([w for w in last if done[w] and last[w]<t],default=0)
        if not w:
            all_['before_2026_week_one_data_final']+=1
            continue
        all_['after_first_complete_week']+=1
        pool=[x for x in sources if max(last[w],t-timedelta(days=7))<=x[0]<t]
        if not pool:
            all_['no_strictly_preballot_eligible_quote_snapshot']+=1;continue
        t0,p,kind=max(pool)
        if str(p) not in groups:
            b=(evidence_board if kind=='trade' else historical_board)(read(p),q)
            f=forecasts[forecasts.week.eq(w)]
            v=stage_board(b,f,ids,POS).set_index('key')
            groups[str(p)]=v
        v=groups[str(p)]
        if not all(k in v.index for k in assets):
            all_['one_or_more_assets_unmatched']+=1;continue
        all_['matched_ballots']+=1
        seen_voter.add(voter)
        b=v.loc[assets]
        for j,k in ((0,1),(0,2),(1,2)):
            row={}
            for p in MODES:
                x=float(b.iloc[j][p]);y=float(b.iloc[k][p])
                row[p]=1. if x>y else 0. if x<y else .5
            pieces.append((int(w),voter,b.iloc[j].pos==b.iloc[k].pos,row))
    summary={}
    for name,data in [('all',pieces),('same_pos',[x for x in pieces if x[2]])]:
        r={}
        for m in MODES:
            ok=[x[-1][m] for x in data]
            votes_by_voter=[[x[-1][m] for x in data if x[1]==j] for j in seen_voter]
            per=[sum(v)/len(v) for v in votes_by_voter if v]
            r[m]={'fraction_correct':None if not ok else sum(ok)/len(ok),
                  'voter_equal_fraction_correct':None if not per else sum(per)/len(per)}
        summary[name]={'comparisons':len(data),'policies':r}
    answer={'status':'research_only','input_sha256':sha(a.votes),'coverage':dict(all_),
            'eligible_contributing_members':len(seen_voter),'metrics':summary}
    (a.results/'league-preference-summary.json').write_text(json.dumps(answer,indent=2)+'\n')
    print(json.dumps(answer,indent=2))
if __name__=='__main__':main()
