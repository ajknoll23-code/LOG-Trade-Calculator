"""Build dated football inputs by exact LOG position. No player quote is overwritten."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime,timedelta
from pathlib import Path
import hashlib,json,math,subprocess
import pandas as pd
from evaluate import calendar
from score_check import identity
from backtest import TEAM_MAP

SKILL=('QB','RB','WR','TE')
IDP=('DL','LB','DB')
POSITIONS=(*SKILL,*IDP,'K')
UNIT_METRIC={'QB':'share_team_dropbacks','RB':'share_team_carries','WR':'share_team_targets','TE':'share_team_targets',
             'DL':'defensive_snap_share','LB':'defensive_snap_share','DB':'defensive_snap_share'}
EXTRA_METRIC={'QB':'offensive_snap_share','RB':'share_team_targets','WR':'offensive_snap_share','TE':'offensive_snap_share',
              'DL':'tackle_equivalents_per_defensive_snap','LB':'tackle_equivalents_per_defensive_snap','DB':'tackle_equivalents_per_defensive_snap'}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def scores(raw,ss,pfr,gsi,w):
    s=ss[(ss.pfr_player_id.eq(pfr))&ss.st_snaps.gt(0)&ss.position.str.upper().isin(('K','PK'))]
    r=raw[raw.gsis.eq(gsi)]
    z=s[['game_id','week','team','st_snaps']].merge(r[['game_id','week','team','points']],on=['game_id','week','team'],validate='one_to_one')
    # Never infer a missing kicker score or treat a non-kicker special teams row as a kick.
    if not len(s) or len(s)!=len(z):return None
    return {'kind':'kicker_actuals_only_no_two_year_model','active_games':len(z),'current_LOG_points':round(float(z.points.sum()),4),
      'current_LOG_PPG_active':round(float(z.points.mean()),4),'weeks_since_verified_game':int(w-z.week.max()),
      'actual_special_teams_snaps':int(z.st_snaps.sum())}

def span(r,a,b,c):
    return {'prior_season':round(float(getattr(r,a)),5),'completed_weeks_to_date':round(float(getattr(r,b)),5),'recent':round(float(getattr(r,c)),5)}

def measured_role(raw,ss,pfr,gsi,w,pos):
    sid,share=('offense_snaps','offense_pct') if pos in SKILL else ('defense_snaps','defense_pct')
    s=ss[(ss.pfr_player_id.eq(pfr))&ss[sid].gt(0)]
    r=raw[raw.gsis.eq(gsi)]
    z=s[['game_id','week','team',sid,share]].merge(r[['game_id','week','team','points']],on=['game_id','week','team'],validate='one_to_one')
    if not len(s) or len(z)!=len(s) or z[share].isna().any() or z[share].lt(0).any() or z[share].gt(1).any():
        return None
    assert z.week.max()<=w
    recent=z[z.week.ge(w-4)].sort_values('week').tail(4)
    return {'kind':'verified_participation_and_actual_LOG_points_no_position_forecast','active_games_for_this_unit':len(z),
       'LOG_points_all_actions_in_these_games':round(float(z.points.sum()),4),
       'LOG_PPG_all_actions_in_these_games':round(float(z.points.mean()),4),
       'weeks_since_verified_unit_snaps':int(w-z.week.max()),
       'played_unit':'offense' if pos in SKILL else 'defense',
       'measured_unit_snaps':int(z[sid].sum()),'mean_unit_snap_share':round(float(z[share].mean()),5),
       'recent_unit_snap_share':round(float(recent[share].mean()),5) if len(recent) else None}

def main():
    t=ArgumentParser()
    for k in ('repo','public','forecast','actual','quotes','out'):t.add_argument(k,type=Path)
    t.add_argument('--allow-explicit-role-bridge',action='store_true')
    t.add_argument('--include-actual-only',action='store_true')
    t.add_argument('--week',type=int,required=True)
    t.add_argument('--observed-at',type=str,required=True)
    a=t.parse_args()
    stamp=datetime.fromisoformat(a.observed_at);assert stamp.utcoffset()==timedelta(0)
    first,last,finished=calendar(a.public/'games.csv')
    assert a.week+1 in first and finished[a.week] and last[a.week]<=stamp,'Batch week is not fully completed'
    quote=json.loads(a.quotes.read_text())
    tip=subprocess.check_output(['git','rev-parse','HEAD'],cwd=a.repo,text=True).strip()
    assert quote['pinned_git_source']==tip, 'Exact quote identity census pinned to the requested calculator'
    assert len(quote['verified_player_quotes'])==quote['exact_unique_sleeper_id_count']
    b=pd.DataFrame(quote['verified_player_quotes'])[['key','id','pos']]
    assert b.id.nunique()==len(b) and set(b.pos)==set(POSITIONS)
    links=identity(a.public).set_index('sleeper_id')
    raw=pd.read_csv(a.actual,dtype={'gsis':str})
    assert set(raw.week)==set(range(1,a.week+1)) and not raw.duplicated(['week','gsis']).any()
    raw['team']=raw.team.replace(TEAM_MAP)
    sf=pd.read_csv(a.public/'snap-2026.csv',low_memory=False,dtype={'pfr_player_id':str})
    sf=sf[sf.game_type.eq('REG')&sf.week.le(a.week)].copy()
    sf['team']=sf.team.replace(TEAM_MAP)
    fc=pd.read_csv(a.forecast,dtype={'id':str})
    fc=fc[fc.year.eq(2026)&fc.week.eq(a.week)].set_index('id')
    assert not fc.index.duplicated().any() and set(fc.pos)==set((*SKILL,*IDP))
    cache=json.loads((a.repo/'data/players_cache.json').read_text())['players']
    models=[];measured=[];kickers=[];skipped=[]
    for q in b.sort_values(['pos','id']).itertuples():
        row={'sleeper_id':q.id,'key':q.key,'LOG_position':q.pos}
        reason=None
        if q.id not in links.index:reason='missing_exact_Sleeper_to_NFL_identity'
        else:
            li=links.loc[q.id]
            row['gsis_id']=li.gsis_id
            if q.pos=='K':
                if pd.isna(li.pfr_id):reason='missing_exact_kicker_snap_identity'
                else:
                    a1=scores(raw,sf,li.pfr_id,li.gsis_id,a.week)
                    if a1:kickers.append(row|a1);continue
                    reason='no_complete_kicker_participation_and_scoring_match'
            elif li.gsis_id not in fc.index:reason='no_verified_forecast_features_at_cutoff'
            else:
                fr=fc.loc[li.gsis_id]
                if fr.pos!=q.pos:row['NFL_model_position']=fr.pos
                pub=cache.get(q.id,{})
                fantasy=pub.get('fantasy_positions')
                bridged=(a.allow_explicit_role_bridge and fr.pos!=q.pos and q.pos in IDP and fr.pos in IDP
                        and str(pub.get('player_id'))==q.id and isinstance(fantasy,list) and q.pos in fantasy)
                if fr.pos!=q.pos and not bridged:
                    reason='NFL_model_position_differs_from_LOG_position'
                else:
                    row['NFL_model_position']=fr.pos
                    row['role_receipt']='explicit_Sleeper_LOG_eligibility_NFL_model_role_preserved' if bridged else 'exact_LOG_position_matches_NFL_model'
                    role=span(fr,'prior_role','current_role','recent_role')
                    second=span(fr,'prior_second','current_second','recent_second')
                    snaps=span(fr,'prior_snap','current_snap','recent_snap')
                    assert all(0<=v<=1 for v in [*role.values(),*snaps.values()])
                    assert all(math.isfinite(v) and v>=0 for v in second.values())
                    assert 0<=fr.current_games<=a.week
                    points=span(fr,'prior_ppg','current_ppg','recent_ppg')
                    latest={k:[round(float(fr[k+'_1']),3),round(float(fr[k+'_2']),3)] for k in ('fixed','weekly','two_stage')}
                    assert all(math.isfinite(v) and v>=0 for x in latest.values() for v in x)
                    models.append(row|{'kind':'football_inputs_only','age_years_at_checkpoint':round(float(fr.age),4),
                      'active_games':{'prior_season':int(fr.prior_games),'completed_weeks_to_date':int(fr.current_games)},
                      'points_per_active_game':points,'offensive_or_defensive_snap_share':snaps,
                      UNIT_METRIC[q.pos]:role,EXTRA_METRIC[q.pos]:second,
                      'weeks_since_verified_game':int(fr.recency),
                      'next_two_season_LOG_point_forecasts_not_prices':latest})
                    continue
        if a.include_actual_only and q.pos!='K' and q.id in links.index:
            li=links.loc[q.id]
            if pd.notna(li.pfr_id):
                x=measured_role(raw,sf,li.pfr_id,li.gsis_id,a.week,q.pos)
                if x:
                    measured.append(row|x|{'model_held_reason':reason})
                    continue
        skipped.append(row|{'reason':reason})
    expected=Counter(b.pos)
    matched=Counter(r['LOG_position'] for r in [*models,*kickers,*measured])
    forecast_counts=Counter(r['LOG_position'] for r in models)
    bridge_counts=Counter(r['LOG_position'] for r in models if r['role_receipt'].startswith('explicit_Sleeper'))
    skips=Counter(r['LOG_position'] for r in skipped)
    assert expected==matched+skips
    assert len({r['sleeper_id'] for r in [*models,*kickers,*measured,*skipped]})==len(b)
    d={'schema_version':1,'status':'draft_football_inputs_no_price_changes','season':2026,'through_completed_week':a.week,
       'reconstructed_at_utc':stamp.isoformat(),'quote_identity_revision':tip,'runtime_quotes':quote['runtime_quote_count'],
       'exact_quotes':len(b),'model_input_rows':len(models),'explicit_IDP_cross_roles_inside_model_rows':sum(bridge_counts.values()),
       'actual_only_skill_or_IDP':len(measured),'verified_kicker_actuals':len(kickers),'no_refresh':len(skipped),
       'by_LOG_position':{k:{'exact_canonical':expected[k],'refreshed_or_verified_actuals':matched[k],
           'forecast':forecast_counts[k],'explicit_cross_role_forecasts':bridge_counts[k],
           'actuals_only':matched[k]-forecast_counts[k],'held':skips[k]} for k in POSITIONS},
       'input_content_hashes':{x.name:digest(x) for x in [a.forecast,a.actual,a.public/'games.csv',a.public/'snap-2026.csv']},
       'football_inputs':models,'other_verified_actuals_no_forecast':measured,'kicker_actuals':kickers,'excluded_with_reason':skipped,
       'important':'All outputs use exact identity and scoped game/position receipts. A kickoff or poor production never resolves an identity or positional conflict. Please do not reuse these points as trade prices.'}
    a.out.write_text(json.dumps(d,separators=(',',':'),allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in d.items() if k not in ('football_inputs','other_verified_actuals_no_forecast','kicker_actuals','excluded_with_reason')},indent=2))
if __name__=='__main__':main()
