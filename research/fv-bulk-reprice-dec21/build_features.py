"""Create matched historical and 2026 replay forecasts from exact scoring receipts."""
from argparse import ArgumentParser
import sys,json
from pathlib import Path
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'fv-weekly-usage-v1'))
from multi import arrange,predict,ORIGINS, vector, cap_games, norm, USAGE, ADV
from exact import fetch_archived_raw,merge_official,filter_unsafe
from sources import read_inputs

HIST=(6,10,14)

def main():
    arg=ArgumentParser()
    arg.add_argument('source',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--newest-wr-clock', action='store_true')
    arg.add_argument('--current-cut',type=int,default=14,choices=range(4,19))
    a=arg.parse_args()
    calendar=pd.read_csv(a.source/'games.csv',low_memory=False)
    cur=calendar[calendar.season.eq(2026)&calendar.game_type.eq('REG')&calendar.week.le(a.current_cut)]
    assert a.current_cut in set(cur.week) and cur[['home_score','away_score']].notna().all().all(), 'Week cutoff has an unplayed or unverified game'
    live_weeks=tuple(range(1,a.current_cut+1))
    a.out.mkdir(parents=True,exist_ok=True)
    weights=json.loads((a.source/'scoring.json').read_text())['scoring_settings']
    raw,bad,exact,coverage,hashes,gsis=fetch_archived_raw(a.source/'raw',a.source,weights,current_cut=a.current_cut)
    print('Raw receipts checked, exact game-rows:',sum(x['exact_game_rows'] for x in coverage.values()),flush=True)
    date,born,proxy,use,grid=read_inputs(a.source,weights,True,current_cut=a.current_cut)
    amended,dropped,align=merge_official(use,proxy,exact,raw,bad,gsis)
    hist=arrange(date,born,exact,amended,False,live_weeks)
    hist,excluded=filter_unsafe(hist,dropped)
    print('Historical features:',len(hist),'exclusions:',excluded,flush=True)
    test=predict(hist,ORIGINS,HIST)
    test.to_csv(a.out/'historical-forecasts.csv',index=False)
    if a.newest_wr_clock:
        assert a.current_cut==14, 'Pinned newest-clock evaluation uses current archive only through Week 14'
        # 2024: evaluate only 2025, fully finished. 2025: evaluate only W1–14
        # 2026; use ranks solely as a short outcome-horizon sensitivity.
        cols=('week','points','share','role','second','team','pos')
        names=['year','week','id','pos','future1','future2','games1','games2',*USAGE,*[k for k in ADV if k not in USAGE]]
        def arr(fr,w):
            return {k:fr.loc[fr.week.le(w),k].to_numpy() for k in cols}
        for origin in (2024,2025):
            more=[]
            for w in HIST:
                when=pd.Timestamp(date.loc[(origin,w)])
                for i,prior in amended[origin-1].items():
                    cur=amended[origin].get(i)
                    if cur is None or i not in born or len(prior)<12 or len(cur[cur.week.le(w)])<4:continue
                    if i in dropped[origin+1]:continue
                    p,c=arr(prior,18),arr(cur,w)
                    age=(when-pd.Timestamp(born[i])).days/365.2425
                    if c['pos'][-1]!='WR' or not 24<=age<=30:continue
                    old=amended[origin-2].get(i,prior.iloc[:0])
                    games=len(amended[origin+1].get(i,old.iloc[:0]))
                    more.append([origin,w,i,'WR',exact[origin+1].get(i,0.),float('nan'),games,float('nan'),*vector(p,c,arr(old,18),age,w)])
            batch=pd.DataFrame(more,columns=names)
            from multi import start_prediction
            results=pd.concat([start_prediction(pd.concat([hist,batch],ignore_index=True),origin,w,'WR') for w in HIST])
            results.to_csv(a.out/f'newest-wr-clock-{origin}.csv',index=False)
    views=[]
    for w in live_weeks:
        a1=arrange(date,born,exact,amended,True,(),w)
        a1,errs=filter_unsafe(a1,dropped)
        views.append(predict(pd.concat([hist[hist.week.eq(w)],a1],ignore_index=True),(2026,),current_cut=w))
    pd.concat(views,ignore_index=True).to_csv(a.out/'current-forecasts.csv',index=False)
    pd.DataFrame([(k,i,v,t,g) for (k,i),(v,t,g) in raw[2026].items()],columns=['week','gsis','points','team','game_id']).to_csv(a.out/'current-actuals.csv',index=False)
    (a.out/'receipts.json').write_text(json.dumps({'hashes_of_uncompressed_files':hashes,'score_coverage':coverage,
        'source_cross_match':dict(align),'dropped_2026':sorted(dropped[2026]),'complete_through_week':a.current_cut,'schedule_stats_snaps_coverage':grid},indent=2)+'\n')
    print('Output replay files ready',flush=True)

if __name__=='__main__':main()
