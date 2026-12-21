"""Grade a frozen two-year panel from full official schedule/stat receipts."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import pandas as pd
from scipy.stats import spearmanr
from exact import team
from backtest import SCORE,score

YEARS=(2027,2028)
MODELS=('published_fv','fixed_two_year','weekly_two_year','usage_two_year',
        'two_stage_two_year','half_fv_half_weekly_pct','half_fv_half_two_stage_pct')

def season_scores(panel,games,weights,source,exact_proxy,y):
    sg=games[games.season.eq(y)&games.game_type.eq('REG')]
    if len(sg)!=272 or sg.game_id.duplicated().any() or not sg[['home_score','away_score']].notna().all().all():
        raise ValueError(f'{y}: full 272-game regular-season schedule is not final')
    schedule={}
    for x in sg.itertuples():
        h,a=team(x.home_team),team(x.away_team)
        for club,opp in ((h,a),(a,h)):
            k=(int(x.week),club)
            if k in schedule:raise ValueError('Multiple club receipts for the same week')
            schedule[k]=(opp,x.gameday,x.game_id)
    if any(n!=17 for n in Counter(t for w,t in schedule).values()) or len(schedule)!=544:
        raise ValueError('No regular season completeness proof for every team')
    sid=panel.set_index('sleeper').id.to_dict()
    assert len(sid)==len(panel) and len(set(sid.values()))==len(sid)
    coverage=Counter();scorable={};unknown=set();inputs={}
    for w in range(1,19):
        f=source/f'{y}-{w}.json.gz'
        with gzip.open(f,'rb') as h:payload=h.read()
        inputs[f.name]=hashlib.sha256(payload).hexdigest()
        for r in json.loads(payload):
            if str(r.get('season'))!=str(y) or r.get('week')!=w or r.get('category')!='stat' or r.get('season_type')!='regular':continue
            t=team(r.get('team'));o=team(r.get('opponent'));s=schedule.get((w,t))
            i=sid.get(str(r.get('player_id')))
            z=r.get('stats') or {}
            pts=sum(z.get(k,0)*v for k,v in weights.items())
            if not s or s[:2]!=(o,r.get('date')) or not r.get('game_id'):
                if i and abs(pts)>.011:unknown.add(i)
                continue
            coverage[w,t]+=1
            if not i:continue
            hkey=(w,i)
            value=(pts,t,s[2])
            if hkey in scorable and scorable[hkey]!=value:
                unknown.add(i)
            else:scorable[hkey]=value
    if set(coverage)!=set(schedule) or min(coverage.values())<16:
        raise ValueError(f'{y} has missing or incomplete official team-game stat receipts')
    proxy=exact_proxy[exact_proxy.season.eq(y)&exact_proxy.season_type.eq('REG')].copy()
    if set(proxy.game_id)!=set(sg.game_id) or proxy.duplicated(['player_id','game_id']).any():
        raise ValueError('Independent participation/production game coverage incomplete')
    needed=set(SCORE)|{'def_punt_blocks','def_pat_blocks','def_fg_blocks'}
    proxy['points']=score(proxy.fillna({c:0 for c in needed}),weights)
    # A source gap with known scoring is not retirement or 0. A player with
    # no mapped scoring and two fully covered feeds can legitimately have 0.
    for r in proxy[proxy.player_id.isin(panel.id)].itertuples():
        if abs(r.points)>.011 and (int(r.week),r.player_id) not in scorable:unknown.add(r.player_id)
    points=defaultdict(float)
    for (w,i),(p,_,_) in scorable.items(): points[i]+=p
    return points,unknown,inputs

def evaluate(board,stats):
    x=board.copy()
    missing=set.union(*(a[1] for a in stats))
    x=x[~x.id.isin(missing)].copy()
    for j,(score_map,_,_) in enumerate(stats,1):
        x[f'actual{j}']=x.id.map(score_map).fillna(0)
    out={}
    for pos,g in x.groupby('pos'):
        r={'members':len(g),'excluded':int(board.pos.eq(pos).sum()-len(g))}
        for weight in (.4,.65,1.):
            actual=g.actual1+weight*g.actual2
            row={}
            for col in MODELS:
                if col.endswith('_two_year') and weight!=.65:
                    k=col.removesuffix('_two_year')
                    signal=g[k+'_1']+weight*g[k+'_2']
                elif col.endswith('_pct') and weight!=.65:
                    k=col.removeprefix('half_fv_half_').removesuffix('_pct')
                    signal=(g.published_fv.rank(pct=True)+(g[k+'_1']+weight*g[k+'_2']).rank(pct=True))/2.
                else:signal=g[col]
                row[col]=float(spearmanr(signal,actual).statistic)
            r[str(weight)]=row
        out[pos]=r
    return out

def main():
    a=ArgumentParser(); a.add_argument('board',type=Path);a.add_argument('schedule',type=Path)
    a.add_argument('raw_folder',type=Path);a.add_argument('nflverse_folder',type=Path)
    a.add_argument('scoring',type=Path);a.add_argument('--year-one-only',action='store_true');a.add_argument('--out',type=Path,default=Path('forward-two-year.json'))
    x=a.parse_args()
    receipt=json.loads(Path(__file__).with_name('board-receipt.json').read_text())
    if hashlib.sha256(x.board.read_bytes()).hexdigest()!=receipt['hashes']['multiyear-board.csv']:
        a.error('frozen projection bytes mismatch')
    panel=pd.read_csv(x.board,dtype={'sleeper':str})
    one_year=json.loads(Path(__file__).with_name('receipt.json').read_text())
    if hashlib.sha256(x.scoring.read_bytes()).hexdigest()!=one_year['scoring_sha256']:
        a.error('grading must use the original reviewed LOG scoring bytes')
    weights=json.loads(x.scoring.read_text())['scoring_settings']
    days=pd.read_csv(x.schedule,low_memory=False)
    years=(2027,) if x.year_one_only else YEARS
    both=[season_scores(panel,days,weights,x.raw_folder,
          pd.read_csv(x.nflverse_folder/f'stats-{y}.csv',low_memory=False),y) for y in years]
    res={'years':years,'data_hashes':{str(y):a[2] for y,a in zip(years,both,strict=True)},
         'scope':'first component only, not a two-year grade' if x.year_one_only else 'two-year frozen score',
         'outcomes':evaluate_2027(panel,both[0]) if x.year_one_only else evaluate(panel,both)}
    x.out.write_text(json.dumps(res,indent=2)+'\n')
def evaluate_2027(board,stats):
    points,unknown,_=stats
    x=board[~board.id.isin(unknown)].copy()
    x['actual']=x.id.map(points).fillna(0)
    out={}
    for pos,g in x.groupby('pos'):
        live_pct=g.published_fv.rank(pct=True)
        test={c:g[c] for c in ('published_fv','fixed_1','weekly_1','usage_1','two_stage_1')}
        test['half_fv_half_weekly']=(live_pct+g.weekly_1.rank(pct=True))/2
        test['half_fv_half_two_stage']=(live_pct+g.two_stage_1.rank(pct=True))/2
        out[pos]={'members':len(g),'excluded':int(board.pos.eq(pos).sum()-len(g)),
                  'rho':{key:float(spearmanr(v,g.actual).statistic) for key,v in test.items()}}
    return out

if __name__=='__main__':main()
