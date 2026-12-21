"""Score the frozen paired panel only after the 2027 regular season is complete."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd
from scipy.stats import spearmanr
from backtest import SCORE, TEAM_MAP, score

def grade(panel, stats, schedule, weights):
    g=schedule[schedule.season.eq(2027)&schedule.game_type.eq('REG')].copy()
    d=stats[stats.season.eq(2027)&stats.season_type.eq('REG')].copy()
    if len(g)!=272 or g.game_id.duplicated().any() or not g[['home_score','away_score']].notna().all().all():
        raise ValueError('2027 regular season schedule is not fully final')
    if set(d.game_id)!=set(g.game_id) or d.duplicated(['player_id','game_id']).any():
        raise ValueError('2027 player stats are incomplete or ambiguous')
    clubs=pd.concat([g[['game_id','week',c]].rename(columns={c:'team'}) for c in ('home_team','away_team')])
    clubs['team']=clubs.team.replace(TEAM_MAP)
    d['team']=d.team.replace(TEAM_MAP)
    if set(d.merge(clubs,how='left',on=['game_id','week','team'],indicator=True)._merge)!={'both'}:
        raise ValueError('Stats include unmatched game/team identifiers')
    if len(d.groupby(['game_id','team']))!=544 or d.groupby(['game_id','team']).size().min()<18:
        raise ValueError('Missing or partial team data')
    required=set(SCORE)|{'def_punt_blocks','def_pat_blocks','def_fg_blocks'}
    d['points']=score(d.fillna({c:0 for c in required}),weights)
    player_points=d.groupby('player_id').points.sum()
    p=panel.join(player_points,on='id').fillna({'points':0})
    result={}
    tests=['published_fv','fixed','scoring','usage','fixed_half_fv_half_scoring_pct']
    for pos,rows in p.groupby('pos'):
        result[pos]={'players':len(rows),'observed_scoring_rows':int(rows.id.isin(player_points.index).sum())}
        for name in tests:
            result[pos][name]=float(spearmanr(rows[name],rows.points).statistic)
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for name in ('panel','stats','schedule'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    receipt=json.loads(Path(__file__).with_name('freeze-receipt.json').read_text())
    expected=receipt['sha256']['comparison-2026-w14.csv']
    if hashlib.sha256(a.panel.read_bytes()).hexdigest()!=expected:
        cli.error('Frozen paired-panel bytes do not match the original capture')
    w=json.loads((Path(__file__).resolve().parents[1]/
        'player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json').read_text())['scoring_settings']
    print(json.dumps(grade(pd.read_csv(a.panel),pd.read_csv(a.stats,low_memory=False),
        pd.read_csv(a.schedule,low_memory=False),w),indent=2))
