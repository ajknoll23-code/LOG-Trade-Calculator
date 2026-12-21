"""Broaden PR #99 source years and require entirely matched game receipts."""
import numpy as np
import pandas as pd
from backtest import POS, OFF, SCORE, ALIASES, TEAM_MAP, score

def read_inputs(root, scoring, shadow=False, current_cut=14):
    sched=pd.read_csv(root/'games.csv',low_memory=False)
    sched=sched[sched.game_type.eq('REG') & sched.season.between(2013,2026 if shadow else 2025)].copy()
    sched=sched[sched.season.lt(2026) | sched.week.le(current_cut)]
    assert not sched.game_id.duplicated().any()
    assert sched[['home_score','away_score']].notna().all().all(), 'Incomplete game schedule'
    date=sched.groupby(['season','week']).gameday.max()
    poss=pd.concat([sched[['game_id','season','week','home_team']].rename(columns={'home_team':'team'}),
                    sched[['game_id','season','week','away_team']].rename(columns={'away_team':'team'})])
    poss['team']=poss.team.replace(TEAM_MAP)
    players=pd.read_csv(root/'players.csv',usecols=['gsis_id','pfr_id','birth_date'],dtype=str).dropna().drop_duplicates()
    players=players[~players.gsis_id.duplicated(False)&~players.pfr_id.duplicated(False)]
    born=players.set_index('gsis_id').birth_date.to_dict()
    scores, use, receipts = {}, {}, {}
    for y in range(2013,2027 if shadow else 2026):
        games=poss[poss.season.eq(y)]
        d=pd.read_csv(root/'unified'/f'stats-{y}.csv',low_memory=False)
        d=d[d.season_type.eq('REG') & (d.season.lt(2026) | d.week.le(current_cut))].copy()
        d['team']=d.team.replace(TEAM_MAP)
        assert set(d.game_id)==set(games.game_id), f'{y} scoring game coverage'
        assert not d.duplicated(['game_id','player_id']).any()
        valid=d.merge(games,on=['game_id','season','week','team'],validate='many_to_one')
        assert len(valid)==len(d), f'{y} game/team identity'
        d=d.fillna({c:0 for c in set(SCORE)|{'def_punt_blocks','def_pat_blocks','def_fg_blocks','targets','attempts','sacks_suffered'}})
        d['points']=score(d,scoring)
        d['dropbacks']=d.attempts+d.sacks_suffered
        d['tackles']=d.def_tackles_solo+.5*d.def_tackle_assists
        t=d.groupby(['game_id','team'])[['dropbacks','carries','targets']].sum().add_prefix('team_')
        cols=['game_id','team','player_id','position_group','points','dropbacks','carries','targets','tackles']
        s=pd.read_csv(root/f'snap-{y}.csv',low_memory=False)
        s=s[s.game_type.eq('REG') & (s.season.lt(2026) | s.week.le(current_cut))].copy()
        s['team']=s.team.replace(TEAM_MAP)
        assert not s.duplicated(['game_id','pfr_player_id']).any(), f'{y} duplicate participation'
        pre=len(s)
        s=s.merge(games,on=['game_id','season','week','team'],validate='many_to_one')
        assert len(s)==pre, f'{y} unmatched snap row'
        coverage=s.groupby(['game_id','team']).size()
        ok=set(coverage[coverage>=30].reset_index().groupby('game_id').size().loc[lambda a:a==2].index)
        assert ok==set(games.game_id), f'{y} incomplete snaps'
        s=s[s.game_id.isin(ok)].merge(players[['pfr_id','gsis_id']],left_on='pfr_player_id',right_on='pfr_id',validate='many_to_one')
        s=s.rename(columns={'gsis_id':'player_id'}).merge(d[cols],how='left',on=['game_id','team','player_id'],validate='one_to_one')
        s['pos']=s.position_group.where(s.position_group.isin(POS),s.position.map(ALIASES))
        s=s[s.pos.isin(POS)].join(t,on=['game_id','team'])
        num=['points','dropbacks','carries','targets','tackles']
        s[num]=s[num].fillna(0)
        active=s.pos.isin(OFF)
        s['share']=np.where(active,s.offense_pct,s.defense_pct)
        s['snaps']=np.where(active,s.offense_snaps,s.defense_snaps)
        s['role']=np.select([s.pos.eq('QB'),s.pos.eq('RB'),s.pos.isin(('WR','TE'))],
            [s.dropbacks/s.team_dropbacks.clip(lower=1),s.carries/s.team_carries.clip(lower=1),s.targets/s.team_targets.clip(lower=1)],default=s.share)
        s['second']=np.select([s.pos.eq('RB'),~active],[s.targets/s.team_targets.clip(lower=1),s.tackles/s.snaps.clip(lower=1)],default=s.share)
        assert s[['share','role','second']].ge(0).all().all() and s[['share','role']].le(1).all().all()
        pts=d[d.position_group.isin(POS)].groupby('player_id').points.sum()
        scores[y]=dict(pts)
        use[y]={p:g.sort_values('week') for p,g in s[s.snaps.gt(0)].groupby('player_id')}
        receipts[y]={'score_games':len(set(d.game_id)),'snap_games':len(ok),'players':len(use[y])}
    return date,born,scores,use,receipts

