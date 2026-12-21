"""Research only: position-specific, walk-forward LOG-scoring usage challenger."""
import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

POS = ("QB", "RB", "WR", "TE", "DL", "LB", "DB")
OFF = POS[:4]
WEEKS = (6, 10, 14)
HOLD = range(2021, 2025)
SCORE = {
    'passing_yards':'pass_yd', 'passing_tds':'pass_td', 'passing_interceptions':'pass_int',
    'passing_2pt_conversions':'pass_2pt', 'carries':'rush_att', 'rushing_yards':'rush_yd',
    'rushing_tds':'rush_td','rushing_2pt_conversions':'rush_2pt',
    'receptions':'rec','receiving_yards':'rec_yd','receiving_tds':'rec_td',
    'receiving_2pt_conversions':'rec_2pt','fumbles_lost_total':'fum_lost',
    'special_teams_tds':'st_td','fumble_recovery_tds':'fum_rec_td',
    'def_tackles_solo':'idp_tkl_solo','def_tackle_assists':'idp_tkl_ast',
    'def_tackles_for_loss':'idp_tkl_loss','def_fumbles_forced':'idp_ff','def_sacks':'idp_sack',
    'def_qb_hits':'idp_qb_hit','def_interceptions':'idp_int','def_pass_defended':'idp_pass_def',
    'def_tds':'idp_def_td','def_safeties':'idp_safe','fumble_recovery_opp':'idp_fum_rec',
}
TEAM_MAP={'LA':'LAR','WSH':'WAS','JAC':'JAX','OAK':'LV','SD':'LAC','STL':'LAR'}
ALIASES={p:p for p in POS}|dict(CB="DB", S="DB", SAF="DB", FS="DB", SS="DB",
    DE="DL", DT="DL", NT="DL", ILB="LB", MLB="LB", OLB="LB", FB="RB")
FIXED=['age','age_sq','prior_total','prior_ppg','prior_games']
REFRESH=FIXED+['current_ppg','current_games','recent_ppg','recency']
USAGE=REFRESH+['prior_snap','current_snap','recent_snap','snap_delta',
               'prior_role','current_role','recent_role','role_delta',
               'prior_second','current_second','recent_second']

def score(d,s):
    pts=sum(d[c]*s[k] for c,k in SCORE.items())
    pts += s['idp_blk_kick']*sum(d[c] for c in ('def_punt_blocks','def_pat_blocks','def_fg_blocks'))
    for c,label,tiers in (
        ('passing_yards','pass_yd',((300,400,'300'),(400,np.inf,'400'))),
        ('rushing_yards','rush_yd',((100,200,'100'),(200,np.inf,'200'))),
        ('receiving_yards','rec_yd',((100,200,'100'),(200,np.inf,'200'))),
    ):
        for lo,hi,k in tiers:
            pts += s.get(f'bonus_{label}_{k}',0)*d[c].between(lo,hi,inclusive='left')
    pts += s['bonus_sack_2p']*(d.def_sacks>=2)
    pts += s['idp_pass_def_3p']*(d.def_pass_defended>=3)
    pts += s['bonus_tkl_10p']*(d.def_tackles_solo+d.def_tackle_assists>=10)
    return pts

def read_inputs(root, scoring, shadow=False):
    sched=pd.read_csv(root/'games.csv',low_memory=False)
    sched=sched[sched.game_type.eq('REG') & sched.season.between(2015,2026 if shadow else 2025)].copy()
    sched=sched[sched.season.lt(2026) | sched.week.le(14)]
    assert not sched.game_id.duplicated().any()
    date=sched.groupby(['season','week']).gameday.max()
    poss=pd.concat([sched[['game_id','season','week','home_team']].rename(columns={'home_team':'team'}),
                    sched[['game_id','season','week','away_team']].rename(columns={'away_team':'team'})])
    poss['team']=poss.team.replace(TEAM_MAP)
    players=pd.read_csv(root/'players.csv',usecols=['gsis_id','pfr_id','birth_date'],dtype=str).dropna().drop_duplicates()
    players=players[~players.gsis_id.duplicated(False)&~players.pfr_id.duplicated(False)]
    born=players.set_index('gsis_id').birth_date.to_dict()
    scores, use, receipts = {}, {}, {}
    for y in range(2015,2027 if shadow else 2026):
        games=poss[poss.season.eq(y)]
        d=pd.read_csv(root/'unified'/f'stats-{y}.csv',low_memory=False)
        d=d[d.season_type.eq('REG') & (d.season.lt(2026) | d.week.le(14))].copy()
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
        s=s[s.game_type.eq('REG') & (s.season.lt(2026) | s.week.le(14))].copy()
        s['team']=s.team.replace(TEAM_MAP)
        assert not s.duplicated(['game_id','pfr_player_id']).any(), f'{y} duplicate participation'
        s=s.merge(games,on=['game_id','season','week','team'],validate='many_to_one')
        coverage=s.groupby(['game_id','team']).size()
        ok=set(coverage[coverage>=30].reset_index().groupby('game_id').size().loc[lambda a:a==2].index)
        assert len(ok)>=len(set(games.game_id))*.98, f'{y} incomplete snaps'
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

def features(prior,cur,age,w):
    def desc(frame):
        return [len(frame),frame.points.sum(),frame.points.mean(),frame.share.mean(),frame.role.mean(),frame.second.mean()] if len(frame) else [0]*6
    g,total,pp,s0,r0,b0=desc(prior)
    n,_,now,s1,r1,b1=desc(cur)
    recent=cur[cur.week.ge(w-4)].tail(4)
    k,_,last,s2,r2,b2=desc(recent)
    if not k:
        s2,r2,b2=s1,r1,b1
    # Stabilize small samples with same-player earlier observations, not future rows.
    older=cur.loc[~cur.index.isin(recent.index)]
    _,_,_,so,ro,_=desc(older)
    old_weight=min(len(older),4); prior_weight=min(g,4)
    s_base=(old_weight*so+prior_weight*s0)/max(old_weight+prior_weight,1)
    r_base=(old_weight*ro+prior_weight*r0)/max(old_weight+prior_weight,1)
    confidence=(k/(k+3)) if old_weight+prior_weight else 0
    gap=(w-int(cur.week.max())) if n else w
    return [age, (age-27)**2, total, pp, g, now,n,last,gap,s0,s1,s2,
            confidence*(s2-s_base),r0,r1,r2,confidence*(r2-r_base),b0,b1,b2]

def build(date,born,scores,use,shadow=False):
    rows=[]; empty=next(iter(use[2015].values())).iloc[:0]
    for y in [*range(2016,2025), *([2026] if shadow else [])]:
        ids=use[y-1].keys() | use[y].keys()
        for w in ((14,) if y==2026 else WEEKS):
            asof=pd.Timestamp(date.loc[(y,w)])
            for i in sorted(ids):
                cur=use[y].get(i,empty)
                cur=cur[cur.week.le(w)]
                prior=use[y-1].get(i,empty)
                if max(len(cur),len(prior))<3 or i not in born:continue
                age=(asof-pd.Timestamp(born[i])).days/365.2425
                if not 19<=age<=49: continue
                # Do not use future position or roster information for membership.
                p=cur.iloc[-1].pos if len(cur) else prior.iloc[-1].pos
                rows.append([y,w,i,p,scores[y+1].get(i,0) if y<2026 else np.nan,*features(prior,cur,age,w)])
    return pd.DataFrame(rows,columns=['year','week','id','pos','outcome',*USAGE])

def predictions(rows,years=HOLD):
    pred=[]
    for y in years:
        for p in POS:
            for w in ((14,) if y==2026 else WEEKS):
                # At week w, season y is not finished. Neither is origin y-1's label.
                tr=rows[(rows.year<=y-2)&rows.pos.eq(p)&rows.week.eq(w)]
                te=rows[rows.year.eq(y)&rows.pos.eq(p)&rows.week.eq(w)].copy()
                assert len(tr)>50 and len(te)>25
                for name,cols in zip(('fixed','scoring','usage'),(FIXED,REFRESH,USAGE)):
                    pipe=make_pipeline(StandardScaler(),Ridge(alpha=20))
                    te[name]=pipe.fit(tr[cols],tr.outcome).predict(te[cols]).clip(0)
                pred.append(te)
    return pd.concat(pred)

def report(all_):
    by=[]
    for (y,p),block in all_.groupby(['year','pos']):
        r={'origin':int(y),'pos':p,'rows':len(block)}
        for k in ('fixed','scoring','usage'):
            rho=[]; top=[]
            for _,g in block.groupby('week'):
                n=min(12,len(g))
                rho.append(float(spearmanr(g[k],g.outcome).statistic))
                top.append(len(set(g.nlargest(n,k).id)&set(g.nlargest(n,'outcome').id))/n)
            r[k]={'rho':float(np.mean(rho)), 'mae':float(abs(block[k]-block.outcome).mean()),'top12':float(np.mean(top))}
        by.append(r)
    return by

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('source_dir',type=Path)
    ap.add_argument('--out',type=Path,default=Path('receipt.json'))
    ap.add_argument('--shadow',type=Path,help='Optional W14 2026 no-label forecast file, never used in pricing')
    args=ap.parse_args()
    root=args.source_dir
    scoring_path=Path(__file__).resolve().parents[1]/'player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json'
    scoring=json.loads(scoring_path.read_text())['scoring_settings']
    date,born,scores,use,coverage=read_inputs(root,scoring,bool(args.shadow))
    data=build(date,born,scores,use,bool(args.shadow))
    years=range(2015,2027 if args.shadow else 2026)
    files=[root/'games.csv',root/'players.csv',*[root/'unified'/f'stats-{i}.csv' for i in years],*[root/f'snap-{i}.csv' for i in years]]
    played=predictions(data)
    out={'coverage':coverage, 'evaluation':report(played),
         'veteran_sensitivity':report(played[played.prior_games.ge(8)]),
         'hashes':{str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
         'scoring_sha256':hashlib.sha256(scoring_path.read_bytes()).hexdigest()}
    if args.shadow:
        current=predictions(data,(2026,))
        current=current[['week','pos','id','current_games','prior_games','fixed','scoring','usage']].copy()
        assert not current.duplicated(['week','pos','id']).any()
        current.sort_values(['pos','id']).to_csv(args.shadow,index=False,float_format='%.6f')
        out['shadow']={'cutoff':'2026 W14','outcome':'2027 regular-season points proxy',
                       'n':len(current),'forecast_sha256':hashlib.sha256(args.shadow.read_bytes()).hexdigest()}
    args.out.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    main()
