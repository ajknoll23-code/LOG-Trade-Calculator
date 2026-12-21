"""Exploratory dated injury / roster-state features on the exact-score replay."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from exact import team
from multi import ORIGINS,ADV,max_train_origin
from backtest import POS,WEEKS
from structure import h2

IR={'R01','R04','R05','R27','R34','R36','R47','R48','R49'}
HIST=('prior_report_severe','recent_report_severe','now_report_severe','old_report_any',
      'prior_generic_reserve','recent_generic_reserve','recent_practice','current_status_unknown')
NONGAME='(?:rest|not injury|personal|covid|illness|suspension|coach|non-injury)'

def dated(root):
    games=pd.read_csv(root/'games.csv',low_memory=False)
    games=games[games.game_type.eq('REG')&games.season.between(2013,2024)].copy()
    # An unofficial feed can be published later than its stamped NFL week.
    # End-of-day includes the same NFL game day but not a later week's feed.
    deadline={};scope=set()
    for g in games.itertuples():
        for c in (team(g.home_team),team(g.away_team)):
            k=(int(g.season),int(g.week),c)
            if k in deadline:raise ValueError('Duplicate calendar venue')
            raw=pd.Timestamp(f'{g.gameday}T{g.gametime or "23:59"}',tz='America/New_York')
            deadline[k]=(raw+pd.Timedelta(hours=4)).tz_convert('UTC')
            scope.add(k)
    injuries,states=defaultdict(dict),defaultdict(dict)
    counts={}
    used={}
    for y in range(2013,2024):
        path=root/'injury'/f'{y}.csv'; file=root/'rosters'/f'{y}.csv.gz'
        used[str(path.relative_to(root))]=hashlib.sha256(path.read_bytes()).hexdigest()
        used[str(file.relative_to(root))]=hashlib.sha256(file.read_bytes()).hexdigest()
        i=pd.read_csv(path,dtype={'gsis_id':str})
        i=i[i.game_type.eq('REG')&i.season.eq(y)&i.gsis_id.notna()].copy()
        i['team']=i.team.map(team)
        i['modified']=pd.to_datetime(i.date_modified,format='mixed',utc=True,errors='coerce')
        i['cut']=[deadline.get((y,int(w),c)) for w,c in zip(i.week,i.team,strict=True)]
        # Ignore canceled games, malformed times, and rows revised after the game.
        q=i[i.modified.notna()&i.cut.notna()&i.modified.le(i.cut)].sort_values('modified')
        q=q.drop_duplicates(['gsis_id','week','team'],keep='last')
        q=q[~q.duplicated(['gsis_id','week'],keep=False)]
        for r in q.itertuples():
            tag=str(r.report_status)
            trauma=not pd.Series([str(r.report_primary_injury)]).str.contains(NONGAME,case=False,regex=True).iloc[0]
            injuries[y,r.gsis_id][int(r.week)]=(int(tag in ('Out','Doubtful') and trauma),int(tag in ('Out','Doubtful','Questionable','Probable') and trauma))
        roster=pd.read_csv(file,dtype={'gsis_id':str},low_memory=False)
        roster=roster[roster.game_type.eq('REG')&roster.season.eq(y)&roster.gsis_id.notna()]
        roster=roster[['gsis_id','week','team','status','status_description_abbr']].drop_duplicates().copy()
        roster['team']=roster.team.map(team)
        roster=roster[[ (y,int(w),c) in scope for w,c in zip(roster.week,roster.team,strict=True)]]
        # A player with conflicting records (trade, roster elevation) at a
        # weekly cutoff provides no single safe explicit state.
        roster=roster[~roster.duplicated(['gsis_id','week'],keep=False)]
        for r in roster.itertuples():
            explicit=r.status_description_abbr
            on_reserve=r.status in ('RES','PUP','RSN') or explicit in IR
            states[y,r.gsis_id][int(r.week)]=(int(on_reserve),int(r.status=='DEV'))
        counts[y]={'injury_rows':len(i),'dated_on_time_unique':len(q),'schedule_matched_rosters':len(roster),
                   'injury_multiple_or_late':len(i)-len(q)}
    return injuries,states,counts,used

def context(d,inj,roster):
    out=d.copy()
    buf=[]
    for y,w,i in zip(out.year,out.week,out.id,strict=True):
        p=inj.get((y-1,i),{}); c=inj.get((y,i),{})
        p_roster=roster.get((y-1,i),{}); c_roster=roster.get((y,i),{})
        # Roster file has only a week label, not a within-week timestamp.
        # Use roster state only through w-1, not the current-week label.
        row=[sum(v[0] for v in p.values()),sum(v[0] for t,v in c.items() if w-3<=t<=w),
             c.get(w,(0,0))[0],sum(v[1] for v in p.values()),
             sum(v[0] for v in p_roster.values()),
             sum(v[0] for t,v in c_roster.items() if w-3<=t<w),
             sum(v[1] for t,v in c_roster.items() if w-3<=t<w),
             int(w-1 not in c_roster)]
        buf.append(row)
    out[list(HIST)]=np.asarray(buf)
    return out

def eval(d):
    out=[]
    for y in ORIGINS:
        for p in POS:
            for w in WEEKS:
                tr=d[d.pos.eq(p)&d.week.eq(w)&d.year.le(max_train_origin(y))]
                t=d[d.pos.eq(p)&d.week.eq(w)&d.year.eq(y)].copy()
                assert tr.year.max()+2<y
                for k in (1,2):
                    t[f'plain{k}'],t[f'plain_games{k}'],_=h2(tr,t,ADV,f'future{k}',f'games{k}')
                    t[f'injury{k}'],t[f'injury_games{k}'],_=h2(tr,t,ADV+list(HIST),f'future{k}',f'games{k}')
                for label,subset in [('all',t),('known_recent',t[t.recent_report_severe.gt(0)|t.recent_generic_reserve.gt(0)])]:
                    if len(subset)<8:continue
                    actual=subset.future1+.65*subset.future2
                    vals={'n':len(actual),'year':y,'pos':p,'week':w,'cohort':label}
                    for m in ('plain','injury'):
                        pred=subset[f'{m}1']+.65*subset[f'{m}2']
                        vals[m+'_rho']=float(spearmanr(actual,pred).statistic)
                        vals[m+'_mae']=float(abs(actual-pred).mean())
                        vals[m+'_games_mae']=float(abs(subset[f'{m}_games1']-subset.games1).mean())
                        vals[m+'_top12']=len(set(actual.nlargest(12).index)&set(pred.nlargest(12).index))/min(12,len(subset))
                    out.append(vals)
    return pd.DataFrame(out)

def main():
    a=ArgumentParser(); a.add_argument('data',type=Path);a.add_argument('features',type=Path)
    a.add_argument('--out',type=Path,default=Path('health-receipt.json'));p=a.parse_args()
    d,*_=pd.read_pickle(p.features)
    inj,states,counts,hashes=dated(p.data)
    v=context(d[d.year.le(2023)],inj,states)
    r=eval(v)
    k=r.query('cohort=="all"')
    print(k.groupby('pos')[['plain_rho','injury_rho','plain_mae','injury_mae','plain_games_mae','injury_games_mae']].mean().round(4))
    print(r.groupby('cohort')[['plain_rho','injury_rho','plain_mae','injury_mae','plain_games_mae','injury_games_mae']].mean().round(4))
    p.out.write_text(json.dumps({'counts':counts,'hashes':hashes,'results':json.loads(r.to_json(orient='records'))},indent=2)+'\n')
if __name__=='__main__':main()
